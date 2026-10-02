# -*- coding: utf-8 -*-
"""component_validator: C0.7 certification framework helpers.

Separates:
  Component validity   — registration gates on the Component object
  Renderer certification — per-(component, renderer) test matrix

Renderer certification is NEVER a bare "Renderer = PASS".
It is a matrix: geometry compatibility / identity preservation / F0 rows /
speaker adaptation.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from phoneme_component import (
    CertificationCell,
    CertificationReport,
    PhonemeComponent,
    RealizationContract,
)

# Re-export for registry import stability
from phoneme_registry import ComponentValidator, RegistrationResult  # noqa: F401


def certify_renderer(
    component: PhonemeComponent,
    renderer_id: str,
    test_matrix: Sequence[Mapping[str, Any]],
) -> CertificationReport:
    """Build a Renderer Certification report (not a Component verdict)."""
    return RealizationContract().evaluate(component, renderer_id, test_matrix)


def format_certification(report: CertificationReport) -> str:
    lines = [
        f"Renderer Certification — {report.renderer_id}",
        "─" * 40,
        f"component              {report.component_id}",
        f"geometry compatibility {report.geometry_compatibility}",
        f"identity preservation  {report.identity_preservation}",
        f"speaker adaptation     {report.speaker_adaptation}",
    ]
    for cell in report.cells:
        line = f"{cell.test_id:<22} {cell.status}"
        if cell.detail:
            line += f"  {cell.detail}"
        lines.append(line)
    return "\n".join(lines)


def format_registration(result: RegistrationResult) -> str:
    head = f"{result.component_id}"
    tail = "REGISTERED" if result.ok else "REJECTED"
    lines = [head, "─" * 40]
    for g in result.gates:
        mark = "PASS" if g["ok"] else "FAIL"
        lines.append(f"{g['name']:<16} {mark}  {g.get('detail','')}")
    lines.append(f"{result.n_pass}/{result.n_total} gates PASS · {tail}")
    return "\n".join(lines)
