# -*- coding: utf-8 -*-
"""phoneme_registry: C0.2 Component Registry — pure data + contract, no NN.

Registry answers "which phonemes exist".
Component answers "what this phoneme is".
Renderer answers "how it sounds".
Trajectory answers "how it enters continuous speech".

Language identity and speaker realization must not be conflated:
  component_id = ns::phoneme::version   (e.g. canon::a::pcf1-geo-lib-2026-10-02)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from phoneme_component import (
    COMPONENT_ID_RE,
    PhysicalContract,
    PhonemeComponent,
)


@dataclass
class RegistrationResult:
    component_id: str
    ok: bool
    gates: List[dict] = field(default_factory=list)

    @property
    def n_pass(self) -> int:
        return sum(1 for g in self.gates if g.get("ok"))

    @property
    def n_total(self) -> int:
        return len(self.gates)


class PhonemeComponentRegistry:
    """In-memory Component registry with mandatory registration validation."""

    def __init__(self, language: str = "cmn-Hans"):
        self.language = language
        self._by_id: Dict[str, PhonemeComponent] = {}
        self._by_phoneme: Dict[str, List[str]] = {}
        self._registration_log: List[RegistrationResult] = []

    def register(self, component: PhonemeComponent,
                 validator: Optional["ComponentValidator"] = None) -> RegistrationResult:
        from component_validator import ComponentValidator
        v = validator or ComponentValidator()
        result = v.validate(component)
        self._registration_log.append(result)
        if not result.ok:
            return result
        cid = component.component_id
        if cid in self._by_id:
            result.ok = False
            result.gates.append({"name": "REG_unique_id", "ok": False,
                                 "detail": f"duplicate {cid}"})
            return result
        self._by_id[cid] = component
        self._by_phoneme.setdefault(component.phoneme, []).append(cid)
        return result

    def get(self, phoneme: str, language: Optional[str] = None,
            version: Optional[str] = None) -> PhonemeComponent:
        ids = self._by_phoneme.get(phoneme, [])
        if not ids:
            raise KeyError(f"phoneme not registered: {phoneme!r}")
        cands = [self._by_id[i] for i in ids]
        if language is not None:
            cands = [c for c in cands if c.identity.language == language]
        if version is not None:
            cands = [c for c in cands if c.version == version]
        if not cands:
            raise KeyError(f"no component for phoneme={phoneme!r} "
                           f"language={language!r} version={version!r}")
        # default: latest registered (stable insertion order)
        return cands[-1]

    def get_by_id(self, component_id: str) -> PhonemeComponent:
        if component_id not in self._by_id:
            raise KeyError(f"unknown component_id: {component_id!r}")
        return self._by_id[component_id]

    def resolve(self, language: str, phonemes: Sequence[str]) -> List[PhonemeComponent]:
        return [self.get(p, language=language) for p in phonemes]

    def list(self) -> List[PhonemeComponent]:
        return list(self._by_id.values())

    def list_ids(self) -> List[str]:
        return list(self._by_id.keys())

    def registration_log(self) -> List[RegistrationResult]:
        return list(self._registration_log)


class ComponentValidator:
    """C0.7 registration-time gates. Every component must pass before REGISTERED."""

    # Naming follows the design doc COMPONENT-G* family, extended for D3 contracts.
    GATE_NAMES = (
        "COMPONENT-G01",  # geometry valid (19/44, finite, positive)
        "COMPONENT-G02",  # min-area valid
        "COMPONENT-G03",  # passivity / f0 range
        "COMPONENT-I01",  # identity contract valid
        "COMPONENT-P01",  # physical contract PASS
        "COMPONENT-R01",  # renderer binding valid
        "COMPONENT-V01",  # version + component_id format
        "COMPONENT-C01",  # context permission model present
        "COMPONENT-D01",  # D3 three contracts encoded
    )

    def validate(self, component: PhonemeComponent) -> RegistrationResult:
        gates = []
        cid = component.component_id

        def add(name: str, ok: bool, detail: str = ""):
            gates.append({"name": name, "ok": bool(ok), "detail": detail})

        # G01 geometry
        a19 = component.physical.a19_cm2
        a44 = component.physical.a44_cm2
        import math
        finite = all(math.isfinite(x) for x in a19) and all(math.isfinite(x) for x in a44)
        add("COMPONENT-G01",
            len(a19) == 19 and len(a44) == 44 and finite
            and all(x > 0 for x in a19) and all(x > 0 for x in a44),
            f"n19={len(a19)} n44={len(a44)} finite={finite}")

        # G02 min-area
        floor = component.articulation.min_area_cm2
        add("COMPONENT-G02", all(x >= floor - 1e-15 for x in a44), f"min_area={floor}")

        # G03 passivity / f0 range
        lo, hi = component.articulation.valid_f0_range
        add("COMPONENT-G03",
            bool(component.articulation.passivity) and 0 < lo < hi,
            f"passivity={component.articulation.passivity} f0=[{lo},{hi}]")

        # I01 identity
        fm = component.physical.formants_meas_hz
        f1 = fm.get("F1")
        f2 = fm.get("F2")
        ident_ok = (
            component.identity.authority == "geo-lib"
            and component.identity.forbidden_authority
            and component.identity_contract is not None
            and f1 is not None and f2 is not None
            and 50.0 <= float(f1) <= 1500.0
            and 200.0 <= float(f2) <= 4000.0
        )
        add("COMPONENT-I01", ident_ok,
            f"authority={component.identity.authority} "
            f"contract={component.identity_contract.contract_id} "
            f"F1={f1} F2={f2}")

        # P01 physical contract
        phys = component.physical_contract.evaluate(component)
        add("COMPONENT-P01", bool(phys.get("PASS")), phys.get("contract", ""))

        # R01 renderer binding
        from phoneme_component import RENDERER_BACKENDS
        rb_ok = True
        rb_detail = []
        for rb in component.renderer_bindings:
            if rb.backend not in RENDERER_BACKENDS:
                rb_ok = False
            rb_detail.append(f"{rb.backend}:{rb.status}")
        add("COMPONENT-R01", rb_ok, ",".join(rb_detail) or "none")

        # V01 version / id
        m = COMPONENT_ID_RE.match(cid)
        add("COMPONENT-V01",
            bool(m) and bool(component.version) and m.group("phoneme") == component.phoneme,
            cid)

        # C01 context permission model
        may = set(component.articulation.context_may_change)
        must_not = set(component.articulation.context_must_not_change)
        add("COMPONENT-C01",
            "phoneme_id" in must_not and "F0" in may and not (may & must_not),
            f"may={len(may)} must_not={len(must_not)}")

        # D01 D3 contracts — identity independent of renderer
        add("COMPONENT-D01",
            component.identity_contract is not None
            and component.physical_contract is not None
            and component.realization_contract is not None
            and len(component.renderer_bindings) >= 1,
            "identity/physical/realization present")

        ok = all(g["ok"] for g in gates)
        return RegistrationResult(component_id=cid, ok=ok, gates=gates)
