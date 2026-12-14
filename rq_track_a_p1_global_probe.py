# -*- coding: utf-8 -*-
"""rq_track_a_p1_global_probe: P1 decision dataset — best-achievable mid-vowel F1.

Third-party review §10–12: local a44 polish (0 Hz) ≠ global inversion potential.
This is a SMALL global-recovery probe (not a full 19→44 re-invert / no DR):

  Parameterization (low-D, physiological):
      log-area = base_a44 + c0·scale + c1·pharynx_bump + c2·front_dip
  Search: multi-start coordinate descent on (c0,c1,c2) per vowel
  Objective: e1 + 1.5·e2 vs formants_meas (FD transfer)
  Report: best F1/F2/F3, spread, collateral (F2/F3 err, area rel-L2, smoothness)

Answers review Q1/Q2/Q3:
  Q1 84 → best-case ?
  Q2 does F1 recovery damage F2/F3/geometry?
  Q3 is compression global (5/5) or local?

Writes rq_track_a_p1_global_probe_out.json

Run:  python -X utf8 rq_track_a_p1_global_probe.py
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
OUT = os.path.join(BASE, "rq_track_a_p1_global_probe_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
MID = ["i", "u", "e", "o"]


def fd_formants(a44, n=3):
    a = np.clip(np.asarray(a44, dtype=np.float64), 0.3e-4, None)
    f = np.arange(80.0, 3200.0, 8.0)
    H = reference_tract_transfer(a, f)
    db = 20.0 * np.log10(np.abs(H) + 1e-12)
    peaks = []
    for i in range(1, len(f) - 1):
        if db[i] > db[i - 1] and db[i] >= db[i + 1]:
            peaks.append(float(f[i]))
    out = peaks[:n]
    while len(out) < n:
        out.append(float("nan"))
    return out


def basis(n=44):
    x = np.linspace(0.0, 1.0, n)
    scale = np.ones(n)
    pharynx = np.exp(-0.5 * ((x - 0.15) / 0.12) ** 2)   # glottis-side
    front = np.exp(-0.5 * ((x - 0.75) / 0.12) ** 2)     # lip-side
    return scale, pharynx, front


def apply_c(a0, c):
    s, ph, fr = basis(a0.size)
    log_a = np.log(a0) + c[0] * (s - 1.0) + c[1] * ph + c[2] * fr
    return np.clip(np.exp(log_a), 0.3e-4, 12e-4)


def obj(a, gt):
    fd = fd_formants(a)
    e1 = abs(fd[0] - gt[0]) if math.isfinite(fd[0]) else 500.0
    e2 = abs(fd[1] - gt[1]) if math.isfinite(fd[1]) else 800.0
    return e1 + 1.5 * e2, e1, e2, fd


def smoothness(a):
    return float(np.mean(np.diff(np.log(a)) ** 2))


def main() -> int:
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    fm_lib = lib["formants_meas"].item()

    rows = {}
    for v in VOWELS:
        a0 = np.asarray(a44_lib[v], dtype=np.float64)
        gt = np.asarray(fm_lib[v], dtype=np.float64)
        base, e1b, e2b, fdb = obj(a0, gt)
        best_c = np.zeros(3)
        best = (base, e1b, e2b, fdb, a0.copy())
        # multi-start coordinate descent
        starts = [np.zeros(3), np.array([0.05, 0.05, -0.05]),
                  np.array([-0.05, -0.05, 0.05]), np.array([0.1, 0.0, 0.0])]
        for c0 in starts:
            c = c0.copy()
            step = 0.08
            for _ in range(25):
                improved = False
                for k in range(3):
                    for sgn in (+1.0, -1.0):
                        ct = c.copy()
                        ct[k] += sgn * step
                        at = apply_c(a0, ct)
                        val, e1, e2, fd = obj(at, gt)
                        if val < best[0] - 1e-6:
                            best = (val, e1, e2, fd, at.copy())
                            c = ct
                            improved = True
                if not improved:
                    step *= 0.5
                    if step < 1e-3:
                        break
        val, e1, e2, fd, a1 = best
        st0 = acoustic_state_from_geometry(v, a0)
        st1 = acoustic_state_from_geometry(v, a1)
        rows[v] = {
            "gt_F1F2": [float(gt[0]), float(gt[1])],
            "baseline_fd": fdb,
            "baseline_e1_e2": [e1b, e2b],
            "best_fd": fd,
            "best_e1_e2": [e1, e2],
            "best_AcousticState_F1F2": [st1.formant.f1_hz, st1.formant.f2_hz],
            "d_F1_hz": float(fd[0] - fdb[0]) if math.isfinite(fd[0]) else None,
            "d_F2_hz": float(fd[1] - fdb[1]) if math.isfinite(fd[1]) else None,
            "area_rel_L2": float(np.linalg.norm(a1 - a0) / (np.linalg.norm(a0) + 1e-12)),
            "smoothness_base": smoothness(a0),
            "smoothness_best": smoothness(a1),
            "min_area": float(a1.min()),
            "max_area": float(a1.max()),
        }

    def spread(which):
        vals = [rows[v][which][0] for v in MID]
        return float(max(vals) - min(vals))

    gt_spread = float(max(float(fm_lib[v][0]) for v in MID)
                      - min(float(fm_lib[v][0]) for v in MID))
    fd_base = spread("baseline_fd")
    fd_best = spread("best_fd")
    # collateral: mean |e2| change
    e2_base = float(np.mean([rows[v]["baseline_e1_e2"][1] for v in VOWELS]))
    e2_best = float(np.mean([rows[v]["best_e1_e2"][1] for v in VOWELS]))

    # per-vowel compression pattern (review Q3)
    local = {}
    for v in VOWELS:
        local[v] = {
            "e1_base": rows[v]["baseline_e1_e2"][0],
            "e1_best": rows[v]["best_e1_e2"][0],
            "recovered_e1": float(rows[v]["baseline_e1_e2"][0] - rows[v]["best_e1_e2"][0]),
        }
    n_recovered = sum(1 for v in VOWELS if local[v]["recovered_e1"] > 5.0)

    payload = {
        "gate": "P1 global-recovery probe (decision dataset, not full re-invert)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "identity_frozen": True,
        "overwrites_geo_lib": False,
        "parameterization": "log-a = a44 + c0·scale + c1·pharynx + c2·front (3-D)",
        "Q1_recoverable_spread": {
            "gt_hz": gt_spread,
            "current_fd_hz": fd_base,
            "best_case_fd_hz": fd_best,
            "gain_hz": float(fd_best - fd_base),
        },
        "Q2_collateral": {
            "mean_abs_e2_baseline": e2_base,
            "mean_abs_e2_best": e2_best,
            "d_e2": float(e2_best - e2_base),
            "reading": (
                "Report F1 gain together with F2/F3/CSA damage; "
                "positive d_e2 means F2 worsened."
            ),
        },
        "Q3_per_vowel": local,
        "n_vowels_with_e1_recovery_gt5hz": n_recovered,
        "rows": rows,
        "decision_rule": {
            "open_DR_reinvert": (
                "gain_hz >= 20 AND d_e2 <= 15 AND n_recovered >= 3"
            ),
            "close_P1_evidence_based": (
                "gain_hz < 15 OR collateral high → document residual as "
                "model-family bound; no DR"
            ),
        },
        "interpretation_hint": (
            "Local polish recovered 0 Hz. This 3-D global probe estimates "
            "best-achievable under a restricted family. Full 19-node "
            "re-inversion is a larger search — only justified if this probe "
            "shows material recoverable gain without collateral damage."
        ),
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("spread GT", round(gt_spread, 1), "cur", round(fd_base, 1),
          "best", round(fd_best, 1), "gain", round(fd_best - fd_base, 1))
    print("e2 base", round(e2_base, 1), "best", round(e2_best, 1),
          "d_e2", round(e2_best - e2_base, 1))
    print("n_recovered", n_recovered)
    for v in VOWELS:
        print(v, local[v], "best", [round(x, 1) for x in rows[v]["best_fd"][:2]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
