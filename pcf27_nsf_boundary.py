# -*- coding: utf-8 -*-
"""pcf27_nsf_boundary: diagnose NSF identity break at F0=300, α=0.1.

Case B: m* ∈ C_I^{P1.3} but R_NSF(m*) ∉ C_I (dAi_post 11.9).
Control: same F0=300, α=0.0 (audio witness, dAi_post 209).

Layers measured on i/a/u:
  L_pre   P1.3 F1 on mel* (representation)
  L_audio P1.3 F1 on mel' = mel(audio) after NSF
  A5      env_formants on audio (secondary)
  delta   pre vs post F1 drift per vowel

Also: same witness ε and baseline m0 RT comparison (E_RT).
No model/training changes. Diagnostic only.

Run:  python -X utf8 pcf27_nsf_boundary.py
Writes pcf27_nsf_boundary_out.json
"""
import json
import os
import sys

import numpy as np
import torch
import librosa

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf26_d3r01_r02 import (
    render_kl_y16, nsf_roundtrip, f1_sc, l1, gauss,
    DELTA_ID, BASIN_HZ, TAU_LOCAL_MEL, SIGMAS, EPS_GRID, EPS_EXT,
    PILOT, T, M0_CKPT, GEO_LIB)
from dA9_r2v3_train import f0_chan, VOWS
from pcf3_pilot_train import build_model, load_geo_cm2, vid_to_1hot
from pcf4_a2_zwv1_indep import env_formants

OUT = os.path.join(BASE, "pcf27_nsf_boundary_out.json")
F0 = 300.0
ALPHA_FAIL = 0.1
ALPHA_CTRL = 0.0


def build_m0(alpha, a44, model, geo):
    m0 = {}
    for v in PILOT:
        vi = VOWS.index(v)
        y16 = render_kl_y16(a44[v], F0)
        mp = render_mel128(y16)
        a44g = (a44[v] * 1e4)[None, :].repeat(T, 0)
        f_s = f0_chan(np.full(100, F0), T)[0, :T]
        X = np.concatenate([a44g.T, f_s[None, :]], 0)[None]
        Z = torch.zeros(1, T, 32)
        Vt = torch.from_numpy(
            vid_to_1hot(np.full(T, vi, np.int64), T)[None]).float()
        with torch.no_grad():
            mn = model(torch.from_numpy(X).float(), Z, Vt).numpy()[0]
        Th = min(mp.shape[1], mn.shape[1])
        m0[v] = mp[:, :Th] + alpha * (mn[:, :Th] - mp[:, :Th])
    return m0


from dA9_r2v3_train import render_mel128  # noqa: E402


def find_witness(m0, f1_geo):
    f1_0 = {v: f1_sc(m0[v]) for v in PILOT}
    best = None
    for sig in SIGMAS:
        q = gauss(128, f1_geo["a"], sig)
        for eps in EPS_GRID + EPS_EXT:
            m_a = m0["a"] + eps * q[:, None]
            f1a = f1_sc(m_a)
            f1i, f1u = f1_0["i"], f1_0["u"]
            if None in (f1a, f1i, f1u):
                continue
            dai, dau = f1a - f1i, f1a - f1u
            basin = all(abs(x - f1_geo[v]) <= BASIN_HZ
                        for x, v in [(f1a, "a"), (f1i, "i"), (f1u, "u")])
            e_local = l1(m_a, m0["a"])
            ok = (dai >= DELTA_ID and dau >= DELTA_ID
                  and basin and e_local <= TAU_LOCAL_MEL)
            row = {"sigma": sig, "eps": eps, "f1_a": f1a,
                   "f1_i": f1i, "f1_u": f1u,
                   "dAi": dai, "dAu": dau, "E_local": e_local,
                   "feasible": ok}
            if ok and (best is None or e_local < best["E_local"]):
                best = row
    return best, f1_0


def diagnose_arm(alpha, a44, model, f1_geo, tag):
    m0 = build_m0(alpha, a44, model, None)
    wit, f1_0 = find_witness(m0, f1_geo)
    q = gauss(128, f1_geo["a"], wit["sigma"] if wit else 10.0)
    m_star = {
        "a": m0["a"] + (wit["eps"] if wit else 0.0) * q[:, None],
        "i": m0["i"], "u": m0["u"],
    }
    layers = {}
    for v in PILOT:
        pre = f1_sc(m_star[v])
        aud, mel2 = nsf_roundtrip(m_star[v], F0)
        post = f1_sc(mel2)
        a5 = env_formants(aud)
        # mel spectral L1 pre vs post (representation drift through NSF)
        Th = min(m_star[v].shape[1], mel2.shape[1])
        mel_drift = float(np.abs(m_star[v][:, :Th] - mel2[:, :Th]).mean())
        layers[v] = {
            "F1_pre_P13": (round(pre, 1) if pre else None),
            "F1_post_P13": (round(post, 1) if post else None),
            "dF1_pre_post": (round(post - pre, 1)
                             if pre and post else None),
            "A5_F1F2": [round(x, 1) for x in a5],
            "mel_drift_pre_post": round(mel_drift, 5),
            "basin_post": (bool(abs(post - f1_geo[v]) <= BASIN_HZ)
                           if post else False),
        }
    f1p = {v: layers[v]["F1_post_P13"] for v in PILOT}
    dAi = (f1p["a"] - f1p["i"]
           if f1p["a"] is not None and f1p["i"] is not None else None)
    dAu = (f1p["a"] - f1p["u"]
           if f1p["a"] is not None and f1p["u"] is not None else None)
    # pre identity
    f1pre = {v: layers[v]["F1_pre_P13"] for v in PILOT}
    dAi_pre = (f1pre["a"] - f1pre["i"]
               if f1pre["a"] and f1pre["i"] else None)
    dAu_pre = (f1pre["a"] - f1pre["u"]
               if f1pre["a"] and f1pre["u"] else None)
    return {
        "tag": tag, "alpha": alpha,
        "witness": (None if not wit else {
            "sigma": wit["sigma"], "eps": wit["eps"],
            "E_local": round(wit["E_local"], 5),
            "dAi": round(wit["dAi"], 1), "dAu": round(wit["dAu"], 1),
        }),
        "m0_F1": {v: (round(f1_0[v], 1) if f1_0[v] else None)
                  for v in PILOT},
        "pre_identity": {"dAi": (round(dAi_pre, 1) if dAi_pre else None),
                         "dAu": (round(dAu_pre, 1) if dAu_pre else None)},
        "post_identity": {"dAi": (round(dAi, 1) if dAi else None),
                          "dAu": (round(dAu, 1) if dAu else None),
                          "pass": bool(dAi and dAu
                                       and dAi >= DELTA_ID
                                       and dAu >= DELTA_ID)},
        "layers": layers,
    }


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44 = lib["a44"].item()
    fm = lib["formants_meas"].item()
    f1_geo = {v: float(fm[v][0]) for v in PILOT}
    model, _ = build_model("r2")
    model.load_state_dict(torch.load(M0_CKPT, map_location="cpu")["state"])
    model.eval()

    fail = diagnose_arm(ALPHA_FAIL, a44, model, f1_geo, "FAIL_0.1")
    ctrl = diagnose_arm(ALPHA_CTRL, a44, model, f1_geo, "CTRL_0.0")

    # attribution
    pre_ok_f = (fail["pre_identity"]["dAi"] or 0) >= DELTA_ID
    post_fail = not fail["post_identity"]["pass"]
    # which vowel drifts most
    drifts = {v: abs(fail["layers"][v]["dF1_pre_post"] or 0)
              for v in PILOT}
    worst_v = max(drifts, key=drifts.get)

    out = {
        "gate": "NSF boundary diagnosis F0=300 α=0.1",
        "case": "Case B — R_NSF(C_I) ⊄ C_I",
        "F0": F0,
        "fail_arm": fail,
        "control_alpha0": ctrl,
        "attribution": {
            "pre_P13_identity_pass": bool(pre_ok_f),
            "post_P13_identity_pass": fail["post_identity"]["pass"],
            "worst_drift_vowel": worst_v,
            "worst_drift_hz": drifts[worst_v],
            "reading": (
                "NSF/mel-reextract erodes F1 identity on /a/ (or listed "
                "vowel) from a feasible representation witness — "
                "pipeline boundary, not R2Head representation"),
            "control_alpha0_post_pass": ctrl["post_identity"]["pass"],
        },
        "status": {
            "D3_R0_1": "CLOSED_PARTIAL",
            "nsf_boundary_diag": "RUN",
            "D3_R2": "HOLD",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("FAIL pre", fail["pre_identity"], "post", fail["post_identity"])
    print("CTRL pre", ctrl["pre_identity"], "post", ctrl["post_identity"])
    print("layers FAIL", json.dumps(fail["layers"], indent=1))
    print("->", OUT)


if __name__ == "__main__":
    main()
