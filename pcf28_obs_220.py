# -*- coding: utf-8 -*-
"""pcf28_obs_220: P1.3 ↔ A5 observable disagreement at F0=220.

From D3-R0.2: A5 F1_a_max disagrees with P1.3 on both α ∈ {0, 0.1} at 220.
Earlier (P1.2): soft-centroid keeps identity; env_formants peaks collapse.

This diagnostic:
  * same witness m* path as pcf26 (centroid m0 + local F1_a basis)
  * measure P1.3 soft-centroid F1 on mel and on post-NSF mel
  * measure A5 env_formants F1 on NSF audio
  * also mel-peak picker (third instrument)
  * record harmonic proximity of A5 peaks to n·F0
  * compare α=0 and α=0.1
  * control register F0=120 where A5 agreed

No threshold changes. Instruments reported separately.

Run:  python -X utf8 pcf28_obs_220.py
Writes pcf28_obs_220_out.json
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
from dA9_r2v3_train import f0_chan, VOWS, render_mel128
from pcf3_pilot_train import build_model, load_geo_cm2, vid_to_1hot
from pcf4_a2_zwv1_indep import env_formants

OUT = os.path.join(BASE, "pcf28_obs_220_out.json")
F0S_DIAG = [220.0, 120.0]   # 220 fail / 120 control
ALPHAS = [0.0, 0.1]


def mel_peaks(mel, n_form=2):
    env = mel.mean(axis=1)
    k = 5
    pad = np.pad(env, (k // 2, k // 2), mode="edge")
    sm = np.convolve(pad, np.ones(k) / k, mode="valid")
    sm = sm - sm.max()
    hz = librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0)
    peaks = []
    for i in range(2, len(sm) - 2):
        if (sm[i] >= sm[i - 1] and sm[i] >= sm[i + 1]
                and hz[i] >= 180.0 and sm[i] >= -25.0):
            peaks.append(float(hz[i]))
    merged = []
    for fr in peaks:
        if merged and fr - merged[-1] < 150.0:
            continue
        merged.append(fr)
    return [round(x, 1) for x in merged[:n_form]]


def harm_tag(fr, f0, tol=30.0):
    if f0 <= 0:
        return None
    n = int(round(fr / f0))
    return {"n": n, "locked": bool(n >= 2 and abs(fr - n * f0) <= tol)}


def build_m0(alpha, a44, model, f0):
    m0 = {}
    for v in PILOT:
        vi = VOWS.index(v)
        y16 = render_kl_y16(a44[v], f0)
        mp = render_mel128(y16)
        a44g = (a44[v] * 1e4)[None, :].repeat(T, 0)
        f_s = f0_chan(np.full(100, f0), T)[0, :T]
        X = np.concatenate([a44g.T, f_s[None, :]], 0)[None]
        Z = torch.zeros(1, T, 32)
        Vt = torch.from_numpy(
            vid_to_1hot(np.full(T, vi, np.int64), T)[None]).float()
        with torch.no_grad():
            mn = model(torch.from_numpy(X).float(), Z, Vt).numpy()[0]
        Th = min(mp.shape[1], mn.shape[1])
        m0[v] = mp[:, :Th] + alpha * (mn[:, :Th] - mp[:, :Th])
    return m0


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
            row = {"sigma": sig, "eps": eps, "E_local": e_local,
                   "dAi": dai, "dAu": dau, "feasible": ok}
            if ok and (best is None or e_local < best["E_local"]):
                best = row
    return best


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44 = lib["a44"].item()
    fm = lib["formants_meas"].item()
    f1_geo = {v: float(fm[v][0]) for v in PILOT}
    model, _ = build_model("r2")
    model.load_state_dict(torch.load(M0_CKPT, map_location="cpu")["state"])
    model.eval()

    cells = []
    for f0 in F0S_DIAG:
        for alpha in ALPHAS:
            m0 = build_m0(alpha, a44, model, f0)
            wit = find_witness(m0, f1_geo)
            q = gauss(128, f1_geo["a"], wit["sigma"] if wit else 10.0)
            m_star = {
                "a": m0["a"] + (wit["eps"] if wit else 0.0) * q[:, None],
                "i": m0["i"], "u": m0["u"],
            }
            rows = {}
            for v in PILOT:
                pre = f1_sc(m_star[v])
                aud, mel2 = nsf_roundtrip(m_star[v], f0)
                post = f1_sc(mel2)
                a5 = env_formants(aud)
                pk = mel_peaks(mel2)
                rows[v] = {
                    "P13_pre": (round(pre, 1) if pre else None),
                    "P13_post": (round(post, 1) if post else None),
                    "A5_F1F2": [round(x, 1) for x in a5],
                    "A5_F1": (round(a5[0], 1) if a5 else None),
                    "mel_peaks_post": pk,
                    "A5_F1_harm": (harm_tag(a5[0], f0) if a5 else None),
                    "P13_vs_A5_dF1": (
                        round(post - a5[0], 1)
                        if post and a5 else None),
                }
            # identity under each instrument (post)
            def idmax(getter):
                f = {v: getter(rows[v]) for v in PILOT}
                if any(f[v] is None for v in PILOT):
                    return None
                return bool(f["a"] > f["i"] and f["a"] > f["u"]), f
            p13 = idmax(lambda r: r["P13_post"])
            a5i = idmax(lambda r: r["A5_F1"])
            mpk = idmax(lambda r: r["mel_peaks_post"][0]
                        if r["mel_peaks_post"] else None)
            agree = (p13 and a5i and p13[0] == a5i[0])
            cells.append({
                "f0": int(f0), "alpha": alpha,
                "witness_eps": (wit["eps"] if wit else None),
                "rows": rows,
                "P13_F1_a_max": (p13[0] if p13 else None),
                "A5_F1_a_max": (a5i[0] if a5i else None),
                "melpeak_F1_a_max": (mpk[0] if mpk else None),
                "P13_A5_agree": bool(agree),
            })
            print(f"f0={f0} α={alpha} P13={cells[-1]['P13_F1_a_max']} "
                  f"A5={cells[-1]['A5_F1_a_max']} "
                  f"peak={cells[-1]['melpeak_F1_a_max']} "
                  f"agree={agree}", flush=True)
            print("  ", json.dumps(rows), flush=True)

    n_dis = sum(1 for c in cells if not c["P13_A5_agree"])
    out = {
        "gate": "Observable disagreement diagnosis P1.3 vs A5",
        "context": "D3-R0.2: A5 F1_a_max disagree on F0=220 both α",
        "instruments": {
            "P1.3": "soft-centroid F1 on mel (formal existence instrument)",
            "A5": "env_formants peaks on NSF audio (secondary / independent)",
            "melpeak": "local maxima on post-NSF mel (diagnostic)",
        },
        "cells": cells,
        "summary": {
            "n_disagree": n_dis,
            "disagree_cells": [(c["f0"], c["alpha"]) for c in cells
                               if not c["P13_A5_agree"]],
            "note": "P1.3 and A5 are different observables (frozen); "
                    "disagreement ≠ infeasibility",
        },
        "status": {
            "D3_R0_2": "CLOSED_PARTIAL",
            "obs_diag_220": "RUN",
            "D3_R2": "HOLD",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("disagree", n_dis, "->", OUT)


if __name__ == "__main__":
    main()
