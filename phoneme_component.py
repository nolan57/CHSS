# -*- coding: utf-8 -*-
"""phoneme_component: C0.1 schema — frozen data + contract layer (no NN).

D3 is the frozen basis for this architectural transition:

  F_representation != empty
  R_NSF(F_representation) not-subset F_identity
  h_P13 != h_peak

Therefore the Component identity contract exists independently of the Renderer.
The Renderer is a realization backend, not the identity authority.

Hard layer rules:
  Component           — what this phoneme is
  Identity Contract   — which phoneme is this (above Renderer)
  Physical Contract   — do geometry / articulation constraints hold
  Realization Contract— does a given Renderer preserve identity
  Renderer            — how it sounds (realization / texture only)
  Observable          — measure audio under a declared regime (F0, harmonic spacing)
  Acceptance          — judges only; FAIL -> ABORT

  Component validity  !=  Renderer certification
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Mapping, Optional, Protocol, Sequence, Tuple

# ---------------------------------------------------------------------------
# Frozen constants (bind to existing hard locks)
# ---------------------------------------------------------------------------

GEOMETRY_CONTRACT = "D6/D7 19-node B-spline -> GeometryAdapter 44-seg"
N_A19 = 19
N_A44 = 44
MIN_AREA_CM2 = 0.3e-4
# A12: the residual-form bound. The ceiling is a PER-COMPONENT declared
# parameter (`ArticulationSpec.a12_alpha_max`); its default is not a policy
# lock since 2026-12-12 (charter 1.0 §7 item 3). It must equal
# m6_resnet.ALPHA_MAX — `verify_smoke.py` / `verify_contract.py` (A12_RESIDUAL).
A12_ALPHA_MAX = 0.3
IDENTITY_SAFE_ALPHA_OBS = 0.1
FORBIDDEN_IDENTITY_AUTHORITY = "CoreArtic conditional-mean targets"
IDENTITY_AUTHORITY = "geo-lib"

RENDERER_BACKENDS = frozenset({"unbound", "R0", "R1", "R2", "NSF", "KL", "hybrid"})
PHONEME_CLASSES = frozenset({
    "vowel", "stop", "nasal", "fricative", "affricate", "approximant", "aspirate",
})

COMPONENT_ID_RE = re.compile(
    r"^(?P<ns>[a-z0-9_]+)::(?P<phoneme>[^:]+)::(?P<version>[^:]+)$"
)

# D3 standing state (not re-derived here)
D3_STATE = {
    "D3-R0": "CLOSED / NON-EMPTY",
    "D3-R0.1": "CLOSED / PIPELINE",
    "D3-R0.2": "CLOSED / OBSERVABLE-REGIME",
    "D3-R1": "CLOSED / NO-PARETO",
    "D3-R2": "HOLD",
    "D3-R2_entry": "renderer-independent identity contract",
}

# Acceptance Principle (freeze record §8): three distinct layers.
ACCEPTANCE_PRINCIPLE = (
    "Optimization proxy != Physical observable != Perceptual acceptance. "
    "Every production gate MUST run at least one independent acceptance "
    "estimator outside the training loop after parameters are frozen. "
    "IG-3 judges only: FAIL -> ABORT."
)
IDENTITY_GUARD_POLICY = "ABORT if identity_degradation > threshold"


# ---------------------------------------------------------------------------
# Specs (C0.1)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class IdentitySpec:
    """What this phoneme IS — language identity, not speaker texture."""
    language: str
    phoneme: str
    phoneme_class: str
    features: Mapping[str, str]
    authority: str = IDENTITY_AUTHORITY
    forbidden_authority: str = FORBIDDEN_IDENTITY_AUTHORITY
    coreartic_role: str = "estimator_only"


@dataclass(frozen=True)
class PhysicalSpec:
    """Geometry + measured physical signature (geo-lib authority)."""
    contract: str
    a19_cm2: Tuple[float, ...]
    a44_cm2: Tuple[float, ...]
    source: str
    formants_meas_hz: Mapping[str, Optional[float]]
    relative_targets: Mapping[str, float]
    n_windows: int = 0
    nodes: int = N_A44


@dataclass(frozen=True)
class ArticulationSpec:
    """Constraints the physical realization must satisfy."""
    min_area_cm2: float = MIN_AREA_CM2
    passivity: bool = True
    # Singing production coverage (2026-10-03 freeze): 80–700 Hz
    valid_f0_range: Tuple[float, float] = (80.0, 700.0)
    f0_phase1_grid: Tuple[float, ...] = (
        100.0, 120.0, 160.0, 200.0, 250.0, 300.0, 385.0, 500.0, 600.0, 700.0,
    )
    a12_alpha_max: float = A12_ALPHA_MAX
    identity_safe_alpha_obs: float = IDENTITY_SAFE_ALPHA_OBS
    context_may_change: Tuple[str, ...] = (
        "F0", "duration", "energy", "formant_trajectory",
        "articulation_trajectory", "transition_timing", "micro_timbre",
    )
    context_must_not_change: Tuple[str, ...] = (
        "phoneme_id", "canonical_identity_class",
        "fundamental_acoustic_identity", "articulation_constraints",
    )


@dataclass(frozen=True)
class RendererBinding:
    """One realization backend bound to this component. May be many."""
    backend: str
    binding: str
    status: str = "unbound"          # unbound | bound | certified | conditional | fail
    role: str = "realization_only"
    note: str = ""


@dataclass(frozen=True)
class ObservationContext:
    """Observables are regime-dependent (D3-R0.2). Never a bare get_f1(audio)."""
    f0: float
    signal_regime: str = "harmonic"          # harmonic | noise | mixed
    harmonic_spacing_hz: float = 0.0
    expected_resolution_hz: float = 50.0
    alpha: float = 0.0
    register: str = "modal"
    note: str = ""


@dataclass(frozen=True)
class Observation:
    contract_id: str
    values: Mapping[str, Any]
    context: ObservationContext
    identifiable: bool = True
    grade: str = "diagnostic"       # diagnostic | acoustic | production


@dataclass(frozen=True)
class CertificationCell:
    test_id: str
    status: str                     # PASS | CONDITIONAL | FAIL | OBSERVABLE-LIMITED | NOT_CERTIFIED
    detail: str = ""


@dataclass(frozen=True)
class CertificationReport:
    renderer_id: str
    component_id: str
    cells: Tuple[CertificationCell, ...]
    # Overall is NEVER a bare PASS/FAIL of the Component
    identity_preservation: str = "NOT_CERTIFIED"
    geometry_compatibility: str = "NOT_CERTIFIED"
    speaker_adaptation: str = "NOT_CERTIFIED"


# ---------------------------------------------------------------------------
# Three contracts (C0.3 / C0.4 / Realization)
# ---------------------------------------------------------------------------

class IdentityContract:
    """Which phoneme is this? Pluggable — Component identity != one estimator."""

    contract_id: str = "IdentityContract"
    grade: str = "diagnostic"

    def evaluate(self, observation: Mapping[str, Any]) -> Mapping[str, Any]:
        raise NotImplementedError

    def validate(self, observation: Mapping[str, Any]) -> Mapping[str, Any]:
        """Alias kept for the D3-R2 call shape: component.identity_contract.validate(...)."""
        return self.evaluate(observation)

    def explain(self) -> str:
        return self.contract_id


class P13IdentityContract(IdentityContract):
    """Soft-centroid / P1.3 family. Training-proxy grade — NOT production acceptance."""
    contract_id = "P13IdentityContract"
    grade = "diagnostic"

    def evaluate(self, observation: Mapping[str, Any]) -> Mapping[str, Any]:
        f1 = observation.get("F1")
        f2 = observation.get("F2")
        target = observation.get("target") or {}
        tol_f1 = float(observation.get("tol_f1", 200.0))
        ok = True
        detail = {}
        if f1 is not None and target.get("F1") is not None:
            d1 = abs(float(f1) - float(target["F1"]))
            detail["dF1"] = d1
            ok = ok and d1 <= tol_f1
        if f2 is not None and target.get("F2") is not None:
            detail["dF2"] = abs(float(f2) - float(target["F2"]))
        return {"contract": self.contract_id, "PASS": bool(ok), "detail": detail,
                "grade": self.grade}


class PeakIdentityContract(IdentityContract):
    """h_peak family (A5 / env_formants). Independent of P1.3 (D3-R0.2)."""
    contract_id = "PeakIdentityContract"
    grade = "acoustic"

    def evaluate(self, observation: Mapping[str, Any]) -> Mapping[str, Any]:
        forms = observation.get("env_formants") or observation.get("formants") or {}
        f1 = {v: forms[v][0] for v in forms if forms[v]}
        r1 = bool(f1) and f1.get("a", -1) > f1.get("i", -1) and f1.get("a", -1) > f1.get("u", -1)
        return {"contract": self.contract_id, "F1_a_max": r1, "F1": f1,
                "PASS": r1, "grade": self.grade}


class IG3SignatureContract(IdentityContract):
    """Post-render physical signature match. Production instrument. Judges only."""
    contract_id = "IG3SignatureContract"
    grade = "production"

    def evaluate(self, observation: Mapping[str, Any]) -> Mapping[str, Any]:
        forms = observation.get("env_formants") or {}
        lib = observation.get("formants_meas_hz") or {}
        tol = float(observation.get("tol_f1", 200.0))
        ok = True
        f1 = {}
        for v, fm in forms.items():
            if not fm:
                continue
            f1[v] = fm[0]
            ref = lib.get(v)
            if ref is None and isinstance(lib.get(v), (list, tuple)):
                ref = lib[v][0]
            if ref is not None and abs(fm[0] - float(ref)) > tol:
                ok = False
        r1 = bool(f1) and f1.get("a", -1) > f1.get("i", -1) and f1.get("a", -1) > f1.get("u", -1)
        return {"contract": self.contract_id, "R1_order": r1, "R2_basin": ok,
                "F1": f1, "PASS": bool(r1 and ok), "grade": self.grade}


class PhysicalContract:
    """Do the geometry / articulation / physical constraints hold?"""

    contract_id = "PhysicalContract"

    def evaluate(self, component: "PhonemeComponent",
                 state: Optional["ComponentState"] = None) -> Mapping[str, Any]:
        checks = []
        a19 = component.physical.a19_cm2
        a44 = component.physical.a44_cm2
        floor = component.articulation.min_area_cm2
        checks.append(("G01_a19_len", len(a19) == N_A19, len(a19)))
        checks.append(("G01_a44_len", len(a44) == N_A44, len(a44)))
        checks.append(("G02_min_area", all(x >= floor - 1e-15 for x in a44), floor))
        checks.append(("G03_passivity", bool(component.articulation.passivity), True))
        checks.append(("G03_f0_range",
                       component.articulation.valid_f0_range[0]
                       < component.articulation.valid_f0_range[1],
                       component.articulation.valid_f0_range))
        if state is not None:
            lo, hi = component.articulation.valid_f0_range
            checks.append(("G04_state_f0", lo <= state.f0 <= hi, state.f0))
            checks.append(("G04_state_area",
                           all(x >= floor - 1e-15 for x in state.geometry), True))
        ok = all(c[1] for c in checks)
        return {
            "contract": self.contract_id,
            "PASS": bool(ok),
            "checks": [{"name": n, "ok": bool(o), "detail": d} for n, o, d in checks],
            "grade": "physical",
        }

    def validate(self, component: "PhonemeComponent",
                 state: Optional["ComponentState"] = None) -> Mapping[str, Any]:
        return self.evaluate(component, state)

    def explain(self) -> str:
        return self.contract_id


class RealizationContract:
    """Does a given Renderer preserve Component identity?

    Allows different Renderers different certifications.
    Component validity != Renderer certification.
    """

    contract_id = "RealizationContract"

    def evaluate(self, component: "PhonemeComponent",
                 renderer_id: str,
                 test_matrix: Sequence[Mapping[str, Any]]) -> CertificationReport:
        cells = []
        for row in test_matrix:
            cells.append(CertificationCell(
                test_id=str(row.get("test_id", "?")),
                status=str(row.get("status", "NOT_CERTIFIED")),
                detail=str(row.get("detail", "")),
            ))
        statuses = [c.status for c in cells]
        if not statuses:
            ident = "NOT_CERTIFIED"
        elif any(s == "FAIL" for s in statuses):
            ident = "FAIL"
        elif any(s == "CONDITIONAL" for s in statuses) or any(
                s == "OBSERVABLE-LIMITED" for s in statuses):
            ident = "CONDITIONAL"
        elif all(s == "PASS" for s in statuses):
            ident = "PASS"
        else:
            ident = "CONDITIONAL"
        return CertificationReport(
            renderer_id=renderer_id,
            component_id=component.component_id,
            cells=tuple(cells),
            identity_preservation=ident,
            geometry_compatibility="PASS" if cells else "NOT_CERTIFIED",
            speaker_adaptation="NOT_CERTIFIED",
        )


# Observable protocol (C0.6) — regime-aware
class Observable(Protocol):
    def measure(self, audio: Any, context: ObservationContext) -> Observation:
        ...


class Renderer(Protocol):
    def render(self, component: "PhonemeComponent", state: "ComponentState") -> Any:
        ...


@dataclass(frozen=True)
class PhonemeComponent:
    """C0.1 Component API — identity above renderer; no NN in this layer."""
    component_id: str
    identity: IdentitySpec
    physical: PhysicalSpec
    articulation: ArticulationSpec
    identity_contract: IdentityContract
    physical_contract: PhysicalContract
    renderer_bindings: Tuple[RendererBinding, ...] = ()
    version: str = "1.0.0"
    speaker_id: str = "canonical"
    identity_gates: Tuple[str, ...] = ("G1-A", "G1-B", "G1-C")
    realization_contract: RealizationContract = field(default_factory=RealizationContract)
    provenance: Mapping[str, Any] = field(default_factory=dict)

    @property
    def phoneme(self) -> str:
        return self.identity.phoneme

    @property
    def language(self) -> str:
        return self.identity.language

    def to_json_dict(self) -> dict:
        d = asdict(self)
        # contracts are objects; store their ids
        d["identity_contract"] = self.identity_contract.contract_id
        d["physical_contract"] = self.physical_contract.contract_id
        d["realization_contract"] = self.realization_contract.contract_id
        return d


@dataclass(frozen=True)
class ComponentState:
    """Physical realization state — still no audio, no NN."""
    component_id: str
    geometry: Tuple[float, ...]
    f0: float
    duration_ms: float
    control: Mapping[str, float] = field(default_factory=dict)
    alpha: float = 0.0
    note: str = ""


def instantiate(component: PhonemeComponent, f0: float, duration_ms: float,
                alpha: float = 0.0) -> ComponentState:
    """Component -> physical realization source. NOT Renderer -> what /a/ means."""
    lo, hi = component.articulation.valid_f0_range
    if not (lo <= float(f0) <= hi):
        raise ValueError(f"f0 {f0} outside {component.articulation.valid_f0_range}")
    if duration_ms <= 0:
        raise ValueError("duration_ms must be > 0")
    if alpha > component.articulation.a12_alpha_max + 1e-9:
        raise ValueError(f"alpha {alpha} exceeds A12 cap "
                         f"{component.articulation.a12_alpha_max}")
    a44 = tuple(float(x) for x in component.physical.a44_cm2)
    floor = component.articulation.min_area_cm2
    if any(x < floor - 1e-15 for x in a44):
        raise ValueError(f"geometry below min_area {floor}")
    return ComponentState(
        component_id=component.component_id,
        geometry=a44,
        f0=float(f0),
        duration_ms=float(duration_ms),
        alpha=float(alpha),
    )


# ---------------------------------------------------------------------------
# Loaders — wrap existing evidence, do not re-derive numbers
# ---------------------------------------------------------------------------

CONTRACT_BY_ID = {
    "P13IdentityContract": P13IdentityContract,
    "PeakIdentityContract": PeakIdentityContract,
    "A5PeakContract": PeakIdentityContract,  # alias used in older prose
    "IG3SignatureContract": IG3SignatureContract,
}


def get_identity_contract(name: str) -> IdentityContract:
    if name not in CONTRACT_BY_ID:
        raise KeyError(f"unknown identity contract: {name!r}")
    return CONTRACT_BY_ID[name]()


def component_from_pcf1(raw: Mapping[str, Any],
                        identity_contract: Optional[IdentityContract] = None,
                        ) -> PhonemeComponent:
    """Build a PhonemeComponent from a PCF-1 canonical package entry."""
    geom = raw["geometry"]
    ac = raw["acoustic_signature"]
    fm = ac["formants_meas_hz"]
    identity = IdentitySpec(
        language=raw.get("language_id", "cmn-Hans"),
        phoneme=raw["phoneme_id"],
        phoneme_class="vowel",
        features={},
        authority=raw.get("identity_source", {}).get("authority", IDENTITY_AUTHORITY),
        forbidden_authority=raw.get("identity_source", {}).get(
            "forbidden_authority", FORBIDDEN_IDENTITY_AUTHORITY),
        coreartic_role=raw.get("identity_source", {}).get("coreartic_role", "estimator_only"),
    )
    physical = PhysicalSpec(
        contract=geom.get("contract", GEOMETRY_CONTRACT),
        a19_cm2=tuple(float(x) for x in geom["a19_cm2"]),
        a44_cm2=tuple(float(x) for x in geom["a44_cm2"]),
        source=raw.get("identity_source", {}).get("path", "geo-lib"),
        formants_meas_hz={"F1": fm.get("F1"), "F2": fm.get("F2"), "F3": fm.get("F3")},
        relative_targets={k: float(v) for k, v in ac.get("relative_targets", {}).items()},
        n_windows=int(ac.get("n_windows", 0)),
    )
    articulation = ArticulationSpec()
    rb = raw.get("renderer_binding", {})
    bindings = (RendererBinding(
        backend=rb.get("backend", "unbound"),
        binding=rb.get("binding", rb.get("status", "unbound")),
        status=rb.get("status", "unbound"),
        note=rb.get("note", ""),
    ),)
    cid = raw["component_id"]
    m = COMPONENT_ID_RE.match(cid)
    version = m.group("version") if m else raw.get("canonical_version", "unknown")
    return PhonemeComponent(
        component_id=cid,
        identity=identity,
        physical=physical,
        articulation=articulation,
        identity_contract=identity_contract or P13IdentityContract(),
        physical_contract=PhysicalContract(),
        renderer_bindings=bindings,
        version=str(version),
        speaker_id=raw.get("speaker_id", "canonical"),
        provenance=dict(raw.get("provenance", {})),
    )
