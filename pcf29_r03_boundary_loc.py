# -*- coding: utf-8 -*-
"""pcf29_r03_boundary_loc: D3-R0.3 Experiment A — continuous path t*.

Theory: docs/design/Mathematical_Theory_of_Pipeline_Boundary_and_Observable_Boundary_Localization.md

m(t) = m0 + t (m* − m0), t ∈ [0,1]
g_i(t) = F1a(t) − F1i(t) − 20
g_u(t) = F1a(t) − F1u(t) − 20
t* = inf { t : g_i(t)=0 or g_u(t)=0 }  (after NSF)

Case: F0=300, α=0.1 (pipeline boundary).
Control: F0=300, α=0 (should stay feasible).

Run:  python -X utf8 pcf29_r03_boundary_loc.py
Writes pcf29_r03_out.json
"""
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf26_d3r01_r02 import (
    nsf_roundtrip, f1_sc, gauss, DELTA_ID, PILOT, T)
from dA9_r2v3_train import render_mel128, f0_chan, VOWS
from pcf3_pilot_train import build_model
from pcf27_nsf_boundary import build_m0, find_witness, GEO_LIB, M0_CKPT, F0

OUT = os.path.join(BASE, "pcf29_r03_out.json")
T_GRID = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9,
          0.95, 1.0]
ALPHAS = [0.1, 0.0]


def margins_pre_post(m_star, m0, f0, f1_geo):
    """P1.3 margins pre (mel) and post (NSF RT)."""
    def margs(f1):
        if any(f1[v] is None for v in PILOT):
            return None, None, None
        gi = f1["a"] - f1["i"] - DELTA_ID
        gu = f1["a"] - f1["u"] - DELTA_ID
        return gi, gu, f1
    f1_pre = {v: f1_sc(m_star[v]) for v in PILOT}
    gi_pre, gu_pre, _ = margs(f1_pre)
    f1_post = {}
    for v in PILOT:
        _, mel2 = nsf_roundtrip(m_star[v], f0)
        f1_post[v] = f1_sc(mel2)
    gi_post, gu_post, _ = margs(f1_post)
    return {
        "F1_pre": {v: (round(f1_pre[v], 1) if f1_pre[v] else None)
                   for v in PILOT},
        "F1_post": {v: (round(f1_post[v], 1) if f1_post[v] else None)
                    for v in PILOT},
        "g_i_pre": (round(gi_pre, 1) if gi_pre is not None else None),
        "g_u_pre": (round(gu_pre, 1) if gu_pre is not None else None),
        "g_i_post": (round(gi_post, 1) if gi_post is not None else None),
        "g_u_post": (round(gu_post, 1) if gu_post is not None else None),
        "identity_pass_post": bool(
            gi_post is not None and gu_post is not None
            and gi_post >= 0 and gu_post >= 0),
    }


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44 = lib["a44"].item()
    fm = np.load(GEO_LIB, allow_pickle=True)["formants_meas"].item()
    f1_geo = {v: float(fm[v][0]) for v in PILOT}
    model, _ = build_model("r2")
    import torch
    model.load_state_dict(torch.load(M0_CKPT, map_location="cpu")["state"])
    model.eval()

    arms = []
    for alpha in ALPHAS:
        m0 = build_m0(alpha, a44, model, F0)
        wit, _f1_0 = find_witness(m0, f1_geo)
        q = gauss(128, f1_geo["a"], wit["sigma"] if wit else 10.0)
        m_star = {
            "a": m0["a"] + (wit["eps"] if wit else 0.0) * q[:, None],
            "i": m0["i"], "u": m0["u"],
        }
        path = []
        for t in T_GRID:
            mt = {v: m0[v] + t * (m_star[v] - m0[v]) for v in PILOT}
            row = {"t": t}
            row.update(margins_pre_post(mt, m0, F0, f1_geo))
            path.append(row)
            print(f"α={alpha} t={t:.2f} g_i_post={row['g_i_post']} "
                  f"g_u_post={row['g_u_post']}", flush=True)

        # t* = first t where post identity fails (g<0) going from t=0
        t_star = None
        for i in range(1, len(path)):
            prev, cur = path[i - 1], path[i]
            if (prev.get("g_i_post") is not None
                    and cur.get("g_i_post") is not None):
                if prev["g_i_post"] >= 0 and cur["g_i_post"] < 0:
                    t_star = {"margin": "g_i", "t": cur["t"],
                              "prev_t": prev["t"]}
                    break
            if (prev.get("g_u_post") is not None
                    and cur.get("g_u_post") is not None):
                if prev["g_u_post"] >= 0 and cur["g_u_post"] < 0:
                    t_star = {"margin": "g_u", "t": cur["t"],
                              "prev_t": prev["t"]}
                    break
        # also pre-space t* (should stay feasible if witness is pre-feasible)
        t_star_pre = None
        for i in range(1, len(path)):
            prev, cur = path[i - 1], path[i]
            if (prev.get("g_i_pre") is not None
                    and cur.get("g_i_pre") is not None
                    and prev["g_i_pre"] >= 0 and cur["g_i_pre"] < 0):
                t_star_pre = {"margin": "g_i", "t": cur["t"]}
                break

        arms.append({
            "alpha": alpha,
            "witness": (None if not wit else {
                "eps": wit["eps"], "sigma": wit["sigma"],
                "E_local": round(wit["E_local"], 5)}),
            "path": path,
            "t_star_post": t_star,
            "t_star_pre": t_star_pre,
            "g_i_post_at_t0": path[0]["g_i_post"],
            "g_i_post_at_t1": path[-1]["g_i_post"],
            "boundary_kind": (
                "pipeline_crossing" if t_star else
                "no_crossing_in_path"),
        })
        print(f"α={alpha} t*={t_star} kind={arms[-1]['boundary_kind']}",
              flush=True)

    out = {
        "gate": "D3-R0.3 Experiment A — continuous path t*",
        "theory": "Mathematical_Theory_of_Pipeline_Boundary_and_Observable_Boundary_Localization.md",
        "F0": F0,
        "m_t": "m0 + t (m* − m0)",
        "margins": "g = F1a − F1v − 20 on P1.3 post-NSF",
        "arms": arms,
        "conformity": {
            "pipeline_crossing_defined": True,
            "t_star_located": any(a["t_star_post"] for a in arms),
            "jacobian": "NOT_RUN (optional refinement)",
        },
        "status": {
            "D3_R0_3A": "RUN",
            "D3_R2": "HOLD",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("->", OUT)


if __name__ == "__main__":
    main()
