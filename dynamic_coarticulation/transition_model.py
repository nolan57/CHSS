# -*- coding: utf-8 -*-
"""TransitionModel v2 — EP-09 dynamic / coarticulation, geometry-derived formants.

Inputs:  phoneme A/B geometry+identity, context, duration, F0(t)
Outputs: F1(t), F2(t), F3(t), geometry trajectory (a44)

Identity rule (EP2-I04 / I3): endpoints keep their registered identity.
Coarticulation moves the articulation *path*; it never redefines either
phoneme's canonical formants_meas.

v2 (DR: docs/design/DSS_TransitionModel_Geometry_Derived_Formants_DR_2026-10-05.md,
SS12 finding "formant path is a cosmetic linear blend not derived from geometry"):

  * DEFAULT mode "geometry_derived": every planned geometry frame g(s) is
    evaluated through the runtime EXECUTE-side physics instrument — the
    Kelly–Lochbaum TractWaveguide impulse response, rfft, interpolated onto the
    reference frequency grid (80–8000 Hz, 10 Hz step) — and formants are picked
    with the envelope-maxima picker EP-11 uses on its H_wg_live observation
    stage (n=3). Frames with fewer than 3 detectable peaks (near-closure) get
    null (NaN) formants; coverage is reported by trajectory_metrics.
  * LEGACY mode "linear_blend": the v1 formant path (1-s)·fa + s·fb incl. the
    fake _consonant_locus scale factors — kept for A/B comparison only; no
    gate uses it by default.

This is EXECUTE-side realization planning (geometry → instantaneous formants of
the trajectory), NOT identity definition: identity authority stays formants_meas
(PCF-1). reference_acoustic / identity_factory are deliberately NOT imported
(EP-12 forbidden scan); tract.waveguide is runtime physics (allowed import).
The d_id comparison of solver-derived endpoints vs registered identity is
computed at gate level (verify_ep09 / verify_ep11), not here.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np


def smoothstep(u: float) -> float:
    u = min(1.0, max(0.0, float(u)))
    return u * u * (3.0 - 2.0 * u)


# ---------------------------------------------------------------------------
# Geometry-derived formant instrument (v2)
# ---------------------------------------------------------------------------
# Reference frequency grid: identical to ReferenceAcousticSolver().freqs as used
# by EP-11 for its H_wg_live observation stage (80–8000 Hz, 10 Hz step).
F_LO, F_HI, F_STEP = 80.0, 8000.0, 10.0
N_IMPULSE_SAMPLES = 8192  # identical to h_family.waveguide_H default


def _formant_peaks(freqs: np.ndarray, mag_db: np.ndarray, n: int = 3) -> List[float]:
    """Envelope-maxima formant picker.

    Verbatim mirror of reference_acoustic.solver._formants (the picker EP-11
    calls with n=3 via _obs_from_H). Duplicated here because dynamic_coarticulation
    must not import reference_acoustic (EP-12 forbidden scan). Same 1.0 dB local
    prominence rule, same ±5 sample window.
    """
    f = np.asarray(freqs)
    y = np.asarray(mag_db)
    peaks = []
    for i in range(1, y.size - 1):
        if y[i] > y[i - 1] and y[i] >= y[i + 1]:
            left = y[max(0, i - 5):i]
            right = y[i + 1:min(y.size, i + 6)]
            if left.size and right.size and y[i] - max(left.min(), right.min()) > 1.0:
                peaks.append(float(f[i]))
    return peaks[:n]


class _WaveguideFormantSolver:
    """Geometry frame → instantaneous formants via the runtime KL waveguide.

    Same instrument, family, solver settings and frequency grid as the EP-11
    H_wg_live observation stage (reference_acoustic.h_family.waveguide_H called
    with TractWaveguide defaults: unit glottal impulse, 8192 samples, float64),
    so v2 endpoint numbers are directly comparable to EP-11 observation d_id.
    reference_acoustic itself is NOT imported (EP-12); tract.waveguide is the
    runtime EXECUTE-side physics module.

    Deterministic: batched evaluation is bit-identical to single evaluation,
    and an instance-level cache keyed by the exact geometry float tuple makes
    repeated geometries (vowel endpoints, consonant loci) cheap without any
    call-order dependence.
    """

    def __init__(self) -> None:
        self.freqs = np.arange(F_LO, F_HI + 0.5 * F_STEP, F_STEP)
        self._cache: Dict[Tuple[float, ...], Optional[Tuple[float, float, float]]] = {}
        self._wg = None
        self.n_frames_evaluated = 0  # diagnostics (unique solver evaluations)
        self.n_cache_hits = 0

    def _ensure_wg(self):
        if self._wg is None:
            import torch
            from tract.waveguide import TractWaveguide
            self._wg = TractWaveguide()
            self._torch = torch
        return self._wg

    def _evaluate_batch(self, geoms: List[Tuple[float, ...]]
                        ) -> List[Optional[Tuple[float, float, float]]]:
        wg = self._ensure_wg()
        torch = self._torch
        areas = torch.tensor(np.asarray(geoms, dtype=np.float64),
                             dtype=torch.float64)
        src = torch.zeros(len(geoms), N_IMPULSE_SAMPLES, dtype=torch.float64)
        src[:, 0] = 1.0
        out = wg.forward(areas, src)
        spec = np.fft.rfft(out.detach().cpu().numpy(), axis=1)
        f_full = np.fft.rfftfreq(N_IMPULSE_SAMPLES, d=1.0 / wg.sample_rate)
        mags = np.abs(spec)
        results: List[Optional[Tuple[float, float, float]]] = []
        for row in mags:
            mag = np.interp(self.freqs, f_full, row, left=0.0, right=0.0)
            db = 20.0 * np.log10(mag + 1e-12)
            peaks = _formant_peaks(self.freqs, db, n=3)
            # closure frames: fewer than 3 detectable peaks → null formants
            results.append((peaks[0], peaks[1], peaks[2]) if len(peaks) >= 3 else None)
        return results

    def formants_many(self, geoms: Sequence[Sequence[float]]
                      ) -> List[Optional[Tuple[float, float, float]]]:
        """Solver formants for a list of geometry frames (cached, batched)."""
        keys = [tuple(float(x) for x in g) for g in geoms]
        missing = []
        seen = set()
        for k in keys:
            if k not in self._cache and k not in seen:
                seen.add(k)
                missing.append(k)
        if missing:
            self.n_frames_evaluated += len(missing)
            evaluated = self._evaluate_batch(missing)
            for k, r in zip(missing, evaluated):
                self._cache[k] = r
        else:
            self.n_cache_hits += len(keys)
        return [self._cache[k] for k in keys]

    def formants(self, geom: Sequence[float]) -> Optional[Tuple[float, float, float]]:
        return self.formants_many([geom])[0]


@dataclass(frozen=True)
class TransitionInput:
    phoneme_a: str
    phoneme_b: str
    geom_a: Tuple[float, ...]
    geom_b: Tuple[float, ...]
    # Declared endpoint identity targets. Vowel side: registered formants_meas
    # (PCF-1). Consonant side in v2: solver-derived locus formants (or None —
    # consonants carry no registered identity). Used by the linear_blend mode
    # and recorded in endpoint_identity; the geometry_derived formant PATH is
    # independent of these (solver-derived from geometry).
    formants_a: Optional[Tuple[float, float, float]] = None
    formants_b: Optional[Tuple[float, float, float]] = None
    duration_ms: float = 60.0
    f0_hz: float = 120.0
    frame_ms: float = 5.0
    context: str = "CV"
    label: str = ""


@dataclass
class TransitionTrajectory:
    """F(t) + geometry path. Endpoints carry registered identity (declared);
    endpoint_measured carries the solver-derived realization of the endpoint
    geometry (v2, may be null at closure)."""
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
    mode: str = "geometry_derived"

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "phoneme_a": self.phoneme_a,
            "phoneme_b": self.phoneme_b,
            "f0_hz": self.f0_hz,
            "duration_ms": self.duration_ms,
            "frame_ms": self.frame_ms,
            "context": self.context,
            "mode": self.mode,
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


class TransitionModel:
    """Deterministic smoothstep coarticulation (Level-3, EP-09 v2).

    mode="geometry_derived" (default): formant path derived from the planned
    geometry through the runtime KL waveguide instrument (see DR 2026-10-05).
    mode="linear_blend": legacy v1 formant path (independent blend of declared
    endpoint formants + fake consonant scale factors), kept for A/B only.
    """

    VERSION = "TransitionModel-v2-geometry-derived"
    MODES = ("geometry_derived", "linear_blend")

    def __init__(self, mode: str = "geometry_derived") -> None:
        if mode not in self.MODES:
            raise ValueError(f"unknown TransitionModel mode {mode!r}; "
                             f"expected one of {self.MODES}")
        self.mode = mode
        self._solver = _WaveguideFormantSolver() if mode == "geometry_derived" else None

    # ------------------------------------------------------------------
    def plan(self, tin: TransitionInput) -> TransitionTrajectory:
        dur = float(tin.duration_ms)
        dt = float(tin.frame_ms)
        n = max(2, int(round(dur / dt)))
        ga = np.asarray(tin.geom_a, dtype=np.float64)
        gb = np.asarray(tin.geom_b, dtype=np.float64)
        t_ms, s_list = [], []
        geom: List[List[float]] = []
        for i in range(n):
            u = i / (n - 1)
            s = smoothstep(u)
            g = (1.0 - s) * ga + s * gb
            t_ms.append(i * dt)
            s_list.append(s)
            geom.append([float(x) for x in g])

        if self.mode == "linear_blend":
            if tin.formants_a is None or tin.formants_b is None:
                raise ValueError("linear_blend mode requires declared endpoint "
                                 "formants (v1 behaviour)")
            fa = np.asarray(tin.formants_a, dtype=np.float64)
            fb = np.asarray(tin.formants_b, dtype=np.float64)
            F1, F2, F3 = [], [], []
            for s in s_list:
                f = (1.0 - s) * fa + s * fb
                F1.append(float(f[0]))
                F2.append(float(f[1]))
                F3.append(float(f[2]))
            meas_a = meas_b = None
        else:
            triples = self._solver.formants_many(geom)
            nan = float("nan")
            F1 = [t[0] if t is not None else nan for t in triples]
            F2 = [t[1] if t is not None else nan for t in triples]
            F3 = [t[2] if t is not None else nan for t in triples]
            # solver-derived realization of the endpoint geometries (cache hits)
            meas_a = self._solver.formants(tuple(float(x) for x in ga))
            meas_b = self._solver.formants(tuple(float(x) for x in gb))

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
            mode=self.mode,
            endpoint_identity={
                "A": {
                    "phoneme_id": tin.phoneme_a,
                    "formants_meas": list(tin.formants_a) if tin.formants_a is not None else None,
                    "component_id_unchanged": True,
                    "endpoint_measured": list(meas_a) if meas_a is not None else None,
                },
                "B": {
                    "phoneme_id": tin.phoneme_b,
                    "formants_meas": list(tin.formants_b) if tin.formants_b is not None else None,
                    "component_id_unchanged": True,
                    "endpoint_measured": list(meas_b) if meas_b is not None else None,
                },
                "rule": "context may move trajectory; MUST NOT redefine identity",
                "note": ("formants_meas = declared identity (vowel side: registered "
                         "PCF-1); endpoint_measured = solver-derived formants of the "
                         "endpoint geometry (v2 EXECUTE-side realization, null at "
                         "closure). d_id vs registered is computed at gate level."),
                "mode": self.mode,
            },
        )

    # ------------------------------------------------------------------
    def _consonant_locus(self, geom_v: Sequence[float],
                         formants_v: Optional[Sequence[float]] = None,
                         place: str = "labial"
                         ) -> Tuple[Tuple[float, ...], Optional[Tuple[float, float, float]]]:
        """Consonant carrier (not identity): constriction geometry construction.

        v2: formants come from the solver on the constriction geometry (null if
        undetectable at closure) — the v1 fake scale factors are dropped from
        the formant path. linear_blend mode keeps the v1 scaled factors for A/B.
        """
        geom_c = [float(x) for x in geom_v]
        if place == "labial":
            geom_c[-1] = min(geom_c[-1], 1.2e-4)
        elif place == "alveolar":
            geom_c[28] = min(geom_c[28], 1.5e-4)
        else:  # velar / default
            geom_c[12] = min(geom_c[12], 1.5e-4)
        if self.mode == "linear_blend":
            if formants_v is None:
                raise ValueError("linear_blend mode requires vowel formants")
            if place == "labial":
                formants_c = (float(formants_v[0]) * 0.85,
                              float(formants_v[1]) * 1.10,
                              float(formants_v[2]) * 1.05)
            elif place == "alveolar":
                formants_c = (float(formants_v[0]) * 0.90,
                              float(formants_v[1]) * 1.25,
                              float(formants_v[2]) * 1.10)
            else:
                formants_c = (float(formants_v[0]) * 0.95,
                              float(formants_v[1]) * 0.85,
                              float(formants_v[2]) * 1.05)
        else:
            formants_c = self._solver.formants(tuple(geom_c))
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
        elif self.mode == "linear_blend":
            formants_c = (
                float(formants_v[0]) * 0.85,
                float(formants_v[1]) * 1.10,
                float(formants_v[2]) * 1.05,
            )
        else:
            formants_c = self._solver.formants(
                tuple(float(x) for x in geom_c))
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


# Backwards-compat alias: pre-v2 gates imported this name. The class is now the
# v2 model (geometry-derived default); the v1 formant path lives behind
# mode="linear_blend".
TransitionModelV1 = TransitionModel


def trajectory_metrics(tr: TransitionTrajectory) -> Dict[str, Any]:
    """EP-09-3 contextual identity: endpoints + continuity + F0-invariance.

    v2: formants may be null (NaN) at near-closure frames. max_frame_jump_hz is
    computed over DETECTED consecutive frames only (nulls excluded; None if no
    detected consecutive pair exists); formant_coverage records the detected
    fraction (informational).
    """
    F1 = np.asarray(tr.F1, dtype=np.float64)
    F2 = np.asarray(tr.F2, dtype=np.float64)
    F3 = np.asarray(tr.F3, dtype=np.float64)

    def _max_jump(F: np.ndarray) -> Optional[float]:
        if F.size < 2:
            return 0.0
        pair_ok = np.isfinite(F[:-1]) & np.isfinite(F[1:])
        if not pair_ok.any():
            return None
        return float(np.max(np.abs(np.diff(F))[pair_ok]))

    def _end(F: np.ndarray) -> List[Optional[float]]:
        return [float(F[0]) if np.isfinite(F[0]) else None,
                float(F[-1]) if np.isfinite(F[-1]) else None]

    n = F1.size
    detected = np.isfinite(F1) & np.isfinite(F2) & np.isfinite(F3)
    n_detected = int(detected.sum())
    g0 = np.asarray(tr.geometry[0], dtype=np.float64)
    g1 = np.asarray(tr.geometry[-1], dtype=np.float64)
    return {
        "endpoint_F1": _end(F1),
        "endpoint_F2": _end(F2),
        "endpoint_F3": _end(F3),
        "max_frame_jump_hz": {"F1": _max_jump(F1), "F2": _max_jump(F2), "F3": _max_jump(F3)},
        "formant_coverage": (n_detected / n) if n else 0.0,
        "n_frames": int(n),
        "n_frames_detected": n_detected,
        "geometry_endpoint_delta_l2": float(np.linalg.norm(g1 - g0)),
        "monotonic_s": bool(all(tr.s[i] <= tr.s[i + 1] + 1e-12 for i in range(len(tr.s) - 1))),
        "f0_hz": tr.f0_hz,
    }
