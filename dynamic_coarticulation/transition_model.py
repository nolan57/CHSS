# -*- coding: utf-8 -*-
"""TransitionModel v1 — EP-09 dynamic / coarticulation.

Inputs:  phoneme A/B geometry+identity, context, duration, F0(t)
Outputs: F1(t), F2(t), F3(t), geometry trajectory (a44)

Identity rule (EP2-I04 / I3): endpoints keep their registered identity.
Coarticulation moves the articulation *path*; it never redefines either
phoneme's canonical formants_meas.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np


def smoothstep(u: float) -> float:
    u = min(1.0, max(0.0, float(u)))
    return u * u * (3.0 - 2.0 * u)


@dataclass(frozen=True)
class TransitionInput:
    phoneme_a: str
    phoneme_b: str
    geom_a: Tuple[float, ...]
    geom_b: Tuple[float, ...]
    formants_a: Tuple[float, float, float]
    formants_b: Tuple[float, float, float]
    duration_ms: float = 60.0
    f0_hz: float = 120.0
    frame_ms: float = 5.0
    context: str = "CV"
    label: str = ""


@dataclass
class TransitionTrajectory:
    """F(t) + geometry path. Endpoints carry registered identity."""
    label: str
    phoneme_a: str
    phoneme_b: str
    f0_hz: float
    duration_ms: float
    frame_ms: float
    t_ms: List[float]
    geometry: List[List[float]]
    F1: List[float]
    F2: List[float]
    F3: List[float]
    s: List[float]
    context: str = "CV"
    endpoint_identity: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "phoneme_a": self.phoneme_a,
            "phoneme_b": self.phoneme_b,
            "f0_hz": self.f0_hz,
            "duration_ms": self.duration_ms,
            "frame_ms": self.frame_ms,
            "context": self.context,
            "n_frames": len(self.t_ms),
            "t_ms": self.t_ms,
            "s": self.s,
            "F1": self.F1,
            "F2": self.F2,
            "F3": self.F3,
            "geometry_head": self.geometry[0] if self.geometry else None,
            "geometry_tail": self.geometry[-1] if self.geometry else None,
            "endpoint_identity": self.endpoint_identity,
        }


class TransitionModelV1:
    """Deterministic smoothstep coarticulation (Level-3 skeleton, EP-09 v1)."""

    VERSION = "TransitionModel-v1-smoothstep"

    def plan(self, tin: TransitionInput) -> TransitionTrajectory:
        dur = float(tin.duration_ms)
        dt = float(tin.frame_ms)
        n = max(2, int(round(dur / dt)))
        ga = np.asarray(tin.geom_a, dtype=np.float64)
        gb = np.asarray(tin.geom_b, dtype=np.float64)
        fa = np.asarray(tin.formants_a, dtype=np.float64)
        fb = np.asarray(tin.formants_b, dtype=np.float64)
        t_ms, s_list = [], []
        geom, F1, F2, F3 = [], [], [], []
        for i in range(n):
            u = i / (n - 1)
            s = smoothstep(u)
            g = (1.0 - s) * ga + s * gb
            f = (1.0 - s) * fa + s * fb
            t_ms.append(i * dt)
            s_list.append(s)
            geom.append([float(x) for x in g])
            F1.append(float(f[0]))
            F2.append(float(f[1]))
            F3.append(float(f[2]))
        return TransitionTrajectory(
            label=tin.label or f"{tin.phoneme_a}->{tin.phoneme_b}",
            phoneme_a=tin.phoneme_a,
            phoneme_b=tin.phoneme_b,
            f0_hz=float(tin.f0_hz),
            duration_ms=dur,
            frame_ms=dt,
            t_ms=t_ms,
            geometry=geom,
            F1=F1, F2=F2, F3=F3,
            s=s_list,
            context=tin.context,
            endpoint_identity={
                "A": {
                    "phoneme_id": tin.phoneme_a,
                    "formants_meas": list(tin.formants_a),
                    "component_id_unchanged": True,
                },
                "B": {
                    "phoneme_id": tin.phoneme_b,
                    "formants_meas": list(tin.formants_b),
                    "component_id_unchanged": True,
                },
                "rule": "context may move trajectory; MUST NOT redefine identity",
            },
        )

    def _consonant_locus(self, geom_v: Sequence[float],
                         formants_v: Sequence[float],
                         place: str = "labial") -> Tuple[Tuple[float, ...], Tuple[float, float, float]]:
        """Placeholder consonant carrier (not identity). Vowel is gated."""
        geom_c = [float(x) for x in geom_v]
        if place == "labial":
            geom_c[-1] = min(geom_c[-1], 1.2e-4)
            formants_c = (float(formants_v[0]) * 0.85,
                          float(formants_v[1]) * 1.10,
                          float(formants_v[2]) * 1.05)
        elif place == "alveolar":
            geom_c[28] = min(geom_c[28], 1.5e-4)
            formants_c = (float(formants_v[0]) * 0.90,
                          float(formants_v[1]) * 1.25,
                          float(formants_v[2]) * 1.10)
        else:  # velar / default
            geom_c[12] = min(geom_c[12], 1.5e-4)
            formants_c = (float(formants_v[0]) * 0.95,
                          float(formants_v[1]) * 0.85,
                          float(formants_v[2]) * 1.05)
        return tuple(geom_c), formants_c

    def plan_cv(self, vowel: str, geom_v: Sequence[float],
                formants_v: Sequence[float], f0_hz: float,
                consonant: str = "b",
                geom_c: Optional[Sequence[float]] = None,
                transition_ms: float = 60.0) -> TransitionTrajectory:
        """C→V: consonant locus → vowel identity (EP-09-1)."""
        place = {"b": "labial", "p": "labial", "m": "labial",
                 "d": "alveolar", "t": "alveolar", "n": "alveolar",
                 "g": "velar", "k": "velar"}.get(consonant, "labial")
        if geom_c is None:
            geom_c, formants_c = self._consonant_locus(geom_v, formants_v, place)
        else:
            formants_c = (
                float(formants_v[0]) * 0.85,
                float(formants_v[1]) * 1.10,
                float(formants_v[2]) * 1.05,
            )
        tin = TransitionInput(
            phoneme_a=consonant,
            phoneme_b=vowel,
            geom_a=tuple(float(x) for x in geom_c),
            geom_b=tuple(float(x) for x in geom_v),
            formants_a=formants_c,
            formants_b=tuple(float(x) for x in formants_v),
            duration_ms=float(transition_ms),
            f0_hz=float(f0_hz),
            context="CV",
            label=f"{consonant}{vowel}@{int(f0_hz)}",
        )
        return self.plan(tin)

    def plan_vc(self, vowel: str, geom_v: Sequence[float],
                formants_v: Sequence[float], f0_hz: float,
                consonant: str = "b",
                transition_ms: float = 60.0) -> TransitionTrajectory:
        """V→C: vowel identity → consonant locus (EP-09-2)."""
        place = {"b": "labial", "p": "labial", "m": "labial",
                 "d": "alveolar", "t": "alveolar", "n": "alveolar",
                 "g": "velar", "k": "velar"}.get(consonant, "labial")
        geom_c, formants_c = self._consonant_locus(geom_v, formants_v, place)
        tin = TransitionInput(
            phoneme_a=vowel,
            phoneme_b=consonant,
            geom_a=tuple(float(x) for x in geom_v),
            geom_b=geom_c,
            formants_a=tuple(float(x) for x in formants_v),
            formants_b=formants_c,
            duration_ms=float(transition_ms),
            f0_hz=float(f0_hz),
            context="VC",
            label=f"{vowel}{consonant}@{int(f0_hz)}",
        )
        return self.plan(tin)

    def plan_cvc(self, vowel: str, geom_v: Sequence[float],
                 formants_v: Sequence[float], f0_hz: float,
                 c1: str = "b", c2: str = "b",
                 hold_ms: float = 80.0,
                 transition_ms: float = 50.0) -> List[TransitionTrajectory]:
        """C→V hold → V→C (EP-09-2 CVC)."""
        place1 = {"b": "labial", "d": "alveolar", "g": "velar"}.get(c1, "labial")
        place2 = {"b": "labial", "d": "alveolar", "g": "velar"}.get(c2, "labial")
        g1, f1 = self._consonant_locus(geom_v, formants_v, place1)
        g2, f2 = self._consonant_locus(geom_v, formants_v, place2)
        segs = [
            self.plan(TransitionInput(
                phoneme_a=c1, phoneme_b=vowel,
                geom_a=g1, geom_b=tuple(float(x) for x in geom_v),
                formants_a=f1, formants_b=tuple(float(x) for x in formants_v),
                duration_ms=transition_ms, f0_hz=f0_hz, context="CVC",
                label=f"{c1}{vowel}{c2}@{int(f0_hz)}-onset",
            )),
            self.plan(TransitionInput(
                phoneme_a=vowel, phoneme_b=c2,
                geom_a=tuple(float(x) for x in geom_v), geom_b=g2,
                formants_a=tuple(float(x) for x in formants_v), formants_b=f2,
                duration_ms=hold_ms if hold_ms > 0 else transition_ms,
                f0_hz=f0_hz, context="CVC",
                label=f"{c1}{vowel}{c2}@{int(f0_hz)}-offset",
            )),
        ]
        return segs

    def plan_ccv(self, vowel: str, geom_v: Sequence[float],
                 formants_v: Sequence[float], f0_hz: float,
                 c1: str = "b", c2: str = "d",
                 transition_ms: float = 45.0) -> List[TransitionTrajectory]:
        """C1→C2→V onset cluster (EP-09-2 CCV)."""
        place1 = {"b": "labial", "d": "alveolar", "g": "velar"}.get(c1, "labial")
        place2 = {"b": "labial", "d": "alveolar", "g": "velar"}.get(c2, "labial")
        g1, f1 = self._consonant_locus(geom_v, formants_v, place1)
        g2, f2 = self._consonant_locus(geom_v, formants_v, place2)
        return [
            self.plan(TransitionInput(
                phoneme_a=c1, phoneme_b=c2,
                geom_a=g1, geom_b=g2,
                formants_a=f1, formants_b=f2,
                duration_ms=transition_ms, f0_hz=f0_hz, context="CCV",
                label=f"{c1}{c2}{vowel}@{int(f0_hz)}-cluster",
            )),
            self.plan(TransitionInput(
                phoneme_a=c2, phoneme_b=vowel,
                geom_a=g2, geom_b=tuple(float(x) for x in geom_v),
                formants_a=f2, formants_b=tuple(float(x) for x in formants_v),
                duration_ms=transition_ms, f0_hz=f0_hz, context="CCV",
                label=f"{c1}{c2}{vowel}@{int(f0_hz)}-nucleus",
            )),
        ]


def trajectory_metrics(tr: TransitionTrajectory) -> Dict[str, Any]:
    """EP-09-3 contextual identity: endpoints + continuity + F0-invariance."""
    F1 = np.asarray(tr.F1, dtype=np.float64)
    F2 = np.asarray(tr.F2, dtype=np.float64)
    F3 = np.asarray(tr.F3, dtype=np.float64)
    dF1 = np.max(np.abs(np.diff(F1))) if F1.size > 1 else 0.0
    dF2 = np.max(np.abs(np.diff(F2))) if F2.size > 1 else 0.0
    dF3 = np.max(np.abs(np.diff(F3))) if F3.size > 1 else 0.0
    g0 = np.asarray(tr.geometry[0], dtype=np.float64)
    g1 = np.asarray(tr.geometry[-1], dtype=np.float64)
    return {
        "endpoint_F1": [float(F1[0]), float(F1[-1])],
        "endpoint_F2": [float(F2[0]), float(F2[-1])],
        "endpoint_F3": [float(F3[0]), float(F3[-1])],
        "max_frame_jump_hz": {"F1": float(dF1), "F2": float(dF2), "F3": float(dF3)},
        "geometry_endpoint_delta_l2": float(np.linalg.norm(g1 - g0)),
        "monotonic_s": bool(all(tr.s[i] <= tr.s[i + 1] + 1e-12 for i in range(len(tr.s) - 1))),
        "f0_hz": tr.f0_hz,
    }
