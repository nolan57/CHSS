# -*- coding: utf-8 -*-
"""verify_ep14_evidence_bundle: EP-14 Evidence Bundle Contract Gate

Validates that a release produces a complete, traceable evidence bundle
with all 9 required JSON files, matching schemas, and verified hashes.

Authority: DSS_Extreme-Precision_Execution_Checklist_v1.md §EP-14
           DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md

Run:  python -X utf8 verify_ep14_evidence_bundle.py [bundle_dir]

If no bundle_dir provided, creates and validates a demo bundle.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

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


def main(bundle_dir: Optional[str] = None) -> int:
    if bundle_dir is None:
        # Create and validate demo bundle
        print("No bundle directory provided; creating demo bundle...")
        demo_dir = os.path.join(BASE, "evidence_bundle_demo")
        bundle = create_demo_bundle()
        bundle.to_files(demo_dir)
        bundle_dir = demo_dir
        print(f"Demo bundle created at: {bundle_dir}")
    
    print(f"\n=== EP-14 Evidence Bundle Contract Verification ===")
    print(f"Bundle: {bundle_dir}")
    print(f"Schema: {EVIDENCE_BUNDLE_SCHEMA}")
    print(f"Foundation Freeze: {FOUNDATION_FREEZE}")
    
    # Validate bundle
    ok, errors = validate_bundle(bundle_dir)
    
    # Load bundle for detailed evidence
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
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    
    # Print summary
    print(f"\nValidation: {'PASS' if ok else 'FAIL'}")
    if errors:
        print("Errors:")
        for e in errors:
            print(f"  - {e}")
    print(f"\nEvidence written to: {OUT}")
    
    return 0 if ok else 1


if __name__ == "__main__":
    bundle_dir = sys.argv[1] if len(sys.argv) > 1 else None
    raise SystemExit(main(bundle_dir))