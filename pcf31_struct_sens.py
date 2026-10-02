# -*- coding: utf-8 -*-
"""pcf31_struct_sens: NSF structured sensitivity / attribution at 300/0.1.

Question: why does NSF erode /a/ F1?
Directions (no training):
  v1 F1-band Gaussian  (~645 Hz)
  v2 F2-band Gaussian  (~1494 Hz)
  v3 broadband tilt
  v4 harmonic amplitude (n·F0 gain)
  v5 loudness (global scale)

Measure dF1/dλ and dL1(post, pre)/dλ.

Run:  python -X utf8 pcf31_struct_sens.py
Writes pcf31_struct_sens_out.json
"""
import json
import os
import sys

import numpy as np
import librosa

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf26_d3r01_r02 import nsf_roundtrip, f1_sc, gauss, l1, PILOT, T
from pcf27_nsf_boundary import build_m0, find_witness, GEO_LIB, M0_CKPT, F0
from dA9_r2v3_train import VOWS
from pcf3_pilot_train import build_model
from pcf18_d3_peak_loss import F1_WIN, F2_WIN

OUT = os.path.join(BASE, "pcf31_struct_sens_out.json")
LAMBDAS = [-2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0]
ALPHA = 0.1


def direction(name, n_mels=128):
    hz = librosa.mel_frequencies(n_mels=n_mels, fmin=40.0, fmax=16000.0)
    if name == "F1_band":
        return gauss(n_mels, 645.0, 40.0)
    if name == "F2_band":
        return gauss(n_mels, 1494.0, 80.0)
    if name == "tilt":
        # linear tilt in log-freq
        x = np.linspace(-1, 1, n_mels, dtype=np.float32)
        return x
    if name == "harmonic":
        # emphasize n·F0 for F0=300 up to 2 kHz
        f0 = F0
        v = np.zeros(n_mels, dtype=np.float32)
        for n in range(1, 8):
            v += gauss(n_mels, n * f0, 15.0)
        return v / (v.max() + 1e-9)
    if name == "loudness":
        return np.ones(n_mels, dtype=np.float32)
    raise ValueError(name)


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44 = lib["a44"].item()
    fm = lib["formants_meas"].item()
    f1_geo = {v: float(fm[v][0]) for v in PILOT}
    model, _ = build_model("r2")
    import torch
    model.load_state_dict(torch.load(M0_CKPT, map_location="cpu")["state"])
    model.eval()

    m0 = build_m0(ALPHA, a44, model, F0)
    wit, _ = find_witness(m0, f1_geo)
    q = gauss(128, f1_geo["a"], wit["sigma"] if wit else 10.0)
    m_a = m0["a"] + (wit["eps"] if wit else 0.0) * q[:, None]

    # baseline post
    _, mel_base = nsf_roundtrip(m_a, F0)
    f1_base = f1_sc(mel_base)

    dirs = ["F1_band", "F2_band", "tilt", "harmonic", "loudness"]
    results = {}
    for dname in dirs:
        v = direction(dname)
        rows = []
        for lam in LAMBDAS:
            m_l = m_a + lam * v[:, None]
            _, mel_p = nsf_roundtrip(m_l, F0)
            f1 = f1_sc(mel_p)
            rows.append({
                "lam": lam,
                "F1_post": (round(f1, 1) if f1 else None),
                "dF1_from_base": (round(f1 - f1_base, 2)
                                  if f1 and f1_base else None),
                "E_post_vs_base_mel": round(l1(mel_p, mel_base), 5),
            })
        # slope dF1/dλ near 0
        near = [r for r in rows if abs(r["lam"]) <= 1.0
                and r["dF1_from_base"] is not None]
        if len(near) >= 2:
            xs = [r["lam"] for r in near]
            ys = [r["dF1_from_base"] for r in near]
            slope = float(np.polyfit(xs, ys, 1)[0])
        else:
            slope = None
        results[dname] = {
            "rows": rows,
            "dF1_dlam_near0": (round(slope, 2) if slope is not None else None),
            "max_abs_dF1": (round(max(abs(r["dF1_from_base"] or 0)
                                      for r in rows), 1)),
        }
        print(dname, "slope", results[dname]["dF1_dlam_near0"],
              "max", results[dname]["max_abs_dF1"], flush=True)

    # attribution
    slopes = {k: abs(v["dF1_dlam_near0"] or 0) for k, v in results.items()}
    dominant = max(slopes, key=slopes.get)
    out = {
        "gate": "NSF structured sensitivity / attribution",
        "case": "F0=300 α=0.1 /a/ witness",
        "directions": results,
        "attribution": {
            "dominant_direction": dominant,
            "abs_slopes": {k: round(v, 2) for k, v in slopes.items()},
            "reading": (
                "F1-band aligned distortion" if dominant == "F1_band" else
                "envelope / tilt issue" if dominant == "tilt" else
                "harmonic-excitation interaction" if dominant == "harmonic"
                else "see rows"),
        },
        "status": {
            "D3_R0_1": "CLOSED_PIPELINE",
            "struct_sens": "RUN",
            "D3_R2": "HOLD_requires_renderer_independent_identity_contract",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("ATTR", out["attribution"])
    print("->", OUT)


if __name__ == "__main__":
    main()
