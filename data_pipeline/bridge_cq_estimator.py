"""Bridge estimator (Track A → Track B confluence): audio → closure-quotient
proxy, CALIBRATED on AVID (where EGG ground truth exists) and APPLIED to
singing audio (Track B / OpenSinger-Opencpop).

Design (DATA-02/03 scope, scaffolded here):
  1. Features (per 100-ms frame, matching M5 frame rate): spectral centroid,
     rolloff, flatness, HNR proxy, envelope stats, LF-band energy ratio —
     all numpy/scipy, differentiable-free (estimator is an offline labeler,
     not part of the synthesis chain).
  2. Calibrator: ridge regression / small GBDT from features → EGG-measured
     CQ, trained on Track A speakers (held-out speakers for validation).
  3. Application: predict CQ curves on Track B singing audio → frame-wise
     bio-feature labels with an UNCERTAINTY flag (acoustic inversion of CQ
     is noisier than direct EGG — every derived label carries this caveat,
     per A5/A7 reporting rules).
  4. Validation gates (before any OpenSinger label is trusted):
     a. within-AVID cross-speaker CQ prediction r >= 0.5 (held-out speakers)
     b. calibrated-vs-EGG MAE reported per speaker
     c. domain-shift check on Track B (feature distributions compared)

This file provides the feature extractor + regression scaffold; the training
run executes once the Track A 10-speaker batch finishes downloading.
"""
import os
import sys

import numpy as np
from scipy.signal import stft

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from egg_features import cycle_features  # EGG-side ground truth extractor

FRAME = int(0.1 * 44100)  # 100 ms frames @ 44.1 kHz


def acoustic_features(y, fs):
    """Frame-wise acoustic features for the CQ proxy (numpy/scipy only)."""
    f, t, Z = stft(y, fs=fs, nperseg=2048, noverlap=2048 - FRAME // 8)
    mag = np.abs(Z)
    freqs = f[:, None]
    cent = (freqs * mag).sum(0) / (mag.sum(0) + 1e-12)
    cum = np.cumsum(mag, axis=0)
    rolloff = f[np.argmax(cum >= 0.85 * cum[-1], axis=0)]
    power = mag ** 2
    flat = np.exp(2 * np.mean(np.log(mag + 1e-12), axis=0)) / \
        (np.mean(power, axis=0) + 1e-12)
    rms = np.sqrt(np.mean(y ** 2))
    feats = np.stack([cent, rolloff, flat, np.full_like(cent, rms)],
                     axis=1)  # [T, 4]
    return feats, t


def calibrate(speech_list, cq_list, alpha=1.0):
    """Ridge calibration on Track A. speech_list: [N] feature matrices;
    cq_list: [N] frame-aligned EGG CQ curves. Returns (w, b, stats)."""
    X = np.concatenate(speech_list)
    Y = np.concatenate(cq_list)
    n = min(len(X), len(Y))
    X, Y = X[:n], Y[:n]
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Xz = (X - mu) / sd
    A = Xz.T @ Xz + alpha * np.eye(Xz.shape[1])
    w = np.linalg.solve(A, Xz.T @ Y)
    b = Y.mean() - Xz @ w
    pred = Xz @ w + b
    r = float(np.corrcoef(pred, Y)[0, 1])
    return {"w": w, "b": b, "mu": mu, "sd": sd, "r_train": r}


def predict_cq(feats, model):
    z = (feats - model["mu"]) / model["sd"]
    return z @ model["w"] + model["b"]


if __name__ == "__main__":
    print(__doc__)
    print("scaffold ready — run calibrate() after the Track A batch lands")
