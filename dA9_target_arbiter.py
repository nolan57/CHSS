# -*- coding: utf-8 -*-
"""dA9_target_arbiter: P1 — Target-Source Arbiter (the minimal falsification
experiment).

Question: if R1 (FDTD, the faithful solver on pure vowels) is given a44
targets that are GUARANTEED acoustically distinct, does it preserve the
distinction? Three arms, everything else identical:

  A1 COREARTIC : CoreArtic conditional-mean targets (the registered
                 blocker candidate; first probe showed F1 spread 50 Hz)
  B1 LIB-MEAN  : qg-weighted singer-general mean a19 per vowel from the
                 real-geometry library (23,883 windows)
  B2 LIB-EXTREME: the single most extreme real window per vowel (selected
                 BY real-audio measured formants: /i/ max F2, /u/ min
                 F1+F2 centroid, /a/ max F1) — maximal measured contrast

Verdict logic (pre-registered):
  - spread(arm) = max pairwise F1 diff and F2 diff across /a i u/
  - Case 1 (target-source is the first bottleneck): oracle arms separate
    (dF1 >= 150 Hz or dF2 >= 300 Hz) while CoreArtic does not
  - Case 2 (renderer/formulation): even B2 extreme fails separation
  - B1-flat-but-B2-separated: MEAN-averaging collapses contrast; fix =
    per-cluster (not mean) library targets

Writes dA9_target_arbiter_out.json.
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import verify_v40_c4_fdtd_webster as fdtd   # noqa: E402
import verify_b_b04 as b4                   # noqa: E402
from dA9_render_hybrid import VOCAB, load_models  # noqa: E402
import dA9_primitives as P                  # noqa: E402

LIB = np.load(os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz"),
              allow_pickle=True)
OUT = os.path.join(BASE, "dA9_target_arbiter_out.json")
F0 = 120.0
VOWELS = ["i", "a", "u"]
THRESH = {"dF1_hz": 150.0, "dF2_hz": 300.0}


def env_formants_from_atf(env_db, freqs, floor_db=20.0, merge_hz=200.0):
    db = np.asarray(env_db, dtype=np.float64)
    db = db - db.max()
    k = 3
    pad = np.pad(db, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    mx = []
    for i in range(2, len(freqs) - 2):
        if env[i] >= env[i - 1] and env[i] >= env[i + 1] \
                and freqs[i] >= 200.0 and env[i] >= -floor_db:
            mx.append((float(freqs[i]), float(env[i])))
    merged = []
    for fr, lv in mx:
        if merged and fr - merged[-1][0] < merge_hz:
            if lv > merged[-1][1]:
                merged[-1] = (fr, lv)
        else:
            merged.append((fr, lv))
    if len(merged) >= 2:
        return [round(merged[0][0]), round(merged[1][0])]
    if merged:
        f1 = merged[0][0]
        tail = [(f, l) for f, l in mx if f >= f1 + 300.0]
        if tail:
            return [round(f1), round(max(tail, key=lambda x: x[1])[0])]
    return [None, None]


def fdtd_formants(a44_44):
    peaks, env_db, freqs, _ = fdtd.solve_vowel(a44_44)
    return env_formants_from_atf(env_db, freqs)


def spreads(forms):
    f1 = [f[0] for f in forms.values() if f[0]]
    f2 = [f[1] for f in forms.values() if f[1] and f[1] > 0]
    d1 = (max(f1) - min(f1)) if len(f1) == 3 else None
    d2 = (max(f2) - min(f2)) if len(f2) == 3 else None
    return (round(d1) if d1 is not None else None,
            round(d2) if d2 is not None else None)


def main():
    core, mean_emb, vae, ad, _ = load_models()
    P.VOCAB = VOCAB
    P.PARAMS.update({"gain_scale": 1.4})

    # ---- arm A1: CoreArtic conditional-mean targets ----
    a_by = P.solve_targets(VOWELS, core, mean_emb, F0)
    arm_a = {v: np.clip(P.trajectory([v] * 60, a_by, 60), 0.3e-4, None)
             for v in VOWELS}

    # ---- oracle arms from the real-geometry library ----
    fin = np.array([str(x) for x in
                    np.load(os.path.join(
                        BASE, "data_pipeline", "data03_stg2_real_geo",
                        "geo_library.npz"), allow_pickle=True)["rec_final"]]) \
        if False else None
    z = np.load(os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo",
                             "geo_library.npz"), allow_pickle=True)
    fin = np.array([str(x) for x in z["rec_final"]])
    nasal = z["rec_nasal"].astype(bool)
    qg = z["rec_qg"].astype(np.float64)
    a19 = z["rec_a19"].astype(np.float64)
    forms_meas = z["rec_formants"].astype(np.float64)

    B1 = {}
    B2 = {}
    B2_src = {}
    for v in VOWELS:
        m = (fin == v) & (~nasal) & (qg >= 0.3)
        w = qg[m]
        a19_mean = (a19[m] * w[:, None]).sum(0) / w.sum()
        B1[v] = np.asarray(b4.up44(a19_mean), dtype=np.float64)
        # extreme exemplar by measured acoustics
        if v == "i":
            sel = np.argmax(forms_meas[m][:, 1] + 0.3 * forms_meas[m][:, 0])
        elif v == "u":
            sel = np.argmin(forms_meas[m][:, 0] + forms_meas[m][:, 1])
        else:
            sel = np.argmax(forms_meas[m][:, 0])
        a19_ext = a19[m][sel]
        B2[v] = np.asarray(b4.up44(a19_ext), dtype=np.float64)
        B2_src[v] = {"window_formants": [round(float(x)) for x in
                                         forms_meas[m][sel]]}

    results = {"gate": "P1 Target-Source Arbiter (same R1 FDTD, three "
                       "target arms)",
               "thresholds": THRESH,
               "arms": {}}
    forms_all = {}
    for arm_name, arm in (("A1_coreartic", arm_a),
                          ("B1_lib_mean", B1),
                          ("B2_lib_extreme", B2)):
        forms_all[arm_name] = {}
        for v in VOWELS:
            a44_v = arm[v]
            if a44_v.ndim == 2:
                a44_v = a44_v.mean(0)   # sustained: all rows identical
            forms_all[arm_name][v] = fdtd_formants(a44_v)
        d1, d2 = spreads(forms_all[arm_name])
        sep = (d1 is not None and d1 >= THRESH["dF1_hz"]) or \
              (d2 is not None and d2 >= THRESH["dF2_hz"])
        results["arms"][arm_name] = {
            "F1F2": forms_all[arm_name],
            "dF1_spread": d1, "dF2_spread": d2,
            "separated": bool(sep)}
        print(arm_name, forms_all[arm_name], "spread", d1, d2,
              "sep", sep, flush=True)

    a_sp = results["arms"]["A1_coreartic"]["separated"]
    b1_sp = results["arms"]["B1_lib_mean"]["separated"]
    b2_sp = results["arms"]["B2_lib_extreme"]["separated"]
    if b2_sp and not a_sp:
        verdict = ("CASE 1 — target-source is the first bottleneck: "
                   "oracle geometries separate through R1 while "
                   "CoreArtic does not. Fix = library substitution / "
                   "differentiation retrain (P2 ladder). R1 formulation "
                   "is not the blocker for vowels.")
    elif not b2_sp:
        verdict = ("CASE 2 — even extreme real-geometry exemplars fail "
                   "through R1: the 1-D family/formulation at this "
                   "resolution cannot express vowel contrast; renderer "
                   "formulation question re-opens.")
    else:
        verdict = "INCONCLUSIVE — see arm data."
    results["verdict"] = verdict
    json.dump(results, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(verdict)


if __name__ == "__main__":
    main()
