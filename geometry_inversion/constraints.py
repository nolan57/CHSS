# -*- coding: utf-8 -*-
"""Physical constraints for geometry candidates (EP-G01…G04, G09)."""
from __future__ import annotations

from typing import Any, Dict

import numpy as np

MIN_AREA = 0.3e-4      # m^2 (physiological floor, matches D6)
MAX_AREA = 2.0e-3      # m^2 screen ceiling used in data03 a44_rt


def positivity(a44: np.ndarray) -> Dict[str, Any]:
    ok = bool(np.isfinite(a44).all() and (a44 > 0).all())
    return {"ok": ok, "min": float(a44.min()) if a44.size else None}


def tube_validity(a44: np.ndarray) -> Dict[str, Any]:
    ok = bool((a44 >= MIN_AREA * 0.5).all() and (a44 <= MAX_AREA * 1.5).all())
    return {"ok": ok, "min": float(a44.min()), "max": float(a44.max())}


def smoothness(a44: np.ndarray) -> Dict[str, Any]:
    d2 = np.diff(a44, 2)
    m = float(np.mean(d2 ** 2)) if d2.size else 0.0
    return {"ok": m < 1e-6, "mean_d2_sq": m}


def passivity(a44: np.ndarray) -> Dict[str, Any]:
    # area function of a passive tube: finite, positive, no NaN/Inf
    ok = bool(np.isfinite(a44).all() and (a44 > 0).all())
    return {"ok": ok, "reason": "finite positive area (lossy chain assumes passive)"}


def csa_stats(a44: np.ndarray) -> Dict[str, float]:
    return {
        "mean_csa_m2": float(np.mean(a44)),
        "min_csa_m2": float(np.min(a44)),
        "max_csa_m2": float(np.max(a44)),
        "range_csa_m2": float(np.max(a44) - np.min(a44)),
    }


def constraint_vector(a44: np.ndarray) -> Dict[str, Any]:
    return {
        "positivity": positivity(a44),
        "tube_validity": tube_validity(a44),
        "smoothness": smoothness(a44),
        "passivity": passivity(a44),
        "csa": csa_stats(a44),
    }


def all_hard_ok(cv: Dict[str, Any]) -> bool:
    return all(cv[k]["ok"] for k in ("positivity", "tube_validity", "passivity"))
