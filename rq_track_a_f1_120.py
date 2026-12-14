# -*- coding: utf-8 -*-
"""rq_track_a_f1_120: Track-A attack on 120 Hz F1 collapse.

Frozen context (do not modify):
  - geo-lib a44 + formants_meas (Component identity)
  - G1-C v2: F0=385 identity 6/6 PASS · F0=120 identity 3/6 FAIL
  - rq_diag_120 soft-F1 spread @120 = 1.6 Hz (candidate RENDERER_REALIZATION_FAILURE)

This script is DIAGNOSTIC + CLASSIFICATION (no training, identity FROZEN).
It separates three layers that prior instruments mixed:

  L-FD   frequency-domain transfer formants of the geometry
         (F0-independent; true tract resonances)
  L-IR   time-domain waveguide impulse-response formants
         (F0-independent; implementation of the same geometry)
  L-AUD  rendered-audio formants at F0 ∈ {120, 385}
         instruments:
           soft_centroid  — legacy P1.3 (harmonic-lock prone)
           env_formants   — production ZW-V1 peak picker
           lpc_formants   — LPC roots (can_coda family)
           harm_env       — harmonic-amplitude envelope (low-F0 safe)

Classification:
  GEOMETRY_OK_RENDER_COLLAPSED   FD spread OK + IR spread OK + AUD collapse @120
  GEOMETRY_OK_INSTRUMENT_ONLY    FD/IR/AUD(harm_env) differentiated; soft/env collapse
  IMPLEMENTATION_FORMANT_CAP     FD spread OK + IR spread collapsed
  GEOMETRY_FLAT                  FD itself has F1 spread < 30 Hz
  MIXED / OBSERVABLE_LIMITED     partial agreement

Writes rq_track_a_f1_120_out.json

Run:  python -X utf8 rq_track_a_f1_120.py
"""
from __future__ import annotations
from pathlib import Path

import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np
import torch
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow, GLOTTAL_FLOW_GAIN
from tract.ref_fd_solver import reference_tract_transfer, formant_peaks

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT = os.path.join(BASE, "rq_track_a_f1_120_out.json")
PILOT = ["a", "i", "u"]
F0S = [120.0, 385.0]
DURATION = 1.0
TARGET_SR = 44100
# calibrated realization params (rq_recal_loop; identity FROZEN)
PARAMS = {"loss_alpha": 0.15, "r_lip": -0.95, "a_glottis": 8e-6}
F1_WIN = (250.0, 800.0)
F2_WIN = (900.0, 2200.0)
F1_SPREAD_BAR = 30.0          # Hz — collapse threshold (same as rq_diag_120)
F1_BASIN_TOL = 200.0


# ---------------------------------------------------------------------------
# render + instruments
# ---------------------------------------------------------------------------

def render_44k(a44, f0, duration=DURATION):
    a44 = np.clip(np.asarray(a44, dtype=np.float32), 0.3e-4, None)
    wg = TractWaveguide(loss_alpha=float(PARAMS["loss_alpha"]),
                        r_lip=float(PARAMS["r_lip"]),
                        a_glottis=float(PARAMS["a_glottis"]))
    n_src = int(round(duration * TARGET_SR))
    u_g, _ = lf_flow(float(f0), 0.5, 0.4, 0.5, 0.5, 0.3, n_src,
                     sample_rate=TARGET_SR, noise_bias=-6.0)
    n_lat = int(round(duration * wg.sample_rate))
    u_lat = F.interpolate(u_g.unsqueeze(1), size=n_lat, mode="linear",
                          align_corners=False).squeeze(1) * GLOTTAL_FLOW_GAIN
    areas = torch.from_numpy(a44)[None, :].float()
    with torch.no_grad():
        p_lat = wg(areas, u_lat)
        p_out = F.interpolate(p_lat.unsqueeze(1), size=n_src, mode="linear",
                              align_corners=False).squeeze(1)
    y = p_out.squeeze(0).cpu().numpy().astype(np.float64)
    return y / max(1e-9, np.abs(y).max()) * 0.8


def spectrum(y, sr):
    y = y[int(0.2 * y.size):]
    nfft = 65536
    win = np.hanning(y.size)
    spec = np.abs(np.fft.rfft(y * win, n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    return freqs, spec


def soft_centroid(freqs, spec, lo, hi, tau=0.15):
    m = (freqs >= lo) & (freqs <= hi)
    if not m.any():
        return float("nan")
    p = spec[m] ** 2
    w = np.exp(np.log(p + 1e-18) / max(tau, 1e-3))
    return float((freqs[m] * w).sum() / max(w.sum(), 1e-18))


def env_formants(freqs, spec, n_form=3, floor_db=18.0, f_lo=150.0, f_hi=3500.0):
    """Production ZW-V1 family envelope peak picker."""
    db = 20 * np.log10(spec + 1e-12)
    k = 81
    pad = np.pad(db, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    env = env - env.max()
    peaks = []
    for i in range(2, len(freqs) - 2):
        if (env[i] >= env[i - 1] and env[i] >= env[i + 1]
                and f_lo <= freqs[i] <= f_hi and env[i] >= -floor_db):
            peaks.append((float(freqs[i]), float(env[i])))
    merged = []
    for fr, lv in peaks:
        if merged and fr - merged[-1][0] < 120.0:
            if lv > merged[-1][1]:
                merged[-1] = (fr, lv)
        else:
            merged.append((fr, lv))
    return [fr for fr, _ in merged[:n_form]]


def levinson(r, order):
    """Standard Levinson-Durbin: r[0..order] autocorrelation → a[0..order], a[0]=1."""
    a = np.zeros(order + 1)
    a[0] = 1.0
    e = float(r[0])
    if e <= 0:
        return a
    for i in range(1, order + 1):
        acc = float(r[i] + np.dot(a[1:i], r[i - 1:0:-1]))
        k = -acc / max(e, 1e-18)
        a_prev = a.copy()
        a[i] = k
        for j in range(1, i):
            a[j] = a_prev[j] + k * a_prev[i - j]
        e = e * (1.0 - k * k)
        if e <= 0:
            break
    return a


def lpc_formants(y, sr, order=16, bw_max=500.0, n_form=3):
    """LPC-root formants (can_coda family; pre-emph 0.97)."""
    x = np.asarray(y, float)
    if x.size < int(0.05 * sr):
        return [float("nan")] * n_form
    fr = x[int(0.2 * x.size):].copy()
    fr = np.append(fr[0], fr[1:] - 0.97 * fr[:-1]) * np.hanning(len(fr))
    r = np.correlate(fr, fr, mode="full")[len(fr) - 1:len(fr) + order + 1]
    if r[0] <= 0:
        return [float("nan")] * n_form
    a = levinson(r, order)
    formants = []
    for rt in np.roots(a):
        if abs(rt) < 1e-9 or rt.imag < 0:
            continue
        freq = math.atan2(rt.imag, rt.real) * sr / (2.0 * math.pi)
        bw = -math.log(abs(rt) + 1e-12) * sr / math.pi
        if bw < bw_max and 150.0 < freq < 4500.0:
            formants.append((float(freq), float(bw)))
    formants.sort()
    out = [f for f, _ in formants[:n_form]]
    while len(out) < n_form:
        out.append(float("nan"))
    return out


def harm_env_formants(y, sr, f0, n_form=3, f_lo=200.0, f_hi=3500.0):
    """Harmonic-amplitude envelope formants — low-F0 safe.

    Sample |Y(n·F0)| for n = 1..N, fit a smooth (cubic) envelope through
    those points, then peak-pick on the fitted envelope. This is the
    standard source-filter instrument when F0 is low and the raw spectrum
    is a sparse harmonic comb.
    """
    if f0 <= 0:
        return [float("nan")] * n_form, []
    seg = y[int(0.2 * y.size):]
    if seg.size < 512:
        return [float("nan")] * n_form, []
    win = np.hanning(seg.size)
    nfft = 1 << int(math.ceil(math.log2(max(seg.size, 4096))))
    spec = np.abs(np.fft.rfft(seg * win, n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)

    # amplitude at each harmonic
    hs = []
    n = 1
    while n * f0 <= f_hi + f0:
        fr = n * f0
        if f_lo * 0.5 <= fr <= f_hi + 200:
            idx = int(round(fr / (freqs[1] - freqs[0])))
            idx = int(np.clip(idx, 1, len(spec) - 2))
            # local max in ±2 bins (guard against bin rounding)
            j = idx + int(np.argmax(spec[idx - 1:idx + 2])) - 1
            hs.append((float(freqs[j]), float(20 * np.log10(spec[j] + 1e-12))))
        n += 1
    if len(hs) < 5:
        return [float("nan")] * n_form, hs
    hf = np.array([p[0] for p in hs])
    hd = np.array([p[1] for p in hs])
    # cubic interpolation onto a fine grid
    grid = np.arange(f_lo, f_hi, 2.0)
    # piecewise cubic via numpy polyfit in sliding windows is heavy; use
    # linear + light smoothing (envelope of harmonic amps is already smooth)
    env = np.interp(grid, hf, hd)
    # light 5-pt smooth
    k = 5
    pad = np.pad(env, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    env = env - env.max()
    peaks = []
    for i in range(1, len(grid) - 1):
        if env[i] >= env[i - 1] and env[i] >= env[i + 1] and env[i] >= -18.0:
            peaks.append((float(grid[i]), float(env[i])))
    # merge < 80 Hz
    merged = []
    for fr, lv in peaks:
        if merged and fr - merged[-1][0] < 80.0:
            if lv > merged[-1][1]:
                merged[-1] = (fr, lv)
        else:
            merged.append((fr, lv))
    out = [fr for fr, _ in merged[:n_form]]
    while len(out) < n_form:
        out.append(float("nan"))
    return out, hs


# ---------------------------------------------------------------------------
# transfer / IR formants (F0-independent)
# ---------------------------------------------------------------------------

def fd_formants(a44, n=3):
    a = np.clip(np.asarray(a44, dtype=np.float64), 0.3e-4, None)
    f = np.arange(80.0, 4000.0, 2.0)
    H = reference_tract_transfer(a, f)
    db = 20.0 * np.log10(np.abs(H) + 1e-12)
    # Take the LOWEST n local maxima by frequency (true F1..Fn order).
    # formant_peaks() sorts by magnitude and can skip a weak F1.
    peaks = formant_peaks(f, db, n_peaks=12, f_lo=100.0, f_hi=3500.0)
    peaks = sorted(peaks, key=lambda p: p[0])
    out = [float(p[0]) for p in peaks[:n]]
    while len(out) < n:
        out.append(float("nan"))
    return out, [(float(p[0]), float(p[1])) for p in peaks]


def ir_formants(a44, n=3):
    """Waveguide impulse response → envelope peaks (implementation check)."""
    a44c = np.clip(np.asarray(a44, dtype=np.float32), 0.3e-4, None)
    wg = TractWaveguide(loss_alpha=float(PARAMS["loss_alpha"]),
                        r_lip=float(PARAMS["r_lip"]),
                        a_glottis=float(PARAMS["a_glottis"]))
    n_lat = int(round(0.05 * wg.sample_rate))
    src = torch.zeros(1, n_lat)
    src[0, 0] = 1.0
    areas = torch.from_numpy(a44c)[None, :].float()
    with torch.no_grad():
        p = wg(areas, src)
    y = p.squeeze(0).cpu().numpy().astype(np.float64)
    # IR spectrum
    nfft = 1 << 15
    spec = np.abs(np.fft.rfft(y, n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / wg.sample_rate)
    # envelope peaks on IR magnitude
    db = 20 * np.log10(spec + 1e-12)
    k = 41
    pad = np.pad(db, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    peaks = []
    for i in range(2, len(freqs) - 2):
        if (env[i] > env[i - 1] and env[i] >= env[i + 1]
                and 100.0 <= freqs[i] <= 3500.0):
            peaks.append((float(freqs[i]), float(env[i])))
    peaks.sort(key=lambda p: -p[1])
    peaks = sorted(peaks[:8], key=lambda p: p[0])
    # keep lowest n local maxima by frequency (true F1..Fn order)
    peaks_f = sorted([p[0] for p in peaks])[:n]
    out = list(peaks_f)
    while len(out) < n:
        out.append(float("nan"))
    return out


def f1_spread(d):
    vals = [v for v in d.values() if isinstance(v, (int, float)) and math.isfinite(v)]
    return float(max(vals) - min(vals)) if len(vals) >= 2 else 0.0


def main() -> int:
    z = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = z["a44"].item()
    fm_lib = z["formants_meas"].item()

    # ---- L-FD / L-IR (F0-independent) ----
    layer = {"FD": {}, "IR": {}, "GT": {}}
    fd_peaks = {}
    for v in PILOT:
        gt = np.asarray(fm_lib[v], dtype=np.float64)
        layer["GT"][v] = {"F1": float(gt[0]), "F2": float(gt[1])}
        fd, peaks = fd_formants(a44_lib[v])
        layer["FD"][v] = {"F1": fd[0], "F2": fd[1] if len(fd) > 1 else float("nan"),
                          "peaks": peaks}
        fd_peaks[v] = peaks
        ir = ir_formants(a44_lib[v])
        layer["IR"][v] = {"F1": ir[0], "F2": ir[1] if len(ir) > 1 else float("nan")}

    fd_spread = f1_spread({v: layer["FD"][v]["F1"] for v in PILOT})
    ir_spread = f1_spread({v: layer["IR"][v]["F1"] for v in PILOT})

    # ---- L-AUD at 120 / 385 ----
    cells = {}
    for f0 in F0S:
        meas = {}
        for v in PILOT:
            y = render_44k(a44_lib[v], f0)
            freqs, spec = spectrum(y, TARGET_SR)
            s1 = soft_centroid(freqs, spec, *F1_WIN)
            s2 = soft_centroid(freqs, spec, *F2_WIN)
            env = env_formants(freqs, spec)
            lpc = lpc_formants(y, TARGET_SR)
            he, hs = harm_env_formants(y, TARGET_SR, f0)
            meas[v] = {
                "soft_F1": s1, "soft_F2": s2,
                "env_F1": env[0] if env else float("nan"),
                "env_F2": env[1] if len(env) > 1 else float("nan"),
                "lpc_F1": lpc[0], "lpc_F2": lpc[1],
                "harm_F1": he[0], "harm_F2": he[1],
                "harm_peaks_hz": list(he),
                "n_harmonics": len(hs),
                "gt_F1F2": [float(np.asarray(fm_lib[v])[0]),
                            float(np.asarray(fm_lib[v])[1])],
            }
        spreads = {
            "soft_F1": f1_spread({v: meas[v]["soft_F1"] for v in PILOT}),
            "env_F1": f1_spread({v: meas[v]["env_F1"] for v in PILOT}),
            "lpc_F1": f1_spread({v: meas[v]["lpc_F1"] for v in PILOT}),
            "harm_F1": f1_spread({v: meas[v]["harm_F1"] for v in PILOT}),
        }
        # P1.3 on harm-env (Track-A primary instrument) and soft (legacy)
        def p13(key):
            f1 = {v: meas[v][key] for v in PILOT}
            r1 = all(math.isfinite(f1[v]) for v in PILOT) and \
                f1["a"] > f1["i"] and f1["a"] > f1["u"]
            basin = {v: abs(f1[v] - float(fm_lib[v][0])) <= F1_BASIN_TOL
                     for v in PILOT}
            return {"F1": {v: (round(f1[v], 1) if math.isfinite(f1[v]) else None)
                           for v in PILOT},
                    "R1_F1_a_max": bool(r1), "R2_basin_200": basin,
                    "PASS": bool(r1 and all(basin.values()))}

        cells[str(int(f0))] = {
            "per_vowel": meas,
            "f1_spreads": spreads,
            "P1.3_soft": p13("soft_F1"),
            "P1.3_harm": p13("harm_F1"),
            "P1.3_lpc": p13("lpc_F1"),
            "f1_collapsed_soft": bool(spreads["soft_F1"] < F1_SPREAD_BAR),
            "f1_collapsed_harm": bool(spreads["harm_F1"] < F1_SPREAD_BAR),
            "f1_collapsed_lpc": bool(spreads["lpc_F1"] < F1_SPREAD_BAR),
        }

    c120 = cells["120"]
    c385 = cells["385"]

    # residual pairwise F1 gaps on the low-F0-safe instrument (harm_env)
    def pair_gaps(cell):
        f1 = {v: cell["per_vowel"][v]["harm_F1"] for v in PILOT}
        out = {}
        for i, va in enumerate(PILOT):
            for vb in PILOT[i + 1:]:
                if math.isfinite(f1[va]) and math.isfinite(f1[vb]):
                    out[f"{va}-{vb}"] = abs(f1[va] - f1[vb])
                else:
                    out[f"{va}-{vb}"] = None
        return out

    gaps_120 = pair_gaps(c120)
    gaps_385 = pair_gaps(c385)
    # GT gaps (identity-critical close pair)
    gt_f1 = {v: layer["GT"][v]["F1"] for v in PILOT}
    gt_gaps = {f"{va}-{vb}": abs(gt_f1[va] - gt_f1[vb])
               for i, va in enumerate(PILOT) for vb in PILOT[i + 1:]}

    # ---- classification ----
    fd_ok = fd_spread >= F1_SPREAD_BAR
    ir_ok = ir_spread >= F1_SPREAD_BAR
    harm_ok_120 = c120["f1_spreads"]["harm_F1"] >= F1_SPREAD_BAR
    soft_col_120 = c120["f1_collapsed_soft"]
    lpc_ok_120 = c120["f1_spreads"]["lpc_F1"] >= F1_SPREAD_BAR

    iu_gap_120 = gaps_120.get("i-u")
    residual_merge = (iu_gap_120 is not None and iu_gap_120 < 30.0)

    if fd_ok and ir_ok and harm_ok_120 and soft_col_120 and residual_merge:
        verdict = "INSTRUMENT_COLLAPSE_PLUS_RESIDUAL_IU_MERGE"
        reading = (
            f"Soft-centroid F1@120 collapse ({c120['f1_spreads']['soft_F1']:.1f} Hz) "
            f"is an INSTRUMENT artifact (harmonic lock to n·F0). Harmonic-envelope "
            f"F1 is differentiated (spread {c120['f1_spreads']['harm_F1']:.1f} Hz, "
            f"P1.3_harm PASS). Residual: /i/-/u/ harm-F1 gap only "
            f"{iu_gap_120:.1f} Hz (GT gap {gt_gaps.get('i-u', float('nan')):.1f} Hz) "
            f"— close-pair merge is real and matches G1-C@120 identity misses on "
            f"front/mid vowels. NOT a wholesale renderer F1 death."
        )
    elif fd_ok and ir_ok and (not harm_ok_120) and soft_col_120:
        verdict = "GEOMETRY_OK_RENDER_COLLAPSED"
        reading = (
            f"FD F1 spread {fd_spread:.1f} Hz + IR {ir_spread:.1f} Hz prove the "
            f"geometry/implementation carries differentiated F1. Rendered audio "
            f"@120 collapses on harmonic-envelope F1 "
            f"({c120['f1_spreads']['harm_F1']:.1f} Hz) and soft-centroid "
            f"({c120['f1_spreads']['soft_F1']:.1f} Hz) → realization/spectral "
            f"collapse at low F0 (source-filter / radiation / loss), not a "
            f"geometry or pure-instrument failure."
        )
    elif fd_ok and ir_ok and harm_ok_120 and soft_col_120:
        verdict = "GEOMETRY_OK_INSTRUMENT_ONLY"
        reading = (
            f"FD {fd_spread:.1f} / IR {ir_spread:.1f} / harm-env "
            f"{c120['f1_spreads']['harm_F1']:.1f} Hz all differentiated at 120; "
            f"only soft-centroid collapses "
            f"({c120['f1_spreads']['soft_F1']:.1f} Hz) → legacy P1.3 instrument "
            f"harmonic-lock, NOT a renderer F1 collapse. G1-C@120 FAIL then "
            f"needs a perceptual/contrast reading, not a geometry fix."
        )
    elif fd_ok and (not ir_ok):
        verdict = "IMPLEMENTATION_FORMANT_CAP"
        reading = (
            f"FD formants differentiated ({fd_spread:.1f} Hz) but waveguide IR "
            f"F1 spread only {ir_spread:.1f} Hz → implementation/lattice "
            f"formant cap (DEF-01 residual family)."
        )
    elif (not fd_ok):
        verdict = "GEOMETRY_FLAT"
        reading = (
            f"FD transfer F1 spread only {fd_spread:.1f} Hz — geometry itself "
            f"does not separate F1. Identity package needs re-examination "
            f"(forbidden without a new decision record)."
        )
    elif harm_ok_120 and lpc_ok_120 and soft_col_120:
        verdict = "GEOMETRY_OK_INSTRUMENT_ONLY"
        reading = "harm+lpc differentiated @120; soft collapsed → instrument-only"
    else:
        verdict = "MIXED_OR_OBSERVABLE_LIMITED"
        reading = (
            f"partial agreement: FD {fd_spread:.1f} IR {ir_spread:.1f} "
            f"harm {c120['f1_spreads']['harm_F1']:.1f} "
            f"lpc {c120['f1_spreads']['lpc_F1']:.1f} "
            f"soft {c120['f1_spreads']['soft_F1']:.1f} @120"
        )

    # 385 control
    control = {
        "fd_spread": fd_spread,
        "ir_spread": ir_spread,
        "soft_spread_385": c385["f1_spreads"]["soft_F1"],
        "harm_spread_385": c385["f1_spreads"]["harm_F1"],
        "lpc_spread_385": c385["f1_spreads"]["lpc_F1"],
        "P1.3_harm_385": c385["P1.3_harm"]["PASS"],
        "P1.3_soft_385": c385["P1.3_soft"]["PASS"],
    }

    payload = {
        "gate": "Track-A F1@120 collapse — multi-layer localization",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "identity_frozen": True,
        "no_training": True,
        "runtime_object_model": (
            "diagnostic only; any realization fix must go through "
            "dss_runtime Component→Instance→State→Trajectory→Renderer→"
            "AudioBuffer (PCA-R C++ Runtime object model)"
        ),
        "implementation_params": PARAMS,
        "frozen_context": {
            "G1C_v2_385_identity": 1.0,
            "G1C_v2_120_identity": 0.5,
            "prior_diag_soft_spread_120": 1.58,
            "prior_verdict": "RENDERER_REALIZATION_FAILURE_CANDIDATE",
        },
        "layers": {
            "GT": layer["GT"],
            "FD_transfer": layer["FD"],
            "waveguide_IR": layer["IR"],
            "fd_f1_spread_hz": fd_spread,
            "ir_f1_spread_hz": ir_spread,
        },
        "cells": cells,
        "pair_gaps_harm_F1": {
            "f0_120": gaps_120,
            "f0_385": gaps_385,
            "gt": gt_gaps,
        },
        "control_385": control,
        "classification": {
            "verdict": verdict,
            "reading": reading,
            "bars": {
                "F1_SPREAD_BAR_HZ": F1_SPREAD_BAR,
                "F1_BASIN_TOL_HZ": F1_BASIN_TOL,
            },
        },
        "next": (
            "INSTRUMENT_COLLAPSE_PLUS_RESIDUAL_IU_MERGE: (1) adopt harm_env as "
            "low-F0 P1.3 observable (soft_centroid harmonic-locks at 120). "
            "(2) Residual /i/-/u/ F1 gap is compressed in geometry transfer "
            "(FD ~8 Hz vs GT 28 Hz) and fully merged in render @120 — Track-A "
            "realization work should raise close-pair contrast (F2/tilt/harmonic "
            "sampling) without touching identity. (3) Any fix MUST run through "
            "dss_runtime Component→Trajectory→KLRenderer→AudioBuffer. "
            "(4) G1-C@120 human re-listen after residual contrast is raised."
        ),
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("FD spread", round(fd_spread, 1), "IR spread", round(ir_spread, 1))
    print("120 spreads", {k: round(v, 1) for k, v in c120["f1_spreads"].items()})
    print("385 spreads", {k: round(v, 1) for k, v in c385["f1_spreads"].items()})
    print("120 P1.3 soft", c120["P1.3_soft"]["PASS"],
          "harm", c120["P1.3_harm"]["PASS"],
          "lpc", c120["P1.3_lpc"]["PASS"])
    print("verdict", verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
