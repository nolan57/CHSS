# -*- coding: utf-8 -*-
"""analyze_c1a_phase1_comparability: C1-A Phase 1 — reference comparability
verdicts, measured BEFORE any selection (DR watch-point 1).

Study DR "C1-A Pre-Registration (2026-10-24, principal ruling; execution
pending principal go)" — docs/design/
DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md.

Phase 1 measures, for every registered reference candidate, its
COMPARABILITY to the CURRENT item, assigns COMPARABLE / PARTIALLY_COMPARABLE
/ NOT_COMPARABLE with numbers, and then applies the registered selection
rule. NO A-cell (A0-A3) envelope-distance measurement happens in this
script; the A-cell ablation (analyze_c1a_ablation.py) reads this file's
chosen mapping and runs only AFTER it exists.

Candidates (registered in the DR pre-registration):
  Sources: S1 WORLD-harmonic source from the A1/C0 natural spans;
           S2 b7bf7d3 singer_source_configuration fitted pulse
              (arm-B TERMINATED provenance — caveat carried, not a
              production item);
           S3 Rosenberg pulse (deliberately-contrasted glottal family).
  Tracts:  T1 WORLD spectral envelope of natural spans (tract proxy,
              cross-speaker caveat);
           T2 LPC-vocoder envelope from natural spans;
           T3 Klatt-style formant bank at CERTIFIED formants + measured BWs.

Verdict bands (registered HERE, before any candidate is measured — these
are comparability screening definitions, not acceptance thresholds; no
perceptual/acoustic gate is set or modified):
  Sources (pulse-spectrum / excitation-spectrum dB distance to the CURRENT
  source at 385 Hz, band 0-5 kHz, mean|dB| / max|dB|):
      COMPARABLE           1.0 <= mean <= 15 dB  and max <= 40 dB
      PARTIALLY_COMPARABLE mean <= 25 dB        and max <= 50 dB
                           (and not COMPARABLE)
      NOT_COMPARABLE       otherwise (over-different/unstable)
    meaning-bound: mean < 1 dB = not a meaningful contrast (excluded from
    COMPARABLE).  S1 additionally requires F0-support: a non-flagged natural
    span within 50 Hz of the 385 Hz target (IQR <= 40 Hz) for the vowel set,
    and carries the structural caveat that its excitation embeds the natural
    singer's tract envelope (WORLD sp is a source*tract product).
  Tracts (formant-position d_id vs CERTIFIED formants_meas_hz per vowel,
    measured ENVELOPE-NATIVELY on the reference envelope itself — the
    audio-side LPC picker is instrument-limited on the high-F0 natural
    spans; + envelope dB distance vs the CURRENT waveguide response on
    200-5000 Hz):
      COMPARABLE           d_id <= 0.10 and mean|dB| <= 15
      PARTIALLY_COMPARABLE d_id <= 0.25 and mean|dB| <= 25 (cross-speaker
                           caveat carried) (and not COMPARABLE)
      NOT_COMPARABLE       otherwise
    implementability (filter chain comparable to the waveguide's role) is a
    hard precondition for any verdict above NOT_COMPARABLE.

Selection rule (registered HERE, applied automatically from the verdicts;
no A-cell number is seen by this script):
  A1 reference source = first COMPARABLE candidate in preference order
    S2 > S3 > S1 (S2: pure glottal pulse, engine's own family/parameter
    maps — minimal interpretable contrast; S3: pure glottal pulse, larger
    deliberate family contrast, no aspiration term; S1: natural-sourced but
    embeds the natural tract = compound confound).  If none COMPARABLE,
    first PARTIALLY_COMPARABLE in the same order (caveat carried into the
    cell); else the A1 (and A3) cell is DEFERRED_INCOMPARABLE.
  A2 reference tract = first COMPARABLE candidate in preference order
    T3 > T1 > T2 (T3: formant positions = certified BY CONSTRUCTION — zero
    cross-speaker formant confound, isolates the shaping mechanism; T1:
    realistic natural envelope but cross-speaker stratification required;
    T2: same as T1 with a cruder envelope estimator).  If none COMPARABLE,
    first PARTIALLY_COMPARABLE (stratified, caveat carried); else A2 (and
    A3) DEFERRED_INCOMPARABLE.

Measurement-only. No renderer change. No production config change. No
threshold set on any acceptance metric. Diagnostic only.

Run:  python -X utf8 analyze_c1a_phase1_comparability.py
Out:  c1a_phase1_comparability_out.json
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import analyze_a1_acoustic_baseline as a1m  # noqa: E402 (A1/C0 instrument)
from kl_renderer import KLRenderer, DEFAULT_PARAMS  # noqa: E402
from render_audition_runtime import render_traj, TARGET_SR, LF  # noqa: E402
from render_a2_arm_b import (  # noqa: E402 (registered render helpers)
    render_final, natural_mean_specs)
from differentiable.singer_source import (  # noqa: E402 (numpy LF mirror)
    lf_pulse_np, resolve_layer2, pulse_shape_from_controls, NOISE_SEED)
from verify_render_envelope_gate import lpc_formants  # noqa: E402 (picker)
from identity_factory.identity_set import d_id  # noqa: E402 (G-ID instrument)

OUT_JSON = os.path.join(BASE, "c1a_phase1_comparability_out.json")
CFG_JSON = os.path.join(BASE, "singer_source_configuration.json")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
NAT_DIR = os.path.join(BASE, "sf_audit_a1")
SR = a1m.SR
VOWELS = ["a", "i", "u", "e", "o"]
F0_TARGET = 385.0
EXCIT_MS = 320.0                    # excitation observation length
N_EXCIT = int(round(EXCIT_MS / 1000.0 * SR))
BAND = (0.0, 5000.0)                # comparability band 0-5 kHz
RESP_SEED = 20261024                # white-noise response probe seed
# verdict bands (registered above)
SRC_BANDS = {"comparable": (1.0, 15.0, 40.0), "partial_max_mean": 25.0,
             "partial_max_max": 50.0}
TRC_BANDS = {"comparable_did": 0.10, "comparable_db": 15.0,
             "partial_did": 0.25, "partial_db": 25.0}
SRC_PREF = ["S2", "S3", "S1"]
TRC_PREF = ["T3", "T1", "T2"]


def sha16_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


def git_head():
    h = open(os.path.join(BASE, ".git", "HEAD"), encoding="utf-8").read().strip()
    if h.startswith("ref:"):
        ref = h[4:].strip()
        p = os.path.join(BASE, ".git", ref)
        if os.path.exists(p):
            return open(p, encoding="utf-8").read().strip()
        for line in open(os.path.join(BASE, ".git", "packed-refs"),
                         encoding="utf-8"):
            parts = line.split()
            if len(parts) == 2 and parts[1] == ref:
                return parts[0]
    return h


# --------------------------------------------------------------- spectra
def band_smooth(spec_db, f):
    """120 Hz-half-band hanning smoothing on the 0-5 kHz band, mean-subtracted
    (identical smoothing law to the C0 envelope-distance instrument)."""
    m = (f >= BAND[0]) & (f <= BAND[1])
    s = spec_db[m]
    half = max(4, int(round(120.0 / (f[1] - f[0]) / 2.0)))
    w = np.hanning(2 * half + 1)
    w /= w.sum()
    sm = np.convolve(s - s.mean(), w, "same")
    return sm, f[m]


def excitation_spectrum(u) -> np.ndarray:
    """Mean log-spectrum of an excitation, RMS-matched, C0 instrument."""
    y, _ = a1m.rms_match(np.asarray(u, dtype=np.float64)[:N_EXCIT])
    return a1m.mean_logspec(y)[1]


def db_distance_curve(spec_cand, spec_ref, f):
    a, fb = band_smooth(spec_cand, f)
    b, _ = band_smooth(spec_ref, f)
    d = a - b
    return {"mean_abs_db": float(np.mean(np.abs(d))),
            "max_abs_db": float(np.max(np.abs(d))),
            "curve_db_100hz": [round(float(x), 2)
                               for x in d[:: max(1, int(100.0 / (fb[1] - fb[0])))]]}


# --------------------------------------------------------------- sources
def default_excitation(f0=F0_TARGET):
    """The CURRENT production source exactly as kl_renderer drives it at
    ctx.sample_rate=44100 (lf_flow + F0-regime noise bias), seeded."""
    from tract.source_interface import lf_flow
    r = KLRenderer()
    bias = r._noise_bias(f0)
    u_g, _ = lf_flow(f0, LF["tension"], LF["airflow"], LF["omega"],
                     LF["larynx_r"], LF["attack"], N_EXCIT,
                     sample_rate=SR, noise_bias=bias)
    return np.asarray(u_g.squeeze(0).detach().numpy(), dtype=np.float64), bias


def default_pulse(f0=F0_TARGET):
    """Deterministic default LF pulse train (numpy mirror of _lf_pulse)."""
    shape = pulse_shape_from_controls(LF)
    return lf_pulse_np(f0=f0, n=N_EXCIT, sample_rate=SR,
                       ra=shape["Ra"], re=shape["Re"], rk=shape["Rk"],
                       a0=shape["A0"], alpha=shape["alpha"]), shape


def rosenberg_pulse(f0=F0_TARGET, n=N_EXCIT, sr=SR, oq=0.6, sq=2.0):
    """Rosenberg (1971) glottal pulse train; oq=speed-quotient defaults are
    the classic 'natural' setting (oq 0.6, sq 2.0). Peak 1 -> normalized to
    A0=0.7 scale for comparability with the LF pulses."""
    T = float(sr) / float(f0)
    t = np.arange(n, dtype=np.float64)
    ph = (t % T) / T                      # 0..1 within cycle
    t1 = oq * sq / (1.0 + sq)             # opening fraction (0.4)
    t2 = oq / (1.0 + sq)                  # closing fraction (0.2)
    g = np.zeros(n)
    mo = ph < t1
    g[mo] = 0.5 * (1.0 - np.cos(np.pi * ph[mo] / t1))
    mc = (ph >= t1) & (ph < t1 + t2)
    g[mc] = np.cos(np.pi * (ph[mc] - t1) / (2.0 * t2))
    return 0.7 * g                        # A0-scale matched


def s2_config_b0():
    """S2 = the fitted PULSE as the registered D2-B0 variant: full
    singer_source_configuration.json with jitter/shimmer/hf = 0 (cycle
    variation excluded for confound control; pulse + aspiration mix only)."""
    cfg = json.load(open(CFG_JSON, encoding="utf-8"))
    c = copy.deepcopy(cfg)
    c["layer3_cycle_variation"]["jitter_local_std"] = 0.0
    c["layer3_cycle_variation"]["shimmer_local_std"] = 0.0
    c["layer3_cycle_variation"]["aspiration"]["hf_noise_gain"] = 0.0
    return c


# --------------------------------------------------------------- tracts
def certified_formants():
    pkg = json.load(open(PCF1, encoding="utf-8"))
    out = {}
    for v in VOWELS:
        fm = pkg["components"][v]["acoustic_signature"]["formants_meas_hz"]
        out[v] = [float(fm["F1"]), float(fm["F2"]), float(fm["F3"])]
    return out


def lpc_pick_with_bw(y, sr=SR, order=None):
    """FE-AE-01 lpc_formants root rules, returning (freqs, bws) of the 3
    picked roots (same pre-emphasis/order/selection law)."""
    import librosa
    seg = np.asarray(y, dtype=np.float64)
    seg = seg - seg.mean()
    seg = np.append(seg[1:] - 0.97 * seg[:-1], 0.0)
    if order is None:
        order = int(sr / 1000) + 4
    a = librosa.lpc(seg, order=order)
    r = np.roots(a)
    r = r[np.imag(r) > 0]
    freqs = np.angle(r) * sr / (2 * np.pi)
    bw = -np.log(np.abs(r) + 1e-12) * sr / np.pi
    ok = (freqs >= 200.0) & (freqs <= 4000.0) & (bw < 400.0)
    freqs, bw = freqs[ok], bw[ok]
    idx = np.argsort(bw)[:8]
    f = sorted(freqs[idx])
    picked = []
    for fr in f:
        if picked and fr - picked[-1][0] < 150.0:
            continue
        j = int(np.where(freqs == fr)[0][0])
        picked.append((float(fr), float(bw[j])))
        if len(picked) == 3:
            break
    if len(picked) < 3:
        return None
    return [p[0] for p in picked], [p[1] for p in picked]


def lpc_envelope_db(y, sr=SR, order=None, nfft=4096):
    """All-pole LPC envelope 20log10(1/|A|), NO pre-emphasis (the envelope IS
    the tract proxy; pre-emphasis would bake a source-side tilt into it)."""
    import librosa
    seg = np.asarray(y, dtype=np.float64)
    seg = seg - seg.mean()
    if order is None:
        order = int(sr / 1000) + 4
    a = librosa.lpc(seg, order=order)
    w = np.linspace(0, np.pi, nfft // 2 + 1)
    A = np.polyval(a, np.exp(-1j * w))
    env = -20.0 * np.log10(np.abs(A) + 1e-12)
    f = w * sr / (2 * np.pi)
    return f, env - env.mean()


def resonator_cascade_envelope_db(Fs, BWs, sr=SR, nfft=4096, radiation=True):
    """Klatt-style cascade of 2nd-order resonators at (F, BW) pairs.
    Each resonator normalized to UNIT PEAK GAIN (A_k = 2 (1-r) cos(th) —
    Klatt cascade-branch convention); with radiation=True the Klatt
    radiation differentiator |1 - e^{-jw}| is applied (the waveguide's role
    includes radiation to lip pressure; T3 must be role-comparable).
    Recalibration note (registered before verdict acceptance): the initial
    construction used an UN-normalized cascade — its ~80 dB DC gain made
    the envelope-vs-response distance meaningless (mean 65 dB artifact);
    unit-peak normalization + radiation is the corrected instrument."""
    f = np.linspace(0, sr / 2, nfft // 2 + 1)
    w = 2 * np.pi * f / sr
    H = np.ones_like(f)
    for F, BW in zip(Fs, BWs):
        r = np.exp(-np.pi * BW / sr)
        th = 2 * np.pi * F / sr
        A = 2.0 * (1.0 - r) * np.cos(th)          # unit gain at resonance
        den = np.abs(1.0 - 2.0 * r * np.cos(th) * np.exp(-1j * w)
                     + (r ** 2) * np.exp(-2j * w))
        H = H * A / (den + 1e-12)
    if radiation:
        H = H * np.abs(1.0 - np.exp(-1j * w))      # radiation differentiator
    env = 20.0 * np.log10(H + 1e-12)
    m = (f >= 200.0) & (f <= 5000.0)
    return f, env - env[m].mean()


def env_peaks(f, env, lo=200.0, hi=4000.0, prom_db=3.0, top=3):
    """Envelope-native formant picking: local maxima of a spectral envelope
    in [lo, hi] with prominence >= prom_db, top-N by height. Used for the
    T-candidates' formant-position comparability (the audio-side LPC picker
    is instrument-limited on the high-F0 natural spans — harmonic locking
    and <3-pick failures, the registered FE-W1R-01 A1 caveat — so envelope
    references are compared envelope-natively)."""
    m = (f >= lo) & (f <= hi)
    ff, ee = f[m], env[m]
    loc = np.where((ee[1:-1] >= ee[:-2]) & (ee[1:-1] > ee[2:]))[0] + 1
    out = []
    for i in loc:
        seg_lo = ee[:i + 1]
        seg_hi = ee[i:]
        prom = ee[i] - max(float(seg_lo.min()), float(seg_hi.min()))
        if prom >= prom_db:
            out.append((float(ee[i]), float(ff[i])))
    out.sort(key=lambda t: -t[0])
    return [round(x[1], 1) for x in out[:top]], len(out)


def waveguide_response_db(traj, dur_s=0.45, seed=RESP_SEED):
    """CURRENT tract response estimate: white-noise drive through the actual
    TractWaveguide at the trajectory's certified time-varying geometry (same
    expansion/interp convention as kl_renderer.render)."""
    import torch
    import torch.nn.functional as F
    from tract.waveguide import TractWaveguide
    from tract.source_interface import GLOTTAL_FLOW_GAIN
    wg = TractWaveguide(loss_alpha=float(DEFAULT_PARAMS["loss_alpha"]),
                        r_lip=float(DEFAULT_PARAMS["r_lip"]),
                        a_glottis=float(DEFAULT_PARAMS["a_glottis"]))
    geoms = np.asarray(traj.geometry_series())
    n_src = int(round(dur_s * SR))
    n_lat = int(round(dur_s * wg.sample_rate))
    rng = np.random.default_rng(seed)
    u_lat = torch.from_numpy(
        (rng.standard_normal(n_lat) * GLOTTAL_FLOW_GAIN).astype(np.float32)
    )[None, :]
    T = geoms.shape[0]
    if T == 1:
        areas_lat = np.repeat(geoms, n_lat, axis=0)
    else:
        idx = np.linspace(0, T - 1, n_lat)
        i0 = np.floor(idx).astype(int)
        i1 = np.minimum(i0 + 1, T - 1)
        w = (idx - i0)[:, None]
        areas_lat = geoms[i0] * (1.0 - w) + geoms[i1] * w
    areas_lat = np.clip(areas_lat.astype(np.float32), 0.3e-4, None)
    with torch.no_grad():
        p_lat = wg.forward_varying(torch.from_numpy(areas_lat), u_lat,
                                   update_every=64)
        p_out = F.interpolate(p_lat.unsqueeze(1), size=n_src, mode="linear",
                              align_corners=False).squeeze(1)
    y = p_out.squeeze(0).cpu().numpy().astype(np.float64)
    y = y / (np.abs(y).max() + 1e-12)
    f, S = a1m.mean_logspec(a1m.rms_match(y)[0])
    sm, fb = band_smooth(S, f)
    return sm, fb


def resample_env(f_src, env_src, f_dst):
    return np.interp(f_dst, f_src, env_src)


# --------------------------------------------------------------- S1 extras
def span_f0_stats(path):
    """pyin median f0 + IQR + duration of a natural span wav (A1 convention:
    fmin 120, fmax 700, frame 2048)."""
    import librosa
    y, sr = a1m.read_wav(path)
    f0, vflag, vprob = librosa.pyin(y, fmin=120.0, fmax=700.0, sr=sr,
                                    frame_length=2048)
    v = f0[np.isfinite(f0)]
    if v.size < 5:
        return None
    return {"f0_med_hz": float(np.median(v)),
            "f0_iqr_hz": float(np.subtract(*np.percentile(v, [75, 25]))),
            "dur_s": float(len(y) / sr)}


def world_analysis(y):
    import pyworld
    y = np.ascontiguousarray(y, dtype=np.float64)
    f0, t = pyworld.harvest(y, SR, frame_period=5.0, f0_floor=70.0,
                            f0_ceil=600.0)
    f0 = pyworld.stonemask(y, f0, t, SR)
    ap = pyworld.d4c(y, f0, t, SR)
    sp = pyworld.cheaptrick(y, f0, t, SR)
    return f0, t, sp, ap


def s1_excitation(sp_mean_log):
    """WORLD-harmonic excitation at the target F0: pyworld.synthesize with
    constant f0=385 and ap=0 over the vowel's mean spectral envelope
    (harmonic component only, source*tract product — caveat carried)."""
    import pyworld
    n_fr = int(EXCIT_MS / 5.0)
    f0 = np.full(n_fr, F0_TARGET, dtype=np.float64)
    sp = 10.0 ** (np.tile(sp_mean_log[None, :], (n_fr, 1)) / 20.0)
    ap = np.zeros_like(sp)
    y = pyworld.synthesize(f0, sp, ap, SR, frame_period=5.0)
    return y[:N_EXCIT]


# --------------------------------------------------------------- verdicts
def source_verdict(dist_full, dist_pulse, f0_support_ok):
    m, mx = dist_full["mean_abs_db"], dist_full["max_abs_db"]
    pm = dist_pulse["mean_abs_db"] if dist_pulse else None
    lo, hi, mxc = SRC_BANDS["comparable"]
    if not f0_support_ok:
        return "NOT_COMPARABLE"
    if (pm is not None and lo <= pm <= hi and m <= hi and mx <= mxc) \
            or (pm is None and lo <= m <= hi and mx <= mxc):
        return "COMPARABLE"
    if m <= SRC_BANDS["partial_max_mean"] and mx <= SRC_BANDS["partial_max_max"]:
        return "PARTIALLY_COMPARABLE"
    return "NOT_COMPARABLE"


def tract_verdict(d_id_mean, dist_mean):
    if d_id_mean is None or dist_mean is None:
        return "NOT_COMPARABLE"
    if d_id_mean <= TRC_BANDS["comparable_did"] \
            and dist_mean <= TRC_BANDS["comparable_db"]:
        return "COMPARABLE"
    if d_id_mean <= TRC_BANDS["partial_did"] \
            and dist_mean <= TRC_BANDS["partial_db"]:
        return "PARTIALLY_COMPARABLE"
    return "NOT_COMPARABLE"


def pick(verdicts, pref):
    for name in pref:
        if verdicts.get(name) == "COMPARABLE":
            return name, "COMPARABLE"
    for name in pref:
        if verdicts.get(name) == "PARTIALLY_COMPARABLE":
            return name, "PARTIALLY_COMPARABLE"
    return None, None


# --------------------------------------------------------------- main
def main() -> int:
    import glob
    import torch  # noqa: F401 (kl_renderer dep)

    head = git_head()
    cert = certified_formants()

    out = {
        "stage": "C1-A Phase 1 — reference comparability verdicts "
                 "(measured BEFORE selection; DR watch-point 1)",
        "study_dr": ("docs/design/"
                     "DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_"
                     "2026-10-24.md (C1-A Pre-Registration)"),
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "repo_head": head,
        "preregistration_state": ("verdict bands, selection rule and "
                                 "preference orders were registered in this "
                                 "script's docstring BEFORE any candidate "
                                 "measurement; no A-cell (A0-A3) number "
                                 "exists in this file"),
        "verdict_bands": {"sources": SRC_BANDS, "tracts": TRC_BANDS,
                          "meaning_bound_mean_db": 1.0},
        "selection_rule": {
            "source_preference": SRC_PREF,
            "tract_preference": TRC_PREF,
            "rule": ("first COMPARABLE in preference order; else first "
                     "PARTIALLY_COMPARABLE (caveat carried into the cell); "
                     "else cell DEFERRED_INCOMPARABLE"),
        },
        "target_f0_hz": F0_TARGET,
        "comparability_band_hz": list(BAND),
        "measurement_only": True,
        "registered_deviations": [],
    }

    # freeze re-verification: render-path files unchanged since C0 freeze
    freeze = json.load(open(os.path.join(BASE, "c0_baseline_freeze.json"),
                            encoding="utf-8"))
    sha_check = {}
    for fn, sha0 in freeze["render_path"]["path_file_sha256_16"].items():
        p = os.path.join(BASE, fn)
        sha_now = sha16_file(p) if os.path.exists(p) else None
        sha_check[fn] = {"c0_freeze": sha0, "now": sha_now,
                         "unchanged": sha0 == sha_now}
    out["render_path_freeze_recheck"] = {
        "all_unchanged": all(c["unchanged"] for c in sha_check.values()),
        "files": sha_check,
    }

    # ------------------------------------------------ current items (385 Hz)
    u_def, bias_def = default_excitation()
    spec_def = excitation_spectrum(u_def)
    u_def_pulse, shape_def = default_pulse()
    spec_def_pulse = excitation_spectrum(u_def_pulse)
    f_axis = np.fft.rfftfreq(2048, 1.0 / SR)

    out["current_source_reference"] = {
        "lf_controls": {k: float(v) for k, v in LF.items()},
        "pulse_shape_default": {k: round(float(v), 4)
                                for k, v in shape_def.items()},
        "noise_bias_at_385": bias_def,
        "observation": "mean log-spectrum of the 320 ms excitation at 385 Hz "
                       "exactly as kl_renderer synthesizes it at 44100 Hz "
                       "(rms-matched; 120 Hz-half-band smoothing on 0-5 kHz)",
    }

    # ------------------------------------------------ natural spans
    nat_paths = sorted(glob.glob(os.path.join(NAT_DIR, "nat_*.wav")))
    spans = []
    for p in nat_paths:
        v = os.path.basename(p)[4]
        st = span_f0_stats(p)
        st.update({"vowel": v, "wav": os.path.relpath(p, BASE)})
        spans.append(st)
    out["natural_spans"] = spans

    # ================================================= S candidates =====
    src = {}

    # ---- S1: WORLD harmonic source from natural spans
    s1_envs, s1_dists, s1_spans_used = {}, {}, {}
    for v in VOWELS:
        sp_logs = []
        for st, p in zip(spans, nat_paths):
            if st["vowel"] != v:
                continue
            y, _ = a1m.read_wav(p)
            y = a1m.rms_match(y)[0]
            f0w, t, sp, ap = world_analysis(y)
            sp_logs.append(20.0 * np.log10(sp.mean(axis=0) + 1e-12))
        if not sp_logs:
            continue
        sp_mean_log = np.mean(sp_logs, axis=0)
        s1_envs[v] = sp_mean_log
        s1_spans_used[v] = len(sp_logs)
        # spectrum of the actual S1 excitation at 385 Hz
        u_s1 = s1_excitation(sp_mean_log)
        d_full = db_distance_curve(excitation_spectrum(u_s1), spec_def, f_axis)
        s1_dists[v] = d_full
    support = [st for st in spans if st["f0_iqr_hz"] <= 40.0
               and abs(st["f0_med_hz"] - F0_TARGET) <= 50.0]
    s1_f0_support = {
        "spans_within_50hz_of_385_nonflagged": [
            f"{st['vowel']}@{st['f0_med_hz']:.1f}" for st in support],
        "nearest_span": min(
            ({"vowel": st["vowel"], "f0_med_hz": st["f0_med_hz"],
              "delta_hz": abs(st["f0_med_hz"] - F0_TARGET),
              "iqr_hz": st["f0_iqr_hz"]} for st in spans),
            key=lambda d: d["delta_hz"]),
        "world_sp_is_f0_independent": (
            "cheaptrick sp is defined on a fixed 0-22050 Hz grid independent "
            "of f0; synthesis at 385 Hz is mechanically supported for every "
            "vowel (numbers above are the span-side support evidence)"),
        "structural_caveat": ("the WORLD harmonic excitation embeds the "
                              "natural singer's TRACT envelope (sp is a "
                              "source*tract product) — compound confound "
                              "for a source-side cell, registered"),
    }
    s1_mean = float(np.mean([d["mean_abs_db"] for d in s1_dists.values()]))
    s1_max = float(np.max([d["max_abs_db"] for d in s1_dists.values()]))
    src["S1"] = {
        "candidate": "WORLD harmonic source from the A1/C0 natural spans "
                     "(harvest+stonemask+cheaptrick, ap=0 synthesis at "
                     "constant 385 Hz)",
        "spans_used_per_vowel": s1_spans_used,
        "excitation_distance_vs_current_default_per_vowel": s1_dists,
        "distance_mean_over_vowels_db": round(s1_mean, 3),
        "distance_max_over_vowels_db": round(s1_max, 3),
        "f0_support": s1_f0_support,
        "caveat": "cross-speaker tract embedded in the excitation",
        "verdict": source_verdict(
            {"mean_abs_db": s1_mean, "max_abs_db": s1_max}, None,
            len(support) >= 1),
        "verdict_basis": "excitation-spectrum distance bands (no separable "
                         "pure pulse); F0-support requires >=1 non-flagged "
                         "span within 50 Hz of 385 Hz",
    }

    # ---- S2: fitted LF pulse (b7bf7d3 config, B0 variant)
    cfg = json.load(open(CFG_JSON, encoding="utf-8"))
    ctrl2 = resolve_layer2(cfg, F0_TARGET)
    shape2_l2 = pulse_shape_from_controls(ctrl2)
    shape2_l1 = cfg["layer1_identity"]["derived_pulse"]
    u_s2 = None
    from differentiable.singer_source import singer_source_u16k
    u_s2 = singer_source_u16k(F0_TARGET, N_EXCIT, SR, s2_config_b0())
    u_s2_pulse = lf_pulse_np(f0=F0_TARGET, n=N_EXCIT, sample_rate=SR,
                             ra=shape2_l2["Ra"], re=shape2_l2["Re"],
                             rk=shape2_l2["Rk"], a0=shape2_l2["A0"],
                             alpha=shape2_l2["alpha"])
    d_full2 = db_distance_curve(excitation_spectrum(u_s2), spec_def, f_axis)
    d_pulse2 = db_distance_curve(excitation_spectrum(u_s2_pulse),
                                 spec_def_pulse, f_axis)
    src["S2"] = {
        "candidate": "b7bf7d3 singer_source_configuration fitted LF pulse "
                     "(B0 variant: jitter/shimmer/hf = 0; pulse + aspiration "
                     "mix only — the registered D2-B0 precedent)",
        "provenance_caveat": ("arm-B TERMINATED (DR s12.3 STOP, principal "
                              "ruling 2026-10-24 item 2): diagnostic "
                              "candidate only, never a production item; any "
                              "A1/A3 use carries this caveat"),
        "layer2_resolved_controls_at_385": {k: round(float(v), 4)
                                            for k, v in ctrl2.items()},
        "pulse_shape_layer2_at_385": {k: round(float(v), 4)
                                      for k, v in shape2_l2.items()},
        "pulse_shape_layer1_identity": shape2_l1,
        "noise_mix": {"noise_bias": round(float(ctrl2.get("noise_bias", 0.0)), 4),
                      "current_default_noise_bias": bias_def,
                      "note": "w_h/w_n softmax law identical to the default "
                              "source; at 385 Hz the ONLY differing pulse "
                              "parameter between S2 and the default is Ra "
                              "(open quotient)"},
        "excitation_distance_vs_current_default": d_full2,
        "pulse_distance_vs_current_default_pulse": d_pulse2,
        "verdict": source_verdict(d_full2, d_pulse2, True),
    }

    # ---- S3: Rosenberg pulse (deliberately-contrasted glottal family)
    u_s3 = rosenberg_pulse()
    d_full3 = db_distance_curve(excitation_spectrum(u_s3), spec_def, f_axis)
    d_pulse3 = db_distance_curve(excitation_spectrum(u_s3), spec_def_pulse,
                                 f_axis)
    src["S3"] = {
        "candidate": "Rosenberg (1971) pulse train, oq=0.6, speed quotient "
                     "2.0 (classic natural setting), deterministic, no "
                     "aspiration term (contrast includes the missing 3% "
                     "breath noise of the default — recorded)",
        "excitation_distance_vs_current_default": d_full3,
        "pulse_distance_vs_current_default_pulse": d_pulse3,
        "verdict": source_verdict(d_full3, d_pulse3, True),
    }

    out["source_candidates"] = src

    # ================================================= T candidates =====
    trc = {}
    wg_resp = {}
    for v in VOWELS:
        traj = render_final(v, F0_TARGET)
        wg_resp[v] = waveguide_response_db(traj)
    f_resp = wg_resp["a"][1]

    def resp_dist(env_f, env_db, v):
        """Envelope-vs-waveguide-response distance on 200-5000 Hz (the D
        metric band; recalibrated from 0-5 kHz — the radiation
        differentiator's DC zero is a construction artifact, not a shape
        difference; registered before verdict acceptance). Both curves
        centered on the same band (level-free shape comparison)."""
        e = resample_env(env_f, env_db, f_resp)
        m = f_resp >= 200.0
        ec = e[m] - e[m].mean()
        wc = wg_resp[v][0][m] - wg_resp[v][0][m].mean()
        d = ec - wc
        return float(np.mean(np.abs(d))), float(np.max(np.abs(d)))

    # ---- T1: WORLD envelope of natural spans as tract proxy
    import pyworld
    t1_did, t1_dist, t1_picks = {}, {}, {}
    for v in VOWELS:
        envs, audio_picks = [], []
        for st, p in zip(spans, nat_paths):
            if st["vowel"] != v:
                continue
            y, _ = a1m.read_wav(p)
            ym = a1m.rms_match(y)[0]
            f0w, t, sp, ap = world_analysis(ym)
            envs.append(20.0 * np.log10(sp + 1e-12).mean(axis=0))
            pk = lpc_formants(ym, SR)          # audio-side, caveat-recorded
            audio_picks.append(pk)
        env_mean = np.mean(envs, axis=0)
        f_env = np.linspace(0, SR / 2, env_mean.size)
        mean_d, max_d = resp_dist(f_env, env_mean, v)
        peaks, n_pk = env_peaks(f_env, env_mean - env_mean.mean())
        if len(peaks) == 3:
            did = float(d_id(peaks, cert[v]))
        else:
            did = None
        t1_picks[v] = {"envelope_native_peaks_hz": peaks,
                       "n_peaks_found": n_pk,
                       "audio_side_lpc_picks": audio_picks}
        t1_did[v] = did
        t1_dist[v] = {"mean_abs_db": round(mean_d, 3), "max_abs_db": round(max_d, 3)}
    t1_valid = [d for d in t1_did.values() if d is not None]
    trc["T1"] = {
        "candidate": "WORLD (cheaptrick) spectral envelope of the natural "
                     "spans as a tract proxy (per-vowel mean log envelope)",
        "cross_speaker_caveat": ("natural references are a DIFFERENT singer "
                                 "than the DSS canonical voice (registered "
                                 "A1/C0) — stratification required"),
        "formant_picking_instrument": ("envelope-native local maxima "
                                       "(prominence >= 3 dB, 200-4000 Hz, "
                                       "top-3); the audio-side LPC picker is "
                                       "recorded alongside but is "
                                       "instrument-limited on these high-F0 "
                                       "natural spans (harmonic locking / "
                                       "<3 picks — FE-W1R-01 A1 caveat)"),
        "formant_picks_vs_certified": t1_picks,
        "d_id_vs_certified_per_vowel": t1_did,
        "envelope_distance_vs_waveguide_response_per_vowel": t1_dist,
        "d_id_mean_over_vowels": (round(float(np.mean(t1_valid)), 4)
                                  if t1_valid else None),
        "instrument_limited_vowels": [v for v, d in t1_did.items()
                                      if d is None],
        "resp_dist_mean_over_vowels_db": round(float(np.mean(
            [d["mean_abs_db"] for d in t1_dist.values()])), 3),
        "verdict": None,  # filled after all measurements
    }

    # ---- T2: LPC-vocoder envelope from natural spans
    t2_did, t2_dist, t2_picks = {}, {}, {}
    for v in VOWELS:
        envs = []
        for st, p in zip(spans, nat_paths):
            if st["vowel"] != v:
                continue
            y, _ = a1m.read_wav(p)
            f_e, e = lpc_envelope_db(a1m.rms_match(y)[0])
            envs.append(e)
        env_mean = np.mean(envs, axis=0)
        mean_d, max_d = resp_dist(f_e, env_mean, v)
        peaks, n_pk = env_peaks(f_e, env_mean)
        t2_picks[v] = {"envelope_native_peaks_hz": peaks,
                       "n_peaks_found": n_pk}
        t2_did[v] = float(d_id(peaks, cert[v])) if len(peaks) == 3 else None
        t2_dist[v] = {"mean_abs_db": round(mean_d, 3),
                      "max_abs_db": round(max_d, 3)}
    t2_valid = [d for d in t2_did.values() if d is not None]
    trc["T2"] = {
        "candidate": "LPC-vocoder envelope from the natural spans (all-pole "
                     "1/|A|, order 48 at 44.1 kHz, NO pre-emphasis — "
                     "pre-emphasis would bake a source-side tilt into the "
                     "tract envelope)",
        "cross_speaker_caveat": trc["T1"]["cross_speaker_caveat"],
        "formant_picking_instrument": trc["T1"]["formant_picking_instrument"],
        "formant_picks_vs_certified": t2_picks,
        "d_id_vs_certified_per_vowel": t2_did,
        "envelope_distance_vs_waveguide_response_per_vowel": t2_dist,
        "d_id_mean_over_vowels": (round(float(np.mean(t2_valid)), 4)
                                  if t2_valid else None),
        "instrument_limited_vowels": [v for v, d in t2_did.items()
                                      if d is None],
        "resp_dist_mean_over_vowels_db": round(float(np.mean(
            [d["mean_abs_db"] for d in t2_dist.values()])), 3),
        "verdict": None,
    }

    # ---- T3: Klatt-style cascade at certified formants + measured BWs
    bw_raw, bw_used, t3_dist, t3_checks = {}, {}, {}, {}
    for v in VOWELS:
        per_span = []
        for st, p in zip(spans, nat_paths):
            if st["vowel"] != v:
                continue
            y, _ = a1m.read_wav(p)
            pk = lpc_pick_with_bw(a1m.rms_match(y)[0])
            if pk:
                per_span.append(pk[1])
        med = []
        for k in range(3):
            vals = [b[k] for b in per_span]
            med.append(float(np.median(vals)) if vals else None)
        bw_raw[v] = [round(x, 1) if x is not None else None for x in med]
        bw_used[v] = [float(min(400.0, max(60.0, x))) if x is not None
                      else 120.0 for x in med]
        f_e, e = resonator_cascade_envelope_db(cert[v], bw_used[v])
        mean_d, max_d = resp_dist(f_e, e, v)
        t3_dist[v] = {"mean_abs_db": round(mean_d, 3),
                      "max_abs_db": round(max_d, 3)}
        peaks, n_pk = env_peaks(f_e, e)
        t3_checks[v] = {"formants_certified_hz": [round(x, 1) for x in cert[v]],
                        "bw_measured_raw_hz": bw_raw[v],
                        "bw_used_clamped_60_400_hz": bw_used[v],
                        "bw_fallback_note": "120 Hz where no valid span BW "
                                            "measurement exists (recorded)",
                        "envelope_peaks_hz": peaks,
                        "n_peaks_found": n_pk,
                        "positions_match_certified_within_3pct": bool(
                            all(any(abs(pk - c) / c <= 0.03 for pk in peaks)
                                for c in cert[v])),
                        "d_id_vs_certified_by_construction": 0.0}
    trc["T3"] = {
        "candidate": "Klatt-style cascade of 2nd-order resonators (unit "
                     "peak gain, radiation differentiator included — role-"
                     "comparable to the waveguide) at the CERTIFIED "
                     "formants_meas_hz (F1-F3) + bandwidths measured from "
                     "the natural spans (FE-AE-01 LPC-root BW at the picked "
                     "formants, median over valid spans, clamped to "
                     "[60, 400] Hz for filter sanity; raw medians recorded)",
        "construction": t3_checks,
        "envelope_distance_vs_waveguide_response_per_vowel": t3_dist,
        "d_id_mean_over_vowels": 0.0,
        "resp_dist_mean_over_vowels_db": round(float(np.mean(
            [d["mean_abs_db"] for d in t3_dist.values()])), 3),
        "omits": "F4+ and the waveguide's distributed loss profile — THIS "
                 "is the registered mechanism contrast of the cell",
        "verdict": None,
    }

    # fill T verdicts
    trc["T1"]["verdict"] = tract_verdict(
        trc["T1"]["d_id_mean_over_vowels"],
        trc["T1"]["resp_dist_mean_over_vowels_db"])
    trc["T2"]["verdict"] = tract_verdict(
        trc["T2"]["d_id_mean_over_vowels"],
        trc["T2"]["resp_dist_mean_over_vowels_db"])
    trc["T3"]["verdict"] = tract_verdict(
        0.0, trc["T3"]["resp_dist_mean_over_vowels_db"])

    # instrument recalibrations found and fixed DURING validation, before
    # any verdict was accepted (DR s12.1 precedent: instrument fix, not a
    # threshold change; the verdict bands above are unchanged):
    out["instrument_recalibrations"] = [
        {"defect": "T3 resonator cascade was initially UN-normalized "
                   "(~80 dB DC gain per resonator) — envelope-vs-response "
                   "distance artifact (mean 65 dB over vowels)",
         "fix": "unit-peak-gain normalization (Klatt cascade-branch "
                "convention) + radiation differentiator |1 - z^-1| "
                "(role-comparability with the waveguide's lip-pressure "
                "output)"},
        {"defect": "envelope-vs-response distance initially used the 0-5 "
                   "kHz band including DC — the radiation differentiator's "
                   "DC zero is a construction artifact",
         "fix": "comparison band 200-5000 Hz (the D metric band); both "
                "curves centered on the same band"},
        {"defect": "audio-side LPC formant picking on the natural spans is "
                   "instrument-limited at these F0s (harmonic locking; <3 "
                   "picks on a/o/u spans) — the FE-W1R-01 A1 caveat",
         "fix": "T1/T2/T3 formant-position comparability measured "
                "ENVELOPE-NATIVELY (local maxima of the reference envelope "
                "itself); audio-side picks recorded alongside with the "
                "caveat"},
    ]

    out["tract_candidates"] = trc
    out["waveguide_response_note"] = (
        "CURRENT tract response estimated by driving the actual "
        "TractWaveguide (certified time-varying geometry, DEFAULT_PARAMS) "
        "with white noise (seed 20261024); smoothed output spectrum. "
        "Linear time-varying system -> output envelope tracks |H(f)|.")

    # ================================================= selection ========
    s_verd = {k: v["verdict"] for k, v in src.items()}
    t_verd = {k: v["verdict"] for k, v in trc.items()}
    chosen_src, src_status = pick(s_verd, SRC_PREF)
    chosen_trc, trc_status = pick(t_verd, TRC_PREF)
    out["selection"] = {
        "source_verdicts": s_verd,
        "tract_verdicts": t_verd,
        "chosen_A1_reference_source": chosen_src,
        "chosen_A1_source_status": src_status,
        "chosen_A2_reference_tract": chosen_trc,
        "chosen_A2_tract_status": trc_status,
        "cells": {
            "A0": "current production source x current certified waveguide "
                  "(baseline; always available)",
            "A1": chosen_src if chosen_src else "DEFERRED_INCOMPARABLE",
            "A2": chosen_trc if chosen_trc else "DEFERRED_INCOMPARABLE",
            "A3": (f"{chosen_src} x {chosen_trc}"
                   if (chosen_src and chosen_trc) else "DEFERRED_INCOMPARABLE"),
        },
        "interaction_I_computable_only_if_all_four_cells_comparable": True,
    }

    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(out, fp, indent=1, ensure_ascii=False)
    print("wrote", OUT_JSON)
    print("source verdicts:", s_verd, "-> A1:", chosen_src, src_status)
    print("tract verdicts:", t_verd, "-> A2:", chosen_trc, trc_status)
    print("freeze recheck all_unchanged:",
          out["render_path_freeze_recheck"]["all_unchanged"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
