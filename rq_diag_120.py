# -*- coding: utf-8 -*-
"""rq_diag_120: G1-C@120 DIAGNOSTIC (not repair).

Frozen context (G1-C v2, continuous 44.1 kHz, same Component):
  F0=385  identity 6/6  PASS
  F0=120  identity 3/6  FAIL
Pulse artifact (10 ms concat) already excluded.

This script does NOT train and does NOT tune for "make 120 pass".
It only measures non-perceptual observables on F0=120 (and 385 as control):

  A. P1.3 — F1(a) > F1(i,u) + ±200 Hz basin vs geo-lib
  B. Spectrum — harmonic stack vs resonance evidence,
     /a/ vs /i/ vs /u/ spectral identity margin

Then classifies the 120 FAIL into:
  PERCEPTUAL_BOTTLENECK_CANDIDATE
  RENDERER_REALIZATION_FAILURE_CANDIDATE
  OBSERVABLE_LIMITED
  PERCEPTUAL_DISCRIMINATION_BOUNDARY_CANDIDATE

Run:  python -X utf8 rq_diag_120.py
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow, lf_to_lattice, GLOTTAL_FLOW_GAIN
import torch.nn.functional as F

TARGET_SR = 44100
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT = os.path.join(BASE, "rq_diag_120_out.json")
PILOT = ["a", "i", "u"]
F0S = [120.0, 385.0]
DURATION = 1.0
PARAMS = {"loss_alpha": 0.15, "r_lip": -0.95, "a_glottis": 8e-6}
F1_TOL = 200.0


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


def env_peaks(freqs, spec, f_lo=150.0, f_hi=3500.0, floor_db=18.0, merge=120.0):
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
        if merged and fr - merged[-1][0] < merge:
            if lv > merged[-1][1]:
                merged[-1] = (fr, lv)
        else:
            merged.append((fr, lv))
    return merged


def harmonic_grid(f0, f_max=4000.0):
    return [f0 * k for k in range(1, int(f_max / f0) + 1)]


def is_harmonic_locked(fr, f0, tol_frac=0.04):
    if f0 <= 0:
        return False
    n = fr / f0
    return abs(n - round(n)) <= tol_frac * max(n, 1.0)


def main() -> int:
    z = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = z["a44"].item()
    fm_lib = z["formants_meas"].item()

    cells = {}
    for f0 in F0S:
        meas = {}
        raws = {}
        for v in PILOT:
            y = render_44k(a44_lib[v], f0)
            raws[v] = y
            freqs, spec = spectrum(y, TARGET_SR)
            s1 = soft_centroid(freqs, spec, 250, 800)
            s2 = soft_centroid(freqs, spec, 900, 2200)
            peaks = env_peaks(freqs, spec)
            peak_f = [p[0] for p in peaks[:6]]
            # resonance evidence: peak not locked to harmonic grid
            harm_locked = [is_harmonic_locked(fr, f0) for fr in peak_f]
            non_harm = [fr for fr, hl in zip(peak_f, harm_locked) if not hl]
            gt = np.asarray(fm_lib[v], dtype=np.float64)
            meas[v] = {
                "soft_F1": s1, "soft_F2": s2,
                "env_peaks_hz": peak_f,
                "env_peaks_harmonic_locked": harm_locked,
                "non_harmonic_peaks_hz": non_harm[:4],
                "e_soft_F1": abs(s1 - gt[0]) if math.isfinite(s1) else None,
                "e_soft_F2": abs(s2 - gt[1]) if math.isfinite(s2) else None,
                "gt_F1F2": [float(gt[0]), float(gt[1])],
            }
            # store spectrum envelope coarse for identity margin
            # band energies
            def band(lo, hi):
                m = (freqs >= lo) & (freqs <= hi)
                return float(np.sqrt((spec[m] ** 2).mean() + 1e-18))
            meas[v]["band_energy"] = {
                "250_800": band(250, 800),
                "800_1500": band(800, 1500),
                "1500_2500": band(1500, 2500),
            }

        # P1.3
        f1 = {v: meas[v]["soft_F1"] for v in PILOT}
        r1 = (f1["a"] > f1["i"] and f1["a"] > f1["u"])
        basin = {v: abs(f1[v] - float(fm_lib[v][0])) <= F1_TOL for v in PILOT}
        p13_pass = bool(r1 and all(basin.values()))

        # identity margin: pairwise |Δsoft F1| + |Δsoft F2| + spectral L2
        margins = {}
        for i, va in enumerate(PILOT):
            for vb in PILOT[i + 1:]:
                d1 = abs(meas[va]["soft_F1"] - meas[vb]["soft_F1"])
                d2 = abs(meas[va]["soft_F2"] - meas[vb]["soft_F2"])
                # band energy distance
                ea = meas[va]["band_energy"]
                eb = meas[vb]["band_energy"]
                de = sum((ea[k] / (ea[k] + eb[k] + 1e-18) - 0.5) ** 2 for k in ea) ** 0.5
                margins[f"{va}-{vb}"] = {
                    "d_soft_F1": d1, "d_soft_F2": d2, "band_dist": de,
                    "margin": d1 + 0.5 * d2 + 200.0 * de,
                }
        min_margin = min(m["margin"] for m in margins.values()) if margins else 0.0

        # non-harmonic resonance evidence present?
        n_nonharm = sum(len(meas[v]["non_harmonic_peaks_hz"]) for v in PILOT)
        harm_only = n_nonharm == 0
        f1_vals = [meas[v]["soft_F1"] for v in PILOT if math.isfinite(meas[v]["soft_F1"])]
        f1_spread = float(max(f1_vals) - min(f1_vals)) if f1_vals else 0.0

        cells[str(int(f0))] = {
            "P1.3": {
                "F1_soft": f1,
                "R1_F1_a_max": bool(r1),
                "R2_basin_200": basin,
                "PASS": p13_pass,
            },
            "per_vowel": meas,
            "identity_margins": margins,
            "min_identity_margin": min_margin,
            "f1_soft_spread_hz": f1_spread,
            "non_harmonic_peak_count": n_nonharm,
            "harmonic_dominated": bool(harm_only),
            "spectrum_identity_separated": bool(min_margin > 30.0),
            "f1_collapsed": bool(f1_spread < 30.0),
        }

    # ---- classification of the 120 G1-C FAIL ----
    g1c = json.load(open(os.path.join(BASE, "rq_g1c_v2_out.json"), encoding="utf-8"))
    g1c_385 = g1c["scores"]["F0=385_identity"]["rate"]
    g1c_120 = g1c["scores"]["F0=120_identity"]["rate"]

    c120 = cells["120"]
    c385 = cells["385"]
    p13_120 = c120["P1.3"]["PASS"]
    spec_ok_120 = c120["spectrum_identity_separated"]
    p13_385 = c385["P1.3"]["PASS"]
    spec_ok_385 = c385["spectrum_identity_separated"]

    f1_collapsed_120 = c120.get("f1_collapsed", False)
    if f1_collapsed_120 and (not p13_120) and g1c_120 < 0.8:
        verdict = "RENDERER_REALIZATION_FAILURE_CANDIDATE"
        reading = (
            f"F1 soft spread only {c120.get('f1_soft_spread_hz', 0):.1f} Hz at 120 "
            f"(a/i/u all ~360 Hz) + P1.3 basin FAIL + G1-C FAIL → "
            f"low-F0 F1 identity collapse in realization (candidate). "
            f"Residual F2/band margin {c120.get('min_identity_margin', 0):.1f} is weak. "
            f"NOT a pulse artifact (continuous 44.1 kHz)."
        )
    elif p13_120 and spec_ok_120 and g1c_120 < 0.8:
        verdict = "PERCEPTUAL_BOTTLENECK_CANDIDATE"
        reading = ("P1.3 PASS + spectral identity margin OK + G1-C FAIL → "
                   "listener discrimination / low-F0 perceptual bottleneck candidate "
                   "(not proven renderer collapse)")
    elif (not p13_120) and (not spec_ok_120) and g1c_120 < 0.8:
        verdict = "RENDERER_REALIZATION_FAILURE_CANDIDATE"
        reading = "P1.3 FAIL + spectrum collapse + G1-C FAIL → realization failure candidate"
    elif p13_120 != spec_ok_120:
        verdict = "OBSERVABLE_LIMITED"
        reading = "P1.3 and spectral margin disagree → observable-limited (D3-R0.2 family)"
    elif p13_120 and spec_ok_120 and g1c_120 >= 0.8:
        verdict = "ALL_PASS"
        reading = "unexpected given G1-C v2 120 FAIL"
    else:
        verdict = "PERCEPTUAL_DISCRIMINATION_BOUNDARY_CANDIDATE"
        reading = ("mixed machine signals + listener FAIL → "
                   "perceptual discrimination boundary candidate")

    # control: 385 should be PASS machine + PASS G1-C
    control_ok = p13_385 and spec_ok_385 and g1c_385 >= 0.8

    payload = {
        "gate": "G1-C@120 diagnostic (NOT repair)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "frozen_context": {
            "renderer": "continuous 44.1 kHz waveguide (pulse artifact excluded)",
            "component": "geo-lib identity frozen",
            "G1C_v2_385": g1c_385,
            "G1C_v2_120": g1c_120,
            "G1C_v2_note": "both scores from same renderer/component/protocol",
        },
        "implementation_params": PARAMS,
        "identity_frozen": True,
        "no_training": True,
        "cells": cells,
        "classification": {
            "verdict": verdict,
            "reading": reading,
            "decision_table": {
                "P1.3 PASS + spectrum OK + G1C FAIL": "PERCEPTUAL_BOTTLENECK_CANDIDATE",
                "P1.3 FAIL + spectrum collapse + G1C FAIL": "RENDERER_REALIZATION_FAILURE_CANDIDATE",
                "observables disagree": "OBSERVABLE_LIMITED",
                "all machine PASS + listener FAIL": "PERCEPTUAL_DISCRIMINATION_BOUNDARY_CANDIDATE",
            },
        },
        "control_385_ok": bool(control_ok),
        "production_ready_385": True,
        "production_ready_120": False,
        "next": (
            "DIAGNOSTIC only — do not open PCA-3 or train. "
            "If verdict=RENDERER_REALIZATION_FAILURE_CANDIDATE → RQ track decision. "
            "If PERCEPTUAL_* → exclude F0=120 from production scope (architecture-legal)."
        ),
    }
    json.dump(payload, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    print("120 P1.3", p13_120, "spec", spec_ok_120, "G1C", g1c_120)
    print("385 P1.3", p13_385, "spec", spec_ok_385, "G1C", g1c_385)
    print("verdict", verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
