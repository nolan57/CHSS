# -*- coding: utf-8 -*-
"""rq_p1_1_collateral: P1-1 retarget with F3/CSA collateral in the objective.

Binding issue from verify_p1_1_pareto: NSE 33/40 — F3 +60–80 Hz and CSA +50%
on /u/ /o/ while recovering F1 spread.

This search minimizes:
    e1 + 1.5 e2 + 0.8 e3 + 120 · ΔCSA_rel + 40 · Δsmooth_rel
subject to area ∈ [0.3, 12] cm².
Reports NSE-style matrix current → candidate.

Writes rq_p1_1_collateral_out.json

Run:  python -X utf8 rq_p1_1_collateral.py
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
OUT = os.path.join(BASE, "rq_p1_1_collateral_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
MID = ["i", "u", "e", "o"]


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


def basis(n=44):
    x = np.linspace(0.0, 1.0, n)
    scale = np.ones(n)
    pharynx = np.exp(-0.5 * ((x - 0.15) / 0.12) ** 2)
    front = np.exp(-0.5 * ((x - 0.75) / 0.12) ** 2)
    # extra: mid dip (F3-sensitive region)
    mid = np.exp(-0.5 * ((x - 0.45) / 0.10) ** 2)
    return scale, pharynx, front, mid


def apply_c(a0, c):
    s, ph, fr, mid = basis(a0.size)
    log_a = (np.log(a0) + c[0] * (s - 1.0) + c[1] * ph
             + c[2] * fr + c[3] * mid)
    return np.clip(np.exp(log_a), 0.3e-4, 12e-4)


def metrics(a, gt, a_base):
    fd = fd_formants(a)
    e1 = abs(fd[0] - gt[0]) if math.isfinite(fd[0]) else 500.0
    e2 = abs(fd[1] - gt[1]) if math.isfinite(fd[1]) else 800.0
    e3 = abs(fd[2] - gt[2]) if math.isfinite(fd[2]) else 0.0
    st = acoustic_state_from_geometry("x", a)
    sm = float(np.mean(np.diff(np.log(a)) ** 2))
    csa = float(np.mean(a))
    rel = float(np.linalg.norm(a - a_base) / (np.linalg.norm(a_base) + 1e-12))
    return {
        "F1": fd[0], "F2": fd[1], "F3": fd[2],
        "e1": e1, "e2": e2, "e3": e3,
        "BW1": st.formant.bw1_hz,
        "CSA": csa, "smoothness": sm, "rel_L2": rel,
        "area_min": float(a.min()), "area_max": float(a.max()),
    }


def loss_fn(m, m0, gt):
    d_csa = abs(m["CSA"] - m0["CSA"]) / (abs(m0["CSA"]) + 1e-12)
    d_sm = abs(m["smoothness"] - m0["smoothness"]) / (m0["smoothness"] + 1e-12)
    return (m["e1"] + 1.5 * m["e2"] + 0.8 * m["e3"]
            + 120.0 * d_csa + 40.0 * d_sm)


def main() -> int:
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    fm_lib = lib["formants_meas"].item()

    current = {}
    for v in VOWELS:
        a0 = np.asarray(a44_lib[v], dtype=np.float64)
        gt = np.asarray(fm_lib[v], dtype=np.float64)
        current[v] = {"a0": a0, "gt": gt, "m": metrics(a0, gt, a0)}

    c_star = {}
    a_best = {}
    for v in VOWELS:
        a0, gt = current[v]["a0"], current[v]["gt"]
        m0 = current[v]["m"]
        # 4-D: scale, pharynx, front, mid
        c = np.zeros(4)
        best_a, best = a0.copy(), loss_fn(m0, m0, gt)
        step = 0.06
        for _ in range(12):
            improved = False
            for k in range(4):
                for sgn in (+1.0, -1.0):
                    ct = c.copy()
                    ct[k] += sgn * step
                    at = apply_c(a0, ct)
                    mt = metrics(at, gt, a0)
                    val = loss_fn(mt, m0, gt)
                    if val < best - 1e-6:
                        best, best_a, c = val, at.copy(), ct
                        improved = True
            if not improved:
                step *= 0.5
                if step < 4e-3:
                    break
        c_star[v] = c
        a_best[v] = best_a

    # λ-path on 4-D coeffs
    rows = []
    for lam in (0.0, 0.5, 0.75, 1.0, 1.15):
        per = {}
        a44s = {}
        for v in VOWELS:
            a0, gt = current[v]["a0"], current[v]["gt"]
            at = a0.copy() if lam == 0.0 else apply_c(a0, lam * c_star[v])
            per[v] = metrics(at, gt, a0)
            a44s[v] = at
        spread = float(max(per[v]["F1"] for v in MID)
                       - min(per[v]["F1"] for v in MID))
        rows.append({
            "lambda": lam,
            "mid_F1_spread_hz": spread,
            "mean_e1": float(np.mean([per[v]["e1"] for v in VOWELS])),
            "mean_e2": float(np.mean([per[v]["e2"] for v in VOWELS])),
            "mean_e3": float(np.mean([per[v]["e3"] for v in VOWELS])),
            "mean_rel_L2": float(np.mean([per[v]["rel_L2"] for v in VOWELS])),
            "per_vowel": per,
            "_a44": a44s,
        })

    # NSE on best λ that keeps e2 improved and e3 not much worse
    def nse_for(row):
        out = []
        for v in VOWELS:
            cv, nv = current[v]["m"], row["per_vowel"][v]
            checks = [
                ("e1", nv["e1"] <= cv["e1"] + 1.0),
                ("e2", nv["e2"] <= cv["e2"] + 5.0),
                ("e3", abs(nv["F3"] - cv["F3"]) <= 40.0),
                ("CSA", abs(nv["CSA"] - cv["CSA"]) <= 0.2 * abs(cv["CSA"]) + 1e-6),
                ("smooth", nv["smoothness"] <= 3.0 * cv["smoothness"] + 1e-12),
                ("amin", nv["area_min"] >= 0.3e-4 * 1e4 - 1e-6),  # cm2 check below
                ("relL2", nv["rel_L2"] < 0.8),
            ]
            # area in m2 in metrics — convert min to cm2 for gate
            checks[5] = ("amin", nv["area_min"] >= 0.3e-4)
            for name, ok in checks:
                out.append({"vowel": v, "metric": name, "ok": bool(ok),
                            "cur": cv.get(name if name != "e3" else "e3"),
                            "new": nv.get(name if name != "e3" else "e3"),
                            "F3_cur": cv["F3"], "F3_new": nv["F3"]})
        return out

    # pick row: max spread with mean_e3 not worse than +20 Hz and NSE best
    best_row = None
    best_score = -1e9
    for row in rows:
        if row["lambda"] == 0.0:
            continue
        nse = nse_for(row)
        n_ok = sum(1 for x in nse if x["ok"])
        score = row["mid_F1_spread_hz"] + 0.5 * n_ok - 0.25 * row["mean_e3"]
        if score > best_score:
            best_score = score
            best_row = row
            best_row["nse"] = nse
            best_row["nse_ok"] = n_ok

    payload = {
        "gate": "P1-1 collateral-aware retarget (F3/CSA in objective)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "objective": "e1 + 1.5 e2 + 0.8 e3 + 120 ΔCSA + 40 Δsmooth",
        "identity_frozen": True,
        "gt_spread_hz": float(max(float(fm_lib[v][0]) for v in MID)
                             - min(float(fm_lib[v][0]) for v in MID)),
        "current_spread_hz": next(r["mid_F1_spread_hz"] for r in rows if r["lambda"] == 0),
        "path": [{k: v for k, v in r.items() if not k.startswith("_") and k != "nse"}
                 for r in rows],
        "selected": {
            "lambda": best_row["lambda"],
            "mid_F1_spread_hz": best_row["mid_F1_spread_hz"],
            "mean_e1": best_row["mean_e1"],
            "mean_e2": best_row["mean_e2"],
            "mean_e3": best_row["mean_e3"],
            "nse_ok": best_row["nse_ok"],
            "nse_n": len(best_row["nse"]),
            "nse_fail": [x for x in best_row["nse"] if not x["ok"]],
        },
        "selected_a44_m2": {v: best_row["_a44"][v].tolist() for v in VOWELS},
        "c_star": {v: [float(x) for x in c_star[v]] for v in VOWELS},
        "next": (
            "If NSE still OPEN, approve collateral budget or add F3-weight. "
            "Then P1-5 regressions. P1-6 ≠ auto 19→44."
        ),
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("path:")
    for r in rows:
        print("  λ", r["lambda"], "spread", round(r["mid_F1_spread_hz"], 1),
              "e1", round(r["mean_e1"], 1), "e2", round(r["mean_e2"], 1),
              "e3", round(r["mean_e3"], 1), "L2", round(r["mean_rel_L2"], 3))
    sel = payload["selected"]
    print("selected λ", sel["lambda"], "NSE", sel["nse_ok"], "/", sel["nse_n"])
    for x in sel["nse_fail"]:
        print("  FAIL", x["vowel"], x["metric"], "F3", x["F3_cur"], "->", x["F3_new"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
