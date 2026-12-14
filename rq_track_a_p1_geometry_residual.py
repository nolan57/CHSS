# -*- coding: utf-8 -*-
"""rq_track_a_p1_geometry_residual: how much of mid-vowel F1 can geometry recover?

P1 from Technical_Plan_for_F0_Coverage_80_to_700_Hz.md §9:
  investigate 118 → 84 Hz (GT vs FD transfer) — algorithmic, not the
  fundamental fix. Fundamental fix is dual-domain identity (P0, done).

This probe:
  1. measures FD-transfer F1/F2 error vs geo-lib formants_meas (frozen)
  2. runs a BOUNDED local search over a44 (log-area deltas) to minimize
     formant error through the independent FD solver
  3. reports max recoverable mid-vowel F1 spread
  4. does NOT overwrite geo-lib a44 or formants_meas

Writes rq_track_a_p1_geometry_residual_out.json

Run:  python -X utf8 rq_track_a_p1_geometry_residual.py
"""
from __future__ import annotations
from pathlib import Path

import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from acoustic_state import acoustic_state_from_geometry
from tract.ref_fd_solver import reference_tract_transfer

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT = os.path.join(BASE, "rq_track_a_p1_geometry_residual_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
MID = ["i", "u", "e", "o"]
F1_TOL = 200.0


def fd_formants(a44, n=3, res=8.0):
    a = np.clip(np.asarray(a44, dtype=np.float64), 0.3e-4, None)
    f = np.arange(80.0, 3500.0, res)
    H = reference_tract_transfer(a, f)
    db = 20.0 * np.log10(np.abs(H) + 1e-12)
    peaks = []
    for i in range(1, len(f) - 1):
        if db[i] > db[i - 1] and db[i] >= db[i + 1]:
            peaks.append((float(f[i]), float(db[i])))
    peaks.sort(key=lambda p: p[0])
    out = [p[0] for p in peaks[:n]]
    while len(out) < n:
        out.append(float("nan"))
    return out


def formant_err(a44, gt):
    fd = fd_formants(a44)
    e1 = abs(fd[0] - gt[0]) if math.isfinite(fd[0]) else 500.0
    e2 = abs(fd[1] - gt[1]) if len(fd) > 1 and math.isfinite(fd[1]) else 800.0
    return e1 + 1.5 * e2, e1, e2, fd


def refine_a44(a44_0, gt, iters=12, step0=0.05, seed=0):
    """Bounded log-area local search (diagnostic only). Coarse FD grid."""
    a = np.clip(np.asarray(a44_0, dtype=np.float64).copy(), 0.3e-4, None)
    # touch every 2nd node to keep the search tractable
    nodes = list(range(0, a.size, 2))
    base, e1, e2, fd = formant_err(a, gt)
    best_a, best = a.copy(), base
    step = step0
    for _ in range(iters):
        improved = False
        for k in nodes:
            for sgn in (+1.0, -1.0):
                trial = best_a.copy()
                trial[k] = max(trial[k] * math.exp(sgn * step), 0.3e-4)
                val, _, _, _ = formant_err(trial, gt)
                if val < best - 1e-6:
                    best, best_a = val, trial
                    improved = True
        if not improved:
            step *= 0.5
            if step < 5e-3:
                break
    val, e1, e2, fd = formant_err(best_a, gt)
    return best_a, {"err": val, "e1": e1, "e2": e2, "fd": fd}


def main() -> int:
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    fm_lib = lib["formants_meas"].item()

    baseline = {}
    refined = {}
    for v in VOWELS:
        a0 = np.asarray(a44_lib[v], dtype=np.float64)
        gt = np.asarray(fm_lib[v], dtype=np.float64)
        st0 = acoustic_state_from_geometry(v, a0)
        _, e1, e2, fd = formant_err(a0, gt)
        baseline[v] = {
            "gt_F1F2": [float(gt[0]), float(gt[1])],
            "fd_F1F2": [fd[0], fd[1]],
            "e1": e1, "e2": e2,
            "AcousticState_F1F2": [st0.formant.f1_hz, st0.formant.f2_hz],
        }
        a1, info = refine_a44(a0, gt)
        st1 = acoustic_state_from_geometry(v, a1)
        refined[v] = {
            "fd_F1F2": info["fd"],
            "e1": info["e1"], "e2": info["e2"],
            "AcousticState_F1F2": [st1.formant.f1_hz, st1.formant.f2_hz],
            "area_rel_L2": float(np.linalg.norm(a1 - a0) / (np.linalg.norm(a0) + 1e-12)),
            "geometry_sha16": st1.geometry_sha16,
        }

    def mid_spread(d):
        vals = [d[v]["fd_F1F2"][0] for v in MID]
        return float(max(vals) - min(vals))

    gt_mid = [float(fm_lib[v][0]) for v in MID]
    payload = {
        "gate": "P1 geometry residual probe (mid-vowel F1 118→84)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "identity_frozen": True,
        "overwrites_geo_lib": False,
        "note": (
            "Diagnostic only. formants_meas remain identity authority. "
            "Any production a44 replacement requires a decision record."
        ),
        "baseline": baseline,
        "refined_local_search": refined,
        "midvowel_F1_spread_hz": {
            "gt": float(max(gt_mid) - min(gt_mid)),
            "fd_baseline": mid_spread(baseline),
            "fd_refined": mid_spread(refined),
        },
        "mean_abs_e1": {
            "baseline": float(np.mean([baseline[v]["e1"] for v in VOWELS])),
            "refined": float(np.mean([refined[v]["e1"] for v in VOWELS])),
        },
        "recovered": {
            "spread_hz": float(mid_spread(refined) - mid_spread(baseline)),
            "enough_for_F0_120_harmonic": (
                mid_spread(refined) >= 120.0
            ),
            "reading": (
                "Even a perfect inversion cannot make mid-vowel F1 gaps "
                "visible as separate harmonic peaks when spread < F0. "
                "P1 improves Domain-A identity; Domain-B perception at "
                "low F0 still needs multi-cue (F2/tilt) or high-F0 carriers."
            ),
        },
        "next": (
            "If recovered spread is material, open a decision record to "
            "retarget a44 (formants_meas unchanged). Else keep dual-domain "
            "identity + multi-cue realization; do not retune instruments."
        ),
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("mid spread GT", payload["midvowel_F1_spread_hz"]["gt"],
          "FD", payload["midvowel_F1_spread_hz"]["fd_baseline"],
          "-> refined", payload["midvowel_F1_spread_hz"]["fd_refined"])
    print("mean e1", payload["mean_abs_e1"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
