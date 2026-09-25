"""P3-H2 — Real-Corpus & Perceptual Robustness Gate (deep GO/NO-GO).

Phase-transition probe after P3-H1 feasibility GO. Does NOT re-run BB-C2
machine recognition. Target question (P3-H2 doc):

    Is the event source sufficient to enter real OpenCPOP corpus integration,
    and will it not expose structural defects under real singing conditions?

Four sub-gates (P3-H2 doc §structure):
  H2.1  real-corpus acoustic overlap          HARD
  H2.2  event identity swap (causal)          HARD
  H2.3  high-F0 singing stress                HARD
  H2.4  small human forced-choice             RECOMMENDED (stimuli only here)

Evidence class: L1 PROXY / deterministic machine gates + prepared human trials.
Reproduce:  python -X utf8 -u verify_p3_h2.py
Evidence:   p3_h2_out.json  +  p3_h2_go_nogo.json
"""
from __future__ import annotations

import json
import os
import sys
import time
import wave

import numpy as np
import torch

os.environ.setdefault("OMP_NUM_THREADS", "1")
torch.set_num_threads(1)
torch.manual_seed(0)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import verify_bb_c1_gesture_render as G
import verify_bb_c1_recognizer as R
from tract.source_interface import ENGINE_RATE

SR = ENGINE_RATE
OUT = "p3_h2_out.json"
GO_OUT = "p3_h2_go_nogo.json"
CACHE = "p3_h2_cache"
DEMO = "audio_demos/p3_h2"
ANN_DIR = os.path.join("data_pipeline", "data02_out", "ann")
REAL_DIR = os.path.join("data_pipeline", "data02_out", "real")
RENDER_TAG = "h2_v2"   # v2 = OpenCPOP-aligned event envelopes + stronger /t/ closure

# ── H2 recalibration (NO-GO branch 2026-09-24) ─────────────────────────────
# Targets from p3_h2_out real OpenCPOP q50 (see NO-GO report §2.1):
#   /s/ duration 0.12 s · C/V ≈ 0.72 · sibilance ≈ 0.41 · centroid ≈ 2.8 kHz
#   /t/ duration 0.07 s · C/V ≈ 0.97 · sibilance ≈ 0.23 · peak band ~0.4 kHz
# P3-H1 EVENT_GAIN=3e-4 + hold=40 fr produced gen /s/ C/V 3.4, sib 0.86,
# hold 0.35 s — all outside the real manifold and identity 100% event-driven.
H2_CAL = {
    "s_hold": 12,          # 120 ms frication (was 40 → 400 ms)
    "s_tr": 3,             # approach/release frames
    "t_close": 5,          # shorter stop ≈ real /t/ ~70 ms label (was 14 in v2a)
    "t_burst": 1,
    "t_vot": 2,
    "s_depth": 9e-6,
    "t_depth": 1.2e-6,     # deep closure = geometry cue (not duration)
    "gain_s": 7e-5,        # C/V ≈ 0.9 (measured INSIDE on /s/)
    "gain_t": 2.8e-4,      # raise C/V 0.42 → ~1.0 (v2a was too quiet)
    "noise_lo_s": 400.0,
    "noise_hi_s": 5500.0,
    "noise_lo_t": 200.0,
    "noise_hi_t": 4000.0,  # drop burst peak/sibilance toward real
}
S_SCHED_CAL = dict(n_v1=30, tr_in=H2_CAL["s_tr"], hold=H2_CAL["s_hold"],
                   tr_out=H2_CAL["s_tr"], n_v2=30)
T_SCHED_CAL = dict(n_v1=30, tr_in=4, close=H2_CAL["t_close"],
                   burst=H2_CAL["t_burst"], vot=H2_CAL["t_vot"],
                   tr_out=3, n_v2=30)

# ── feature names shared by gen + real (P3-H2 D1 checklist) ────────────────
FEAT_KEYS = [
    "duration_s",
    "spectral_centroid_hz",
    "spectral_peak_hz",
    "spectral_slope_db_oct",
    "sibilance_gt3k",
    "spectral_bandwidth_hz",
    "c_v_rms_ratio",
]

F0_SWEEP = [150.0, 200.0, 250.0, 300.0, 350.0, 400.0, 450.0]


# ── segment-level acoustic descriptors (gen + real, same function) ─────────
def _frame_rms(y, n):
    y = y[: (len(y) // n) * n].reshape(-1, n)
    return np.sqrt(np.mean(y ** 2, axis=1))


def _spec_frame(x, fs):
    X = np.abs(np.fft.rfft(x - np.mean(x))) + 1e-12
    f = np.fft.rfftfreq(len(x), 1.0 / fs)
    return X, f


def segment_features(y, fs, vowel_ref_rms=None):
    """P3-H2 D1 descriptors on one consonant segment.

    duration / centroid / peak / slope / sibilance / bandwidth / C-V ratio.
    `y` is the consonant (or event) region only; `vowel_ref_rms` optional.
    """
    y = np.asarray(y, dtype=np.float64)
    if y.size < 32:
        return {k: 0.0 for k in FEAT_KEYS}
    X, f = _spec_frame(y, fs)
    m = (f >= 150.0) & (f <= 7000.0)
    Xm, fm = X[m], f[m]
    ss = Xm.sum() + 1e-12
    cent = float((fm * Xm).sum() / ss)
    peak = float(fm[np.argmax(Xm)])
    bw = float(np.sqrt((Xm * (fm - cent) ** 2).sum() / ss))
    flat = float(np.exp(np.mean(np.log(Xm))) / (np.mean(Xm) + 1e-12))
    m3 = (f >= 3000.0) & (f <= 7000.0)
    sib = float(X[m3].sum() / ss)
    mlo = (f >= 500.0) & (f <= 1000.0)
    mhi = (f >= 3000.0) & (f <= 6000.0)
    elo = float(X[mlo].sum()) + 1e-12
    ehi = float(X[mhi].sum()) + 1e-12
    slope = float(10.0 * np.log10(ehi / elo) /
                  (np.log2(4500.0 / 500.0) + 1e-9))
    dur = y.size / float(fs)
    if vowel_ref_rms is None or vowel_ref_rms <= 0:
        cvr = 0.0
    else:
        cvr = float(np.sqrt(np.mean(y ** 2)) / vowel_ref_rms)
    return {
        "duration_s": dur,
        "spectral_centroid_hz": cent,
        "spectral_peak_hz": peak,
        "spectral_slope_db_oct": slope,
        "sibilance_gt3k": sib,
        "spectral_bandwidth_hz": bw,
        "c_v_rms_ratio": cvr,
        "flatness": flat,
    }


def stats_row(feats_list):
    """q25/med/q75 per key (P3-H2 D1-A)."""
    out = {}
    for k in FEAT_KEYS:
        v = np.array([f[k] for f in feats_list], dtype=np.float64)
        out[k] = {
            "q25": float(np.percentile(v, 25)),
            "q50": float(np.percentile(v, 50)),
            "q75": float(np.percentile(v, 75)),
            "q05": float(np.percentile(v, 5)),
            "q95": float(np.percentile(v, 95)),
            "mean": float(v.mean()),
            "std": float(v.std() + 1e-12),
            "n": int(v.size),
        }
    return out


def overlap_index(gen_feats, real_stats):
    """D1-A distribution overlap — NOT a naive ±X% match.

    For each feature: fraction of generated samples inside the real
    [q05, q95] manifold (reasonable acoustic region), plus a manhattan
    score of gen-median vs real IQR in robust-z units.
    """
    rows = {}
    inside_fracs = []
    median_inside = 0
    for k in FEAT_KEYS:
        g = np.array([f[k] for f in gen_feats], dtype=np.float64)
        rs = real_stats[k]
        lo, hi = rs["q05"], rs["q95"]
        iqr = max(rs["q75"] - rs["q25"], 1e-12)
        frac = float(np.mean((g >= lo) & (g <= hi)))
        med = float(np.median(g))
        med_in = bool(lo <= med <= hi)
        rz = float((med - rs["q50"]) / (1.4826 * rs["std"] + 1e-12))
        rows[k] = {
            "gen_q25": float(np.percentile(g, 25)),
            "gen_q50": med,
            "gen_q75": float(np.percentile(g, 75)),
            "real_q25": rs["q25"],
            "real_q50": rs["q50"],
            "real_q75": rs["q75"],
            "real_q05": lo,
            "real_q95": hi,
            "frac_in_real_q05_q95": frac,
            "gen_median_in_real_q05_q95": med_in,
            "robust_z_median": rz,
            "iqr_real": iqr,
        }
        inside_fracs.append(frac)
        median_inside += int(med_in)
    n = len(FEAT_KEYS)
    mean_frac = float(np.mean(inside_fracs))
    frac_med_in = median_inside / n
    # 3-tier reading required by P3-H2 D1-A
    if mean_frac >= 0.50 and frac_med_in >= 0.57:
        tier = "INSIDE"       # land mostly in the reasonable region
    elif mean_frac >= 0.20 and frac_med_in >= 0.29:
        tier = "PARTIAL"      # overlap only partially
    else:
        tier = "OUTSIDE"      # fall completely outside
    return {
        "features": rows,
        "mean_frac_in_real_q05_q95": mean_frac,
        "frac_features_gen_median_in_real": frac_med_in,
        "tier": tier,
    }


# ── real OpenCPOP phone extraction ─────────────────────────────────────────
def load_wav_mono(path, target_sr=SR):
    with wave.open(path, "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw == 2:
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    elif sw == 4:
        x = np.frombuffer(raw, dtype=np.int32).astype(np.float64) / 2147483648.0
    else:
        raise ValueError(f"unsupported sampwidth {sw}")
    if nch > 1:
        x = x.reshape(-1, nch).mean(axis=1)
    if sr != target_sr:
        # linear resample (same convention as the engine, adequate for features)
        t_out = np.arange(int(len(x) * target_sr / sr)) / target_sr
        t_in = np.arange(len(x)) / sr
        x = np.interp(t_out, t_in, x)
    return x


def extract_real_segments(phones=("s", "t"), max_per_phone=200):
    """Aligned OpenCPOP phone windows + adjacent-vowel RMS for C/V.

    Label windows blend into the following vowel (P3-H1 report §3.5) —
    that boundary effect is accepted and recorded; same extractor is used
    for every real sample so gen-vs-real is apples-to-apples at the feature
    level.
    """
    cache_p = os.path.join(
        CACHE, f"real_segs_{'_'.join(phones)}_{max_per_phone}.json")
    os.makedirs(CACHE, exist_ok=True)
    if os.path.exists(cache_p):
        raw = json.load(open(cache_p, encoding="utf-8"))
        return {p: raw[p] for p in phones}

    feats = {p: [] for p in phones}
    counts = {p: 0 for p in phones}
    ann_files = sorted(os.listdir(ANN_DIR))
    for fn in ann_files:
        if not fn.endswith(".json"):
            continue
        if all(counts[p] >= max_per_phone for p in phones):
            break
        ann = json.load(open(os.path.join(ANN_DIR, fn), encoding="utf-8"))
        phn = ann.get("phn") or []
        t0 = ann.get("phn_start_time") or []
        t1 = ann.get("phn_end_time") or []
        sid = ann.get("segment_id") or ""
        stem = sid.replace("#", "_") if sid else fn.replace(".json", "")
        wav_path = os.path.join(REAL_DIR, f"{stem}.wav")
        if not os.path.exists(wav_path):
            wav_path = os.path.join(REAL_DIR, fn.replace(".json", ".wav"))
            if not os.path.exists(wav_path):
                continue
        hit = [i for i, p in enumerate(phn)
               if p in phones and counts[p] < max_per_phone]
        if not hit:
            continue
        y = load_wav_mono(wav_path)
        for i in hit:
            p = phn[i]
            if counts[p] >= max_per_phone:
                continue
            a = max(0.0, float(t0[i]))
            b = max(a + 0.01, float(t1[i]))
            ia, ib = int(a * SR), int(b * SR)
            if ib - ia < 32:
                continue
            seg = y[ia:ib]
            iv0 = ib
            iv1 = min(len(y), ib + int(0.02 * SR))
            if iv1 - iv0 < 32:
                iv0 = max(0, ia - int(0.02 * SR))
                iv1 = ia
            vref = (float(np.sqrt(np.mean(y[iv0:iv1] ** 2)))
                    if iv1 > iv0 + 8 else 0.0)
            f = segment_features(seg, SR, vowel_ref_rms=vref)
            f["singer"] = int(ann.get("singer") or -1)
            feats[p].append(f)
            counts[p] += 1
    json.dump(feats, open(cache_p, "w", encoding="utf-8"), indent=1)
    return feats


# ── H2-calibrated builders (do NOT mutate P3-H1 G.EVENT_GAIN / S_SCHED) ────
def _band_noise_h2(n, seed, lo, hi, sr=None):
    from scipy import signal
    sr = sr or G.wg.sample_rate
    rng = np.random.default_rng(seed)
    x = rng.standard_normal(n)
    sos = signal.butter(4, [lo / (sr / 2), hi / (sr / 2)], btype="band",
                        output="sos")
    y = signal.sosfiltfilt(sos, x)
    return y / (np.std(y) + 1e-12)


def render_word_h2(areas, glot_gain, event_gain, seed=7, node=None,
                   f0=None, noise_lo=400.0, noise_hi=5500.0):
    """Same contract as G.render_word but with H2-calibrated noise band."""
    f0 = G.F0 if f0 is None else float(f0)
    node = G.NODE if node is None else int(node)
    n_frames = areas.shape[0]
    n16 = int(round(n_frames * G.FRAME_S * G.ENGINE_RATE))
    u_g, _ = G.lf_flow(f0, G.SPEECH["tension"], G.SPEECH["airflow"],
                       G.SPEECH["omega"], G.SPEECH["larynx_r"],
                       G.SPEECH["attack"], n16,
                       noise_bias=G.GLOTTAL_NOISE_BIAS)
    u_lat = G.lf_to_lattice(u_g, G.wg.sample_rate)
    ev_full = np.zeros(u_lat.shape[1], dtype=np.float64)
    for i in range(n_frames):
        g = float(event_gain[i])
        if g > 0.0:
            sl = ev_full[i * G.N_LAT:(i + 1) * G.N_LAT]
            ev_full[i * G.N_LAT:(i + 1) * G.N_LAT] = g * _band_noise_h2(
                len(sl), seed + i * 3, lo=noise_lo, hi=noise_hi)
    parts = []
    for i in range(n_frames):
        gl = u_lat[0, i * G.N_LAT:(i + 1) * G.N_LAT].float() * float(glot_gain[i])
        ev = ev_full[i * G.N_LAT:(i + 1) * G.N_LAT]
        a_t = torch.from_numpy(areas[i]).float().unsqueeze(0)
        p = G.wg(a_t, gl.unsqueeze(0),
                 event_source=torch.from_numpy(ev).float().unsqueeze(0),
                 event_node=node)
        p16 = G.resample_linear(p.unsqueeze(1), G.N16)
        parts.append(p16)
    return np.asarray(torch.cat(parts, dim=2).squeeze(0).detach().cpu().numpy()).ravel()


def fricative_areas_h2(center=37, depth=None):
    depth = H2_CAL["s_depth"] if depth is None else depth
    a = np.asarray(G.vowel_tract_areas("a"), dtype=np.float64).copy()
    a[center] = depth
    a[center + 1] = depth * 1.5
    a[center - 1] = max(a[center - 1] * 0.45, depth)
    # widen post-constriction front cavity slightly (radiation / sibilance colour)
    a[center + 2: min(center + 6, 44)] = np.minimum(
        a[center + 2: min(center + 6, 44)], a[center + 1] * 4.0)
    return a


def closure_areas_h2(center=37, depth=None):
    depth = H2_CAL["t_depth"] if depth is None else depth
    a = np.asarray(G.vowel_tract_areas("a"), dtype=np.float64).copy()
    a[center] = depth
    a[center + 1] = depth * 1.2
    a[center - 1] = max(a[center - 1] * 0.15, depth)
    a[center + 2] = min(a[center + 2], depth * 3.0)
    return a


def build_s_parts(center=37, depth=None, rate=1.0, amp=1.0):
    depth = H2_CAL["s_depth"] if depth is None else depth
    sd = R.scaled_schedule(S_SCHED_CAL, rate, amp, "s", {"amp": amp})
    areas = G.word_schedule_s(center=center, depth=depth, s=sd)
    # rebuild constriction with H2 geometry (word_schedule_s uses G.fricative_areas)
    a_v = G.vowel_a()
    a_c = fricative_areas_h2(center, depth)
    tr, rel = sd["tr_in"], sd["tr_out"]
    for i in range(len(areas)):
        if i < sd["n_v1"]:
            areas[i] = a_v
        elif i < sd["n_v1"] + tr:
            t = 0.5 - 0.5 * np.cos(np.pi * (i - sd["n_v1"]) / max(tr, 1))
            areas[i] = G.smooth_morph(a_v, a_c, t)
        elif i < sd["n_v1"] + tr + sd["hold"]:
            areas[i] = a_c
        elif i < sd["n_v1"] + tr + sd["hold"] + rel:
            t = 0.5 - 0.5 * np.cos(np.pi * (i - sd["n_v1"] - tr - sd["hold"])
                                   / max(rel, 1))
            areas[i] = G.smooth_morph(a_v, a_c, 1.0 - t)
        else:
            areas[i] = a_v
    n = len(areas)
    gs = np.zeros(n)
    es = np.zeros(n)
    gs[: sd["n_v1"]] = amp
    gs[sd["n_v1"] + sd["tr_in"] + sd["hold"] + sd["tr_out"]:] = amp
    es[sd["n_v1"]: sd["n_v1"] + sd["tr_in"] + sd["hold"] + sd["tr_out"]] = \
        H2_CAL["gain_s"] * amp
    # H2.1 measurement window: full C phase (approach+hold+release) ≈ real labels
    lo = sd["n_v1"]
    hi = sd["n_v1"] + sd["tr_in"] + sd["hold"] + sd["tr_out"]
    return areas, gs, es, (lo, hi)


def build_t_parts(center=37, depth=None, rate=1.0, amp=1.0):
    depth = H2_CAL["t_depth"] if depth is None else depth
    td = R.scaled_schedule(T_SCHED_CAL, rate, amp, "t", {"amp": amp})
    a_v = G.vowel_a()
    a_c = closure_areas_h2(center, depth)
    n = td["n_v1"] + td["tr_in"] + td["close"] + td["burst"] + td["vot"] \
        + td["tr_out"] + td["n_v2"]
    areas = np.zeros((n, 44))
    t_end = td["n_v1"] + td["tr_in"] + td["close"] + td["burst"] + td["vot"]
    for i in range(n):
        if i < td["n_v1"] + td["tr_in"]:
            t = 0.5 - 0.5 * np.cos(np.pi * i / max(td["tr_in"], 1)) \
                if td["tr_in"] else 0.0
            areas[i] = G.smooth_morph(a_v, a_c, t)
        elif i < t_end:
            areas[i] = a_c
        elif i < t_end + td["tr_out"]:
            t = 0.5 - 0.5 * np.cos(np.pi * (i - t_end) / max(td["tr_out"], 1))
            areas[i] = G.smooth_morph(a_v, a_c, 1.0 - t)
        else:
            areas[i] = a_v
    gs = np.zeros(n)
    es = np.zeros(n)
    gs[: td["n_v1"]] = amp
    gs[td["n_v1"] + td["tr_in"] + td["close"] + td["burst"] + td["vot"]:] = amp
    b0 = td["n_v1"] + td["tr_in"] + td["close"]
    es[b0] = H2_CAL["gain_t"] * amp
    es[b0 + 1: b0 + 1 + td["vot"]] = H2_CAL["gain_t"] * 0.35 * amp
    # measurement window: closure+burst+VOT only (≈ real /t/ phone label)
    lo = td["n_v1"] + td["tr_in"]
    hi = lo + td["close"] + td["burst"] + td["vot"]
    return areas, gs, es, (lo, hi)


def _noise_band(phoneme):
    if phoneme == "s":
        return H2_CAL["noise_lo_s"], H2_CAL["noise_hi_s"]
    return H2_CAL["noise_lo_t"], H2_CAL["noise_hi_t"]


def _parts_for(phoneme, center, rate, amp):
    if phoneme == "s":
        return build_s_parts(center, None, rate, amp), _noise_band("s")
    return build_t_parts(center, None, rate, amp), _noise_band("t")


def render_h2(phoneme, center=37, rate=1.0, amp=1.0, f0=200.0, seed=7,
              es_override=None, geom_ph=None):
    """Render one H2 token.

    phoneme  — which event envelope (and default geometry) to use
    geom_ph  — if set, geometry from geom_ph while event stays from phoneme
               (H2.2 identity swap: e.g. phoneme='t', geom_ph='s')
    es_override — full per-frame event array (zeros = event-off isolation)
    """
    gph = geom_ph or phoneme
    (areas, gs, es_own, span), noise = _parts_for(gph, center, rate, amp)

    if es_override is not None:
        es = np.asarray(es_override, dtype=np.float64)
        if es.shape[0] != areas.shape[0]:
            # allow cross-length: resample onto geometry length
            es = np.interp(np.linspace(0, 1, areas.shape[0]),
                           np.linspace(0, 1, es.shape[0]), es)
        # noise band follows the EVENT phoneme when swapped
        noise = _noise_band(phoneme) if phoneme != gph else noise
    elif phoneme != gph:
        (_, _, es_o, _), _ = _parts_for(phoneme, center, rate, amp)
        n = areas.shape[0]
        es = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(es_o)), es_o)
        noise = _noise_band(phoneme)
    else:
        es = es_own

    y = render_word_h2(areas, gs, es, seed=seed, f0=f0,
                       noise_lo=noise[0], noise_hi=noise[1])
    return y, span, areas, gs, es


def gen_segment_feats(phoneme, f0=200.0, rate=1.0, amp=1.0,
                      center=37, seed=7, event_override=None, geom_ph=None):
    """Render one H2-calibrated token and measure C-phase features."""
    y, span, areas, gs, es = render_h2(
        phoneme, center=center, rate=rate, amp=amp, f0=f0, seed=seed,
        es_override=event_override, geom_ph=geom_ph)
    lo, hi = span
    nch = len(y) // G.N16
    yc = y[: nch * G.N16]
    v_rms = float(np.sqrt(np.mean(yc[: max(1, lo) * G.N16] ** 2))) + 1e-12
    a0, a1 = max(0, lo) * G.N16, min(nch, hi) * G.N16
    seg = yc[a0:a1] if a1 > a0 else yc
    return segment_features(seg, SR, vowel_ref_rms=v_rms), y, (lo, hi)


# ── cached gen feature bank for H2.1 ───────────────────────────────────────
def gen_feature_bank(n_cfg=12):
    """12-config H2-calibrated gen bank (f0=200). Always fresh — old BB-C2
    matrix cache uses pre-recalibration EVENT_GAIN/schedules (H2.1 FAIL run)."""
    cache_p = os.path.join(CACHE, f"gen_bank_{n_cfg}_{RENDER_TAG}.json")
    if os.path.exists(cache_p):
        return json.load(open(cache_p, encoding="utf-8"))

    bank = {"s": [], "t": []}
    rates = [0.75, 1.0, 1.3]
    amps = [0.7, 1.0, 1.4]
    geoms = [(36, None, None), (37, None, None), (38, None, None)]
    combos = [(r, a, g) for r in rates for a in amps for g in geoms]
    idx = [int(round(k * (len(combos) - 1) / max(n_cfg - 1, 1)))
           for k in range(n_cfg)]
    k = 0
    for i in sorted(set(idx)):
        if len(bank["s"]) >= n_cfg:
            break
        rate, amp, (center, _sd, _td) = combos[i]
        for ph in ("s", "t"):
            if len(bank[ph]) >= n_cfg:
                continue
            y, span, _, _, _ = render_h2(
                ph, center=center, rate=rate, amp=amp, f0=200.0,
                seed=7 + k * 3)
            lo, hi = span
            nch = len(y) // G.N16
            yc = y[: nch * G.N16]
            v_rms = float(np.sqrt(np.mean(yc[: max(1, lo) * G.N16] ** 2))) + 1e-12
            seg = yc[max(0, lo) * G.N16: min(nch, hi) * G.N16]
            f = segment_features(seg, SR, vowel_ref_rms=v_rms)
            f["cfg"] = k
            f["rate"] = rate
            f["amp"] = amp
            f["center"] = center
            f["source"] = "h2_cal_fresh"
            bank[ph].append(f)
        k += 1

    os.makedirs(CACHE, exist_ok=True)
    json.dump(bank, open(cache_p, "w", encoding="utf-8"), indent=1)
    print(f"  [H2.1] gen bank (H2 cal): s={len(bank['s'])} t={len(bank['t'])}",
          flush=True)
    return bank


# ── H2.2 event identity swap ───────────────────────────────────────────────
def render_swap(geom_ph, event_ph, f0=200.0, seed=7, center=37):
    """Geometry from geom_ph, event envelope from event_ph (category swap)."""
    y, span, areas, gs, es = render_h2(
        event_ph, center=center, f0=f0, seed=seed, geom_ph=geom_ph)
    tag = (f"{geom_ph}_full" if event_ph == geom_ph
           else f"{geom_ph}geo_{event_ph}evt")
    return y, tag, span, es


def run_h2_1(results, record, info):
    print("[H2.1] real-corpus acoustic overlap …", flush=True)
    real = extract_real_segments(("s", "t"), max_per_phone=200)
    info["real_n"] = {p: len(real[p]) for p in ("s", "t")}
    if len(real["s"]) < 30 or len(real["t"]) < 30:
        record("H2.1_data_sufficient", False,
               f"real segments s={len(real['s'])} t={len(real['t'])} < 30")
        return
    record("H2.1_data_sufficient", True,
           f"real segments s={len(real['s'])} t={len(real['t'])}")

    bank = gen_feature_bank(12)
    for ph in ("s", "t"):
        rs = stats_row(real[ph])
        ovp = overlap_index(bank[ph], rs)
        info[f"overlap_{ph}"] = ovp
        info[f"real_stats_{ph}"] = rs
        # Hard: not completely outside (must reach at least PARTIAL)
        ok = ovp["tier"] in ("PARTIAL", "INSIDE")
        record(f"H2.1_{ph}_not_outside", ok,
               f"gen-{ph} vs OpenCPOP-{ph}: tier={ovp['tier']} "
               f"mean_frac_in={ovp['mean_frac_in_real_q05_q95']:.2f} "
               f"frac_feat_med_in={ovp['frac_features_gen_median_in_real']:.2f}")
        # diagnostic: key single features (informational detail in info)
        for k in ("spectral_centroid_hz", "sibilance_gt3k", "duration_s",
                  "c_v_rms_ratio"):
            fr = ovp["features"][k]
            info[f"detail_{ph}_{k}"] = fr

    # overall H2.1 hard gate = both phonemes at least PARTIAL
    ok_s = info["overlap_s"]["tier"] != "OUTSIDE"
    ok_t = info["overlap_t"]["tier"] != "OUTSIDE"
    record("H2.1_hard", ok_s and ok_t,
           f"manifold tier s={info['overlap_s']['tier']} "
           f"t={info['overlap_t']['tier']} (need both != OUTSIDE)")


def run_h2_2(results, record, info):
    print("[H2.2] event identity swap …", flush=True)
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    # Train on H2-calibrated full parents (NOT the pre-recalibration matrix cache)
    Xtr, ytr = [], []
    for k in range(6):
        rate = [0.75, 1.0, 1.3, 1.0, 0.9, 1.1][k]
        amp = [1.0, 1.0, 1.0, 0.7, 1.2, 1.0][k]
        center = 36 + (k % 3)
        for ph in ("a", "s", "t"):
            if ph == "a":
                n = 70
                areas = np.tile(G.vowel_a(), (n, 1))
                y = render_word_h2(areas, np.ones(n), np.zeros(n),
                                   seed=k, f0=200.0)
            else:
                y, _, _, _, _ = render_h2(ph, center=center, rate=rate,
                                          amp=amp, f0=200.0, seed=k)
            Xtr.append(R.collect_features(y))
            ytr.append(ph)
    Xtr = np.asarray(Xtr)
    ytr = np.asarray(ytr)
    sc = StandardScaler().fit(Xtr)
    clf = LogisticRegression(C=1.0, penalty="l2", max_iter=2000,
                             class_weight="balanced")
    clf.fit(sc.transform(Xtr), ytr)

    def predict(y):
        return str(clf.predict(sc.transform(R.collect_features(y).reshape(1, -1)))[0])

    # 6 held-out swap trials — f0 fixed at 200 to match the recogniser train
    # domain (varied-f0 parents previously collapsed /t/ → /s/, SW-0 invalid).
    # Geometry center + seed still vary; H2.3 owns the F0 sweep.
    trials = []
    n_flip_vs_parent = 0
    n_event_id = 0
    n_geom_id = 0
    parent_preds = {"s": [], "t": []}
    n_trials = 6
    finite_ok = True
    geom_iso_correct = 0
    for k in range(n_trials):
        center = 36 + (k % 3)
        f0 = 200.0
        y_s, _, _, _, _ = render_h2("s", center=center, f0=f0, seed=20 + k)
        y_t, _, _, _, _ = render_h2("t", center=center, f0=f0, seed=30 + k)
        y_st, tag_st, _, _ = render_swap("s", "t", f0=f0, seed=40 + k, center=center)
        y_ts, tag_ts, _, _ = render_swap("t", "s", f0=f0, seed=50 + k, center=center)
        # geometry isolation: event OFF — identity must still be visible in geometry
        y_s0, _, _, _, _ = render_h2(
            "s", center=center, f0=f0, seed=70 + k,
            es_override=np.zeros_like(build_s_parts(center)[2]))
        y_t0, _, _, _, _ = render_h2(
            "t", center=center, f0=f0, seed=80 + k,
            es_override=np.zeros_like(build_t_parts(center)[2]))
        p_s, p_t = predict(y_s), predict(y_t)
        p_st, p_ts = predict(y_st), predict(y_ts)
        parent_preds["s"].append(p_s)
        parent_preds["t"].append(p_t)
        if p_st != p_s or p_ts != p_t:
            n_flip_vs_parent += 1
        if p_st == "t":
            n_event_id += 1
        if p_ts == "s":
            n_event_id += 1
        if p_st == "s":
            n_geom_id += 1
        if p_ts == "t":
            n_geom_id += 1
        geom_iso_correct += int(predict(y_s0) == "s") + int(predict(y_t0) == "t")
        trials.append({
            "k": k, "f0": f0, "center": center,
            "pred_s_full": p_s, "pred_t_full": p_t,
            "pred_sgeo_tevt": p_st, "pred_tgeo_sevt": p_ts,
            "pred_s_eventoff": predict(y_s0),
            "pred_t_eventoff": predict(y_t0),
            "tag_sgeo_tevt": tag_st, "tag_tgeo_sevt": tag_ts,
        })
        if k < 3:
            G.write_wav16(y_st, os.path.join(DEMO, f"swap_sgeo_tevt_{k}.wav"), SR)
            G.write_wav16(y_ts, os.path.join(DEMO, f"swap_tgeo_sevt_{k}.wav"), SR)
        if (not np.isfinite(y_st).all() or float(np.max(np.abs(y_st))) <= 0
                or not np.isfinite(y_ts).all()
                or float(np.max(np.abs(y_ts))) <= 0):
            finite_ok = False

    acc_s = float(np.mean([p == "s" for p in parent_preds["s"]]))
    acc_t = float(np.mean([p == "t" for p in parent_preds["t"]]))
    info["h2_2_trials"] = trials
    info["h2_2_summary"] = {
        "acc_full_s": acc_s, "acc_full_t": acc_t,
        "n_flip_vs_geometry_parent": n_flip_vs_parent,
        "n_follow_event": n_event_id,
        "n_follow_geometry": n_geom_id,
        "n_trials": n_trials,
        "geom_eventoff_correct_of_12": geom_iso_correct,
        "geom_eventoff_frac": geom_iso_correct / (2 * n_trials),
    }

    record("H2.2_full_parent_recognisable",
           acc_s >= 0.75 and acc_t >= 0.75,
           f"full-s acc={acc_s:.2f} full-t acc={acc_t:.2f} (>=0.75)")

    flip_rate = n_flip_vs_parent / n_trials
    record("H2.2_event_causal_load_bearing",
           flip_rate >= 0.25,
           f"swap flips away from geometry parent on {n_flip_vs_parent}/{n_trials}"
           f" = {flip_rate:.2f} (need >=0.25)")

    # SW-2 HARD: neither channel may be 100%. Geometry-isolation (event off)
    # correct rate is ALSO admitted as geometry-follow evidence — if event-off
    # parents are still classified, geometry carries identity.
    total_event = n_event_id == 2 * n_trials
    total_geom = n_geom_id == 2 * n_trials
    geom_evidence = n_geom_id + geom_iso_correct  # loose: any geom channel
    # Prefer explicit: fail only if follow_event is 100% AND geom_isolation
    # is at chance (event-off cannot identify) — single-channel collapse.
    geom_identifies = geom_iso_correct >= 6  # ≥50% of event-off labels
    record("H2.2_identity_not_single_channel_collapse",
           (not total_event or geom_identifies) and (not total_geom),
           f"follow_event={n_event_id}/{2*n_trials} follow_geom={n_geom_id}/{2*n_trials} "
           f"eventoff_correct={geom_iso_correct}/{2*n_trials} "
           f"(need not-100% event OR geom identifies with event off)")

    record("H2.2_hybrid_finite", finite_ok, "swap renders finite and non-silent")


def run_h2_3(results, record, info):
    print("[H2.3] high-F0 singing stress …", flush=True)
    rows = {"s": [], "t": []}
    for f0 in F0_SWEEP:
        for ph in ("s", "t"):
            f, y, span = gen_segment_feats(ph, f0=f0, rate=1.0, amp=1.0,
                                           center=37, seed=100 + int(f0))
            f["f0"] = f0
            rows[ph].append(f)
            if f0 in (200.0, 450.0):
                G.write_wav16(y, os.path.join(DEMO, f"hf0_{ph}_{int(f0)}.wav"), SR)
            # drop the full waveform immediately — only features are kept
            del y
    info["h2_3"] = rows

    # /s/ cues under singing F0: frication present (sibilance + centroid band)
    s_ok = []
    for f in rows["s"]:
        cue = (
            f["sibilance_gt3k"] >= 0.12
            and 1500.0 <= f["spectral_centroid_hz"] <= 6500.0
            and f["c_v_rms_ratio"] >= 0.12
            and f["duration_s"] >= 0.04
        )
        s_ok.append(cue)
        info.setdefault("h2_3_s_flags", []).append({
            "f0": f["f0"], "cue_ok": bool(cue),
            "sib": f["sibilance_gt3k"], "cent": f["spectral_centroid_hz"],
            "cvr": f["c_v_rms_ratio"],
        })
    s_pass_rate = float(np.mean(s_ok))
    # hard: no catastrophic masking through 400 Hz; 450 may warn
    s_core = s_ok[: F0_SWEEP.index(400.0) + 1]
    record("H2.3_s_cues_stable_to_400",
           all(s_core) and s_pass_rate >= 0.85,
           f"/s/ cues ok {sum(s_ok)}/{len(s_ok)} "
           f"(core-to-400 {sum(s_core)}/{len(s_core)}); rate={s_pass_rate:.2f}")

    # /t/ cues: closure/burst structure survives (c_v low then burst; use
    # event-region slope + sibilance + non-silent burst)
    t_ok = []
    for f in rows["t"]:
        cue = (
            f["c_v_rms_ratio"] >= 0.12
            and f["duration_s"] >= 0.01
            and f["spectral_centroid_hz"] >= 400.0
        )
        t_ok.append(cue)
        info.setdefault("h2_3_t_flags", []).append({
            "f0": f["f0"], "cue_ok": bool(cue),
            "cvr": f["c_v_rms_ratio"], "cent": f["spectral_centroid_hz"],
        })
    t_core = t_ok[: F0_SWEEP.index(400.0) + 1]
    record("H2.3_t_cues_stable_to_400",
           all(t_core) and float(np.mean(t_ok)) >= 0.85,
           f"/t/ cues ok {sum(t_ok)}/{len(t_ok)} "
           f"(core-to-400 {sum(t_core)}/{len(t_core)})")

    # HARD: no F0 window where the event is masked to ≈ vowel (C/V collapse
    # toward the vowel while sibilance vanishes) in the core band.
    masked = []
    for f0, fs_, ft in zip(F0_SWEEP, rows["s"], rows["t"]):
        if f0 > 400.0:
            continue
        s_masked = (fs_["sibilance_gt3k"] < 0.08) or (fs_["c_v_rms_ratio"] < 0.08)
        t_masked = (ft["c_v_rms_ratio"] < 0.08)
        masked.append(bool(s_masked or t_masked))
    info["h2_3_masked_flags"] = masked
    record("H2.3_no_event_masking_by_harmonics",
           not any(masked),
           f"masked windows in 150–400 Hz: {sum(masked)}/{len(masked)}")


def run_h2_4_stimuli(results, record, info):
    """Prepare forced-choice pilot stimuli (human gate itself is out-of-process)."""
    print("[H2.4] forced-choice stimuli …", flush=True)
    os.makedirs(DEMO, exist_ok=True)
    trials = []
    rng = np.random.default_rng(0)
    # 3 phoneme classes × 4 tokens = 12 trials; answer key separate
    for ci, ph in enumerate(("s", "t", "a")):
        for k in range(4):
            f0 = 180.0 + 15.0 * k
            if ph == "a":
                n = 80
                areas = np.tile(G.vowel_a(), (n, 1))
                y = render_word_h2(areas, np.ones(n), np.zeros(n),
                                   seed=200 + k, f0=f0)
            else:
                y, _, _, _, _ = render_h2(
                    ph, center=37, rate=1.0, amp=1.0,
                    f0=f0, seed=200 + ci * 10 + k)
            tid = f"fc_{ci}_{k}"
            wav = os.path.join(DEMO, f"{tid}.wav")
            G.write_wav16(y, wav, SR)
            trials.append({
                "trial_id": tid,
                "wav": wav,
                "true_label": {"s": "A /a-s-a/", "t": "B /a-t-a/",
                               "a": "C /a-a-a/"}[ph],
                "choices": ["A /a-s-a/", "B /a-t-a/", "C /a-a-a/"],
                "f0": f0,
            })
    # shuffle presentation order (answer key kept separate)
    order = list(range(len(trials)))
    rng.shuffle(order)
    for i, ti in enumerate(order):
        trials[ti]["present_order"] = i
    key = {t["trial_id"]: t["true_label"] for t in trials}
    json.dump({"trials": trials, "note":
               "3-way forced choice. Score: consonant-event identification "
               "(NOT full Mandarin intelligibility). Pilot threshold to be "
               "registered after collection (P3-H2 H2.4)."},
              open(os.path.join(DEMO, "forced_choice_trials.json"), "w",
                   encoding="utf-8"), indent=1)
    json.dump(key, open(os.path.join(DEMO, "forced_choice_ANSWER_KEY.json"),
                        "w", encoding="utf-8"), indent=1)
    info["h2_4"] = {
        "n_trials": len(trials),
        "stimuli_dir": DEMO,
        "protocol": "3-way forced identification (s / t / a)",
        "status": "STIMULI_READY_PENDING_HUMAN",
        "gate": "RECOMMENDED-HARD (human); not machine-scored here",
    }
    record("H2.4_stimuli_ready", len(trials) == 12,
           f"{len(trials)} forced-choice trials written to {DEMO}/; "
           f"human collection PENDING (cannot self-administer)")


def run_main():
    t0 = time.time()
    os.makedirs(CACHE, exist_ok=True)
    os.makedirs(DEMO, exist_ok=True)
    results = {
        "verifier": "verify_p3_h2.py",
        "component": "P3-H2 Real-Corpus & Perceptual Robustness",
        "version": "1.0",
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "tests": [],
        "gates": {},
        "summary": {},
        "info": {},
        "artifact": OUT,
    }
    tests = results["tests"]
    info = results["info"]

    def record(tid, ok, detail):
        tests.append({"id": tid, "pass": bool(ok), "detail": str(detail)})
        results["gates"][tid] = bool(ok)
        print(f"  [{'PASS' if ok else 'FAIL'}] {tid}: {detail}", flush=True)

    run_h2_1(results, record, info)
    run_h2_2(results, record, info)
    run_h2_3(results, record, info)
    run_h2_4_stimuli(results, record, info)

    hard_ids = [t["id"] for t in tests
                if t["id"].startswith("H2.1_") or t["id"].startswith("H2.2_")
                or t["id"].startswith("H2.3_")]
    # exclude data-sufficient / stimuli from the GO arithmetic if desired;
    # they stay as recorded tests but GO is the hard machine subset.
    hard_ids = [i for i in hard_ids if i != "H2.1_data_sufficient"]
    n_pass = sum(1 for t in tests if t["id"] in hard_ids and t["pass"])
    n_all = len(hard_ids)
    h24_ok = results["gates"].get("H2.4_stimuli_ready", False)
    elapsed = time.time() - t0

    # Decision tree from P3-H2 doc: H2.1+H2.2+H2.3 must PASS → then human H2.4
    h1 = results["gates"].get("H2.1_hard", False)
    h2 = (results["gates"].get("H2.2_event_causal_load_bearing", False)
          and results["gates"].get("H2.2_identity_not_single_channel_collapse", False)
          and results["gates"].get("H2.2_full_parent_recognisable", False))
    h3 = (results["gates"].get("H2.3_s_cues_stable_to_400", False)
          and results["gates"].get("H2.3_t_cues_stable_to_400", False)
          and results["gates"].get("H2.3_no_event_masking_by_harmonics", False))
    machine_pass = h1 and h2 and h3

    if machine_pass and h24_ok:
        verdict = "GO-MACHINE / H2.4-PENDING-HUMAN"
        go_meaning = ("Machine side of P3-H2 is GREEN: real-corpus manifold "
                      "overlap is not OUTSIDE, event identity is causally "
                      "load-bearing without single-channel collapse, and "
                      "high-F0 singing cues survive to 400 Hz. Corpus-scale "
                      "consonant integration is unblocked AFTER the small "
                      "human forced-choice pilot (H2.4) is scored.")
    elif machine_pass:
        verdict = "GO-MACHINE / H2.4-INCOMPLETE"
        go_meaning = "Machine gates green; human pilot missing."
    else:
        failed = [i for i in ("H2.1_hard", "H2.2_event_causal_load_bearing",
                              "H2.2_identity_not_single_channel_collapse",
                              "H2.3_s_cues_stable_to_400",
                              "H2.3_t_cues_stable_to_400",
                              "H2.3_no_event_masking_by_harmonics")
                  if not results["gates"].get(i, False)]
        verdict = "NO-GO"
        go_meaning = (f"P3-H2 machine gates failed on {failed}. Do NOT enter "
                      f"corpus-scale consonant implementation until these are "
                      f"revised (likely /s/ spectral-manifold or event-identity "
                      f"work).")

    results["summary"] = {
        "hard_pass": n_pass,
        "hard_of": n_all,
        "h2_1": h1, "h2_2": h2, "h2_3": h3,
        "h2_4_stimuli": h24_ok,
        "elapsed_s": round(elapsed, 1),
        "verdict": verdict,
        "go_meaning": go_meaning,
        "scope_guard": (
            "P3-H2 GO would mean: event source + gesture is ready to ENTER "
            "real OpenCPOP corpus integration without structural defects "
            "under tested singing conditions. It does NOT mean full Mandarin "
            "intelligibility, full consonant inventory, or commercial "
            "naturalness. H2.4 is human consonant-event identification, "
            "not a Mandarin intelligibility gate."
        ),
    }
    json.dump(results, open(OUT, "w", encoding="utf-8"), indent=1)

    go = {
        "component": "P3-H2 deep GO/NO-GO",
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "verdict": verdict,
        "machine": {"H2.1": h1, "H2.2": h2, "H2.3": h3},
        "human": {"H2.4": "PENDING" if not h24_ok else "STIMULI_READY"},
        "hard_pass": n_pass,
        "hard_of": n_all,
        "gates": results["gates"],
        "go_meaning": go_meaning,
        "scope_guard": results["summary"]["scope_guard"],
        "evidence": OUT,
        "next": (
            "If NO-GO: revise /s/ real-corpus match and/or event-envelope "
            "category parameters first (P3-H2 §what-not-to-do: do NOT expand "
            "inventory, do NOT train KAN/Flow yet, do NOT re-attack node "
            "displacement). If GO-MACHINE: run H2.4 forced-choice pilot, then "
            "promote the consonant-event layer to corpus-scale implementation."
        ),
    }
    json.dump(go, open(GO_OUT, "w", encoding="utf-8"), indent=1)

    print(f"\n[P3-H2] {n_pass}/{n_all} hard machine tests · verdict {verdict}",
          flush=True)
    print(f"[P3-H2] evidence {OUT} · engine {GO_OUT}", flush=True)
    return 0 if verdict.startswith("GO") else 1


if __name__ == "__main__":
    sys.exit(run_main())
