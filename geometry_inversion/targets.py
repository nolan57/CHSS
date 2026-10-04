# -*- coding: utf-8 -*-
"""Inversion targets — F1/F2/F3 layer only (EP-04-3).

BW/Q are EP-03 DIAGNOSTIC_ONLY and MUST NOT enter the production objective
until a later reliability pass + A3 challenger DR.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Optional, Sequence, Tuple


@dataclass(frozen=True)
class InversionTarget:
    """Layer-1 acoustic target (measured identity)."""
    phoneme_id: str
    f1: float
    f2: float
    f3: float
    source: str = "geo-lib formants_meas"
    f0_context: str = "observation-only"
    q_g: float = 1.0
    # layered objective: layer 1 active; 2–4 inactive in EP-04
    active_layers: Tuple[int, ...] = (1,)
    bw: Optional[Tuple[float, float, float]] = None  # diagnostic, not objective
    note: str = "EP-04 production objective = F1/F2/F3 only"

    def formants(self) -> Tuple[float, float, float]:
        return (self.f1, self.f2, self.f3)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["active_layers"] = list(self.active_layers)
        d["objective"] = {
            "layer1_F1F2F3": True,
            "layer2_BWQ": False,   # EP-03: not promoted
            "layer3_Hf": False,
            "layer4_dynamic": False,
        }
        return d
