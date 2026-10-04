# -*- coding: utf-8 -*-
"""H-family unification — three transfer formulations on one frequency grid.

1. Webster-ABCD     (ReferenceAcousticSolver primary / EP-06 H_ref)
2. KL state-space   (independent resolvent of the same lattice recurrence)
3. TractWaveguide   (live impulse response — true renderer path)

EP-07 compares (3) vs (2) as the **same-family** identity gate, and
(3)/(2) vs (1) as **cross-family** (bridge-calibrated shape residual).
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np


def _shape_db(mag: np.ndarray) -> np.ndarray:
    m = mag / (np.mean(np.abs(mag)) + 1e-12)
    return 20.0 * np.log10(np.abs(m) + 1e-12)


def bridge_shape_residual(freqs: np.ndarray, mag_a: np.ndarray,
                          mag_b: np.ndarray) -> Dict[str, float]:
    """Fit gain + tilt (dB vs log10 f) to map a→b; return residual shape error.

    Absolute model-family gain/tilt is calibrated OUT; residual is the
    non-rigid shape disagreement that identity preservation cares about.
    """
    f = np.asarray(freqs, dtype=np.float64)
    a = 20 * np.log10(np.asarray(mag_a, dtype=np.float64) + 1e-12)
    b = 20 * np.log10(np.asarray(mag_b, dtype=np.float64) + 1e-12)
    x = np.log10(np.maximum(f, 1.0))
    # fit a + g*x ≈ b  →  residual = b - fit(a)
    A = np.stack([np.ones_like(x), x], axis=1)
    coef, *_ = np.linalg.lstsq(A, b - a, rcond=None)
    residual = (b - a) - (coef[0] + coef[1] * x)
    return {
        "bridge_gain_db": float(coef[0]),
        "bridge_tilt_db_per_dec": float(coef[1]),
        "residual_shape_lsd_db": float(np.sqrt(np.mean(residual ** 2))),
        "residual_shape_max_db": float(np.max(np.abs(residual))),
    }


def multi_band_rms(err_db: np.ndarray, freqs: np.ndarray,
                   bands=((0, 500), (500, 1500), (1500, 3000), (3000, 8000))
                   ) -> Dict[str, float]:
    out = {}
    for lo, hi in bands:
        m = (freqs >= lo) & (freqs < hi)
        out[f"{lo}-{hi}"] = (
            float(np.sqrt(np.mean(err_db[m] ** 2))) if m.any() else float("nan")
        )
    return out


def webster_H(a44: Sequence[float], freqs: np.ndarray) -> np.ndarray:
    from geometry_inversion.solver import chain_transfer_np
    return chain_transfer_np(np.asarray(a44, dtype=np.float64), freqs)


def kl_statespace_H(a44: Sequence[float], freqs: np.ndarray) -> np.ndarray:
    from reference_acoustic.solver import _kl_state_space_h
    return _kl_state_space_h(np.asarray(a44, dtype=np.float64), freqs)


def waveguide_H(a44: Sequence[float], freqs: np.ndarray,
                n_samples: int = 8192) -> np.ndarray:
    """Live TractWaveguide impulse → FFT → interpolate onto `freqs`."""
    import torch
    from tract.waveguide import TractWaveguide

    wg = TractWaveguide()
    areas = torch.tensor(np.asarray(a44, dtype=np.float64),
                         dtype=torch.float64).unsqueeze(0)
    y = wg.impulse_response(areas, n_samples=n_samples)
    y_np = y.detach().cpu().numpy().reshape(-1).astype(np.float64)
    sr = float(wg.sample_rate)
    n = y_np.size
    # rfft
    spec = np.fft.rfft(y_np)
    f_full = np.fft.rfftfreq(n, d=1.0 / sr)
    mag_full = np.abs(spec)
    mag = np.interp(freqs, f_full, mag_full, left=0.0, right=0.0)
    return mag


def compare_pair(freqs: np.ndarray, mag_a: np.ndarray, mag_b: np.ndarray,
                 name: str) -> Dict[str, Any]:
    err = _shape_db(mag_b) - _shape_db(mag_a)
    return {
        "pair": name,
        "raw_shape_lsd_db": float(np.sqrt(np.mean(err ** 2))),
        "multi_band_shape_db": multi_band_rms(err, freqs),
        "bridge": bridge_shape_residual(freqs, mag_a, mag_b),
    }
