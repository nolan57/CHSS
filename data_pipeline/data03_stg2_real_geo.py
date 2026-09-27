# -*- coding: utf-8 -*-
"""data03_stg2_real_geo: Route-B improvement path (1)+(5) — REAL-geometry
targets for Stage-2, inverted from real OpenCPOP sung audio.

Re-target per `Architecture_and_Design/DSS Route-B Improvement Guidance —
Lifting the Geometry Ceiling to Intelligible Lyrics.md` (D-1): the terminated
`stg2_cloud_prep.py` target was the 3-archetype train-free prior
(`schedule_19`); this builder replaces the Stage-2 training target with
per-frame geometry inverted from the real recordings, with an explicit
per-frame confidence `q_g` in [0,1] (guidance §3: the target is
`(A19, confidence)`, never proxy-as-ground-truth) and the D6 extension
`nasal_weight(t)` (guidance path 2).

Method (probed 2026-09-26, probe rounds 1-10; see checklist round notes):
  real wav 48k -> 16k -> per-frame LPC(18) root formants -> per-window
  median F1..F3 -> 10-D articulator search (horn-base + dual Gaussian
  constriction, areas hard-bounded [0.3, 12] cm^2 = physiological by
  construction) matching F1..F3 on the VALIDATED lossy Webster chain
  (`webster_lip_transfer` family) -> a44 -> `coarse_projection` -> a19
  (the frozen 19-node contract representation).
Absolute envelope matching of real audio is ill-posed (model-family gap
~5 dB, probed); only formant POSITIONS are matched — the robust, model-
invariant quantity. Non-vowel frames carry the Stage-1 prior placeholder
with q_g = 0 (consonant physics is improvement path 3, not in scope here).

Determinism: per-window seeds are content-hash derived; Nelder-Mead is
deterministic given the seed; multiprocessing does not affect values.

Outputs (under data_pipeline/data03_stg2_real_geo/):
  stg2_corpus_real.npz   per-utterance, frame-aligned targets:
                         phn [N,Tmax,58] one-hot, f0 [N,Tmax] log-Hz (score),
                         singer [N], T [N], a19 [N,Tmax,19] m^2,
                         qg [N,Tmax] in [0,1], nw [N,Tmax] in [0,1]
  stg2_real_vocab.json   phoneme vocab (same PHN_DIM=58 contract)
  geo_library.npz        per-window records + (final, slot, f0-bin) aggregates
  build_log.json         run metadata
"""
import argparse
import hashlib
import json
import os
import pickle
import sys
import time
import wave
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import scipy.signal as sps
from scipy.linalg import solve_toeplitz
from scipy.optimize import minimize
from scipy.signal import find_peaks

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import verify_b_b04 as b4                      # from_opencpop_ann, timeline
import verify_v40_c4_fdtd_webster as fdtd      # independent FDTD (gate use)
from dss_kan.targets import coarse_projection  # 44 -> 19 contract refit
from tract.webster_pinn import smooth_env_db, webster_lip_transfer, ZETA_REF

# ── vocabulary (locked Stage-2 contract: PHN_DIM = 58) ──────────────────────
from stg2_cloud_prep import (AP, FINALS, FPS, FALLBACK, INITIALS, PHN, PHN_IDX,
                             PHN_DIM, SP, midi_hz)

ANN_DIR = os.path.join("data_pipeline", "data02_out", "ann")
WAV_DIR = os.path.join("data_pipeline", "data02_out", "real")
OUT_DIR = os.path.join("data_pipeline", "data03_stg2_real_geo")

SR = 16000
LPC_ORDER = 18
PREEMPH = 0.97
FRAME_S, HOP_S = 0.024, 0.008
MIN_FRAME_S = 0.020                             # partial frames allowed
FT_FINE = np.arange(150.0, 3951.0, 25.0)       # chain probe grid (C3 convention)
MM_BAND = (200.0, 3300.0)                      # C5 LSD band
MM = (FT_FINE >= MM_BAND[0]) & (FT_FINE <= MM_BAND[1])

NASAL_FINALS = {"an", "en", "in", "un", "vn", "ang", "eng", "ing", "ong",
                "ian", "iang", "uan", "uang", "iong"}
VOWEL_LIKE = set(FINALS) | {"v", "er"}          # finals carry the vowel nucleus
F0_BINS = ((0.0, 55.0), (55.0, 67.0), (67.0, 200.0))   # MIDI edges
# compact singer ids 0..17 for the trainer embedding (raw OpenCPOP ids are
# 1,2,10..25 — feeding them to Embedding(18) is out-of-range)
SINGERS = [1, 2] + list(range(10, 26))
SINGER_IDX = {s: i for i, s in enumerate(SINGERS)}

# 10-D articulator family (horn base + dual Gaussian constriction + lips)
RANGES = np.array([
    [0.30, 2.50],    # go    glottal-end area cm^2
    [2.50, 11.0],    # ph    pharyngeal/mid base area cm^2
    [0.40, 4.00],    # k     horn exponent
    [0.03, 0.95],    # tp    constriction-1 centre (0=glottis, 1=lips)
    [0.025, 0.30],   # tw    constriction-1 width
    [0.00, 6.50],    # td    constriction-1 depth cm^2
    [0.03, 0.95],    # bp    constriction-2 centre
    [0.025, 0.30],   # bw    constriction-2 width
    [0.00, 4.00],    # bd    constriction-2 depth cm^2
    [0.02, 1.00],    # la    lip aperture
])
_NSEG = 44
_XS = np.linspace(0.0, 1.0, _NSEG)
_AREA_CM2 = (0.3, 12.0)                          # physiological hard bound

_QG_ERR_MAX = 0.25        # formant recovery rel-err hard gate
_QG_ERR_SCALE = 0.25
_QG_FRAMES_FULL = 10      # frames for full frame-factor credit
_QG_NASAL_PENALTY = 0.6   # nasal-coda final head windows
MIN_FORMANT_FRAMES = 3
MIN_REL_ERR_GATE = 0.25


# ── audio front-end ──────────────────────────────────────────────────────────
def load_wav_16k(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    x = raw.astype(np.float64) / 32768.0
    if sr != SR:
        g = np.gcd(int(sr), SR)
        x = sps.resample_poly(x, SR // g, sr // g)
    return x


def lpc_a(fr, order=LPC_ORDER, pre=PREEMPH):
    y = np.append(fr[0], fr[1:] - pre * fr[:-1])
    y = (y - y.mean()) * np.hanning(y.size)
    r = np.correlate(y, y, mode="full")[y.size - 1:]
    r = r / (r[0] + 1e-12)
    if r[0] <= 0:
        return None
    return np.concatenate(
        ([1.0], -solve_toeplitz(r[:order], r[1:order + 1])))


def frame_formants(fr, sr=SR, n_f=3):
    a = lpc_a(fr)
    if a is None:
        return None
    rr = np.roots(a)
    rr = rr[np.imag(rr) > 0]
    ff = []
    for z in rr:
        fq = np.angle(z) * sr / (2 * np.pi)
        bw = -np.log(np.abs(z) + 1e-12) * sr / np.pi
        if 180 <= fq <= 3600 and 30 <= bw <= 500:
            ff.append(fq)
    return sorted(ff)[:n_f] if len(ff) >= n_f else None


def window_formants(x, t0, t1, n_f=3):
    """Median per-frame LPC root formants over [t0, t1]; None if sparse."""
    n0, n1 = int(t0 * SR), int(t1 * SR)
    seg = x[n0:n1]
    fl = int(FRAME_S * SR)
    minfl = int(MIN_FRAME_S * SR)
    hp = int(HOP_S * SR)
    picked = []
    for s in range(0, max(seg.size - minfl, 1), hp):
        fr = seg[s:min(s + fl, seg.size)]
        if fr.size < minfl or np.sqrt(np.mean(fr ** 2)) < 1e-4:
            continue
        f = frame_formants(fr, n_f=n_f)
        if f is not None:
            picked.append(f)
    if len(picked) < MIN_FORMANT_FRAMES:
        return None, len(picked)
    med = [float(np.median([f[k] for f in picked])) for k in range(n_f)]
    return med, len(picked)


# ── validated-chain forward (numpy mirror; gate checks vs torch) ─────────────
def chain_transfer_np(areas, freqs, zeta=ZETA_REF):
    """Numpy mirror of webster_pinn.webster_lip_transfer (closed-glottis,
    lossy ABCD chain + Robin terminal). Vectorised over freqs."""
    a = np.asarray(areas, dtype=np.float64).reshape(-1)
    f = np.asarray(freqs, dtype=np.float64)
    n = a.size
    dx = 0.175 / n
    kc = 2 * np.pi * f / 343.0 - 1j * (2 * np.pi * 9.0 / (2 * 343.0))
    cosk, sink = np.cos(kc * dx), np.sin(kc * dx)
    m11 = np.ones_like(f, dtype=np.complex128)
    m12 = np.zeros_like(f, dtype=np.complex128)
    m21 = np.zeros_like(f, dtype=np.complex128)
    m22 = np.ones_like(f, dtype=np.complex128)
    for i in range(n):
        z0 = 1.21 * 343.0 / a[i]
        n11 = cosk * m11 - 1j * z0 * sink * m21
        n12 = cosk * m12 - 1j * z0 * sink * m22
        n21 = -1j * sink / z0 * m11 + cosk * m21
        n22 = -1j * sink / z0 * m12 + cosk * m22
        m11, m12, m21, m22 = n11, n12, n21, n22
    omega = 2 * np.pi * f
    z_term = 1.21 * (1j * omega + 2 * np.pi * 9.0) / (zeta * a[-1])
    return 1.0 / (m11 - z_term * m21)


def chain_env(areas):
    h = chain_transfer_np(areas, FT_FINE)
    _, env = smooth_env_db(np.abs(h), FT_FINE)
    return env


def env_formants(env, n=4):
    idx, _ = find_peaks(env[MM], distance=6, prominence=1.5)
    return sorted(FT_FINE[MM][idx])[:n]


# ── 10-D articulator family + search ─────────────────────────────────────────
def artic_area(p):
    go, ph, k, tp, tw, td, bp, bw, bd, la = p
    base = go + (ph - go) * _XS ** k
    a = (base - td * np.exp(-((_XS - tp) ** 2) / (2 * tw ** 2))
         - bd * np.exp(-((_XS - bp) ** 2) / (2 * bw ** 2)))
    a += (_XS - 0.62).clip(0.0, 1.0) * 2.0 * la
    a[:1] = go
    a[-1] = max(0.4 + 6.0 * la, _AREA_CM2[0])
    return np.clip(a, _AREA_CM2[0], _AREA_CM2[1]) * 1e-4


W_SMOOTH = 5e-5        # profile curvature weight
W_CLOSED = 0.15        # near-closure hinge weight — tie-breaker ONLY (steers
_CLOSED_FLOOR = 0.5e-4  # away from the FDTD floor when the formant fit is
                        # equivalent; at 2.0 it fights the objective, grinds
                        # every NM run to maxfev — 45x slower, no A/B gain)


def _obj(pn, f_tgt):
    p = RANGES[:, 0] + np.clip(pn, 0.0, 1.0) * (RANGES[:, 1] - RANGES[:, 0])
    a44 = artic_area(p)
    env = chain_env(a44)
    fk = env_formants(env, n=len(f_tgt) + 1)
    if len(fk) < len(f_tgt):
        return 10.0
    l_form = float(np.mean([((a - b) / b) ** 2 for a, b in zip(fk, f_tgt)]))
    d2 = np.diff(a44, 2) / (1.0 / (a44.size - 1)) ** 2
    a_min = float(a44.min())
    l_closed = max(0.0, (_CLOSED_FLOOR - a_min) / _CLOSED_FLOOR) ** 2
    return l_form + W_SMOOTH * float(np.mean(d2 ** 2)) + W_CLOSED * l_closed


def invert_artic(f_tgt, seed=0, n_start=16, maxiter=1500, n_seed_tries=2):
    """Multi-start Nelder-Mead formant match in the 10-D articulator family;
    best of n_seed_tries seeds (search-robustness guard).

    Returns dict(a44, rel_err, obj); a44=None on failure."""
    best = (np.inf, None)
    for k in range(n_seed_tries):
        rng = np.random.RandomState((seed + 7919 * k) & 0x7FFFFFFF)
        starts = [np.full(10, 0.5)] + [rng.rand(10) for _ in range(n_start - 1)]
        for x0 in starts:
            r = minimize(_obj, x0, args=(tuple(f_tgt),), method="Nelder-Mead",
                         options={"xatol": 1e-3, "fatol": 1e-8,
                                  "maxiter": maxiter, "maxfev": 2000})
            if r.fun < best[0]:
                best = (float(r.fun), r.x)
    # refinement: jittered local restarts around the incumbent best
    if best[1] is not None and np.isfinite(best[0]):
        rng = np.random.RandomState((seed + 104729) & 0x7FFFFFFF)
        for scale in (0.02, 0.06, 0.12):
            for _ in range(4):
                x0 = np.clip(best[1] + rng.randn(10) * scale, 0.0, 1.0)
                r = minimize(_obj, x0, args=(tuple(f_tgt),),
                             method="Nelder-Mead",
                             options={"xatol": 1e-3, "fatol": 1e-8,
                                      "maxiter": 600, "maxfev": 800})
                if r.fun < best[0]:
                    best = (float(r.fun), r.x)
    if best[1] is None or not np.isfinite(best[0]):
        return {"a44": None, "rel_err": np.inf, "obj": np.inf}
    p = RANGES[:, 0] + np.clip(best[1], 0, 1) * (RANGES[:, 1] - RANGES[:, 0])
    a44 = artic_area(p)
    env = chain_env(a44)
    fk = env_formants(env, n=len(f_tgt))
    if len(fk) < len(f_tgt):
        return {"a44": a44, "rel_err": np.inf, "obj": best[0]}
    rel = float(np.mean([abs(a - b) / b for a, b in zip(fk, f_tgt)]))
    return {"a44": a44, "rel_err": rel, "obj": best[0]}


def window_seed(utt_id, tok, k):
    h = hashlib.md5(f"{utt_id}:{tok}:{k}".encode("utf-8")).hexdigest()
    return int(h[:8], 16)


# ── window planning ──────────────────────────────────────────────────────────
# anchor windows as (start_frac, end_frac) of the final span, per class
ANCH_ORAL_3 = [(0.15, 0.40), (0.375, 0.625), (0.60, 0.85)]   # long finals
ANCH_ORAL_2 = [(0.15, 0.50), (0.50, 0.85)]                   # short finals
ANCH_NASAL = [(0.10, 0.30), (0.32, 0.55)]      # vowel head only (coda nasal)
NW_RAMP = (0.55, 0.95)                          # nasal_weight ramp fractions
THREE_ANCHOR_FRAMES = 22                        # >= 220 ms span -> 3 anchors


def plan_windows(tokens, segs):
    """Yield per-final-occurrence window plans.

    Each plan: dict(tok, i0, i1 (frames), nasal, anchors=[(t0,t1,slot)])."""
    out = []
    for (i0, i1), tok in zip(_spans(segs), tokens):
        p = FALLBACK.get(tok, tok)
        if p not in VOWEL_LIKE:
            continue
        dur = i1 - i0
        if dur < 8:                                # <80 ms: too short to invert
            continue
        nasal = p in NASAL_FINALS or tok in NASAL_FINALS
        if nasal:
            fracs = ANCH_NASAL
        else:
            fracs = ANCH_ORAL_3 if dur >= THREE_ANCHOR_FRAMES else ANCH_ORAL_2
        anchors = [(i0 + int(round(a * dur)), i0 + int(round(b * dur)), k)
                   for k, (a, b) in enumerate(fracs)]
        out.append({"tok": p, "raw_tok": tok, "i0": int(i0), "i1": int(i1),
                    "nasal": bool(nasal), "anchors": anchors})
    return out


def _spans(segs):
    out = []
    for (start, end, *_rest) in segs:
        i0 = int(round(start * FPS))
        i1 = max(i0, int(round(end * FPS)))
        out.append((i0, i1))
    return out


# ── per-utterance processing ─────────────────────────────────────────────────
def process_utterance(ann_path, wav_path):
    """Invert all vowel windows of one utterance.

    Returns dict with padded per-frame arrays + window records."""
    ann = json.load(open(ann_path, encoding="utf-8"))
    utt_id = ann["segment_id"]
    ir = b4.from_opencpop_ann(ann_path)
    t_end = ann["phn_end_time"][-1]
    T = int(np.ceil(t_end * FPS)) + 1
    tokens, segs = b4.build_phn_timeline(ir, T, fps=FPS)[1:3]

    # score f0 per frame (same convention as the terminated builder)
    f0 = np.zeros(T, dtype=np.float64)
    for note in ir.notes:
        j0 = int(round(note.start * FPS))
        j1 = min(max(j0, int(round(note.end * FPS))), T)
        if note.midi is not None:
            f0[j0:j1] = np.log(midi_hz(note.midi))

    x = load_wav_16k(wav_path)
    plans = plan_windows(tokens, segs)

    # prior placeholder (Stage-1 REST anchor) for non-vowel frames
    prior19 = np.asarray(b4.anchor19("REST"), dtype=np.float64).reshape(19)
    a19 = np.tile(prior19, (T, 1))
    qg = np.zeros(T, dtype=np.float64)
    nw = np.zeros(T, dtype=np.float64)

    records = []
    for plan in plans:
        i0, i1 = plan["i0"], plan["i1"]
        anchors = []
        for (w0, w1, slot) in plan["anchors"]:
            if w1 <= w0 or w0 * 0.01 >= x.size / SR:
                continue
            fmed, nfr = window_formants(x, w0 / FPS, w1 / FPS)
            if fmed is None:
                anchors.append({"slot": slot, "ok": False, "nfr": nfr,
                                "t0": w0, "t1": w1})
                continue
            seed = window_seed(utt_id, plan["tok"] + str(slot), slot)
            res = invert_artic(fmed, seed=seed)
            a44, rel = res["a44"], res["rel_err"]
            if a44 is None or not np.isfinite(rel) or rel > MIN_REL_ERR_GATE:
                anchors.append({"slot": slot, "ok": False, "nfr": nfr,
                                "t0": w0, "t1": w1})
                continue
            q = (max(0.0, 1.0 - rel / _QG_ERR_SCALE)
                 * min(1.0, nfr / _QG_FRAMES_FULL)
                 * (_QG_NASAL_PENALTY if plan["nasal"] else 1.0))
            # contract quantity: UNCLIPPED 19-node control coefficients
            # (B1 convention — controls may undershoot; the A16-B screen and
            # the render floor apply to the EXPANDED 44-seg curve). Screening
            # failure -> qg = 0 (evidence discipline: never doctor targets).
            a19_c = coarse_projection(a44)
            a44_rt = np.asarray(b4.up44(a19_c.reshape(1, -1))[0],
                                dtype=np.float64)
            scr = (np.isfinite(a44_rt).all() and (a44_rt > 0).all()
                   and a44_rt.min() >= 5e-6 and a44_rt.max() <= 2e-3)
            if not scr:
                q = 0.0
            anchors.append({"slot": slot, "ok": True, "nfr": nfr,
                            "t0": w0, "t1": w1, "a19": a19_c,
                            "formants": fmed, "rel_err": rel, "qg": float(q),
                            "a44": a44, "a44_rt_min": float(a44_rt.min()),
                            "a44_rt_max": float(a44_rt.max())})
        ok = [a for a in anchors if a.get("ok")]
        if not ok:
            continue                             # prior + qg=0 stand
        # frame grid across the span: piecewise-linear between anchor centres
        cs = [0.5 * (a["t0"] + a["t1"]) for a in ok]
        vals = np.stack([a["a19"] for a in ok])              # (K,19) m^2
        qs = np.asarray([a["qg"] for a in ok])
        fr = np.arange(i0, i1)
        cfr = (fr - i0) / max(i1 - i0, 1)
        a19_span = np.stack([np.interp(cfr, cs, vals[:, j]) for j in range(19)],
                            axis=1)
        qg_span = np.interp(cfr, cs, qs)
        a19[i0:i1] = a19_span
        qg[i0:i1] = qg_span
        if plan["nasal"]:
            r0 = i0 + int(round(NW_RAMP[0] * (i1 - i0)))
            r1 = i0 + int(round(NW_RAMP[1] * (i1 - i0)))
            nw[i0:i1] = 0.0
            if r1 > r0:
                nw[r0:r1] = np.linspace(0.0, 1.0, r1 - r0)
            nw[r1:i1] = 1.0
        for a in ok:
            records.append({
                "final": plan["tok"], "nasal": plan["nasal"],
                "slot": a["slot"], "utt": utt_id,
                "singer": int(ann["singer"]),
                "f0_bin": int(next((b for b, (lo, hi) in enumerate(F0_BINS)
                                    if lo <= np.exp(f0[min(max(int(0.5 * (a["t0"] + a["t1"]) - 1), 0), T - 1)]) < hi), 2)),
                "a19": a["a19"], "formants": a["formants"],
                "rel_err": a["rel_err"], "qg": a["qg"], "nfr": a["nfr"],
                "a44_min": float(a["a44"].min()),
                "a44_rt_min": a["a44_rt_min"], "a44_rt_max": a["a44_rt_max"],
            })

    phn_oh = np.zeros((T, PHN_DIM), dtype=np.float64)
    for (i0, i1), tok in zip(_spans(segs), tokens):
        j = PHN_IDX.get(FALLBACK.get(tok, tok), PHN_IDX[SP])
        phn_oh[i0:min(i1, T), j] = 1.0

    return {"utt": utt_id, "T": T, "a19": a19, "qg": qg, "nw": nw,
            "phn": phn_oh, "f0": f0,
            "singer": SINGER_IDX[int(ann["singer"])],
            "records": records}


CACHE_DIR = os.path.join(OUT_DIR, "cache")


def _cache_path(ann_path):
    return os.path.join(CACHE_DIR, os.path.basename(ann_path)[:-5] + ".pkl")


def _worker(args):
    ann_path, wav_path = args
    cp = _cache_path(ann_path)
    try:
        if os.path.exists(cp) and os.path.getsize(cp) > 0:
            with open(cp, "rb") as fh:
                return pickle.load(fh), None
        res = process_utterance(ann_path, wav_path)
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(cp, "wb") as fh:
            pickle.dump(res, fh, protocol=4)
        return res, None
    except Exception as exc:                     # noqa: BLE001 — per-utt isolation
        return None, f"{os.path.basename(ann_path)}: {exc!r}"


# ── main build ───────────────────────────────────────────────────────────────
def gather_files(pilot, full, limit):
    files = sorted(
        os.path.join(ANN_DIR, f) for f in os.listdir(ANN_DIR)
        if f.endswith(".json"))
    if full:
        pass
    elif pilot:
        by_singer = {}
        for fp in files:
            s = int(os.path.basename(fp).split("_")[1])
            by_singer.setdefault(s, []).append(fp)
        files = [fp for s in sorted(by_singer)
                 for fp in by_singer[s][:pilot]]
    if limit:
        files = files[:limit]
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", type=int, default=0,
                    help="K utterances per singer (stratified pilot)")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=max(1, os.cpu_count() - 2))
    ap.add_argument("--out-dir", type=str, default=OUT_DIR)
    args = ap.parse_args()
    if not args.full and not args.pilot and not args.limit:
        ap.error("one of --pilot K / --full / --limit N is required")

    os.makedirs(args.out_dir, exist_ok=True)
    os.makedirs(os.path.join(args.out_dir, "cache"), exist_ok=True)
    files = gather_files(args.pilot, args.full, args.limit)
    t0 = time.time()
    print(f"[stg2-real] {len(files)} utterances, workers={args.workers}",
          flush=True)

    jobs = []
    for fp in files:
        base = os.path.basename(fp)[:-5]
        wav = os.path.join(WAV_DIR, base + ".wav")
        if not os.path.exists(wav):
            print(f"[stg2-real] MISSING wav for {base}", flush=True)
            continue
        jobs.append((fp, wav))

    results, errors = [], []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for res, err in ex.map(_worker, jobs):
            if err:
                errors.append(err)
                print(f"[stg2-real] ERR {err}", flush=True)
            else:
                results.append(res)

    order = {os.path.basename(fp)[:-5]: i for i, fp in enumerate(files)}
    results.sort(key=lambda r: order.get(r["utt"], 1 << 30))

    Tmax = max(r["T"] for r in results)
    n = len(results)
    corpus = {
        "phn": np.zeros((n, Tmax, PHN_DIM), dtype=np.float32),
        "f0": np.zeros((n, Tmax), dtype=np.float32),
        "singer": np.asarray([r["singer"] for r in results], dtype=np.int32),
        "T": np.asarray([r["T"] for r in results], dtype=np.int32),
        "a19": np.zeros((n, Tmax, 19), dtype=np.float32),
        "qg": np.zeros((n, Tmax), dtype=np.float32),
        "nw": np.zeros((n, Tmax), dtype=np.float32),
    }
    for i, r in enumerate(results):
        t = r["T"]
        corpus["phn"][i, :t] = r["phn"]
        corpus["f0"][i, :t] = r["f0"]
        corpus["a19"][i, :t] = r["a19"]
        corpus["qg"][i, :t] = r["qg"]
        corpus["nw"][i, :t] = r["nw"]
    np.savez_compressed(os.path.join(args.out_dir, "stg2_corpus_real.npz"),
                        **corpus)
    with open(os.path.join(args.out_dir, "stg2_real_vocab.json"), "w",
              encoding="utf-8") as fh:
        json.dump({"PHN_DIM": PHN_DIM, "phn": PHN, "idx": PHN_IDX,
                   "fallbacks": FALLBACK}, fh, ensure_ascii=False, indent=2)

    # library
    recs = [r for res in results for r in res["records"]]
    lib = {
        "rec_final": np.asarray([r["final"] for r in recs]),
        "rec_nasal": np.asarray([r["nasal"] for r in recs], dtype=bool),
        "rec_slot": np.asarray([r["slot"] for r in recs], dtype=np.int32),
        "rec_utt": np.asarray([r["utt"] for r in recs]),
        "rec_singer": np.asarray([r["singer"] for r in recs], dtype=np.int32),
        "rec_f0_bin": np.asarray([r["f0_bin"] for r in recs], dtype=np.int32),
        "rec_a19": np.stack([r["a19"] for r in recs]).astype(np.float32)
        if recs else np.zeros((0, 19), dtype=np.float32),
        "rec_formants": (np.stack([r["formants"] for r in recs])
                         .astype(np.float32) if recs
                         else np.zeros((0, 3), dtype=np.float32)),
        "rec_rel_err": np.asarray([r["rel_err"] for r in recs],
                                  dtype=np.float32),
        "rec_qg": np.asarray([r["qg"] for r in recs], dtype=np.float32),
        "rec_nfr": np.asarray([r["nfr"] for r in recs], dtype=np.int32),
        "rec_a44_min": np.asarray([r["a44_min"] for r in recs],
                                  dtype=np.float32),
        "rec_a44_rt_min": np.asarray([r["a44_rt_min"] for r in recs],
                                     dtype=np.float32),
        "rec_a44_rt_max": np.asarray([r["a44_rt_max"] for r in recs],
                                     dtype=np.float32),
    }
    np.savez_compressed(os.path.join(args.out_dir, "geo_library.npz"), **lib)

    covered = sorted({FALLBACK.get(r["final"], r["final"]) for r in recs})
    meta = {
        "component": "V4.2-B-b-04 Stage-2 REAL-geometry corpus (path 1+5)",
        "method": "LPC(18) median formants -> 10-D articulator search on the "
                  "validated Webster chain -> coarse_projection a19; "
                  "q_g confidence + D6 nasal_weight extension (guidance path 2)",
        "n_utterances": n, "T_max": int(Tmax),
        "n_window_records": len(recs),
        "finals_covered": covered,
        "n_finals_covered": len(covered),
        "qg_mean": float(np.mean([r["qg"] for r in recs])) if recs else 0.0,
        "errors": errors,
        "PHN_DIM": PHN_DIM,
        "elapsed_s": round(time.time() - t0, 1),
    }
    with open(os.path.join(args.out_dir, "build_log.json"), "w",
              encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2)
    print(f"[stg2-real] {n} utt ({len(recs)} window records, "
          f"{len(covered)} finals) -> {args.out_dir} "
          f"({meta['elapsed_s']} s, {len(errors)} errors)", flush=True)


if __name__ == "__main__":
    main()
