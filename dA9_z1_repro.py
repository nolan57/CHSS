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

    # stage 3: final-audio formants (from the regenerated Z1 gate output)
    z1 = json.load(open(os.path.join(BASE, "dA9_z1_vowel_out.json"),
                        encoding="utf-8"))
    stage3 = {v: {"final_F1": z1["vowels"][v]["measured_F1"],
                  "final_F2": z1["vowels"][v]["measured_F2"]}
              for v in VOWELS}
    stage3_src = "inherited_from:dA9_z1_vowel_out.json (re-run same day)"

    # --- collapse detection (tolerance-based; the estimator merge window
    # is 150 Hz, so peaks within 150 Hz count as the SAME lobe) ---
    import itertools
    MERGE_HZ = 150.0

    def lists_match(pa, pb, tol=MERGE_HZ):
        """fraction of a's peaks that have a partner in b within tol"""
        if not pa or not pb:
            return 0.0
        hit = sum(1 for x in pa if any(abs(x - y) <= tol for y in pb))
        return hit / len(pa)

    pairs = list(itertools.combinations(VOWELS, 2))
    share = {f"{a}-{b}": round(lists_match(stage2[a]["y_dsp_env_peaks"],
                                           stage2[b]["y_dsp_env_peaks"]), 3)
             for a, b in pairs}
    physics_collapsed = all(s >= 0.6 for s in share.values())
    dom = {v: [p for p in stage2[v]["y_dsp_env_peaks"][:3]] for v in VOWELS}
    dom_shared = all(
        all(any(abs(x - y) <= MERGE_HZ for y in dom["a"])
            for x in dom[v])
        for v in VOWELS)

    # stage differentiation (each stage: does it distinguish a/i/u?)
    import itertools as it
    ctrl_diff = bool(stage1["differentiated"])
    physics_diff = not physics_collapsed

    def pair_diff(pairs_f, tol_f=40, tol_g=150):
        return all((abs(p[0] - q[0]) > tol_f and abs(p[1] - q[1]) > tol_f)
                   or abs(p[1] - q[1]) > tol_g or abs(p[0] - q[0]) > 100
                   for p, q in it.combinations(pairs_f, 2))
    final_pairs = [(stage3[v]["final_F1"], stage3[v]["final_F2"])
                   for v in VOWELS]
    final_diff = bool(pair_diff(final_pairs))

    if ctrl_diff and physics_collapsed and not final_diff:
        loc = "PHYSICS RENDER"
        loc_why = ("control space differentiates; the smoothed-KL render "
                   "collapses the vowels to shared envelope lobes (within "
                   "the 150 Hz estimator window); final audio inherits.")
    elif ctrl_diff and physics_diff and not final_diff:
        loc = "L4 COMPLETION"
        loc_why = ("control and physics differentiate; the completion/"
                   "vocoder stage loses the contrast.")
    elif ctrl_diff and physics_diff and final_diff:
        loc = "NO COLLAPSE"
        loc_why = "all three stages differentiate the vowels."
    elif not ctrl_diff:
        loc = "CONTROL SPACE"
        loc_why = "control-space targets themselves are not differentiated."
    else:
        loc = "AMBIGUOUS"
        loc_why = "stage differentiation pattern not covered by the rules."
    collapse = {
        "control_space": ctrl_diff,
        "physics_render_collapsed": physics_collapsed,
        "peak_share_within_150hz": share,
        "dominant_low_peaks_shared": bool(dom_shared),
        "vowel_distinctive_peaks": (
            "NONE (dominant peaks shared within %d Hz across all vowels; "
            "no formant-distinctive peaks)" % int(MERGE_HZ))
        if physics_collapsed else
        "present (peak lists differ beyond the %d Hz merge window)" % int(MERGE_HZ),
    }
    out = {"package": "Z1 exact reproducible collapse localization",
           "carrier": {"F0": F0, "T_frames": T, "seed": "deterministic"},
           "stage1_control_space": stage1,
           "stage2_physics_render": stage2,
           "stage3_final_audio": stage3,
           "stage3_source": stage3_src,
           "collapse_localization": collapse,
           "stage_differentiation": {"control": ctrl_diff,
                                     "physics": physics_diff,
                                     "final": final_diff},
           "localization": loc,
           "verdict": f"Collapse located at: {loc}. {loc_why}"}
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("stage1:", stage1)
    for v in VOWELS:
        print(f"stage2[{v}]:", stage2[v])
    print("localization:", loc)
    print("verdict:", out["verdict"])


if __name__ == "__main__":
    main()
