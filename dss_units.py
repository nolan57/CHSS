# -*- coding: utf-8 -*-
"""dss_units: consumer-boundary unit assertions (M3a finding 1 follow-up).

Review DR-2-REVIEW-002 requires the assertion message to show, in one glance:
the field name, the CLAIMED unit, the ACTUAL unit, the measured value range,
and the concrete instruction not to apply the conversion.

Registered defect this guards (dA9a_dimension_audit_out.json A2-MISNOMER):
    the fields named `a19_cm2` / `a44_cm2` STORE m^2
    (a44 range [8.965e-5, 6.226e-4] = [0.896, 6.226] cm^2 — plausible;
     the cm^2 reading would be 8.965e-9 m^2 — physically impossible)

The fields are NOT renamed (they are frozen identity fields); every consumer
boundary calls these asserts instead.
"""
from __future__ import annotations

import numpy as np

# physical plausibility band for human vocal-tract cross-sectional areas, m^2
AREA_M2_MIN = 1e-6      # 0.01 cm^2 (a very tight glottis-ish constriction)
AREA_M2_MAX = 1e-2      # 100 cm^2 (wide open lip aperture)


def assert_area_m2(values, field_name: str) -> np.ndarray:
    """Assert an area array is stored in m^2; raise a maximally-explicit error.

    The error message deliberately states the misnomer trap (review DR-2-REVIEW-002).
    """
    a = np.asarray(values, dtype=np.float64).reshape(-1)
    lo, hi = float(a.min()), float(a.max())
    if not (lo > AREA_M2_MIN and hi < AREA_M2_MAX):
        raise AssertionError(
            f"ASSERT {field_name} values in [{lo:.3e}, {hi:.3e}]\n"
            f"  -> expected m^2 (plausible human tract areas "
            f"[{AREA_M2_MIN:.0e}, {AREA_M2_MAX:.0e}] m^2)\n"
            f"  -> field name claims cm^2 but values are physically m^2 "
            f"(see dA9a_dimension_audit A2-MISNOMER)\n"
            f"  -> do NOT multiply by 1e-4; if you did, the result is "
            f"[{lo * 1e-4:.3e}, {hi * 1e-4:.3e}] m^2 which is physically "
            f"impossible\n"
            f"  -> the cm^2 reading of these values would be "
            f"[{lo * 1e4:.3f}, {hi * 1e4:.3f}] cm^2 (correct physical scale)")
    return a


def cm2_to_m2(v):
    """Explicit registry-figure conversion (registry really IS in cm^2)."""
    return np.asarray(v, dtype=np.float64) * 1e-4


def m2_to_cm2(v):
    """For reporting only — never feed the result back into solver paths."""
    return np.asarray(v, dtype=np.float64) * 1e4
