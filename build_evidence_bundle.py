# -*- coding: utf-8 -*-
"""build_evidence_bundle: assemble the REAL PRODUCTION_EVIDENCE bundle.

Builds `evidence_bundle/` (sibling of evidence_bundle_demo/) from committed
measurement artifacts only — identity packages (EP-01/EP-02), geometry
inversion (EP-04), H_ref dual (EP-06), renderer preservation (EP-07-rev2),
perceptual readiness (EP-10), identity conservation (EP-11 v2) — and computes
the registered `identity_metric` block with identity_factory.identity_set.d_id.

Authority: docs/design/DSS_Identity_Metric_d_Registration_DR_2026-10-05.md
           DSS_Extreme-Precision_Execution_Checklist_v1.md §EP-14

Run:  python -X utf8 build_evidence_bundle.py [--out-dir evidence_bundle]

Determinism: same committed inputs + same created_utc produce byte-identical
content files (only the build timestamp varies across runs). The script is a
PACKAGING script — it is not a runtime module and is outside the EP-12
forbidden-import scan scope.

Honesty markers: manifest kind="PRODUCTION_EVIDENCE", demo=false, provenance=
"PRODUCTION_EVIDENCE_COMMITTED_ARTIFACTS", source_provenance = every consumed
source file -> sha256_16. Values absent from the committed artifacts are null
with the reason recorded — never fabricated.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "build_evidence_bundle_out.json")
DEFAULT_OUT_DIR = os.path.join(BASE, "evidence_bundle")

sys.path.insert(0, BASE)
from evidence_bundle import (  # noqa: E402
    create_bundle_from_artifacts,
    validate_bundle,
    write_bundle,
)


def main(out_dir: str = DEFAULT_OUT_DIR) -> int:
    print("=== build_evidence_bundle: PRODUCTION_EVIDENCE bundle ===")
    print(f"Source dir: {BASE}")
    print(f"Out dir:    {out_dir}")

    bundle = create_bundle_from_artifacts(base_dir=BASE)
    bundle_sha = write_bundle(bundle, out_dir)

    ok, errors = validate_bundle(out_dir)
    im = bundle.identity.identity_metric
    per_phoneme = im.get("per_phoneme", {})
    matrix = im.get("pairwise_matrix", {})
    pids = sorted(per_phoneme)
    sep = [matrix[p][q] for i, p in enumerate(pids) for q in pids[i + 1:]]
    min_sep = min(sep) if sep else None
    min_pair = None
    if sep:
        for i, p in enumerate(pids):
            for q in pids[i + 1:]:
                if matrix[p][q] == min_sep:
                    min_pair = (p, q)

    print(f"\nBundle kind:    {bundle.manifest.kind}")
    print(f"Bundle id:      {bundle.manifest.bundle_id}")
    print(f"Bundle sha256:  {bundle_sha[:16]}...")
    print(f"Phonemes:       {list(bundle.identity.phonemes.keys())}")
    print(f"Validation:     {'PASS' if ok else 'FAIL'}")
    for e in errors:
        print(f"  ERROR: {e}")
    print("\nidentity_metric (registered d_id):")
    for pid in pids:
        e = per_phoneme[pid]
        print(f"  {pid}: d_id(anchor vs window_aggregate) = "
              f"{e['d_id_canonical_vs_window_aggregate']:.6f} "
              f"(n_windows={e['n_windows']}, pkg sha16={e['package_sha16']})")
    if min_sep is not None:
        print(f"  min pairwise anchor separation: {min_sep:.6f} ({min_pair[0]},{min_pair[1]})"
              " — informational, no separation bar registered")
    print(f"\nSource provenance ({len(bundle.manifest.source_provenance)} files):")
    for fname, sha in bundle.manifest.source_provenance.items():
        print(f"  {fname}: {sha}")

    payload = {
        "gate": "build_evidence_bundle (EP-14 PRODUCTION_EVIDENCE assembly)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bundle_directory": out_dir,
        "bundle_kind": bundle.manifest.kind,
        "bundle_id": bundle.manifest.bundle_id,
        "bundle_sha256_16": bundle_sha[:16],
        "manifest_demo": bool(bundle.manifest.demo),
        "manifest_provenance": bundle.manifest.provenance,
        "phoneme_ids": list(bundle.identity.phonemes.keys()),
        "identity_metric_registered": bool(im),
        "identity_metric_dr": im.get("definition_dr"),
        "per_phoneme_d_id": {
            pid: per_phoneme[pid]["d_id_canonical_vs_window_aggregate"]
            for pid in pids
        },
        "pairwise_matrix": matrix,
        "min_pairwise_separation": min_sep,
        "min_pairwise_pair": list(min_pair) if min_pair else None,
        "separation_bar_note": (
            "informational only — no separation bar is registered (DR §7)"
        ),
        "source_provenance": dict(bundle.manifest.source_provenance),
        "validation_PASS": ok,
        "validation_errors": errors,
        "status": "COMPLETED" if ok else "FAILED",
        "refs": [
            "docs/design/DSS_Identity_Metric_d_Registration_DR_2026-10-05.md",
            "evidence_bundle.py (create_bundle_from_artifacts / write_bundle)",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print(f"\nEvidence written to: {OUT}")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    args = ap.parse_args()
    raise SystemExit(main(os.path.abspath(args.out_dir)))
