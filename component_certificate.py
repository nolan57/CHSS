# -*- coding: utf-8 -*-
"""component_certificate: PCA-2 ComponentCertificate schema.

Projects frozen D3 / PCF evidence onto Components. Does NOT re-train,
does NOT re-interpret evidence.

Frozen triple (must never be collapsed):

    Component Validity
      !=  Renderer Certification
      !=  Observable Identifiability

NSF renderer FAIL != Component FAIL.
"""
from __future__ import annotations
from pathlib import Path

import json
from dataclasses import dataclass, field, asdict
from typing import Any, List, Mapping, Optional, Sequence, Tuple

from phoneme_component import PhonemeComponent

# Status vocabulary (frozen)
ST_VALID = "VALID"
ST_PASS = "PASS"
ST_FAIL = "FAIL"
ST_CONDITIONAL = "CONDITIONAL"
ST_OBS_LIMITED = "OBSERVABLE-LIMITED"
ST_USABLE = "usable"
ST_NOT_CERT = "NOT_CERTIFIED"
ST_NOT_PROD = "NOT_PRODUCTION-CERTIFIED"
ST_LOCKED = "LOCKED"


@dataclass(frozen=True)
class EvidenceRef:
    """Pointer to committed evidence — never a free-hand number."""
    artifact: str
    field: str
    value: Any
    note: str = ""


@dataclass(frozen=True)
class IdentityContractCert:
    estimator: str
    regime: str
    thresholds: Mapping[str, Any]
    status: str
    evidence: Tuple[EvidenceRef, ...] = ()


@dataclass(frozen=True)
class PhysicalContractCert:
    geometry_contract: str
    constraints: Mapping[str, Any]
    status: str
    evidence: Tuple[EvidenceRef, ...] = ()


@dataclass(frozen=True)
class RegimeStatus:
    regime: str
    status: str
    detail: str = ""


@dataclass(frozen=True)
class RealizationContractCert:
    renderer: str
    certified: Tuple[RegimeStatus, ...]
    # collapsed labels — kept separate from component_valid
    overall: str = ST_NOT_CERT
    evidence: Tuple[EvidenceRef, ...] = ()


@dataclass(frozen=True)
class ObservableContractCert:
    p13: Mapping[str, Any]
    a5: Mapping[str, Any]
    regime_restrictions: Tuple[str, ...]
    ambiguity_flags: Tuple[str, ...]
    status: str
    evidence: Tuple[EvidenceRef, ...] = ()


@dataclass(frozen=True)
class CertificationStatus:
    component_valid: str
    renderer_certified: str
    production_ready: str
    # The hard rule this file exists to enforce:
    never_collapse_note: str = (
        "Component Validity != Renderer Certification != Observable Identifiability; "
        "renderer FAIL must not mark component FAIL"
    )


@dataclass(frozen=True)
class ComponentCertificate:
    schema: str
    component_id: str
    phoneme: str
    language: str
    version: str
    identity: IdentityContractCert
    physical: PhysicalContractCert
    realization: RealizationContractCert
    observable: ObservableContractCert
    status: CertificationStatus
    d3_binding: Mapping[str, str]
    generated_from: Tuple[str, ...]
    provenance: Mapping[str, Any] = field(default_factory=dict)

    def to_json_dict(self) -> dict:
        return asdict(self)


def certificate_to_json(cert: ComponentCertificate) -> dict:
    return asdict(cert)


def write_certificate(path: str, cert: ComponentCertificate) -> None:
    Path(path).write_text(json.dumps(asdict(cert), indent=1, ensure_ascii=False), 'utf-8')

def format_certificate(cert: ComponentCertificate) -> str:
    """Human-readable certificate — the /a/ form from the PCA-2 brief."""
    lines = [
        f"ComponentCertificate  {cert.component_id}",
        "─" * 48,
        f"Component validity     {cert.status.component_valid}",
        f"PhysicalContract       {cert.physical.status}",
        f"IdentityContract       {cert.identity.status}",
        "ObservableContract:",
        f"    P1.3: {cert.observable.p13.get('status', '?')}",
    ]
    for k, v in cert.observable.a5.items():
        if k == "status":
            continue
        lines.append(f"    A5[{k}]: {v}")
    for r in cert.observable.regime_restrictions:
        lines.append(f"    restriction: {r}")
    for a in cert.observable.ambiguity_flags:
        lines.append(f"    ambiguity: {a}")
    lines.append(f"{cert.realization.renderer} Realization:")
    for cell in cert.realization.certified:
        lines.append(f"    {cell.regime:<18} {cell.status}"
                     + (f"  {cell.detail}" if cell.detail else ""))
    lines.append(f"Renderer certification: {cert.realization.overall}")
    lines.append(f"production_ready:       {cert.status.production_ready}")
    lines.append(f"note: {cert.status.never_collapse_note}")
    return "\n".join(lines)
