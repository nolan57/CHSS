# -*- coding: utf-8 -*-
"""analyze_a2_lf_estimation: A2 arm B, Step 1-3 of the LF three-step estimation.

Study DR s11 (pre-registered 2026-10-24, after the DR-1 ruling admitted the
A0+A1 evidence package):
  docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md
Proposal s3.3 (three-step method):
  docs/architecture/DSS_Rendering_Quality_Audit_Technical_Proposal_20261024.md
Singer source configuration (Layer 1/2/3, target-voice fitting NOT
physiological inversion):
  docs/architecture/DSS_Speaker_Conditioned_Glottal_Source_Modeling_20261024.md

Step 1  extract observables from the reference singing per stable voiced span
        (the 7 A1 natural spans — identical selection code, imported) — F0
        curve, spectral tilt, harmonic structure/decay, cycle periods
        (parselmouth PointProcess), jitter/shimmer, band aperiodicity (D4C).
Step 2  LPC-based inverse filtering for INITIAL estimation only — per-cycle
        morphology (open fraction Ra, closing stiffness Rk) from the
        integrated residual. CONFIDENCE FLAGS per token (mandatory):
        high F0 (>400 Hz), unstable F0 (IQR>40 Hz), few cycles, low
        periodicity (HNR<9 dB). Flagged tokens are never force-fit.
Step 3  constrained joint fit of the ENGINE's own LF control vector
        (tension / omega / larynx_r; airflow amplitude-insensitive and kept
        at the identity default 0.4) minimizing synthesized-vs-reference
        source-level error: spectral tilt + harmonic decay + periodic
        morphology, on held-out spans (leave-one-span-out register-bin
        evaluation). Aspiration (noise bias / HF gain) is fitted at the
        ACOUSTIC level in render_a2_arm_b.py (calibration sweep) and written
        back into the configuration.

Deliverable: singer_source_configuration.json (Layer 1 identity / Layer 2
F0-conditional table / Layer 3 cycle variation + aspiration) + evidence
lf_estimation_out.json. NO renderer code is touched by this script (the
singer_source module it uses for synthesis is config-gated and never on the
default path).

Run:  python -X utf8 analyze_a2_lf_estimation.py
Out:  lf_estimation_out.json, singer_source_configuration.json
"""
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import analyze_a1_acoustic_baseline as a1m  # noqa: E402 (same instruments/spans)
from differentiable.singer_source import (  # noqa: E402
    pulse_shape_from_controls, lf_pulse_np, NOISE_SEED)

SR = a1m.SR
IF_SR = 16000           # inverse-filtering rate (resampled)
LPC_ORDER = 14          # 16 kHz envelope modeler (no harmonic absorption)
OUT_JSON = os.path.join(BASE, "lf_estimation_out.json")
OUT_CFG = os.path.join(BASE, "singer_source_configuration.json")
VOWELS = a1m.VOWELS
REGIME_MAP = {"b120": -4.4, "b350": -2.3, "f_lo": 120.0, "f_hi": 350.0}

# Step-3 grid on the ENGINE controls (renderable deliverable)
GRID = np.round(np.arange(0.0, 1.0001, 0.05), 2)
OBJ_SCALES = {"ra": 0.06, "rk": 0.10, "tilt": 0.003, "h2h1": 4.0}
OBJ_WEIGHTS = {"ra": 1.0, "rk": 1.0, "tilt": 0.5, "h2h1": 0.5}


# ---------------------------------------------------------------- step 1
def harmonic_features(y, f0, sr=SR, n_h=8):
    """Harmonic amplitudes at k*f0 from the mean log-spectrum -> decay."""
    f, S = a1m.mean_logspec(y, sr)
    hs = []
    for k in range(1, n_h + 1):
        m = (f >= k * f0 - 0.35 * f0) & (f <= k * f0 + 0.35 * f0)
        hs.append(float(S[m].max()) if m.any() else np.nan)
    hs = np.asarray(hs)
    kk = np.arange(1, n_h + 1)
    ok = np.isfinite(hs)
    if ok.sum() < 4:
        return None
    p = np.polyfit(np.log2(kk[ok]), hs[ok], 1)  # dB per octave
    return {"h1_db": float(hs[0]), "h2h1_db": float(hs[1] - hs[0]),
            "h3h1_db": float(hs[2] - hs[0]) if np.isfinite(hs[2]) else None,
            "decay_db_per_oct": float(p[0])}


def source_tilt(flow, sr=IF_SR):
    f, S = a1m.mean_logspec(flow, sr)
    m = (f >= 500) & (f <= 4000)
    return float(np.polyfit(f[m], S[m], 1)[0])


def cycle_morphology(flow, resid, f0, sr=IF_SR):
    """Open fraction (Ra proxy) + closing stiffness (Rk proxy) per cycle.

    Cycle boundaries are derived from the residual excitation SPIKES: the
    LPC-residual derivative carries a major positive excursion at each
    glottal closure, while the integrated flow is too drift/noise ridden
    for direct minima detection at these F0 (instrument note recorded in
    lf_estimation_out.json). Between consecutive spikes the flow minimum
    locates the cycle start (engine pulse convention: cycle begins at the
    flow minimum / start of the opening rise); Ra = argmax position as
    fraction of the minimum-to-minimum cycle; Rk = least-squares exp decay
    of the closing branch against the engine's (1-tc)*exp(-Rk*tc) law.
    """
    from scipy.signal import find_peaks
    from scipy.ndimage import uniform_filter1d
    rs = uniform_filter1d(np.asarray(resid, dtype=np.float64), 5)
    med = float(np.median(rs))
    mad = float(np.median(np.abs(rs - med))) + 1e-12
    dist = max(2, int(0.6 * sr / f0))
    pk, _ = find_peaks(rs, distance=dist, prominence=3.0 * mad)
    if pk.size < 5:
        return None
    x = np.asarray(flow, dtype=np.float64)
    x = x - np.median(x)
    # flow minimum within each inter-spike interval -> cycle boundaries
    bounds = []
    for i in range(pk.size - 1):
        a, b = int(pk[i]), int(pk[i + 1])
        if not (int(0.7 * sr / f0) <= b - a <= int(1.4 * sr / f0)):
            continue
        seg_end = a + max(2, int(0.6 * (b - a)))
        bounds.append(a + int(np.argmin(x[a:seg_end])))
    ras, rks = [], []
    for i in range(len(bounds) - 1):
        a, b = bounds[i], bounds[i + 1]
        if b - a < int(0.7 * sr / f0) or b - a > int(1.4 * sr / f0):
            continue
        cyc = x[a:b]
        j = int(np.argmax(cyc))
        ras.append(j / (b - a))
        tc = (np.arange(j, b - a) - j) / max(1, (b - a - j))
        y = cyc[j:] / max(np.abs(cyc[j]), 1e-12)
        best, best_rk = np.inf, None
        for rk in np.arange(0.01, 1.5, 0.01):
            e = float(np.mean((y - (1.0 - tc) * np.exp(-rk * tc)) ** 2))
            if e < best:
                best, best_rk = e, rk
        rks.append(best_rk)
    if len(ras) < 6:
        return None
    return {"ra_open_fraction": float(np.median(ras)),
            "rk_closing": float(np.median(rks)),
            "n_cycles": len(ras),
            "ra_spread": float(np.std(ras))}


# ---------------------------------------------------------------- step 2
def inverse_filter_initial(y, f0):
    """LPC inverse filter at 16 kHz -> initial glottal flow estimate.

    Frame-wise LPC (order 14, 40 ms / 20 ms WOLA) applied as an analysis
    filter A(z); the residual approximates the glottal-flow DERIVATIVE;
    integration recovers a preliminary flow estimate. Frames with
    non-finite/unstable LPC or below-threshold energy are rejected (their
    WOLA weight is zero). INITIAL ESTIMATION ONLY (DR s11.1): results carry
    confidence flags and are never treated as a unique physiological
    recovery. Returns (flow, resid); resid keeps the derivative-domain
    excitation spikes used for cycle segmentation (see cycle_morphology).
    """
    import librosa
    from scipy.signal import lfilter
    y16 = librosa.resample(np.asarray(y, dtype=np.float64),
                           orig_sr=SR, target_sr=IF_SR)
    y16 = np.nan_to_num(y16)
    n = len(y16)
    win = int(0.040 * IF_SR)
    hop = win // 2
    han = np.hanning(win)
    energies = []
    frames = []
    for s in range(0, max(1, n - win), hop):
        fr = y16[s:s + win]
        if fr.size < win:
            fr = np.pad(fr, (0, win - fr.size))
        e = float(np.mean(fr * fr))
        if not np.isfinite(e):
            continue
        frames.append((s, fr, e))
        energies.append(e)
    resid = np.zeros(n)
    wsum = np.zeros(n)
    if not frames:
        return np.zeros(n), np.zeros(n)
    e_med = float(np.median(energies)) + 1e-18
    for s, fr, e in frames:
        if e < 0.1 * e_med:            # near-silent frame -> unstable LPC
            continue
        frz = fr - fr.mean()
        a = librosa.lpc(frz * han, order=LPC_ORDER)
        if not np.isfinite(a).all():
            continue
        # prediction-error FIR A(z) applied to the frame (numerator coeffs,
        # denominator [1]) — the all-pole form 1/A(z) is unstable (NaN) and
        # is NOT used.
        r = lfilter(np.concatenate(([1.0], -a[1:])), [1.0], frz)
        if not np.isfinite(r).all() or np.abs(r).max() > 1e3:
            continue                   # filter blew up: reject frame
        resid[s:s + win] += r * han
        wsum[s:s + win] += han * han
    resid = resid / np.maximum(wsum, 1e-9)
    resid = np.nan_to_num(resid)
    flow = np.cumsum(resid - resid.mean())
    # detrend: remove linear drift + one-period moving average ripple
    t = np.arange(n) / IF_SR
    p = np.polyfit(t, flow, 1)
    flow = flow - np.polyval(p, t)
    w = int(1.0 * IF_SR / f0)
    if w >= 3:
        flow = flow - np.convolve(flow, np.ones(w) / w, "same")
    return flow, resid


# ---------------------------------------------------------------- step 3
def synth_source_features(tension, omega, larynx_r, airflow, f0, dur_s):
    n = int(round(dur_s * IF_SR))
    shape = pulse_shape_from_controls(
        {"tension": tension, "omega": omega, "larynx_r": larynx_r,
         "airflow": airflow})
    u = lf_pulse_np(f0=f0, n=n, sample_rate=IF_SR, ra=shape["Ra"],
                    re=shape["Re"], rk=shape["Rk"], a0=shape["A0"],
                    alpha=shape["alpha"], jitter_std=0.0, shimmer_std=0.0,
                    rng=np.random.default_rng(NOISE_SEED))
    tilt = source_tilt(u)
    f, S = a1m.mean_logspec(u, IF_SR)
    hs = []
    for k in range(1, 9):
        m = (f >= k * f0 - 0.35 * f0) & (f <= k * f0 + 0.35 * f0)
        hs.append(float(S[m].max()) if m.any() else np.nan)
    hs = np.asarray(hs)
    h2h1 = float(hs[1] - hs[0]) if np.isfinite(hs[1]) and np.isfinite(hs[0]) \
        else np.nan
    return {"ra": shape["Ra"], "rk": shape["Rk"], "tilt": tilt, "h2h1": h2h1}


def objective(feat, ref, weights=None):
    j = 0.0
    for k, w in (weights or OBJ_WEIGHTS).items():
        d = feat[k] - ref[k]
        j += w * (d / OBJ_SCALES[k]) ** 2
    return float(j)


def grid_fit(ref, weights=None):
    best = None
    for tension in GRID:
        for omega in GRID:
            for larynx in GRID:
                feat = synth_source_features(tension, omega, larynx, 0.4,
                                             ref["f0"], ref["dur"])
                if not np.isfinite(feat["h2h1"]):
                    continue
                j = objective(feat, ref, weights)
                if best is None or j < best[0]:
                    best = (j, {"tension": float(tension),
                                "omega": float(omega),
                                "larynx_r": float(larynx),
                                "airflow": 0.4}, feat)
    return best


def regime_noise_bias(f0):
    f = min(max(float(f0), REGIME_MAP["f_lo"]), REGIME_MAP["f_hi"])
    b_lo, b_hi = REGIME_MAP["b120"], REGIME_MAP["b350"]
    return b_lo + (b_hi - b_lo) * (f - REGIME_MAP["f_lo"]) / \
        (REGIME_MAP["f_hi"] - REGIME_MAP["f_lo"])


# ---------------------------------------------------------------- main
def main():
    clip_y, spans = a1m.select_natural_spans()
    for s in a1m.select_rs_spans():
        spans.append({**s, "kind": "rs_real"})
    evidence = {
        "stage": "A2 arm B — LF three-step estimation (DR s11; source module scope only)",
        "study_dr": "docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md s11",
        "proposal": "docs/architecture/DSS_Rendering_Quality_Audit_Technical_Proposal_20261024.md s3.3",
        "date": "2026-10-24",
        "objective": "target-voice fitting (singer source configuration); NOT physiological inversion; acceptance = acoustic approximation of the target voice",
        "method": {
            "step1": "observables per A1 natural span (identical selection code imported from analyze_a1_acoustic_baseline)",
            "step2": "frame-wise LPC(14) inverse filter at 16 kHz, integrated residual = preliminary flow; confidence flags per token; initial only",
            "step3": "grid fit of the ENGINE LF controls (tension/omega/larynx_r; airflow fixed 0.4 — amplitude-normalized features insensitive) minimizing morphology+tilt+harmonic-decay error; leave-one-span-out register-bin held-out evaluation",
            "airflow_note": "A0 (airflow) sets pulse amplitude only; all fit features are amplitude-normalized, so airflow is held at the identity default 0.4 (registered)",
            "aspiration_note": "noise_bias initialized from the production F0-regime map equivalent; final mix + HF gain fitted at the ACOUSTIC level in render_a2_arm_b.py calibration sweep",
        },
        "spans": [], "fitted": [], "register_table": [], "held_out": [],
        "confidence_summary": {}, "registered_deviations": [],
    }

    # ---- steps 1+2 per span ----
    for s in spans:
        v = s["vowel"]
        if s.get("source_clip") is None:
            y_full = clip_y
        else:
            y_full, _ = a1m.read_wav(os.path.join(BASE, s["source_clip"]))
        seg = y_full[int(s["win"][0] * SR): int(s["win"][1] * SR)]
        if seg.size < int(0.15 * SR):
            continue
        y, rms_raw = a1m.rms_match(seg)
        dur = len(y) / SR
        f0_med = float(np.median([s["f0_rec"]]))
        # F0 curve / stability (pyin on the span)
        import librosa
        f0c, vflag, vprob = librosa.pyin(y, fmin=120.0, fmax=700.0, sr=SR,
                                         frame_length=2048)
        f0c = f0c[np.isfinite(f0c)]
        if f0c.size:
            f0_med = float(np.median(f0c))
            f0_iqr = float(np.subtract(*np.percentile(f0c, [75, 25])))
        else:
            f0_iqr = float("nan")
        snd = a1m.parselmouth.Sound(y, SR)
        hnr = a1m.praat_hnr(snd)
        jit_shim = a1m.praat_perturbation(y, SR)
        tilt = a1m.spectral_tilt(y, SR)
        harm = harmonic_features(y, f0_med)
        ap = a1m.band_aperiodicity(y)
        # step 2
        flow, resid = inverse_filter_initial(y, f0_med)
        morph = cycle_morphology(flow, resid, f0_med)
        stilt = source_tilt(flow)
        flags = []
        if f0_med > 400.0:
            flags.append("high_f0")
        if not np.isfinite(f0_iqr) or f0_iqr > 40.0:
            flags.append("unstable_f0")
        if morph is None or morph["n_cycles"] < 6:
            flags.append("few_cycles")
        if hnr is not None and hnr < 9.0:
            flags.append("low_periodicity")
        row = {
            "stim_like": f"{v}@{round(f0_med,1)}", "vowel": v,
            "kind": s.get("kind", "clip_span"), "source_clip": s.get("source_clip"),
            "dur_s": round(dur, 4), "f0_median_hz": round(f0_med, 2),
            "f0_iqr_hz": round(f0_iqr, 2) if np.isfinite(f0_iqr) else None,
            "hnr_db": hnr, "jitter_local": jit_shim.get("jitter_local"),
            "shimmer_local": jit_shim.get("shimmer_local"),
            "acoustic_tilt_db_per_hz": round(tilt, 6),
            "harmonics": harm, "band_ap": {k: round(x, 4) for k, x in ap.items()},
            "step2_inverse_filter": {
                "source_tilt_db_per_hz": round(stilt, 6),
                "morphology": None if morph is None else {
                    "ra_open_fraction": round(morph["ra_open_fraction"], 4),
                    "rk_closing": round(morph["rk_closing"], 4),
                    "n_cycles": morph["n_cycles"],
                    "ra_spread": round(morph["ra_spread"], 4)}},
            "confidence_flags": flags,
        }
        evidence["spans"].append(row)

    # ---- step 3 fit per non-flagged span ----
    fit_rows = []
    for row in evidence["spans"]:
        if row["confidence_flags"]:
            continue
        morph = row["step2_inverse_filter"]["morphology"]
        ref = {"f0": row["f0_median_hz"], "dur": row["dur_s"],
               "ra": morph["ra_open_fraction"], "rk": morph["rk_closing"],
               "tilt": row["step2_inverse_filter"]["source_tilt_db_per_hz"],
               "h2h1": row["harmonics"]["h2h1_db"]}
        # morphology-confidence weighting: cycle morphology from inverse
        # filtering is the least reliable feature at high F0 (DR s11.1);
        # when the per-cycle open-fraction spread is large, spectral
        # features dominate the objective.
        weights = dict(OBJ_WEIGHTS)
        if morph.get("ra_spread", 0.0) > 0.15:
            weights.update({"ra": 0.3, "rk": 0.3, "tilt": 1.0, "h2h1": 1.0})
            row["morphology_low_confidence"] = True
        j, ctl, feat = grid_fit(ref, weights)
        fit_rows.append({**row, "fit": {
            "controls": ctl, "objective": round(j, 4),
            "synth_features": {k: round(float(v), 5) for k, v in feat.items()},
            "ref_features": {k: round(float(v), 5) for k, v in ref.items()
                             if k in ("ra", "rk", "tilt", "h2h1")},
        }})

    # register bins (greedy 55 Hz bins over non-flagged fitted spans)
    bins = []
    for r in sorted(fit_rows, key=lambda r: r["f0_median_hz"]):
        if bins and r["f0_median_hz"] - bins[-1][0] <= 55.0:
            bins[-1].append(r)
        else:
            bins.append([r["f0_median_hz"], r])
    bin_rows = []
    for b in bins:
        members = b[1:]
        f0c = float(np.mean([m["f0_median_hz"] for m in members]))
        ctl = {k: float(np.mean([m["fit"]["controls"][k] for m in members]))
               for k in ("tension", "airflow", "omega", "larynx_r")}
        bin_rows.append({"f0_hz": round(f0c, 1), **{k: round(v, 4) for k, v in ctl.items()},
                         "attack": 0.3,
                         "noise_bias": round(regime_noise_bias(f0c), 4),
                         "n_spans": len(members),
                         "vowels": sorted({m["vowel"] for m in members})})

    # held-out: for each fitted span, bin-mean WITHOUT that span -> objective
    for i, r in enumerate(fit_rows):
        others = [m for m in fit_rows if m is not r]
        near = sorted(others, key=lambda m: abs(m["f0_median_hz"] -
                                                r["f0_median_hz"]))[:2]
        if not near:
            evidence["held_out"].append({"span": r["stim_like"],
                                         "note": "no held-out span available"})
            continue
        ctl = {k: float(np.mean([m["fit"]["controls"][k] for m in near]))
               for k in ("tension", "omega", "larynx_r", "airflow")}
        feat = synth_source_features(ctl["tension"], ctl["omega"],
                                     ctl["larynx_r"], ctl["airflow"],
                                     r["f0_median_hz"], r["dur_s"])
        ref = r["fit"]["ref_features"]
        j = objective(feat, ref)
        evidence["held_out"].append({
            "span": r["stim_like"],
            "neighbors": [m["stim_like"] for m in near],
            "objective_held_out": round(j, 4),
            "objective_in_sample": r["fit"]["objective"]})

    # Layer 3 cycle-variation statistics (non-flagged spans)
    jits = [r["jitter_local"] for r in fit_rows if r["jitter_local"] is not None]
    shims = [r["shimmer_local"] for r in fit_rows if r["shimmer_local"] is not None]
    aps_hf = [r["band_ap"]["ap_4k_8k"] for r in fit_rows]
    layer3 = {
        "jitter_local_std": round(float(np.mean(jits)), 6) if jits else None,
        "shimmer_local_std": round(float(np.mean(shims)), 6) if shims else None,
        "jitter_source": "Praat PointProcess (periodic, cc) local jitter/shimmer, mean over non-flagged fitted spans",
        "aperiodicity_measured_4k_8k": {
            "min": round(float(min(aps_hf)), 4), "max": round(float(max(aps_hf)), 4),
            "mean": round(float(np.mean(aps_hf)), 4)},
        "aspiration": {
            "noise_lowpass_cutoff_hz": 4000.0,
            "noise_bias": "per-register in layer2_conditional.rows (fitted at acoustic level in render_a2_arm_b.py calibration)",
            "hf_noise_gain": 0.0,
            "hf_noise_kind": "first-difference white (HF-weighted), fitted gain",
            "target_band_ap_4k_8k": [0.55, 0.76],
            "status": "PROVISIONAL — calibrated in render_a2_arm_b.py before arm-B rendering",
        },
    }

    # Layer 1 identity (duration-weighted mean over fitted spans)
    w = np.asarray([r["dur_s"] for r in fit_rows], dtype=np.float64)
    layer1_ctl = {k: float(np.sum([r["fit"]["controls"][k] * wi
                                   for r, wi in zip(fit_rows, w)]) / w.sum())
                  for k in ("tension", "airflow", "omega", "larynx_r")}
    shape1 = pulse_shape_from_controls(layer1_ctl)

    config = {
        "config": "singer_source_configuration",
        "study_dr": "docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md s11",
        "date": "2026-10-24",
        "singer": {
            "reference": "user reference clip D:/Docs/output/prompt/1988-2-04_000.wav (TextGrid spans a/i/e) + real_singing_bench rs_*_real.wav (u/o) — the 7 A1 natural spans",
            "f0_range_hz_fitted": [round(min(r["f0_median_hz"] for r in fit_rows), 1),
                                   round(max(r["f0_median_hz"] for r in fit_rows), 1)],
        },
        "layer1_identity": {
            "controls": {k: round(v, 4) for k, v in layer1_ctl.items()},
            "attack": 0.3,
            "derived_pulse": {k: round(float(v), 4) for k, v in shape1.items()},
            "spectral_tilt_tendency": {
                "acoustic_db_per_hz": round(float(np.mean(
                    [r["acoustic_tilt_db_per_hz"] for r in fit_rows])), 6),
                "source_db_per_hz": round(float(np.mean(
                    [r["step2_inverse_filter"]["source_tilt_db_per_hz"]
                     for r in fit_rows])), 6)},
            "breathiness_tendency": "see layer3.aspiration (fitted at acoustic level)",
        },
        "layer2_conditional": {
            "interpolation": "linear in f0, clamped to the fitted range [first_row.f0_hz, last_row.f0_hz]",
            "rows": bin_rows,
        },
        "layer3_cycle_variation": layer3,
        "not_a_physiological_claim":
            "Effective parameters reproducing target acoustic features within the fitted register; no unique glottal recovery claimed (Speaker-Conditioned doc sII; DR s7 clarification).",
        "confidence": {
            "flagged_spans": [r["stim_like"] for r in evidence["spans"]
                              if r["confidence_flags"]],
            "n_fit": len(fit_rows), "n_total": len(evidence["spans"]),
        },
        "render_binding": "kl_renderer.KLRenderer(source_config=...) — default path (no config) stays bit-exact arm A",
    }

    # evidence summary blocks
    evidence["fitted"] = [{k: r[k] for k in ("stim_like", "vowel", "f0_median_hz",
                                             "confidence_flags")} |
                          {"fit": r["fit"]} for r in fit_rows]
    evidence["register_table"] = bin_rows
    n_flag = sum(1 for r in evidence["spans"] if r["confidence_flags"])
    evidence["confidence_summary"] = {
        "n_spans": len(evidence["spans"]), "n_flagged": n_flag,
        "n_fitted": len(fit_rows),
        "flags": sorted({f for r in evidence["spans"]
                         for f in r["confidence_flags"]}),
        "policy": "flagged spans excluded from the fit and recorded; never force-fit (DR s11.1)",
    }
    if len(fit_rows) < 3:
        evidence["registered_deviations"].append(
            f"only {len(fit_rows)} spans fitted (<3) — check confidence flags")

    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(evidence, fp, indent=1, ensure_ascii=False)
    with open(OUT_CFG, "w", encoding="utf-8") as fp:
        json.dump(config, fp, indent=1, ensure_ascii=False)
    print("wrote", OUT_JSON)
    print("wrote", OUT_CFG)
    print("fitted spans:", len(fit_rows), "| flagged:",
          [r["stim_like"] for r in evidence["spans"] if r["confidence_flags"]])
    for r in bin_rows:
        print("  row", r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
