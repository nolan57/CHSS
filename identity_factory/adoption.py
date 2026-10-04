# -*- coding: utf-8 -*-
"""PCF adoption gate skeleton (EP-01-6 / later PCF-2 freeze).

IdentityFactory is OFFLINE. Runtime must never call into this module to
re-invert or mutate identity. Adoption = package enters Registry only after
IF-G01..G06 PASS + (later) identity regression vs incumbent + DR citation.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping

IF_GATES = (
    "IF-G01 Measurement provenance",
    "IF-G02 ObservationContext complete",
    "IF-G03 deterministic aggregation",
    "IF-G04 uncertainty present",
    "IF-G05 geometry provenance complete",
    "IF-G06 reproducible rebuild",
)

REVERSE_WRITE_FORBIDDEN = (
    "Renderer -> Identity",
    "Geometry -> Identity",
    "Source -> Identity",
    "Realization -> Identity",
    "Perception -> Identity",
    "Runtime -> IdentityFactory",
)


def adoption_allowed(gate_results: Mapping[str, bool]) -> Dict[str, Any]:
    """PCF generation is permitted only when all IF gates PASS."""
    missing = [g for g in IF_GATES if not gate_results.get(g, False)]
    return {
        "pc_f_generation_permitted": len(missing) == 0,
        "failed_or_missing": missing,
        "if_gates": list(IF_GATES),
        "note": "adoption also requires identity regression + DR citation before Registry",
    }


def authority_split() -> List[Dict[str, str]]:
    return [
        {"authority": "Measurement", "sole": "real-corpus measurement"},
        {"authority": "Identity", "sole": "phoneme identity (geo-lib formants_meas)"},
        {"authority": "Geometry", "sole": "physical geometry carrier (D6/D7)"},
        {"authority": "Renderer", "sole": "geometry+source -> audio (kl44)"},
        {"authority": "Perceptual", "sole": "human/contextual validation"},
    ]
