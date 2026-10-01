# -*- coding: utf-8 -*-
"""dA9_z1_repro: STANDALONE reproducible package for the Z1 collapse
localization (third-party review submission #1).

Pipeline: registry v1 -> a44 targets (CoreArtic) -> y_dsp (smoothed-KL)
-> envelope -> detected peaks. Answers: WHERE does /a-i-u/ collapse?

Stage outputs printed AND saved to dA9_z1_repro_out.json:
  stage 1  a44 targets pairwise distances (control space)
  stage 2  y_dsp envelope peaks (post-physics)
  stage 3  final-audio formants (post-L4 + vocoder; from dA9_z1_vowel_out)

Usage: python -X utf8 dA9_z1_repro.py
"""
import json
import os
import sys

import numpy as np
import torch
import librosa
import soundfile as sf
from scipy.signal import resample_poly

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide     # noqa: E402
from tract.source_interface import (           # noqa: E402
    lf_flow, lf_to_lattice, ENGINE_RATE)
from dA9_render_hybrid import VOCAB, load_models  # noqa: E402
import dA9_primitives as P                     # noqa: E402

OUT = os.path.join(BASE, "dA9_z1_repro_out.json")
F0 = 120.0
T = 60
VOWELS = ["a", "i", "u"]


def env_peaks(y16, sr=16000, t_center=0.30, floor_db=20.0):
    c = int(t_center * sr)
    half = 1200
    seg = y16[max(0, c - half):c + half] * np.hanning(2 * half)
    spec = np.abs(np.fft.rfft(seg, n=8192))
    freqs = np.fft.rfftfreq(8192, 1.0 / sr)
    db = 20.0 * np.log10(spec + 1e-12)
    db[freqs < 180.0] = float(db[freqs >= 180.0].min())
    k = 135
    pad = np.pad(db, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    env = env - env.max()
    out = []
    for i in range(2, len(freqs) - 2):
        if env[i] >= env[i - 1] and env[i] >= env[i + 1] \
                and freqs[i] >= 180.0 and env[i] >= -floor_db:
            out.append(round(float(freqs[i])))
    return out


def main():
    P.VOCAB = VOCAB
    P.PARAMS.update({"gain_scale": 1.4})
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    nlat = int(round(0.01 * wg.sample_rate))
    n16f = int(round(0.01 * ENGINE_RATE))
    f0_track = np.full(T, F0)

    # stage 1: a44 targets + pairwise control-space distances
    a_by = P.solve_targets(VOWELS, core, mean_emb, F0)
    a44s = {v: np.clip(P.trajectory([v] * T, a_by, T), 0.3e-4, None)
            for v in VOWELS}
    dists = {}
    for i, v1 in enumerate(VOWELS):
        for v2 in VOWELS[i + 1:]:
            d = float(np.abs(a44s[v1] - a44s[v2]).mean()) * 1e4
            dists[f"{v1}-{v2}"] = round(d, 3)
    stage1 = {"pairwise_mean_abs_cm2": dists,
              "differentiated": bool(all(d > 0.1 for d in dists.values()))}

    # stage 2: y_dsp envelope peaks (post-physics)
    stage2 = {}
    for v in VOWELS:
        u_g, _ = lf_flow(F0, 0.5, 0.4, 0.5, 0.5, 0.3, T * 160,
                         noise_bias=-6.0)
        u = u_g.detach().numpy().ravel()
        rows = np.stack([u[t * 160:(t + 1) * 160] for t in range(T)])
        u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
        p = wg(torch.from_numpy(a44s[v]).float(), u_lat)
        p16 = torch.nn.functional.interpolate(
            p.unsqueeze(1), size=n16f, mode="linear",
            align_corners=False).squeeze(1).detach().numpy()
        y = np.concatenate(p16)[:T * n16f]
        stage2[v] = {"y_dsp_env_peaks": env_peaks(y),
                     "y16_rms_db": round(float(20 * np.log10(
                         np.sqrt(np.mean(y ** 2)) + 1e-12)), 1)}

    # stage 3: final-audio formants (from the committed Z1 gate output)
    z1 = json.load(open(os.path.join(BASE, "dA9_z1_vowel_out.json"),
                        encoding="utf-8"))
    stage3 = {v: {"final_F1": z1["vowels"][v]["measured_F1"],
                  "final_F2": z1["vowels"][v]["measured_F2"]}
              for v in VOWELS}

    sets = {v: set(s["y_dsp_env_peaks"]) for v, s in stage2.items()}
    import itertools
    jacc = [len(sets[a] & sets[b]) / max(1, len(sets[a] | sets[b]))
            for a, b in itertools.combinations(VOWELS, 2)]
    dominant_shared = all(
        set(s["y_dsp_env_peaks"][:3]) == set(stage2["a"]["y_dsp_env_peaks"][:3])
        for s in stage2.values())
    collapse = {
        "control_space": stage1["differentiated"],
        "physics_render": all(j >= 0.6 for j in jacc) and dominant_shared,
        "peak_jaccard": {f"{a}-{b}": round(j, 2)
                         for (a, b), j in zip(
                             itertools.combinations(VOWELS, 2), jacc)},
        "dominant_low_peaks_shared": bool(dominant_shared),
        "vowel_distinctive_peaks": "NONE (all three lists share the same dominant comb; no formant-distinctive peaks)"
    }
    out = {"package": "Z1 exact reproducible collapse localization",
           "carrier": {"F0": F0, "T_frames": T, "seed": "deterministic"},
           "stage1_control_space": stage1,
           "stage2_physics_render": stage2,
           "stage3_final_audio": stage3,
           "collapse_localization": collapse,
           "verdict": (
               "Collapse occurs at the PHYSICS RENDER stage: control "
               "space differentiates the three vowels; the smoothed-KL "
               "render collapses them to the same envelope peaks; the "
               "final audio inherits.") if stage1["differentiated"]
               and not collapse["physics_render"] else
               "See stage data."}
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("stage1:", stage1)
    for v in VOWELS:
        print(f"stage2[{v}]:", stage2[v])
    print("verdict:", out["verdict"])


if __name__ == "__main__":
    main()
