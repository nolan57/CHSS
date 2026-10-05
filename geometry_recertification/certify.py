# -*- coding: utf-8 -*-
"""C1-C5 certification checks (PRE-REGISTERED, DR 2026-10-05 §3 — no bars).

DR: docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md
Ratio-class only; absolute H(dB)/envelope targets excluded (Master Plan
§1.2 #1). Thresholds are frozen here exactly as pre-registered in the DR;
any change requires a DR amendment BEFORE re-execution.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from identity_factory.identity_set import d_id

# ---- pre-registered thresholds (DR §3) ------------------------------------
C1_D_ID_MAX = 0.10        # d_id scales (200, 300, 400), weights 0.7/0.3
C2_SPACING_REL_MAX = 0.05  # F2/F1 and F3/F2 relative residuals
C3_EO_RATIO_MIN = 0.90    # |F2_e - F2_o| / authority separation
C4_AREA_FLOOR = 0.3e-4    # a19 storage units (min area)
C3_NOT_APPLICABLE = ("a", "i", "u")


def spacing_residuals(picks: Sequence[float],
                      authority: Sequence[float]) -> Dict[str, float]:
    p, a = np.asarray(picks, float), np.asarray(authority, float)
    return {
        "f2f1_rel": float(abs(p[1] / p[0] - a[1] / a[0]) / (a[1] / a[0])),
        "f3f2_rel": float(abs(p[2] / p[1] - a[2] / a[1]) / (a[2] / a[1])),
    }


def check_c1(picks: Optional[Sequence[float]],
             authority: Sequence[float]) -> Dict[str, Any]:
    """d_id vs authority ≤ 0.10 (identity_set.d_id, scales 200/300/400)."""
    if picks is None or any(p is None for p in picks):
        return {"value": None, "max": C1_D_ID_MAX, "pass": False,
                "nondetection": True}
    val = float(d_id(list(picks), list(authority)))
    return {"value": round(val, 6), "max": C1_D_ID_MAX,
            "pass": bool(val <= C1_D_ID_MAX), "nondetection": False}


def check_c2(picks: Optional[Sequence[float]],
             authority: Sequence[float]) -> Dict[str, Any]:
    """Spacing-ratio residuals (F2/F1, F3/F2), each ≤ 0.05 relative."""
    if picks is None or any(p is None for p in picks):
        return {"f2f1_rel": None, "f3f2_rel": None,
                "max": C2_SPACING_REL_MAX, "pass": False}
    res = spacing_residuals(picks, authority)
    res["max"] = C2_SPACING_REL_MAX
    res["pass"] = bool(res["f2f1_rel"] <= C2_SPACING_REL_MAX
                       and res["f3f2_rel"] <= C2_SPACING_REL_MAX)
    return res


def check_c4(a19: Sequence[float], mean_abs_d2: float) -> Dict[str, Any]:
    """All areas finite, min ≥ 0.3e-4; A2 smoothness term recorded."""
    a = np.asarray(a19, dtype=np.float64)
    finite = bool(np.all(np.isfinite(a)))
    mn = float(a.min()) if finite else None
    return {
        "min_area": None if mn is None else round(mn, 12),
        "floor": C4_AREA_FLOOR,
        "all_finite": finite,
        "mean_abs_d2": round(float(mean_abs_d2), 12),
        "smoothness_term": "W_SMOOTH=1e-4 2nd-difference (A2 objective)",
        "pass": bool(finite and mn is not None and mn >= C4_AREA_FLOOR),
    }


def eo_pair_ratio(f2_e: Optional[float], f2_o: Optional[float],
                  authority_sep_hz: float) -> Optional[float]:
    """|F2_e - F2_o| / authority separation (the named residual)."""
    if f2_e is None or f2_o is None:
        return None
    return float(abs(f2_e - f2_o) / authority_sep_hz)


def pair_pass(ratio: Optional[float]) -> bool:
    return ratio is not None and ratio >= C3_EO_RATIO_MIN
