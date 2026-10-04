# -*- coding: utf-8 -*-
"""Aggregation — q_g-weighted, deterministic (EP-01-4, IF-G03).

q_g is retained as:
  - aggregation weight
  - inversion confidence
  - geometry uncertainty contribution
Never discarded.
"""
from __future__ import annotations

from typing import Dict, List, Mapping, Sequence, Tuple

import numpy as np


def _w_median(x: np.ndarray, w: np.ndarray) -> float:
    """Deterministic weighted median (O(n log n), no RNG)."""
    if x.size == 0:
        return float("nan")
    if x.size == 1 or float(np.sum(w)) <= 0:
        return float(np.median(x))
    order = np.argsort(x, kind="mergesort")
    xs, ws = x[order], w[order]
    c = np.cumsum(ws)
    half = 0.5 * c[-1]
    idx = int(np.searchsorted(c, half, side="left"))
    idx = min(idx, xs.size - 1)
    return float(xs[idx])


def _w_iqr(x: np.ndarray, w: np.ndarray) -> float:
    if x.size < 2:
        return 0.0
    if float(np.sum(w)) <= 0:
        return float(np.percentile(x, 75) - np.percentile(x, 25))
    order = np.argsort(x, kind="mergesort")
    xs, ws = x[order], w[order]
    c = np.cumsum(ws)
    total = c[-1]
    def _q(p: float) -> float:
        i = int(np.searchsorted(c, p * total, side="left"))
        return float(xs[min(i, xs.size - 1)])
    return _q(0.75) - _q(0.25)


def aggregate_formants(
    formants: Sequence[Sequence[float]],
    q_g: Sequence[float],
) -> Dict[str, float]:
    """q_g-weighted median F1..F3 + IQR uncertainty + quality.

    Deterministic given the input order (mergesort + fixed formulas).
    """
    f = np.asarray(formants, dtype=np.float64)
    w = np.asarray(q_g, dtype=np.float64)
    if f.ndim != 2 or f.shape[1] != 3 or f.shape[0] != w.shape[0]:
        raise ValueError("formants (N,3) and q_g (N,) must align")
    out: Dict[str, float] = {
        "n_windows": int(f.shape[0]),
        "q_g_sum": float(w.sum()),
        "q_g_mean": float(w.mean()) if w.size else 0.0,
        "quality": float(w.mean()) if w.size else 0.0,
    }
    names = ("f1", "f2", "f3")
    for k, name in enumerate(names):
        out[name] = _w_median(f[:, k], w)
        out[f"{name}_unc"] = _w_iqr(f[:, k], w)
    return out


def qg_roles(q_g: Sequence[float]) -> Dict[str, float]:
    """EP-01-4: q_g must not be lost — record its three roles."""
    w = np.asarray(q_g, dtype=np.float64)
    return {
        "aggregation_weight": float(w.mean()) if w.size else 0.0,
        "inversion_confidence_mean": float(w.mean()) if w.size else 0.0,
        "geometry_uncertainty_contribution": float(1.0 - (w.mean() if w.size else 0.0)),
        "n_records": int(w.size),
    }
