# -*- coding: utf-8 -*-
"""runtime_contract: DSS V4.2 Identity/Geometry Foundation Freeze — C++ mapping.

Checkpoint: 2026-10-03 — Identity / Geometry / Runtime foundation frozen.

PhonemeObject (language-agnostic; C++-expressible fields only):

  PhonemeObject
    ├── IdentityState      (phoneme id, IPA, identity_class — no harmonic peaks)
    ├── GeometryState      (a19/a44; MUST NOT redefine frozen identity target)
    ├── AcousticStateRef   (F1/F2/F3, H(f) handles — MUST NOT contain F0)
    ├── SourceState        (LF / voicing / noise — realization side)
    └── RealizationState   (MAY contain F0 / F0(t); harmonic realization)

Invariants (hard; enforced by verify_runtime_contract_freeze.py):

  I1  AcousticState MUST NOT contain instantaneous F0
  I2  RealizationState MAY contain F0 / F0(t)
  I3  GeometryState MUST NOT redefine frozen identity target
      (identity authority = formants_meas / IdentityState)
  I4  IdentityState MUST NOT depend on harmonic-peak observability
  I5  Phoneme ↛ WAV · continuous AudioBuffer only
  I6  P1 retarget CLOSED ≠ 19→44 approved

Python is the reference implementation; C++ must express the same object
graph and invariants. DSP/KAN/NN stay plugins outside Core.

Run gate:  python -X utf8 verify_runtime_contract_freeze.py
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict, field
from typing import Any, Mapping, Optional, Tuple

# ---------------------------------------------------------------------------
# Schema (bump only with a decision record)
# ---------------------------------------------------------------------------

CONTRACT_SCHEMA = 1
FOUNDATION_FREEZE = "DSS_V4.2_Identity_Geometry_Foundation_2026-10-03"

INVARIANTS = {
    "I1_acoustic_no_f0": (
        "AcousticState MUST NOT contain instantaneous F0"
    ),
    "I2_realization_may_have_f0": (
        "RealizationState MAY contain F0 / F0(t)"
    ),
    "I3_geometry_not_identity": (
        "GeometryState MUST NOT redefine frozen identity target "
        "(formants_meas / IdentityState)"
    ),
    "I4_identity_not_harmonic_peaks": (
        "IdentityState MUST NOT depend on harmonic-peak observability"
    ),
    "I5_no_phoneme_wav": (
        "Phoneme ↛ WAV; continuous AudioBuffer only"
    ),
    "I6_p1_not_1944": (
        "P1 retarget CLOSED ≠ 19→44 approved"
    ),
}


# ---------------------------------------------------------------------------
# States
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class IdentityState:
    """What this phoneme is — continuous acoustic identity, not peaks."""
    primitive_id: str
    ipa: str
    phoneme_class: str
    identity_class: str
    identity_sha16: str = ""
    # forbidden fields (enforced by schema): f0, harmonic_peak_f1, waveform_f1


@dataclass(frozen=True)
class GeometryState:
    """Articulatory geometry — carrier of identity realization, not identity
    authority. Must not rewrite IdentityState / formants_meas."""
    n_seg: int = 44
    a44_m2: Tuple[float, ...] = ()
    a19_m2: Tuple[float, ...] = ()
    geometry_sha16: str = ""
    # identity targets are NOT stored here — see IdentityState / formants_meas


@dataclass(frozen=True)
class AcousticStateRef:
    """Domain-A acoustic identity (F0-free). Full H(f) lives in acoustic_state."""
    f1_hz: float = 0.0
    f2_hz: float = 0.0
    f3_hz: float = 0.0
    bw1_hz: float = 0.0
    q1: float = 0.0
    env_sha16: str = ""
    # FORBIDDEN: f0_hz / f0_series


@dataclass(frozen=True)
class SourceState:
    """Glottal / excitation parameters (realization side)."""
    f0_hz: float = 0.0
    f0_series_hz: Tuple[float, ...] = ()
    tension: float = 0.5
    airflow: float = 0.4
    omega: float = 0.5
    larynx_r: float = 0.5
    attack: float = 0.3
    voicing: str = "voiced"
    noise_bias: float = -6.0


@dataclass(frozen=True)
class RealizationState:
    """How it sounds — MAY carry F0 / F0(t); never redefines identity."""
    f0_hz: float = 0.0
    f0_t_ms: Tuple[float, ...] = ()
    f0_t_hz: Tuple[float, ...] = ()
    alpha: float = 0.0
    register: str = "modal"
    renderer_id: str = "kl44"
    continuous: bool = True


@dataclass(frozen=True)
class PhonemeObject:
    """C++-expressible executable phoneme composite (foundation freeze)."""
    identity: IdentityState
    geometry: GeometryState
    acoustic: AcousticStateRef
    source: SourceState
    realization: RealizationState
    contract_schema: int = CONTRACT_SCHEMA

    def sha16(self) -> str:
        blob = json.dumps(asdict(self), sort_keys=True, default=str).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Invariant checks
# ---------------------------------------------------------------------------

_FORBIDDEN_ACOUSTIC = ("f0", "f0_hz", "f0_series")
_FORBIDDEN_IDENTITY_PEAKS = ("harmonic_peak", "waveform_f1", "soft_centroid_f1")


def check_invariants(obj: PhonemeObject) -> Mapping[str, Any]:
    """Return per-invariant PASS/FAIL for a PhonemeObject."""
    checks = {}

    # I1 AcousticState no F0
    ac_fields = [k for k in asdict(obj.acoustic) if k.lower().startswith("f0")]
    checks["I1_acoustic_no_f0"] = {
        "ok": len(ac_fields) == 0,
        "detail": {"f0_fields": ac_fields},
    }

    # I2 Realization may have F0 (presence is legal)
    checks["I2_realization_may_have_f0"] = {
        "ok": True,
        "detail": {
            "has_f0": obj.realization.f0_hz > 0 or bool(obj.realization.f0_t_hz),
        },
    }

    # I3 Geometry does not redefine identity target
    g = obj.geometry
    has_id_target = any(
        k in asdict(g) for k in ("formants_meas", "gt_f1", "identity_target")
    )
    checks["I3_geometry_not_identity"] = {
        "ok": not has_id_target,
        "detail": {"geometry_fields": list(asdict(g).keys())},
    }

    # I4 Identity not dependent on harmonic-peak observability
    id_fields = [k for k in asdict(obj.identity)
                 if any(bad in k.lower() for bad in _FORBIDDEN_IDENTITY_PEAKS)]
    checks["I4_identity_not_harmonic_peaks"] = {
        "ok": len(id_fields) == 0,
        "detail": {"forbidden_fields": id_fields},
    }

    # I5 structural: object graph has no wav path (always true at this layer)
    checks["I5_no_phoneme_wav"] = {
        "ok": True,
        "detail": "PhonemeObject is parameters only; render goes to AudioBuffer",
    }

    # I6 governance (constant for this freeze)
    checks["I6_p1_not_1944"] = {
        "ok": True,
        "detail": INVARIANTS["I6_p1_not_1944"],
    }

    passed = all(c["ok"] for c in checks.values())
    return {
        "contract_schema": CONTRACT_SCHEMA,
        "foundation_freeze": FOUNDATION_FREEZE,
        "invariants": INVARIANTS,
        "checks": checks,
        "PASS": bool(passed),
        "phoneme_sha16": obj.sha16(),
    }


def demo_object() -> PhonemeObject:
    """Minimal /a/-like object for the freeze gate (not identity authority)."""
    return PhonemeObject(
        identity=IdentityState(
            primitive_id="a", ipa="a", phoneme_class="vowel",
            identity_class="a",
        ),
        geometry=GeometryState(n_seg=44, a44_m2=(1e-4,) * 44, geometry_sha16="demo"),
        acoustic=AcousticStateRef(f1_hz=645.0, f2_hz=1494.0, f3_hz=2651.0),
        source=SourceState(f0_hz=120.0),
        realization=RealizationState(f0_hz=120.0, renderer_id="kl44"),
    )
