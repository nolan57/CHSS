# -*- coding: utf-8 -*-
"""Forward chain + multi-start inversion (layer-1 F1/F2/F3 objective).

Physics mirror of data03_stg2_real_geo (validated lossy Webster chain).
Packaging-level: numpy only; not a Runtime inverter.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

try:
    from scipy.optimize import minimize as _minimize
except Exception:  # pragma: no cover
    _minimize = None

# 10-D articulator family (same bounds as data03_stg2_real_geo)
RANGES = np.array([
    [0.30, 2.50],    # go
    [2.50, 11.0],    # ph
    [0.40, 4.00],    # k
    [0.03, 0.95],    # tp
    [0.025, 0.30],   # tw
    [0.00, 6.50],    # td
    [0.03, 0.95],    # bp
    [0.025, 0.30],   # bw
    [0.00, 4.00],    # bd
    [0.02, 1.00],    # la
])
_NSEG = 44
_XS = np.linspace(0.0, 1.0, _NSEG)
_AREA_CM2 = (0.3, 12.0)
ZETA_REF = 1.0
FT_FINE = np.arange(150.0, 3951.0, 50.0)  # 50 Hz grid (EP-04 packaging speed)
MM = (FT_FINE >= 200.0) & (FT_FINE <= 3300.0)
W_SMOOTH = 5e-5
W_CLOSED = 0.15
_CLOSED_FLOOR = 0.5e-4


def artic_area(p: np.ndarray) -> np.ndarray:
    go, ph, k, tp, tw, td, bp, bw, bd, la = p
    base = go + (ph - go) * _XS ** k
    a = (base - td * np.exp(-((_XS - tp) ** 2) / (2 * tw ** 2))
         - bd * np.exp(-((_XS - bp) ** 2) / (2 * bw ** 2)))
    a += (_XS - 0.62).clip(0.0, 1.0) * 2.0 * la
    a[:1] = go
    a[-1] = max(0.4 + 6.0 * la, _AREA_CM2[0])
    return np.clip(a, _AREA_CM2[0], _AREA_CM2[1]) * 1e-4


def chain_transfer_np(areas: np.ndarray, freqs: np.ndarray, zeta: float = ZETA_REF):
    a = np.asarray(areas, dtype=np.float64).reshape(-1)
    f = np.asarray(freqs, dtype=np.float64)
    n = a.size
    dx = 0.175 / n
    kc = 2 * np.pi * f / 343.0 - 1j * (2 * np.pi * 9.0 / (2 * 343.0))
    cosk, sink = np.cos(kc * dx), np.sin(kc * dx)
    m11 = np.ones_like(f, dtype=np.complex128)
    m12 = np.zeros_like(f, dtype=np.complex128)
    m21 = np.zeros_like(f, dtype=np.complex128)
    m22 = np.ones_like(f, dtype=np.complex128)
    for i in range(n):
        z0 = 1.21 * 343.0 / a[i]
        n11 = cosk * m11 - 1j * z0 * sink * m21
        n12 = cosk * m12 - 1j * z0 * sink * m22
        n21 = -1j * sink / z0 * m11 + cosk * m21
        n22 = -1j * sink / z0 * m12 + cosk * m22
        m11, m12, m21, m22 = n11, n12, n21, n22
    omega = 2 * np.pi * f
    z_term = 1.21 * (1j * omega + 2 * np.pi * 9.0) / (zeta * a[-1])
    return 1.0 / (m11 - z_term * m21)


def chain_env(areas: np.ndarray) -> np.ndarray:
    h = chain_transfer_np(areas, FT_FINE)
    mag = np.abs(h)
    # light smoothing (3-point moving average)
    if mag.size >= 3:
        mag = np.convolve(mag, np.ones(3) / 3.0, mode="same")
    return 20 * np.log10(mag + 1e-12)


def env_formants(env: np.ndarray, n: int = 4) -> List[float]:
    e = env[MM]
    f = FT_FINE[MM]
    # local maxima
    idx = []
    for i in range(1, e.size - 1):
        if e[i] >= e[i - 1] and e[i] >= e[i + 1]:
            # prominence-ish
            left = e[max(0, i - 6):i]
            right = e[i + 1:min(e.size, i + 7)]
            if left.size and right.size and e[i] - max(left.min(), right.min()) > 1.0:
                idx.append(i)
    # also check edges of windows
    peaks = sorted(f[i] for i in idx)
    return peaks[:n]


def _obj(pn: np.ndarray, f_tgt: Sequence[float]) -> float:
    p = RANGES[:, 0] + np.clip(pn, 0.0, 1.0) * (RANGES[:, 1] - RANGES[:, 0])
    a44 = artic_area(p)
    env = chain_env(a44)
    fk = env_formants(env, n=len(f_tgt) + 1)
    if len(fk) < len(f_tgt):
        return 10.0
    l_form = float(np.mean([((a - b) / b) ** 2 for a, b in zip(fk, f_tgt)]))
    d2 = np.diff(a44, 2) / (1.0 / (a44.size - 1)) ** 2
    a_min = float(a44.min())
    l_closed = max(0.0, (_CLOSED_FLOOR - a_min) / _CLOSED_FLOOR) ** 2
    return l_form + W_SMOOTH * float(np.mean(d2 ** 2)) + W_CLOSED * l_closed


def _rel_err(a44: np.ndarray, f_tgt: Sequence[float]) -> float:
    env = chain_env(a44)
    fk = env_formants(env, n=len(f_tgt))
    if len(fk) < len(f_tgt):
        return float("inf")
    return float(np.mean([abs(a - b) / b for a, b in zip(fk, f_tgt)]))


def invert_multi(f_tgt: Sequence[float], n_start: int = 8, seed: int = 0,
                 maxiter: int = 400) -> List[Dict]:
    """Multi-start search — returns ALL finite local solutions (not just best)."""
    rng = np.random.RandomState(seed & 0x7FFFFFFF)
    starts = [np.full(10, 0.5)] + [rng.rand(10) for _ in range(n_start - 1)]
    out: List[Dict] = []
    for i, x0 in enumerate(starts):
        if _minimize is None:
            # crude fallback: evaluate start only
            p = RANGES[:, 0] + np.clip(x0, 0, 1) * (RANGES[:, 1] - RANGES[:, 0])
            a44 = artic_area(p)
            out.append({
                "x0_index": i, "a44": a44, "obj": float(_obj(x0, f_tgt)),
                "rel_err": _rel_err(a44, f_tgt), "solver": "start-eval-only",
            })
            continue
        r = _minimize(_obj, x0, args=(tuple(f_tgt),), method="Nelder-Mead",
                      options={"xatol": 1e-3, "fatol": 1e-8,
                               "maxiter": maxiter, "maxfev": 800})
        p = RANGES[:, 0] + np.clip(r.x, 0, 1) * (RANGES[:, 1] - RANGES[:, 0])
        a44 = artic_area(p)
        out.append({
            "x0_index": i, "a44": a44, "obj": float(r.fun),
            "rel_err": _rel_err(a44, f_tgt), "solver": "nelder-mead",
            "nit": int(getattr(r, "nit", 0)),
        })
    return out
