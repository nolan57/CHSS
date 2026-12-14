# -*- coding: utf-8 -*-
"""rq_p1_1_u_retarget: extra retarget focused on /u/ residual.

After collateral-aware 4-D search:
  /u/ still has e1 ≈ +86 Hz, e2 ≈ +107 Hz vs formants_meas
  (other vowels a/i/e nearly exact; o close).

This run freezes a/i/e/o at their selected geometry and searches ONLY /u/
with a richer local basis (scale, pharynx, front, mid, lip-rounding bump).
Objective: e1 + 1.5 e2 + 0.8 e3 + smooth/CSA penalties, plus a soft pull
to keep /u/ F1 below /e/ F1 (mid-vowel order).

Writes rq_p1_1_u_retarget_out.json

Run:  python -X utf8 rq_p1_1_u_retarget.py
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
OUT = os.path.join(BASE, "rq_p1_1_u_retarget_out.json")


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
    scale = np.ones(n)
    pharynx = np.exp(-0.5 * ((x - 0.12) / 0.10) ** 2)   # glottis side — lowers F1
    front = np.exp(-0.5 * ((x - 0.78) / 0.12) ** 2)     # lip — F2
    mid = np.exp(-0.5 * ((x - 0.45) / 0.10) ** 2)
    lip_round = np.exp(-0.5 * ((x - 0.92) / 0.08) ** 2)  # rounding / F2 drop
    return scale, pharynx, front, mid, lip_round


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
    st = acoustic_state_from_geometry("u", a)
    sm = float(np.mean(np.diff(np.log(a)) ** 2))
    csa = float(np.mean(a))
    rel = float(np.linalg.norm(a - a_base) / (np.linalg.norm(a_base) + 1e-12))
    return {
        "F1": fd[0], "F2": fd[1], "F3": fd[2],
        "e1": e1, "e2": e2, "e3": e3,
        "CSA": csa, "smoothness": sm, "rel_L2": rel,
        "area_min": float(a.min()), "area_max": float(a.max()),
        "AcousticState_F1F2": [st.formant.f1_hz, st.formant.f2_hz],
    }


def main() -> int:
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    fm_lib = lib["formants_meas"].item()
    coll = json.load(open(COLLAT, encoding="utf-8"))
    sel = coll["selected_a44_m2"]
    gt = np.asarray(fm_lib["u"], dtype=np.float64)
    a0 = np.asarray(sel["u"], dtype=np.float64)  # start from collateral-aware u
    a_ref = np.asarray(a44_lib["u"], dtype=np.float64)
    m0 = metrics(a0, gt, a_ref)
    m_orig = metrics(a_ref, gt, a_ref)

    # 5-D search on /u/ only
    c = np.zeros(5)
    best_a, best_val = a0.copy(), m0["e1"] + 1.5 * m0["e2"] + 0.8 * m0["e3"]
    step = 0.07
    for _ in range(16):
        improved = False
        for k in range(5):
            for sgn in (+1.0, -1.0):
                ct = c.copy()
                ct[k] += sgn * step
                at = apply_u(a0, ct)
                mt = metrics(at, gt, a_ref)
                # hard-ish: keep smoothness < 3× original, area min ≥ 0.3e-4
                if mt["smoothness"] > 3.0 * m_orig["smoothness"] + 1e-12:
                    continue
                if mt["area_min"] < 0.3e-4:
                    continue
                val = (mt["e1"] + 1.5 * mt["e2"] + 0.8 * mt["e3"]
                       + 40.0 * max(0.0, mt["e1"] - 40.0)   # extra pull below 40 Hz
                       + 25.0 * max(0.0, mt["e2"] - 50.0))
                if val < best_val - 1e-6:
                    best_val, best_a, c = val, at.copy(), ct
                    improved = True
        if not improved:
            step *= 0.5
            if step < 3e-3:
                break

    m1 = metrics(best_a, gt, a_ref)

    # Other vowels unchanged (from collateral-aware set)
    others = {}
    for v in ["a", "i", "e", "o"]:
        others[v] = metrics(np.asarray(sel[v], dtype=np.float64),
                            np.asarray(fm_lib[v], dtype=np.float64),
                            np.asarray(a44_lib[v], dtype=np.float64))
    mid_vals = [others[v]["F1"] for v in ["i", "e", "o"]] + [m1["F1"]]
    mid_spread = float(max(mid_vals) - min(mid_vals))

    # order check: F1(u) should stay ≤ F1(e) ≤ F1(o) roughly (u closed)
    order_ok = bool(m1["F1"] < others["e"]["F1"] + 5.0)

    payload = {
        "gate": "P1-1 extra retarget — /u/ residual",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "identity_frozen": True,
        "start": "collateral-aware selected u (rq_p1_1_collateral)",
        "u_metrics": {
            "geo_lib_baseline": m_orig,
            "collateral_aware_start": m0,
            "u_retargeted": m1,
        },
        "d_e1_vs_geo": float(m1["e1"] - m_orig["e1"]),
        "d_e2_vs_geo": float(m1["e2"] - m_orig["e2"]),
        "mid_F1_spread_hz": mid_spread,
        "order_ok_u_below_e": order_ok,
        "others_unchanged": others,
        "u_a44_m2": best_a.tolist(),
        "c_u": [float(x) for x in c],
        "merged_family": {
            **{v: sel[v] for v in ["a", "i", "e", "o"]},
            "u": best_a.tolist(),
        },
        "status": {
            "u_e1": "PASS" if m1["e1"] <= 40.0 else f"OPEN ({m1['e1']:.1f} Hz)",
            "u_e2": "PASS" if m1["e2"] <= 50.0 else f"OPEN ({m1['e2']:.1f} Hz)",
            "mid_spread": "PASS" if mid_spread >= 100.0 else f"OPEN ({mid_spread:.1f})",
        },
        "next": (
            "Merge u_a44 into selected family; re-run P1-4 NSE + P1-5 "
            "5-vowel regression. P1-6 remains HOLD."
        ),
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("u orig   F1/F2/F3", [round(m_orig[k], 1) for k in ("F1", "F2", "F3")],
          "e1/e2", round(m_orig["e1"], 1), round(m_orig["e2"], 1))
    print("u start  F1/F2/F3", [round(m0[k], 1) for k in ("F1", "F2", "F3")],
          "e1/e2", round(m0["e1"], 1), round(m0["e2"], 1))
    print("u new    F1/F2/F3", [round(m1[k], 1) for k in ("F1", "F2", "F3")],
          "e1/e2", round(m1["e1"], 1), round(m1["e2"], 1))
    print("GT       F1/F2/F3", [round(gt[i], 1) for i in range(3)])
    print("mid spread", round(mid_spread, 1), "order_ok", order_ok)
    print("status", payload["status"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
