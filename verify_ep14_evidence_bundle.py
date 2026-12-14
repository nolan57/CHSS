# -*- coding: utf-8 -*-
"""verify_ep14_evidence_bundle: EP-14 Evidence Bundle Contract Gate

Validates that a release produces a complete, traceable evidence bundle
with all 9 required JSON files, matching schemas, and verified hashes.

Authority: DSS_Extreme-Precision_Execution_Checklist_v1.md §EP-14
           DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md
           DSS_Identity_Metric_d_Registration_DR_2026-10-05.md (real bundle)

Run:  python -X utf8 verify_ep14_evidence_bundle.py [bundle_dir] [--rebuild-demo]

Default (no args): VALIDATES the existing PRODUCTION_EVIDENCE bundle directory
(evidence_bundle/) — fail-closed if it does not exist. The gate never creates
the artifact it validates. (Since the d_id registration DR 2026-10-05, the
default input is the real bundle; the SCHEMA_DEMO bundle is no longer the
gate's default evidence.)

--rebuild-demo: regenerates the SCHEMA DEMO bundle (structure example,
NOT measurement evidence) into evidence_bundle_demo/, then validates it.
For schema round-trip checks only; never usable as PASS evidence for a release.
A positional bundle_dir still works to validate any other directory (e.g.
evidence_bundle_demo).
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import sys
from datetime import datetime, timezone
from typing import Optional

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "verify_ep14_evidence_bundle_out.json")

sys.path.insert(0, BASE)
from evidence_bundle import (
    EVIDENCE_BUNDLE_SCHEMA, EVIDENCE_BUNDLE_VERSION, FOUNDATION_FREEZE,
    EvidenceBundle, validate_bundle, create_demo_bundle,
    Manifest, IdentityBundle, GeometryBundle, AcousticReferenceBundle,
    MeasurementProvenance, InversionProvenance, SolverProvenance,
    ValidationResult, HashBundle
)


def main(bundle_dir: Optional[str] = None, rebuild_demo: bool = False) -> int:
    ok = True
    errors: list = []

    if rebuild_demo:
        if bundle_dir is not None:
            print("ERROR: --rebuild-demo regenerates the default demo bundle; "
                  "do not pass a bundle_dir with it.")
            return 1
        print("WARNING: --rebuild-demo writes a SCHEMA DEMO bundle "
              "(structure example), NOT measurement evidence.")
        demo_dir = os.path.join(BASE, "evidence_bundle_demo")
        bundle = create_demo_bundle()
        bundle.to_files(demo_dir)
        bundle_dir = demo_dir
        print(f"Demo bundle written to: {bundle_dir}")
    elif bundle_dir is None:
        # Fail-closed default: validate the existing PRODUCTION_EVIDENCE bundle
        # directory (DR 2026-10-05); never create the artifact we validate.
        bundle_dir = os.path.join(BASE, "evidence_bundle")

    print(f"\n=== EP-14 Evidence Bundle Contract Verification ===")
    print(f"Bundle: {bundle_dir}")
    print(f"Schema: {EVIDENCE_BUNDLE_SCHEMA}")
    print(f"Foundation Freeze: {FOUNDATION_FREEZE}")

    # Validate bundle (fail-closed when the directory is absent)
    if os.path.isdir(bundle_dir):
        ok, errors = validate_bundle(bundle_dir)
    else:
        ok = False
        errors.append(
            f"Bundle directory not found (fail-closed; pass bundle_dir or "
            f"use --rebuild-demo for the SCHEMA DEMO): {bundle_dir}"
        )

    # Load bundle for detailed evidence
    bundle = None
    bundle_loaded = False
    if ok:
        try:
            bundle = EvidenceBundle.from_dir(bundle_dir)
            bundle_loaded = True
        except Exception as e:
            bundle_loaded = False
            bundle = None
            errors.append(f"Failed to load bundle: {e}")
            ok = False
    
    # Build evidence payload
    payload = {
        "gate": "EP-14 Evidence Bundle Contract",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "schema_version": EVIDENCE_BUNDLE_SCHEMA,
        "bundle_version": EVIDENCE_BUNDLE_VERSION,
        "foundation_freeze": FOUNDATION_FREEZE,
        "bundle_directory": bundle_dir,
        "bundle_loaded": bundle_loaded,
        "required_files": [
            "manifest.json", "identity.json", "geometry.json",
            "acoustic_reference.json", "measurement_provenance.json",
            "inversion_provenance.json", "solver_provenance.json",
            "validation.json", "hashes.json"
        ],
        "validation_errors": errors,
        "bundle_kind": (
            getattr(bundle.manifest, "kind", "SCHEMA_DEMO") if bundle_loaded else None
        ),
        "demo_bundle": {
            "demo": bool(getattr(bundle.manifest, "demo", False)) if bundle_loaded else False,
            "provenance": getattr(bundle.manifest, "provenance", "") if bundle_loaded else "",
        },
        "overall_PASS": ok,
        "status": "EP-14 COMPLETED" if ok else "EP-14 FAILED"
    }
    
    if bundle_loaded and bundle:
        # Add detailed bundle info
        payload["bundle_details"] = {
            "manifest": {
                "bundle_id": bundle.manifest.bundle_id,
                "schema_version": bundle.manifest.schema_version,
                "foundation_freeze": bundle.manifest.foundation_freeze,
                "component_ids": list(bundle.manifest.component_ids),
                "phoneme_ids": list(bundle.manifest.phoneme_ids),
                "corpus_ids": list(bundle.manifest.corpus_ids),
                "declared_files": list(bundle.manifest.files.keys()),
            },
            "identity": {
                "schema_version": bundle.identity.schema_version,
                "phonemes": list(bundle.identity.phonemes.keys()),
                "has_identity_metric": bool(bundle.identity.identity_metric),
                "canonical_spectral_env_sha16": {
                    pid: ps.canonical.spectral_env_sha16
                    for pid, ps in bundle.identity.phonemes.items()
                },
            },
            "geometry": {
                "schema_version": bundle.geometry.schema_version,
                "phonemes": list(bundle.geometry.phonemes.keys()),
                "contract": bundle.geometry.geometry_contract,
            },
            "acoustic_reference": {
                "schema_version": bundle.acoustic_reference.schema_version,
                "references": list(bundle.acoustic_reference.references.keys()),
            },
            "measurement_provenance": {
                "count": len(bundle.measurement_provenance),
                "corpora": [p.corpus_id for p in bundle.measurement_provenance],
            },
            "inversion_provenance": {
                "count": len(bundle.inversion_provenance),
                "phonemes": [p.phoneme_id for p in bundle.inversion_provenance],
            },
            "solver_provenance": {
                "count": len(bundle.solver_provenance),
                "solvers": [p.solver for p in bundle.solver_provenance],
                "validation_results": {
                    p.solver: p.validation_results for p in bundle.solver_provenance
                },
            },
            "validation": {
                "count": len(bundle.validation),
                "phonemes": [v.phoneme_id for v in bundle.validation],
                "ep_gates_sample": bundle.validation[0].ep_gates if bundle.validation else {},
            },
            "hashes": {
                "schema_version": bundle.hashes.schema_version,
                "file_count": len(bundle.hashes.file_hashes),
                "bundle_sha256": bundle.hashes.bundle_sha256[:16] + "...",
            }
        }
        
        # Cross-reference traceability
        payload["traceability_chain"] = {
            "component_id": bundle.manifest.component_ids[0] if bundle.manifest.component_ids else None,
            "corpus": bundle.measurement_provenance[0].corpus_id if bundle.measurement_provenance else None,
            "measurement_tool": bundle.measurement_provenance[0].measurement_tool if bundle.measurement_provenance else None,
            "inversion_solver": bundle.inversion_provenance[0].solver if bundle.inversion_provenance else None,
            "geometry_candidate": bundle.geometry.phonemes[bundle.manifest.phoneme_ids[0]].selected_candidate_id if bundle.manifest.phoneme_ids and bundle.manifest.phoneme_ids[0] in bundle.geometry.phonemes else None,
            "acoustic_solver": bundle.acoustic_reference.references[bundle.manifest.phoneme_ids[0]].solver if bundle.manifest.phoneme_ids and bundle.manifest.phoneme_ids[0] in bundle.acoustic_reference.references else None,
            "renderer": "kl44",
            "validation_result": bundle.validation[0].ep_gates if bundle.validation else {},
        }
    
    # Write evidence
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')    
    # Print summary
    print(f"\nValidation: {'PASS' if ok else 'FAIL'}")
    if bundle_loaded:
        print(f"Bundle kind: {getattr(bundle.manifest, 'kind', 'SCHEMA_DEMO')}")
    if bundle_loaded and getattr(bundle.manifest, "demo", False):
        print("NOTE: bundle is a SCHEMA DEMO (manifest.demo=true, "
              f"provenance={bundle.manifest.provenance!r}) — NOT measurement evidence.")
    if errors:
        print("Errors:")
        for e in errors:
            print(f"  - {e}")
    print(f"\nEvidence written to: {OUT}")
    
    return 0 if ok else 1


if __name__ == "__main__":
    argv = list(sys.argv[1:])
    rebuild_demo = "--rebuild-demo" in argv
    argv = [a for a in argv if a != "--rebuild-demo"]
    bundle_dir = argv[0] if argv else None
    raise SystemExit(main(bundle_dir, rebuild_demo=rebuild_demo))