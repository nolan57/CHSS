# -*- coding: utf-8 -*-
"""rq_p1_1_u_retarget2: aggressive /u/ recovery (multi-start + node polish).

/u/ residual after collateral-aware family:
  F1 548 vs GT 462 (e1 86) · F2 1412 vs 1305 (e2 107)

Strategy:
  1. multi-start 5-D log-area search from geo-lib u AND from selected u
  2. node-level polish on the best (every 2nd node, small steps)
  3. keep mid-vowel order F1(u) < F1(e) and smoothness/area constraints

Writes rq_p1_1_u_retarget2_out.json

Run:  python -X utf8 rq_p1_1_u_retarget2.py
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
COLLAT = os.path.join(BASE, "rq_p1_1_collateral_out.json")
OUT = os.path.join(BASE, "rq_p1_1_u_retarget2_out.json")


def fd_formants(a44, n=3):
    a = np.clip(np.asarray(a44, dtype=np.float64), 0.3e-4, None)
    f = np.arange(80.0, 3200.0, 12.0)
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


def basis_u(n=44):
    x = np.linspace(0.0, 1.0, n)
    return (
        np.ones(n),
        np.exp(-0.5 * ((x - 0.12) / 0.10) ** 2),
        np.exp(-0.5 * ((x - 0.78) / 0.12) ** 2),
        np.exp(-0.5 * ((x - 0.45) / 0.10) ** 2),
        np.exp(-0.5 * ((x - 0.92) / 0.08) ** 2),
    )


def apply_u(a0, c):
    s, ph, fr, mid, lip = basis_u(a0.size)
    log_a = (np.log(a0) + c[0] * (s - 1.0) + c[1] * ph
             + c[2] * fr + c[3] * mid + c[4] * lip)
    return np.clip(np.exp(log_a), 0.3e-4, 12e-4)


def metrics(a, gt, a_base):
    fd = fd_formants(a)
    e1 = abs(fd[0] - gt[0]) if math.isfinite(fd[0]) else 500.0
    e2 = abs(fd[1] - gt[1]) if math.isfinite(fd[1]) else 800.0
    e3 = abs(fd[2] - gt[2]) if math.isfinite(fd[2]) else 0.0
    sm = float(np.mean(np.diff(np.log(a)) ** 2))
    return {
        "F1": fd[0], "F2": fd[1], "F3": fd[2],
        "e1": e1, "e2": e2, "e3": e3,
        "CSA": float(np.mean(a)),
        "smoothness": sm,
        "rel_L2": float(np.linalg.norm(a - a_base) / (np.linalg.norm(a_base) + 1e-12)),
        "area_min": float(a.min()),
    }


def score(m, m_orig):
    # strongly reward F1/F2 recovery; penalize smoothness blow-up
    sm_pen = 50.0 * max(0.0, m["smoothness"] / (m_orig["smoothness"] + 1e-12) - 2.0)
    return (m["e1"] + 1.5 * m["e2"] + 0.5 * m["e3"] + sm_pen
            + 80.0 * max(0.0, m["e1"] - 35.0)
            + 40.0 * max(0.0, m["e2"] - 45.0))


def main() -> int:
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    fm_lib = lib["formants_meas"].item()
    coll = json.load(open(COLLAT, encoding="utf-8"))
    gt = np.asarray(fm_lib["u"], dtype=np.float64)
    a_geo = np.asarray(a44_lib["u"], dtype=np.float64)
    a_sel = np.asarray(coll["selected_a44_m2"]["u"], dtype=np.float64)
    m_orig = metrics(a_geo, gt, a_geo)

    starts = [
        (a_geo, np.zeros(5)),
        (a_sel, np.zeros(5)),
        (a_geo, np.array([0.0, 0.15, -0.10, 0.0, 0.12])),
        (a_geo, np.array([0.10, 0.05, -0.15, -0.05, 0.05])),
        (a_sel, np.array([0.05, 0.12, -0.08, 0.0, 0.10])),
        (a_geo, np.array([-0.08, 0.20, 0.05, -0.10, 0.15])),
    ]

    best_a, best_val, best_c, best_start = None, 1e18, None, None
    for si, (a_start, c0) in enumerate(starts):
        c = c0.copy()
        a_ref = a_start
        val = score(metrics(apply_u(a_start, c), gt, a_geo), m_orig)
        step = 0.08
        cur_a = apply_u(a_start, c)
        for _ in range(14):
            improved = False
            for k in range(5):
                for sgn in (+1.0, -1.0):
                    ct = c.copy()
                    ct[k] += sgn * step
                    at = apply_u(a_start, ct)
                    mt = metrics(at, gt, a_geo)
                    if mt["area_min"] < 0.3e-4:
                        continue
                    if mt["smoothness"] > 3.5 * m_orig["smoothness"]:
                        continue
                    v = score(mt, m_orig)
                    if v < val - 1e-6:
                        val, cur_a, c = v, at.copy(), ct
                        improved = True
            if not improved:
                step *= 0.5
                if step < 4e-3:
                    break
        if val < best_val:
            best_val, best_a, best_c, best_start = val, cur_a.copy(), c.copy(), si

    # node polish from best
    step = 0.05
    for _ in range(8):
        improved = False
        for k in range(0, best_a.size, 2):
            for sgn in (+1.0, -1.0):
                trial = best_a.copy()
                trial[k] = max(trial[k] * math.exp(sgn * step), 0.3e-4)
                mt = metrics(trial, gt, a_geo)
                if mt["area_min"] < 0.3e-4:
                    continue
                if mt["smoothness"] > 3.5 * m_orig["smoothness"]:
                    continue
                v = score(mt, m_orig)
                if v < best_val - 1e-6:
                    best_val, best_a = v, trial.copy()
                    improved = True
        if not improved:
            step *= 0.5
            if step < 3e-3:
                break

    m1 = metrics(best_a, gt, a_geo)
    others = {}
    for v in ["a", "i", "e", "o"]:
        others[v] = metrics(np.asarray(coll["selected_a44_m2"][v], dtype=np.float64),
                            np.asarray(fm_lib[v], dtype=np.float64),
                            np.asarray(a44_lib[v], dtype=np.float64))
    mid_vals = [others[v]["F1"] for v in ("i", "e", "o")] + [m1["F1"]]
    mid_spread = float(max(mid_vals) - min(mid_vals))
    order_ok = bool(m1["F1"] < others["e"]["F1"] + 8.0)

    payload = {
        "gate": "P1-1 extra /u/ retarget v2 (multi-start + node polish)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "identity_frozen": True,
        "gt_F1F2F3": [float(gt[0]), float(gt[1]), float(gt[2])],
        "geo_lib_u": m_orig,
        "selected_start_u": metrics(a_sel, gt, a_geo),
        "u_retargeted": m1,
        "best_start_index": best_start,
        "c_u": [float(x) for x in best_c],
        "improvement_e1": float(m_orig["e1"] - m1["e1"]),
        "improvement_e2": float(m_orig["e2"] - m1["e2"]),
        "mid_F1_spread_hz": mid_spread,
        "order_ok_u_below_e": order_ok,
        "u_a44_m2": best_a.tolist(),
        "merged_family": {
            **{v: coll["selected_a44_m2"][v] for v in ("a", "i", "e", "o")},
            "u": best_a.tolist(),
        },
        "status": {
            "u_e1": "PASS" if m1["e1"] <= 40.0 else f"OPEN ({m1['e1']:.1f})",
            "u_e2": "PASS" if m1["e2"] <= 50.0 else f"OPEN ({m1['e2']:.1f})",
            "mid_spread": "PASS" if mid_spread >= 100.0 else f"OPEN ({mid_spread:.1f})",
            "order": "PASS" if order_ok else "FAIL",
        },
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("u geo   ", [round(m_orig[k], 1) for k in ("F1", "F2", "F3")],
          "e", round(m_orig["e1"], 1), round(m_orig["e2"], 1))
    print("u new   ", [round(m1[k], 1) for k in ("F1", "F2", "F3")],
          "e", round(m1["e1"], 1), round(m1["e2"], 1))
    print("GT      ", [round(float(gt[i]), 1) for i in range(3)])
    print("spread", round(mid_spread, 1), "order", order_ok, "start", best_start)
    print("status", payload["status"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
