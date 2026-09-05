"""DSS Phase 2.5 — Enhancement Layer (non-black-box differentiable DSP blocks).

Chain (applied to the v6 output waveform, 16 kHz):
  B1 de-harsh low-shelf tilt      (tilt_gain_db <= 0, tilt_corner 1-3 kHz)
  B2 aspiration noise shaper      (g_n 0-0.15, bandpassed 1-4 kHz, envelope-following)
  B3 formant high-shelf           (shelf_gain_db 0-4, shelf_corner 2.5-4 kHz)
  B4 soft-knee compressor         (th 0.3-0.7, ratio 1.5-4)
  DC blocker

Pure numpy/scipy implementation (search path). A torch mirror for end-to-end
differentiable use is a future item; the blocks are standard IIR/static-curve
DSP so the port is mechanical.
"""
import math
import numpy as np
from scipy.signal import butter, lfilter

SR = 16000
PARAM_GRID = {
    "tilt_gain_db": (-3.0, 0.0),
    "tilt_corner":  (1000.0, 3000.0),
    "asp_gain":     (0.0, 0.15),
    "shelf_gain_db": (0.0, 4.0),
    "shelf_corner": (2500.0, 4000.0),
    "comp_th":      (0.3, 0.7),
    "comp_ratio":   (1.5, 4.0),
}
DEFAULTS = {"tilt_gain_db": -1.5, "tilt_corner": 2000.0, "asp_gain": 0.05,
            "shelf_gain_db": 2.0, "shelf_corner": 3200.0,
            "comp_th": 0.5, "comp_ratio": 2.5}


def _lp1(x, fc):
    """one-pole lowpass (scipy lfilter, state-based)."""
    a = 1.0 - math.exp(-2 * np.pi * fc / SR)
    return lfilter([a], [1, -(1 - a)], x)


def low_shelf(x, gain_db, corner):
    """first-order low shelf: boosts/cuts the low band by gain_db."""
    lp = _lp1(x, corner)
    return x + (10 ** (gain_db / 20) - 1.0) * lp


def high_shelf(x, gain_db, corner):
    """first-order high shelf: boosts the high band by gain_db."""
    lp = _lp1(x, corner)
    hp = x - lp
    return x + (10 ** (gain_db / 20) - 1.0) * hp


def bandpass(x, lo, hi):
    b, a = butter(2, [lo / (SR / 2), hi / (SR / 2)], btype="band")
    return lfilter(b, a, x)


def smooth(x, alpha):
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = alpha * v + (1 - alpha) * acc
        y[i] = acc
    return y


def aspiration(x, gain, seed=99):
    """envelope-following bandpassed noise (1-4 kHz), gain 0-0.15."""
    if gain <= 0:
        return np.zeros_like(x)
    rng = np.random.RandomState(seed)
    n = rng.randn(len(x))
    nb = bandpass(n, 1000.0, 4000.0)
    env = smooth(np.abs(x), 0.05)
    env = env / (env.max() + 1e-12)
    return gain * nb * env


def soft_comp(x, th, ratio):
    """soft-knee compressor on the smoothed envelope (th in RMS units)."""
    env = np.sqrt(smooth(x ** 2, 0.1) + 1e-12)
    over = np.maximum(env - th, 0.0)
    gain = (th + over / ratio) / (env + 1e-12)
    return x * gain


def enhance(x, p, seed=99):
    """apply the full chain. p: dict with the 7 parameters."""
    x = np.asarray(x, dtype=np.float64)
    y = low_shelf(x, p["tilt_gain_db"], p["tilt_corner"])
    y = y + aspiration(y, p["asp_gain"], seed)
    y = high_shelf(y, p["shelf_gain_db"], p["shelf_corner"])
    y = soft_comp(y, p["comp_th"], p["comp_ratio"])
    y = y - y.mean()             # DC blocker
    pk = np.abs(y).max()
    if pk > 0.99:                # peak guard (gates: no clipping)
        y = y * (0.99 / pk)
    return y
