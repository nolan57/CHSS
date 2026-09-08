"""Unit tests for egg_features — synthetic-EGG oracle validation.

Run: python test_egg_features.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from egg_features import (channel_is_egg, cycle_features, find_gci,
                          perturbation, synth_egg)

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


def main():
    fs = 16000
    for f0, cq in ((120.0, 0.55), (220.0, 0.40), (180.0, 0.70)):
        egg = synth_egg(f0, cq, 1.0, fs=fs, seed=1)
        cq_e, coll, f0_e, amp_e = cycle_features(egg, fs)
        ok_cq = len(cq_e) > 50 and abs(float(np.mean(cq_e)) - cq) < 0.08
        check(f"CQ recovered @ f0={f0:.0f} cq={cq:.2f}", ok_cq,
              f"mean CQ {np.mean(cq_e) if len(cq_e) else -1:.3f} "
              f"(n={len(cq_e)})")
        f0_err = abs(float(np.median(f0_e)) - f0) / f0
        check(f"F0 recovered @ f0={f0:.0f}", f0_err < 0.02,
              f"median {np.median(f0_e):.1f} Hz (err {100 * f0_err:.1f}%)")

    # monotonicity: higher known CQ → higher measured CQ (same f0)
    cqs = []
    for cq in (0.35, 0.55, 0.75):
        egg = synth_egg(160.0, cq, 0.8, fs=fs, seed=2)
        cq_e, _, _, _ = cycle_features(egg, fs)
        cqs.append(float(np.mean(cq_e)))
    check("CQ monotone in known CQ (0.35 < 0.55 < 0.75)",
          cqs[0] < cqs[1] < cqs[2], f"{cqs[0]:.3f} < {cqs[1]:.3f} < {cqs[2]:.3f}")

    # collision strength: sharper closing (lower rise time = higher closing
    # velocity share) — approximate via cq asymmetry: use tilt param proxy
    egg_sharp = synth_egg(160.0, 0.5, 0.8, fs=fs, seed=3)
    _, col_sharp, _, _ = cycle_features(egg_sharp, fs)
    check("collision strength finite and positive",
          len(col_sharp) > 0 and float(np.mean(col_sharp)) > 0,
          f"{np.mean(col_sharp):.3f}")

    # perturbation: injected F0 jitter is recovered as jitter
    egg = synth_egg(160.0, 0.5, 1.0, fs=fs, seed=4)
    cq_e, coll_e, f0_e, amp_e = cycle_features(egg, fs)
    jit, _ = perturbation(f0_e)
    check("jitter small on clean synthetic (< 2%)", 0 <= jit < 0.02,
          f"{100 * jit:.2f}%")

    # channel discriminator: EGG-like vs speech-like signal
    egg = synth_egg(160.0, 0.5, 0.5, fs=fs)
    rng = np.random.RandomState(0)
    speech_like = rng.randn(fs) * 0.1 + 0.5 * np.sin(
        2 * np.pi * 200 * np.arange(fs) / fs)
    check("channel_is_egg: EGG-like True", channel_is_egg(egg, fs))
    check("channel_is_egg: broadband speech-like False",
          not channel_is_egg(speech_like, fs))

    print("=" * 60)
    print(f"RESULT: {len(PASS)} passed, {len(FAIL)} failed")
    if FAIL:
        print("FAILED:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    main()
