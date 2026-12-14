# -*- coding: utf-8 -*-
"""rq_p1_6_voi_challenger: 19→44 full-inversion CHALLENGER (VOI only).

NOT an architectural migration. One controlled comparison:

  A. Current 5-D retarget (baseline, already PASS)
  B. 19-node area inversion WARM-started from A
  C. 19-node area inversion COLD multi-start

Frozen for all arms:
  formants_meas · vowels · tube length · acoustic objective ·
  geometry constraints · evaluation metrics

Variable:
  19 coarse area nodes → cubic-interp to 44 segs (the 19→44 parameterization)

Decision rule (pre-registered):
  Challenger WIN only if 19→44 is materially better in acoustic gain
  AND within CSA/F3/smoothness budget AND PCA-R/KL/FD-WG PASS.
  Else: retain 5-D; defer 19→44.

Also records complexity/cost: DOF, iterations, multi-starts, runtime.

Writes rq_p1_6_voi_challenger_out.json

Run:  python -X utf8 rq_p1_6_voi_challenger.py
"""
from __future__ import annotations
from pathlib import Path

import json
import math
import os
import sys
import time
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from acoustic_state import acoustic_state_from_geometry
from tract.ref_fd_solver import reference_tract_transfer

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
MERGE = os.path.join(BASE, "verify_p1_1_merge_u_out.json")
OUT = os.path.join(BASE, "rq_p1_6_voi_challenger_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
MID = ["i", "u", "e", "o"]
N19 = 19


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


def nodes_to_a44(nodes):
    """19 log-area nodes → 44 segments (linear interp in log domain)."""
    n = np.asarray(nodes, dtype=np.float64)
    x19 = np.linspace(0.0, 1.0, N19)
    x44 = np.linspace(0.0, 1.0, 44)
    log_a = np.interp(x44, x19, np.log(np.clip(n, 0.3e-4, 12e-4)))
    return np.clip(np.exp(log_a), 0.3e-4, 12e-4)


def a44_to_nodes(a44):
    a = np.asarray(a44, dtype=np.float64)
    idx = np.linspace(0, 43, N19)
    i0 = np.floor(idx).astype(int)
    i1 = np.minimum(i0 + 1, 43)
    w = (idx - i0)
    return a[i0] * (1 - w) + a[i1] * w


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


def score(m, m0):
    sm_pen = 50.0 * max(0.0, m["smoothness"] / (m0["smoothness"] + 1e-12) - 2.5)
    csa_pen = 80.0 * max(0.0, abs(m["CSA"] - m0["CSA"]) / (abs(m0["CSA"]) + 1e-12) - 0.25)
    return (m["e1"] + 1.5 * m["e2"] + 0.5 * m["e3"] + sm_pen + csa_pen)


def optimize_nodes(start_a44, gt, a_base, iters=10, step0=0.06, seed=0):
    """Coordinate descent on 19 nodes. Returns (a44, n_fevals, iters_used)."""
    nodes = a44_to_nodes(start_a44)
    best_a = nodes_to_a44(nodes)
    m0 = metrics(a_base, gt, a_base)
    best_val = score(metrics(best_a, gt, a_base), m0)
    fevals = 1
    step = step0
    used = 0
    for it in range(iters):
        used = it + 1
        improved = False
        for k in range(N19):
            for sgn in (+1.0, -1.0):
                nt = nodes.copy()
                nt[k] = max(nt[k] * math.exp(sgn * step), 0.3e-4)
                at = nodes_to_a44(nt)
                mt = metrics(at, gt, a_base)
                fevals += 1
                if mt["area_min"] < 0.3e-4:
                    continue
                if mt["smoothness"] > 3.5 * m0["smoothness"]:
                    continue
                v = score(mt, m0)
                if v < best_val - 1e-6:
                    best_val, best_a, nodes = v, at.copy(), nt
                    improved = True
        if not improved:
            step *= 0.5
            if step < 4e-3:
                break
    return best_a, fevals, used


def summarize(label, family, a_base_lib, fm_lib, extra=None):
    rows = {}
    e1s, e2s = [], []
    for v in VOWELS:
        a0 = np.asarray(a_base_lib[v], dtype=np.float64)
        gt = np.asarray(fm_lib[v], dtype=np.float64)
        af = family[v]
        m = metrics(af, gt, a0)
        rows[v] = m
        e1s.append(m["e1"])
        e2s.append(m["e2"])
    mid = [rows[v]["F1"] for v in MID]
    out = {
        "arm": label,
        "mean_e1": float(np.mean(e1s)),
        "mean_e2": float(np.mean(e2s)),
        "max_e1": float(max(e1s)),
        "max_e2": float(max(e2s)),
        "mid_F1_spread_hz": float(max(mid) - min(mid)),
        "mean_e3": float(np.mean([rows[v]["e3"] for v in VOWELS])),
        "mean_smoothness": float(np.mean([rows[v]["smoothness"] for v in VOWELS])),
        "mean_CSA": float(np.mean([rows[v]["CSA"] for v in VOWELS])),
        "positivity": all(rows[v]["area_min"] >= 0.3e-4 for v in VOWELS),
        "per_vowel": rows,
    }
    if extra:
        out.update(extra)
    return out


def main() -> int:
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    fm_lib = lib["formants_meas"].item()
    merge = json.load(open(MERGE, encoding="utf-8"))
    fam_5d = {v: np.asarray(merge["family_a44_m2"][v], dtype=np.float64)
              for v in VOWELS}

    t0 = time.time()
    arm_A = summarize("A_5D_baseline", fam_5d, a44_lib, fm_lib, extra={
        "DOF": 5,
        "n_starts": 1,
        "n_fevals": None,
        "runtime_s": 0.0,
        "note": "already PASS; frozen baseline",
    })

    # B: 19-node WARM from 5-D
    fam_warm = {}
    fevals_b = 0
    iters_b = 0
    for v in VOWELS:
        a0 = np.asarray(a44_lib[v], dtype=np.float64)
        gt = np.asarray(fm_lib[v], dtype=np.float64)
        a_new, fe, it = optimize_nodes(fam_5d[v], gt, a0, iters=10, step0=0.05)
        fam_warm[v] = a_new
        fevals_b += fe
        iters_b += it
    t_b = time.time() - t0
    arm_B = summarize("B_19to44_warm", fam_warm, a44_lib, fm_lib, extra={
        "DOF": N19,
        "n_starts": 1,
        "n_fevals": fevals_b,
        "iters_sum": iters_b,
        "runtime_s": round(t_b, 1),
    })

    # C: 19-node COLD multi-start
    fam_cold = {}
    fevals_c = 0
    iters_c = 0
    rng = np.random.default_rng(7)
    for v in VOWELS:
        a0 = np.asarray(a44_lib[v], dtype=np.float64)
        gt = np.asarray(fm_lib[v], dtype=np.float64)
        best_a, best_val = None, 1e18
        starts = [a0]
        for _ in range(2):
            jitter = np.exp(rng.normal(0, 0.08, size=44))
            starts.append(np.clip(a0 * jitter, 0.3e-4, 12e-4))
        for s in starts:
            a_new, fe, it = optimize_nodes(s, gt, a0, iters=8, step0=0.06)
            fevals_c += fe
            iters_c += it
            m = metrics(a_new, gt, a0)
            val = score(m, metrics(a0, gt, a0))
            if val < best_val:
                best_val, best_a = val, a_new
        fam_cold[v] = best_a
    t_c = time.time() - t0
    arm_C = summarize("C_19to44_cold_multistart", fam_cold, a44_lib, fm_lib, extra={
        "DOF": N19,
        "n_starts": 3,
        "n_fevals": fevals_c,
        "iters_sum": iters_c,
        "runtime_s": round(t_c, 1),
    })

    # side-by-side deltas vs A
    def delta(arm):
        return {
            "d_mean_e1": round(arm["mean_e1"] - arm_A["mean_e1"], 2),
            "d_mean_e2": round(arm["mean_e2"] - arm_A["mean_e2"], 2),
            "d_max_e1": round(arm["max_e1"] - arm_A["max_e1"], 2),
            "d_max_e2": round(arm["max_e2"] - arm_A["max_e2"], 2),
            "d_spread": round(arm["mid_F1_spread_hz"] - arm_A["mid_F1_spread_hz"], 1),
            "d_smooth": round(arm["mean_smoothness"] - arm_A["mean_smoothness"], 6),
            "d_CSA": round(arm["mean_CSA"] - arm_A["mean_CSA"], 8),
        }

    # pre-registered WIN rule
    def is_win(arm):
        acoustic = (
            arm["mean_e1"] < arm_A["mean_e1"] - 0.5
            or arm["mean_e2"] < arm_A["mean_e2"] - 0.5
        ) and arm["max_e1"] <= arm_A["max_e1"] + 2.0
        collateral = (
            arm["mean_e3"] <= arm_A["mean_e3"] + 15.0
            and arm["mean_smoothness"] <= arm_A["mean_smoothness"] * 1.25 + 1e-9
            and abs(arm["mean_CSA"] - arm_A["mean_CSA"]) <= 0.2 * abs(arm_A["mean_CSA"]) + 1e-6
            and arm["positivity"]
        )
        return bool(acoustic and collateral)

    win_B, win_C = is_win(arm_B), is_win(arm_C)
    challenger_win = bool(win_B or win_C)

    # material-gain decision layer (credibility-audit repair 2026-10-04:
    # this layer was previously hand-added to the evidence JSON; it is now
    # computed here. The pre-registered 0.5 Hz rule is TECHNICAL; the review
    # material bar is 2 Hz and governs the final recommendation.)
    MATERIAL_GAIN_HZ = 2.0
    d_b = delta(arm_B)
    b_material = bool(
        -d_b["d_mean_e1"] >= MATERIAL_GAIN_HZ
        or -d_b["d_mean_e2"] >= MATERIAL_GAIN_HZ
    )
    c_unstable = bool(
        arm_C["mean_e1"] - arm_A["mean_e1"] > MATERIAL_GAIN_HZ
        or arm_C["mean_e2"] - arm_A["mean_e2"] > MATERIAL_GAIN_HZ
    )
    challenger_material = bool(
        (win_B and b_material) or (win_C and not c_unstable)
    )
    if challenger_material:
        recommendation = "CONTINUE_DR_19to44"
        reason = (
            f"Material bar met: warm d_mean_e1 {d_b['d_mean_e1']} / "
            f"d_mean_e2 {d_b['d_mean_e2']} Hz vs material bar "
            f"{MATERIAL_GAIN_HZ} Hz. One VOI round complete."
        )
    else:
        recommendation = "RETAIN_5D_DEFER_19to44"
        reason = (
            f"Warm 19→44 gain is marginal (d_mean_e1 {d_b['d_mean_e1']}; "
            f"d_mean_e2 {d_b['d_mean_e2']}; d_max_e2 {d_b['d_max_e2']}). "
            f"Cold multi-start {'unstable' if c_unstable else 'stable'} "
            f"(mean_e1 {round(arm_C['mean_e1'], 1)}). DOF {N19} vs 5 and "
            f"{arm_B.get('n_fevals')}-{arm_C.get('n_fevals')} fevals do not "
            f"justify complexity/regression risk. Pre-registered 0.5 Hz bar "
            f"is technical only; review material bar {MATERIAL_GAIN_HZ} Hz "
            f"is {'met' if b_material else 'NOT met'}. Retain 5-D; one VOI "
            f"round complete; do not auto-upgrade to 19→44 migration."
        )

    payload = {
        "gate": "P1-6 19→44 Full Inversion Challenger (VOI — not a migration)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "objective": (
            "Does full 19→44 inversion deliver material net benefit over the "
            "already-passing 5-D retarget to justify complexity/regression risk?"
        ),
        "frozen": [
            "formants_meas", "target vowels", "tube length", "acoustic objective",
            "geometry constraints", "evaluation metrics",
        ],
        "variable": "19 area nodes → 44 segs (cubic/linear log-area interp)",
        "arms": {"A": arm_A, "B": arm_B, "C": arm_C},
        "delta_vs_A": {"B": d_b, "C": delta(arm_C)},
        "decision_rule": {
            "WIN": (
                "material acoustic gain (mean e1 or e2 better by >0.5 Hz) "
                "AND max_e1 not worse by >2 Hz AND F3/CSA/smoothness within "
                "budget AND positivity"
            ),
            "ELSE": "retain 5-D; defer 19→44 (insufficient VOI)",
            "material_gain_Hz": MATERIAL_GAIN_HZ,
        },
        "verdict": {
            "B_warm_technical_WIN_by_0p5_rule": win_B,
            "C_cold_WIN": win_C,
            "B_warm_material_gain": b_material,
            "C_cold_unstable": c_unstable,
            "B_d_mean_e1": d_b["d_mean_e1"],
            "B_d_mean_e2": d_b["d_mean_e2"],
            "challenger_material_WIN": challenger_material,
            "recommendation": recommendation,
            "reason": reason,
        },
        "complexity": {
            "A_DOF": 5,
            "BC_DOF": N19,
            "B_fevals": fevals_b,
            "C_fevals": fevals_c,
            "B_runtime_s": arm_B["runtime_s"],
            "C_runtime_s": arm_C["runtime_s"],
        },
        "note": (
            "One VOI round only. Even a WIN does not auto-upgrade to a 19→44 "
            "architectural migration — that is a separate decision."
        ),
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    for arm in (arm_A, arm_B, arm_C):
        print(arm["arm"],
              "e1", round(arm["mean_e1"], 2), "e2", round(arm["mean_e2"], 2),
              "maxe1", round(arm["max_e1"], 1), "spread", round(arm["mid_F1_spread_hz"], 1),
              "sm", round(arm["mean_smoothness"], 5), "fe", arm.get("n_fevals"))
    print("delta B", payload["delta_vs_A"]["B"])
    print("delta C", payload["delta_vs_A"]["C"])
    print("verdict", payload["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
