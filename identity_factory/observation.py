# -*- coding: utf-8 -*-
"""ObservationContext — measurement regime; F0 is NOT identity (EP-01-3)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Optional, Tuple


@dataclass(frozen=True)
class ObservationContext:
    """How a measurement was taken. Identity must never depend on F0."""
    f0_regime: str                    # e.g. "opencpop-mixed", "low", "mid"
    measurement_method: str           # e.g. "LPC18-root-median"
    window_ms: Tuple[float, float]    # analysis window range used
    snr_db: Optional[float] = None
    speaker_id: str = "multi"
    speaker_class: str = "unknown"
    register: str = "modal"
    recording_condition: str = "studio-singing"
    sample_rate_hz: int = 16000
    extra: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["window_ms"] = list(self.window_ms)
        d["extra"] = dict(self.extra)
        # hard invariant documentation
        d["invariant"] = "F0 != identity; F0 = observation/realization context"
        return d

    def is_complete(self) -> bool:
        return bool(self.f0_regime) and bool(self.measurement_method) \
            and len(self.window_ms) == 2 and bool(self.speaker_class)
