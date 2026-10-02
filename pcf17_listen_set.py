# -*- coding: utf-8 -*-
"""pcf17_listen_set: research listening batch (not a P4-B gate).

Samples (9):
  transitions: a→i@120, a→i@220, i→u@220  × α {0, 0.1}   (6)
  baselines:   static /a/ /i/ /u/                         (3)

Purpose: independent perceptual evidence chain.
  a→i@220 — audible correlate of explained mode-switch?
  a→i@120 — tracker-limitation perceptual anomaly?
  i→u@220 — clean F2/mel transition control
  α=0 vs 0.1 — residual perceptible?

Run:  python -X utf8 pcf17_listen_set.py
Writes pcf17_listen_manifest.json + pcf17_*.wav
"""
import json
import os
import sys

import numpy as np
import torch
import soundfile as sf

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf13_f1track_holdout import render_path, smoothstep

OUT = os.path.join(BASE, "pcf17_listen_manifest.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")
T = 80

TRANS = [("a", "i", 120.0), ("a", "i", 220.0), ("i", "u", 220.0)]
ALPHAS = [0.0, 0.1]
STATICS = ["a", "i", "u"]


def main():
    from pcf3_pilot_train import build_model, load_geo_cm2
    from dA9_r2v3_train import VOWS
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    geo = load_geo_cm2()
    model, _ = build_model("r2")
    model.load_state_dict(torch.load(A2_CKPT, map_location="cpu")["state"])
    model.eval()

    samples = []

    # transitions
    for v0, v1, f0 in TRANS:
        A = np.asarray(a44_lib[v0], dtype=np.float32)
        B = np.asarray(a44_lib[v1], dtype=np.float32)
        a44_seq = np.stack(
            [(1 - smoothstep(t / (T - 1))) * A + smoothstep(t / (T - 1)) * B
             for t in range(T)], 0)
        for alpha in ALPHAS:
            V = np.zeros((T, 6), dtype=np.float32)
            vi0, vi1 = VOWS.index(v0), VOWS.index(v1)
            for t in range(T):
                s = smoothstep(t / (T - 1))
                V[t, vi0] = 1.0 - s
                V[t, vi1] = s
            Vt = torch.from_numpy(V.T[None]).float()
            audio, mel = render_path(a44_seq, f0, alpha, model, Vt)
            name = f"pcf17_trans_{v0}2{v1}_f0{int(f0)}_a{alpha}.wav"
            sf.write(os.path.join(BASE, name), audio, 44100)
            samples.append({
                "file": name, "kind": "transition",
                "pair": f"{v0}->{v1}", "f0": f0, "alpha": alpha,
                "purpose": (
                    "mode-switch audible?" if (v0, v1, f0) == ("a", "i", 220.0)
                    else "tracker-limitation perceptual?" if (v0, v1, f0) == ("a", "i", 120.0)
                    else "F2/mel transition control"),
            })
            print("wrote", name, flush=True)

    # static baselines
    for v in STATICS:
        A = np.asarray(a44_lib[v], dtype=np.float32)
        a44_seq = np.tile(A[None, :], (T, 1))
        for alpha in [0.0]:
            V = np.zeros((T, 6), dtype=np.float32)
            vi = VOWS.index(v)
            V[:, vi] = 1.0
            Vt = torch.from_numpy(V.T[None]).float()
            audio, mel = render_path(a44_seq, 120.0, alpha, model, Vt)
            name = f"pcf17_static_{v}.wav"
            sf.write(os.path.join(BASE, name), audio, 44100)
            samples.append({
                "file": name, "kind": "baseline",
                "vowel": v, "f0": 120.0, "alpha": alpha,
                "purpose": "static identity reference",
            })
            print("wrote", name, flush=True)

    man = {
        "gate": "RESEARCH LISTENING SET — not a P4-B / P3-B gate",
        "n_samples": len(samples),
        "samples": samples,
        "questions": [
            "a→i@220: audible correlate of explained mode-switch?",
            "a→i@120: tracker-limitation perceptual anomaly?",
            "i→u@220: clean F2/mel transition control",
            "α=0 vs 0.1: residual perceptible?",
        ],
        "status": {
            "P4_B_tracker_iteration": "STOPPED",
            "ITC_v2": "NOT_PROMOTED",
            "P3_B_contract": "V1_WRITTEN",
            "listening": "SAMPLES_READY",
            "continuous": "LOCKED",
        },
    }
    json.dump(man, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("n", len(samples), "->", OUT)


if __name__ == "__main__":
    main()
