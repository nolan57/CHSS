# -*- coding: utf-8 -*-
"""MeasuredAcousticIdentity — unified measurement schema (EP-01-2).

Mandatory fields: F1/F2/F3 + per-formant uncertainty + regime tags.
BW/Q/F4 are progressive (diagnostic), not forced identity hard gates.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, List, Mapping, Optional, Tuple


@dataclass(frozen=True)
class WindowMeasurement:
    """One accepted analysis window (corpus record)."""
    sample_id: str
    window_id: str
    phoneme_id: str
    f1: float
    f2: float
    f3: float
    q_g: float
    n_frames: int
    rel_err: float
    singer: int = -1
    f0_bin: int = -1
    nasal: bool = False
    slot: int = -1
    bw1: Optional[float] = None
    bw2: Optional[float] = None
    bw3: Optional[float] = None
    quality: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class MeasuredAcousticIdentity:
    """Aggregated measured identity for one phoneme (canonical row)."""
    phoneme_id: str
    f1: float
    f2: float
    f3: float
    f1_unc: float
    f2_unc: float
    f3_unc: float
    f0_context: str
    speaker_id: str
    speaker_class: str
    register: str
    sample_id: str
    window_id: str
    measurement_method: str
    quality: float
    n_windows: int = 0
    # progressive / diagnostic (AM-2: not primary identity constraints yet)
    bw1: Optional[float] = None
    bw2: Optional[float] = None
    bw3: Optional[float] = None
    q1: Optional[float] = None
    q2: Optional[float] = None
    q3: Optional[float] = None
    f4: Optional[float] = None
    role: str = "canonical"
    extras: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["extras"] = dict(self.extras)
        d["field_roles"] = {
            "primary": ["f1", "f2", "f3"],
            "secondary_primary": ["bw1", "bw2", "bw3", "q1", "q2", "q3"],
            "diagnostic_conditional": ["f4"],
            "class_specific": ["zeros / anti-formants (deferred)"],
        }
        return d

    def positions(self) -> Tuple[float, float, float]:
        return (self.f1, self.f2, self.f3)
