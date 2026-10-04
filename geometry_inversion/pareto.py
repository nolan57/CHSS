# -*- coding: utf-8 -*-
"""Pareto filter — EP-04-4. Never collapse to one scalar-only winner."""
from __future__ import annotations

from typing import Any, Dict, List, Sequence

import numpy as np

from .candidates import GeometryCandidate


def _metrics(c: GeometryCandidate) -> np.ndarray:
    """Minimize: formant err, smoothness, |CSA range|, F3 collateral proxy, soft penalties."""
    sm = float(c.constraint_status.get("smoothness", {}).get("mean_d2_sq", 1.0))
    csa_r = float(c.constraint_status.get("csa", {}).get("range_csa_m2", 1.0))
    rel = float(c.objective_vector.get("rel_err_F1F2F3", 1.0))
    # F3 collateral: larger |a44| variation near front often moves F3 — use max-min front
    a44 = np.asarray(c.a44, dtype=np.float64)
    f3_coll = float(np.std(a44[-10:])) if a44.size >= 10 else 0.0
    hard_pen = 0.0 if (
        c.constraint_status.get("positivity", {}).get("ok")
        and c.constraint_status.get("tube_validity", {}).get("ok")
        and c.constraint_status.get("passivity", {}).get("ok")
    ) else 10.0
    return np.array([rel, sm, csa_r, f3_coll, hard_pen], dtype=np.float64)


def pareto_front(cands: Sequence[GeometryCandidate]) -> List[str]:
    if not cands:
        return []
    M = np.stack([_metrics(c) for c in cands], axis=0)
    n = M.shape[0]
    keep = []
    for i in range(n):
        dominated = False
        for j in range(n):
            if i == j:
                continue
            if np.all(M[j] <= M[i]) and np.any(M[j] < M[i]):
                dominated = True
                break
        if not dominated:
            keep.append(cands[i].candidate_id)
    return keep
