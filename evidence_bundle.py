# -*- coding: utf-8 -*-
"""evidence_bundle: EP-14 Evidence Bundle Contract v1

Every PCF / geometry / renderer release must produce a fully traceable
evidence bundle with the following 9 JSON files:

  1. manifest.json              — bundle metadata + version + hashes
  2. identity.json              — MeasuredAcousticIdentity + PhonemeIdentitySet
  3. geometry.json              — GeometryCandidateSet + Pareto objectives
  4. acoustic_reference.json    — H_ref(f) from FD/Webster/KL
  5. measurement_provenance.json — corpus, windows, tools, rejections
  6. inversion_provenance.json   — solver, constraints, q_g, residuals
  7. solver_provenance.json      — FD/Webster/KL versions, mesh, tolerances
  8. validation.json             — EP-G01..G10 + identity conservation
  9. hashes.json                 — SHA256 of all files for integrity

Authority: DSS_Extreme-Precision_Execution_Checklist_v1.md §EP-14
           DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md

Traceability chain:
  component_id
    → which corpus?
    → which measurement?
    → which inversion?
    → which geometry?
    → which solver?
    → which H(f)?
    → which renderer?
    → which perceptual result?
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from typing import Any, Dict, Mapping, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Contract version
# ---------------------------------------------------------------------------
EVIDENCE_BUNDLE_SCHEMA = 1
# 1.1: identity_metric block registered in IdentityBundle (DR
# docs/design/DSS_Identity_Metric_d_Registration_DR_2026-10-05.md) + real
# PRODUCTION_EVIDENCE bundle support. Schema int stays 1: all changes are
# additive fields with defaults, so existing (demo) bundles still validate.
EVIDENCE_BUNDLE_VERSION = "1.1.0"
FOUNDATION_FREEZE = "DSS_V4.2_Identity_Geometry_Foundation_2026-10-03"

# Bundle kinds (manifest.kind). SCHEMA_DEMO = structure example, NOT
# measurement evidence; PRODUCTION_EVIDENCE = assembled from committed
# measurement artifacts with full source provenance.
KIND_SCHEMA_DEMO = "SCHEMA_DEMO"
KIND_PRODUCTION_EVIDENCE = "PRODUCTION_EVIDENCE"

# ---------------------------------------------------------------------------
# 1. MANIFEST
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Manifest:
    """Bundle-level metadata."""
    bundle_id: str
    schema_version: int = EVIDENCE_BUNDLE_SCHEMA
    bundle_version: str = EVIDENCE_BUNDLE_VERSION
    foundation_freeze: str = FOUNDATION_FREEZE
    created_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    component_ids: Sequence[str] = ()
    phoneme_ids: Sequence[str] = ()
    corpus_ids: Sequence[str] = ()
    files: Mapping[str, str] = field(default_factory=dict)  # filename -> sha256
    notes: str = ""
    # Honesty markers: demo bundles are schema examples, NOT measurement evidence.
    demo: bool = False
    provenance: str = ""  # e.g. "SCHEMA_DEMO_NOT_MEASUREMENT"
    # Bundle kind (1.1): "SCHEMA_DEMO" | "PRODUCTION_EVIDENCE" — see KIND_*.
    kind: str = KIND_SCHEMA_DEMO
    # 1.1: source-file provenance for PRODUCTION_EVIDENCE bundles:
    # source filename -> sha256_16 of the committed bytes consumed by the builder.
    source_provenance: Mapping[str, str] = field(default_factory=dict)

# ---------------------------------------------------------------------------
# 2. IDENTITY
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class MeasuredAcousticIdentity:
    """Single-window measurement (from EP-03).

    1.1: f0_hz / bw1..3 / q1..3 are Optional — the real committed identity
    packages (identity_factory_out.json) carry no numeric f0 (only an f0
    context string) and record BW/Q as DIAGNOSTIC_ONLY, not part of the
    identity package. Absent values are None, never fabricated.
    """
    phoneme_id: str
    window_id: str
    f1_hz: float
    f2_hz: float
    f3_hz: float
    f0_hz: Optional[float] = None
    bw1_hz: Optional[float] = None
    bw2_hz: Optional[float] = None
    bw3_hz: Optional[float] = None
    q1: Optional[float] = None
    q2: Optional[float] = None
    q3: Optional[float] = None
    spectral_env_sha16: str = ""
    uncertainty: Mapping[str, float] = field(default_factory=dict)
    observation_context: Mapping[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class PhonemeIdentitySet:
    """EP-02 IdentitySet: canonical + exemplars + clusters + uncertainty."""
    phoneme_id: str
    canonical: MeasuredAcousticIdentity
    exemplars: Sequence[MeasuredAcousticIdentity] = field(default_factory=list)
    clusters: Mapping[str, Sequence[MeasuredAcousticIdentity]] = field(default_factory=dict)
    distribution: Mapping[str, float] = field(default_factory=dict)
    uncertainty: Mapping[str, float] = field(default_factory=dict)
    regimes: Mapping[str, Any] = field(default_factory=dict)
    provenance: Mapping[str, Any] = field(default_factory=dict)
    schema_version: int = EVIDENCE_BUNDLE_SCHEMA

@dataclass(frozen=True)
class IdentityBundle:
    """All phonemes in this release."""
    schema_version: int = EVIDENCE_BUNDLE_SCHEMA
    phonemes: Mapping[str, PhonemeIdentitySet] = field(default_factory=dict)
    # 1.1: registered d_id metric block (DR
    # docs/design/DSS_Identity_Metric_d_Registration_DR_2026-10-05.md §4):
    # {name, version, definition_dr, input_domain, normalization_scales_hz,
    #  weights, formula, aggregation, range, registered_reference_bars,
    #  per_phoneme (finite d_id values + exact comparison statement),
    #  pairwise_matrix (phoneme x phoneme, square, finite), computed_from,
    #  status}. Populated by create_bundle_from_artifacts; demo leaves empty.
    identity_metric: Mapping[str, Any] = field(default_factory=dict)

# ---------------------------------------------------------------------------
# 3. GEOMETRY
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class GeometryCandidate:
    """Single geometry candidate from EP-04."""
    candidate_id: str
    a19_m2: Sequence[float]
    a44_m2: Sequence[float]
    objectives: Mapping[str, float]  # formants, smoothness, CSA, F3, passivity, tube_validity
    constraints: Mapping[str, bool]
    q_g: float
    # Real bundles carry the solver dict (method/nit/seed from
    # geometry_inversion_sets.json); the demo carries a status string.
    solver_status: Any
    provenance: Mapping[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class GeometryCandidateSet:
    """Pareto set per phoneme (EP-04 output)."""
    phoneme_id: str
    candidates: Sequence[GeometryCandidate] = field(default_factory=list)
    pareto_frontier: Sequence[str] = field(default_factory=list)  # candidate_ids
    selected_candidate_id: Optional[str] = None
    schema_version: int = EVIDENCE_BUNDLE_SCHEMA

@dataclass(frozen=True)
class GeometryBundle:
    phonemes: Mapping[str, GeometryCandidateSet] = field(default_factory=dict)
    geometry_contract: str = "D6/D7 19-node B-spline -> GeometryAdapter 44-seg"
    schema_version: int = EVIDENCE_BUNDLE_SCHEMA

# ---------------------------------------------------------------------------
# 4. ACOUSTIC REFERENCE
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class AcousticReference:
    """H_ref(f) from forward solver (EP-06).

    1.1: freq_hz / H_real / H_imag / bw1..3 are Optional — the committed real
    H_ref evidence (reference_acoustic_href.json) records solver/mesh/
    tolerance, formant peaks and envelope sha16s but not the full curves
    (git size policy; curves are recomputable deterministically, EP06-G02).
    Real bundles carry that committed-envelope representation in `provenance`.
    """
    phoneme_id: str
    geometry_candidate_id: str
    solver: str  # "FD" | "Webster" | "KL"
    f1_hz: float
    f2_hz: float
    f3_hz: float
    freq_hz: Optional[Sequence[float]] = None
    H_real: Optional[Sequence[float]] = None
    H_imag: Optional[Sequence[float]] = None
    bw1_hz: Optional[float] = None
    bw2_hz: Optional[float] = None
    bw3_hz: Optional[float] = None
    solver_version: str = ""
    mesh_params: Mapping[str, Any] = field(default_factory=dict)
    numerical_tolerance: Mapping[str, float] = field(default_factory=dict)
    reference_sha16: str = ""
    provenance: Mapping[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class AcousticReferenceBundle:
    references: Mapping[str, AcousticReference] = field(default_factory=dict)  # phoneme_id -> ref
    schema_version: int = EVIDENCE_BUNDLE_SCHEMA

# ---------------------------------------------------------------------------
# 5. MEASUREMENT PROVENANCE
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class MeasurementProvenance:
    """EP-01/03: which corpus, which windows, which tool, which rejected."""
    corpus_id: str
    corpus_version: str
    speaker_ids: Sequence[str]
    window_selection: Mapping[str, Any]  # criteria, counts
    measurement_tool: str  # e.g., "LPC-parselmouth-v4"
    measurement_params: Mapping[str, Any]
    rejected_windows: Sequence[str] = field(default_factory=list)
    rejection_reasons: Mapping[str, str] = field(default_factory=dict)
    q_g_stats: Mapping[str, float] = field(default_factory=dict)
    date_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    schema_version: int = EVIDENCE_BUNDLE_SCHEMA

# ---------------------------------------------------------------------------
# 6. INVERSION PROVENANCE
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class InversionProvenance:
    """EP-04: solver, constraints, q_g, residuals."""
    phoneme_id: str
    solver: str  # "GeometryInversionEngine.v1"
    solver_version: str
    constraints: Mapping[str, Any]  # positivity, smoothness, passivity, tube_validity
    objective_weights: Mapping[str, float]
    q_g_contribution: Mapping[str, float]
    residuals: Mapping[str, float]
    pareto_method: str
    date_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    schema_version: int = EVIDENCE_BUNDLE_SCHEMA

# ---------------------------------------------------------------------------
# 7. SOLVER PROVENANCE
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SolverProvenance:
    """EP-06: FD/Webster/KL versions, mesh, tolerances."""
    solver: str  # "FD" | "Webster" | "KL"
    version: str
    mesh_params: Mapping[str, Any] = field(default_factory=dict)  # N_seg, dx, dt
    numerical_tolerance: Mapping[str, float] = field(default_factory=dict)
    validation_results: Mapping[str, Any] = field(default_factory=dict)
    date_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    schema_version: int = EVIDENCE_BUNDLE_SCHEMA

# ---------------------------------------------------------------------------
# 8. VALIDATION
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ValidationResult:
    """EP-05/EP-11: gate results + identity conservation."""
    phoneme_id: str
    ep_gates: Mapping[str, bool] = field(default_factory=dict)  # EP-G01..G10
    identity_conservation: Mapping[str, Any] = field(default_factory=dict)  # d_id through chain
    renderer_preservation: Mapping[str, Any] = field(default_factory=dict)  # H_render vs H_ref
    perceptual: Mapping[str, Any] = field(default_factory=dict)  # G1-C / G1-R / G1-P
    # 1.1: source pointers for real bundles (which committed evidence JSON each
    # block was read from). Demo bundles leave it empty.
    provenance: Mapping[str, Any] = field(default_factory=dict)
    date_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    schema_version: int = EVIDENCE_BUNDLE_SCHEMA

# ---------------------------------------------------------------------------
# 9. HASHES
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class HashBundle:
    """SHA256 of all bundle files for integrity."""
    file_hashes: Mapping[str, str] = field(default_factory=dict)  # filename -> sha256
    bundle_sha256: str = ""
    schema_version: int = EVIDENCE_BUNDLE_SCHEMA

# ---------------------------------------------------------------------------
# FULL BUNDLE CONTAINER
# ---------------------------------------------------------------------------
@dataclass
class EvidenceBundle:
    """Complete evidence bundle for a release."""
    manifest: Manifest
    identity: IdentityBundle
    geometry: GeometryBundle
    acoustic_reference: AcousticReferenceBundle
    measurement_provenance: Sequence[MeasurementProvenance]
    inversion_provenance: Sequence[InversionProvenance]
    solver_provenance: Sequence[SolverProvenance]
    validation: Sequence[ValidationResult]
    hashes: HashBundle

    def to_files(self, out_dir: str) -> None:
        """Write all 9 JSON files to directory."""
        os.makedirs(out_dir, exist_ok=True)
        
        def to_jsonable(obj):
            """Convert dataclass or sequence of dataclasses to JSON-serializable."""
            if hasattr(obj, '__dataclass_fields__'):
                return asdict(obj, dict_factory=dict)
            elif isinstance(obj, (list, tuple)):
                return [to_jsonable(item) for item in obj]
            elif isinstance(obj, dict):
                return {k: to_jsonable(v) for k, v in obj.items()}
            else:
                return obj
        
        files = {
            "manifest.json": self.manifest,
            "identity.json": self.identity,
            "geometry.json": self.geometry,
            "acoustic_reference.json": self.acoustic_reference,
            "measurement_provenance.json": self.measurement_provenance,
            "inversion_provenance.json": self.inversion_provenance,
            "solver_provenance.json": self.solver_provenance,
            "validation.json": self.validation,
            "hashes.json": self.hashes,
        }
        
        # Write each file
        for fname, obj in files.items():
            path = os.path.join(out_dir, fname)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(to_jsonable(obj), f, indent=1, ensure_ascii=False, default=str)
        
        # Compute and write hashes.json last (after all files exist)
        self._write_hashes(out_dir)

    def _write_hashes(self, out_dir: str) -> None:
        """Compute SHA256 of all 8 content files and write hashes.json."""
        file_hashes = {}
        content_files = [
            "manifest.json", "identity.json", "geometry.json",
            "acoustic_reference.json", "measurement_provenance.json",
            "inversion_provenance.json", "solver_provenance.json",
            "validation.json"
        ]
        
        for fname in content_files:
            path = os.path.join(out_dir, fname)
            if os.path.exists(path):
                with open(path, "rb") as f:
                    content = f.read()
                file_hashes[fname] = hashlib.sha256(content).hexdigest()
        
        # Bundle hash = hash of concatenated sorted file hashes
        concat = "".join(file_hashes[f] for f in sorted(file_hashes.keys()))
        bundle_hash = hashlib.sha256(concat.encode()).hexdigest()
        
        self.hashes = HashBundle(
            schema_version=EVIDENCE_BUNDLE_SCHEMA,
            file_hashes=file_hashes,
            bundle_sha256=bundle_hash
        )
        
        # Write hashes.json
        hashes_path = os.path.join(out_dir, "hashes.json")
        with open(hashes_path, "w", encoding="utf-8") as f:
            json.dump(asdict(self.hashes), f, indent=1, ensure_ascii=False)

    @classmethod
    def from_dir(cls, bundle_dir: str) -> "EvidenceBundle":
        """Load bundle from directory (validates hashes)."""
        files = {}
        for fname in [
            "manifest.json", "identity.json", "geometry.json",
            "acoustic_reference.json", "measurement_provenance.json",
            "inversion_provenance.json", "solver_provenance.json",
            "validation.json", "hashes.json"
        ]:
            path = os.path.join(bundle_dir, fname)
            if not os.path.exists(path):
                raise FileNotFoundError(f"Missing bundle file: {fname}")
            with open(path, encoding="utf-8") as f:
                files[fname] = json.load(f)
        
        # Verify hashes
        hashes = files["hashes.json"]
        for fname, expected_hash in hashes.get("file_hashes", {}).items():
            path = os.path.join(bundle_dir, fname)
            with open(path, "rb") as f:
                actual_hash = hashlib.sha256(f.read()).hexdigest()
            if actual_hash != expected_hash:
                raise ValueError(f"Hash mismatch for {fname}: expected {expected_hash}, got {actual_hash}")
        
        # Verify bundle hash
        concat = "".join(hashes["file_hashes"][f] for f in sorted(hashes["file_hashes"].keys()))
        if hashlib.sha256(concat.encode()).hexdigest() != hashes.get("bundle_sha256"):
            raise ValueError("Bundle hash mismatch")
        
        # Reconstruct nested objects properly
        identity_data = files["identity.json"]
        identity_phonemes = {}
        for pid, pdata in identity_data.get("phonemes", {}).items():
            canonical = MeasuredAcousticIdentity(**pdata["canonical"])
            exemplars = [MeasuredAcousticIdentity(**e) for e in pdata.get("exemplars", [])]
            clusters = {k: [MeasuredAcousticIdentity(**e) for e in v] for k, v in pdata.get("clusters", {}).items()}
            identity_phonemes[pid] = PhonemeIdentitySet(
                phoneme_id=pdata["phoneme_id"],
                canonical=canonical,
                exemplars=exemplars,
                clusters=clusters,
                distribution=pdata.get("distribution", {}),
                uncertainty=pdata.get("uncertainty", {}),
                regimes=pdata.get("regimes", {}),
                provenance=pdata.get("provenance", {}),
                schema_version=pdata.get("schema_version", EVIDENCE_BUNDLE_SCHEMA)
            )
        identity = IdentityBundle(
            schema_version=identity_data.get("schema_version", EVIDENCE_BUNDLE_SCHEMA),
            phonemes=identity_phonemes,
            identity_metric=identity_data.get("identity_metric", {})
        )
        
        geometry_data = files["geometry.json"]
        geometry_phonemes = {}
        for pid, gdata in geometry_data.get("phonemes", {}).items():
            candidates = [GeometryCandidate(**c) for c in gdata.get("candidates", [])]
            geometry_phonemes[pid] = GeometryCandidateSet(
                phoneme_id=gdata["phoneme_id"],
                candidates=candidates,
                pareto_frontier=gdata.get("pareto_frontier", []),
                selected_candidate_id=gdata.get("selected_candidate_id"),
                schema_version=gdata.get("schema_version", EVIDENCE_BUNDLE_SCHEMA)
            )
        geometry = GeometryBundle(
            phonemes=geometry_phonemes,
            geometry_contract=geometry_data.get("geometry_contract", "D6/D7 19-node B-spline -> GeometryAdapter 44-seg"),
            schema_version=geometry_data.get("schema_version", EVIDENCE_BUNDLE_SCHEMA)
        )
        
        acoustic_data = files["acoustic_reference.json"]
        acoustic_refs = {}
        for pid, rdata in acoustic_data.get("references", {}).items():
            acoustic_refs[pid] = AcousticReference(**rdata)
        acoustic_reference = AcousticReferenceBundle(
            references=acoustic_refs,
            schema_version=acoustic_data.get("schema_version", EVIDENCE_BUNDLE_SCHEMA)
        )
        
        return cls(
            manifest=Manifest(**files["manifest.json"]),
            identity=identity,
            geometry=geometry,
            acoustic_reference=acoustic_reference,
            measurement_provenance=[MeasurementProvenance(**x) for x in files["measurement_provenance.json"]],
            inversion_provenance=[InversionProvenance(**x) for x in files["inversion_provenance.json"]],
            solver_provenance=[SolverProvenance(**x) for x in files["solver_provenance.json"]],
            validation=[ValidationResult(**x) for x in files["validation.json"]],
            hashes=HashBundle(**hashes)
        )


# ---------------------------------------------------------------------------
# Schema validation helpers
# ---------------------------------------------------------------------------
def validate_bundle(bundle_dir: str) -> tuple[bool, list[str]]:
    """Validate a bundle directory against EP-14 contract."""
    errors = []
    
    required_files = [
        "manifest.json", "identity.json", "geometry.json",
        "acoustic_reference.json", "measurement_provenance.json",
        "inversion_provenance.json", "solver_provenance.json",
        "validation.json", "hashes.json"
    ]
    
    # Check all files exist
    for fname in required_files:
        if not os.path.exists(os.path.join(bundle_dir, fname)):
            errors.append(f"Missing required file: {fname}")
    
    if errors:
        return False, errors
    
    try:
        # Try to load (validates hashes)
        bundle = EvidenceBundle.from_dir(bundle_dir)
        
        # Validate manifest
        if bundle.manifest.schema_version != EVIDENCE_BUNDLE_SCHEMA:
            errors.append(f"Manifest schema_version mismatch: {bundle.manifest.schema_version} != {EVIDENCE_BUNDLE_SCHEMA}")
        if bundle.manifest.foundation_freeze != FOUNDATION_FREEZE:
            errors.append(f"Foundation freeze mismatch: {bundle.manifest.foundation_freeze}")
        
        # Validate identity
        if bundle.identity.schema_version != EVIDENCE_BUNDLE_SCHEMA:
            errors.append("Identity schema_version mismatch")
        
        # Validate geometry
        if bundle.geometry.schema_version != EVIDENCE_BUNDLE_SCHEMA:
            errors.append("Geometry schema_version mismatch")
        
        # Validate acoustic reference
        if bundle.acoustic_reference.schema_version != EVIDENCE_BUNDLE_SCHEMA:
            errors.append("Acoustic reference schema_version mismatch")
        
        # Validate provenance files
        for prov in bundle.measurement_provenance:
            if prov.schema_version != EVIDENCE_BUNDLE_SCHEMA:
                errors.append(f"Measurement provenance schema mismatch: {prov.corpus_id}")
        
        for prov in bundle.inversion_provenance:
            if prov.schema_version != EVIDENCE_BUNDLE_SCHEMA:
                errors.append(f"Inversion provenance schema mismatch: {prov.phoneme_id}")
        
        for prov in bundle.solver_provenance:
            if prov.schema_version != EVIDENCE_BUNDLE_SCHEMA:
                errors.append(f"Solver provenance schema mismatch: {prov.solver}")
        
        # Validate validation results
        for val in bundle.validation:
            if val.schema_version != EVIDENCE_BUNDLE_SCHEMA:
                errors.append(f"Validation schema mismatch: {val.phoneme_id}")
        
        # Validate hashes
        if bundle.hashes.schema_version != EVIDENCE_BUNDLE_SCHEMA:
            errors.append("Hashes schema_version mismatch")
        
        # Cross-reference: manifest files should match actual files
        for fname, declared_hash in bundle.manifest.files.items():
            actual_hash = bundle.hashes.file_hashes.get(fname)
            if actual_hash and actual_hash != declared_hash:
                errors.append(f"Manifest hash mismatch for {fname}: declared {declared_hash}, actual {actual_hash}")
        
    except Exception as e:
        errors.append(f"Bundle validation error: {e}")
    
    return len(errors) == 0, errors


# ---------------------------------------------------------------------------
# Demo: create example bundle from existing artifacts
# ---------------------------------------------------------------------------
def _sha16_obj(obj: Any) -> str:
    """sha256_16 over canonical JSON — same algorithm as
    identity_factory.provenance.sha16_obj (kept local so this module stays
    import-standalone)."""
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _sha16_file(path: str) -> str:
    """sha256_16 of the raw bytes of a committed file (fail-closed)."""
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def _load_json(path: str) -> Any:
    """Load a committed evidence JSON; raises on missing/unparseable — the
    real-bundle builder is fail-closed by design (never fabricate)."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# Source files consumed by create_bundle_from_artifacts (all committed).
REAL_BUNDLE_SOURCES = (
    "identity_factory_out.json",
    "identity_set_out.json",
    "pcf2_candidate_phonemes.json",
    "pcf1_canonical_phonemes.json",
    "geometry_inversion_out.json",
    "geometry_inversion_sets.json",
    "reference_acoustic_href.json",
    "reference_acoustic_out.json",
    "kl_identity_preservation_out.json",
    "ep10_perceptual_layer_out.json",
    "ep11_identity_conservation_out.json",
)

# Geometry gate key -> canonical EP-15/EP-G key. Real committed keys come from
# geometry_inversion_out.json per_vowel[v].validation.gates; EP-G08 (FD/WG
# same-family agreement) has no geometry-gate equivalent and is sourced from
# the committed EP-07-rev2 gate EP-07-2 (H_wg vs H_kl_ss).
_GEOMETRY_GATE_KEY_MAP = {
    "EP-G01 positivity": "EP-G01_positivity",
    "EP-G02 smoothness": "EP-G02_smoothness",
    "EP-G03 passivity": "EP-G03_passivity",
    "EP-G04 tube validity": "EP-G04_tube_validity",
    "EP-G05 F1/F2/F3 objective present": "EP-G05_F1F2F3",
    "EP-G06 BW/Q NOT in production objective": "EP-G06_BW_Q",
    "EP-G07 H(f) produced": "EP-G07_Hf",
    "EP-G09 cross-vowel collateral (suite)": "EP-G09_cross_vowel",
    "EP-G10 reproducibility (suite)": "EP-G10_reproducibility",
}
_EP07_GATE_FD_WG = "EP-07-2 same-family H_wg ≈ H_kl_ss"


def compute_identity_metric(factory: dict, identity_set_out: dict,
                            sources_sha: Mapping[str, str]) -> dict:
    """Compute the registered identity_metric block (DR §4) from committed
    identity evidence, using identity_factory.identity_set.d_id itself.

    per_phoneme[p] = d_id(registered canonical anchor_p, window_aggregate_p)
      — anchor_p: PCF-1 / geo-lib formants_meas triple
        (identity_factory_out.json per_package[p].measured.{f1,f2,f3});
      — window_aggregate_p: IdentityFactory deterministic window aggregate
        triple (per_package[p].window_aggregate_hz) over n_windows corpus
        windows. chosen_K = 1 for all phonemes, so there is no cluster
        centroid to compare against.
    pairwise_matrix[p][q] = d_id(anchor_p, anchor_q) — informational only;
      NO separation bar is registered (DR §7).
    """
    import numpy as np

    # Packaging script import (NOT a runtime module; outside the EP-12 scan).
    from identity_factory.identity_set import d_id  # noqa: E402

    scales = (200.0, 300.0, 400.0)
    packages = factory["per_package"]
    per_phoneme: Dict[str, Any] = {}
    anchors: Dict[str, Tuple[float, float, float]] = {}
    for pid, pkg in packages.items():
        m = pkg["measured"]
        anchor = (float(m["f1"]), float(m["f2"]), float(m["f3"]))
        agg = pkg["window_aggregate_hz"]
        agg_t = (float(agg["F1"]), float(agg["F2"]), float(agg["F3"]))
        anchors[pid] = anchor
        val = d_id(anchor, agg_t, scales)
        per_phoneme[pid] = {
            "d_id_canonical_vs_window_aggregate": float(val),
            "compares": (
                "registered canonical anchor (PCF-1/geo-lib formants_meas) vs "
                "IdentityFactory deterministic window aggregate over n_windows "
                "corpus windows (chosen_K=1; no cluster centroid exists)"
            ),
            "anchor_F1F2F3_hz": list(anchor),
            "window_aggregate_hz": list(agg_t),
            "n_windows": int(pkg["n_windows"]),
            "package_sha16": pkg["package_sha16"],
        }

    pairwise = {
        p: {q: float(d_id(anchors[p], anchors[q], scales)) for q in anchors}
        for p in anchors
    }

    metric = {
        "name": "d_id",
        "version": "d_id-v1-registered-2026-10-05",
        "definition_dr": "docs/design/DSS_Identity_Metric_d_Registration_DR_2026-10-05.md",
        "input_domain": "formant triple (F1, F2, F3) in Hz (finite; F1, F2 > 0 for the spacing term)",
        "normalization_scales_hz": list(scales),
        "weights": {"w_p": 0.7, "w_s": 0.3},
        "formula": (
            "d_id = w_p * mean_i(|F_ai - F_bi| / s_i) "
            "+ w_s * mean_j(|(F_a(j+1)/max(F_aj,1)) - (F_b(j+1)/max(F_bj,1))| / s_j), "
            "i=1..3, j=1..2; s=(200,300,400) Hz; w_p=0.7, w_s=0.3"
        ),
        "aggregation": (
            "weighted mean-absolute normalized position distance (0.7) + "
            "formant-ratio spacing distance (0.3); NOT L2/Euclidean"
        ),
        "range": "[0, inf)",
        "registered_reference_bars": {
            "observation_max": 0.8,
            "composition_max": 0.35,
            "role": "referenced from EP-11; not defined or moved here",
        },
        "per_phoneme": per_phoneme,
        "pairwise_matrix": pairwise,
        "pairwise_note": (
            "d_id between phonemes' registered anchors (PCF-1 formants_meas "
            "triples). Informational — no separation bar is registered (DR §7)."
        ),
        "chosen_k_from_identity_set_evidence": {
            pid: int(identity_set_out.get("k_summary", {}).get(pid, {}).get("chosen_K", 1))
            for pid in per_phoneme
        },
        "computed_from": {
            **{fname: sources_sha[fname] for fname in sources_sha},
            "metric_implementation": "identity_factory/identity_set.py:d_id",
            "computed_by": "build_evidence_bundle.py",
        },
        "status": "REGISTERED_2026-10-05",
    }

    # Fail-closed: the registration requires all values finite.
    for pid, entry in per_phoneme.items():
        v = entry["d_id_canonical_vs_window_aggregate"]
        if not (isinstance(v, float) and np.isfinite(v)):
            raise ValueError(f"identity_metric per_phoneme[{pid}] not finite: {v!r}")
    for p, row in pairwise.items():
        for q, v in row.items():
            if not np.isfinite(v):
                raise ValueError(f"identity_metric pairwise[{p}][{q}] not finite: {v!r}")
    return metric


def create_bundle_from_artifacts(base_dir: Optional[str] = None,
                                 created_utc: Optional[str] = None,
                                 phoneme_order: Sequence[str] = ("a", "i", "u", "e", "o"),
                                 ) -> EvidenceBundle:
    """Assemble a REAL PRODUCTION_EVIDENCE bundle from committed artifacts.

    Authority: docs/design/DSS_Identity_Metric_d_Registration_DR_2026-10-05.md
    §5 (source map) and §4 (identity_metric block).

    Fail-closed: every consumed file must exist and parse; absent values are
    None with the reason recorded in provenance — never fabricated. Determinism:
    same inputs + same created_utc → byte-identical content files.
    """
    if base_dir is None:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    ts = created_utc or datetime.now(timezone.utc).isoformat()

    # --- fail-closed loads + source provenance -----------------------------
    sources_sha = {}
    for fname in REAL_BUNDLE_SOURCES:
        path = os.path.join(base_dir, fname)
        if not os.path.isfile(path):
            raise FileNotFoundError(f"real bundle source missing: {fname}")
        sources_sha[fname] = _sha16_file(path)

    factory = _load_json(os.path.join(base_dir, "identity_factory_out.json"))
    idset_out = _load_json(os.path.join(base_dir, "identity_set_out.json"))
    pcf2 = _load_json(os.path.join(base_dir, "pcf2_candidate_phonemes.json"))
    geo_sets = _load_json(os.path.join(base_dir, "geometry_inversion_sets.json"))
    geo_out = _load_json(os.path.join(base_dir, "geometry_inversion_out.json"))
    href = _load_json(os.path.join(base_dir, "reference_acoustic_href.json"))
    href_out = _load_json(os.path.join(base_dir, "reference_acoustic_out.json"))
    kl_out = _load_json(os.path.join(base_dir, "kl_identity_preservation_out.json"))
    ep10 = _load_json(os.path.join(base_dir, "ep10_perceptual_layer_out.json"))
    ep11 = _load_json(os.path.join(base_dir, "ep11_identity_conservation_out.json"))

    if factory.get("verdict") != "PASS":
        raise ValueError("identity_factory_out.json verdict is not PASS")
    phonemes = list(phoneme_order)
    missing = [p for p in phonemes if p not in factory["per_package"]]
    if missing:
        raise ValueError(f"identity_factory evidence missing phonemes: {missing}")

    # EP-02 cross-checks (fail-closed): chosen_K must be 1 for every phoneme
    # (the per-phoneme metric semantics assume no cluster centroid), and the
    # PCF-2 candidate package sha must match the committed IdentitySet
    # deterministic rebuild sha.
    for pid in phonemes:
        ks = idset_out.get("k_summary", {}).get(pid, {})
        if int(ks.get("chosen_K", 1)) != 1:
            raise ValueError(
                f"{pid}: chosen_K != 1 — per-phoneme metric semantics "
                f"(no cluster centroid) would not hold; extend the DR first")
        reb = idset_out.get("rebuild", {}).get(pid, {})
        pcf2_sha = pcf2["components"][pid]["package_sha16"]
        if reb.get("sha_a") not in (None, pcf2_sha):
            raise ValueError(
                f"{pid}: pcf2 package_sha16 {pcf2_sha} != IdentitySet rebuild "
                f"sha {reb.get('sha_a')}")

    # --- 1. manifest --------------------------------------------------------
    manifest = Manifest(
        bundle_id="dss-ep14-production-evidence-20261005",
        component_ids=list(phonemes),
        phoneme_ids=list(phonemes),
        corpus_ids=["opencpop"],
        notes=(
            "EP-14 PRODUCTION_EVIDENCE bundle assembled from committed "
            "measurement artifacts (identity factory EP-01, IdentitySet EP-02, "
            "geometry inversion EP-04, H_ref EP-06, renderer preservation "
            "EP-07-rev2, perceptual readiness EP-10, identity conservation "
            "EP-11 v2). All 5 PCF-1 vowels. Real H_ref committed as envelope "
            "sha16s + formant peaks (deterministic rebuild, EP06-G02); f0/BW/Q "
            "absent from the committed identity package (null, not fabricated)."
        ),
        demo=False,
        provenance="PRODUCTION_EVIDENCE_COMMITTED_ARTIFACTS",
        kind=KIND_PRODUCTION_EVIDENCE,
        source_provenance=dict(sources_sha),
    )

    # --- 2. identity (per-phoneme packages + registered metric) -------------
    idsets = idset_out.get("k_summary", {})
    identity_phonemes: Dict[str, PhonemeIdentitySet] = {}
    for pid in phonemes:
        pkg = factory["per_package"][pid]
        m = pkg["measured"]
        extras = m.get("extras", {})
        pcf2c = pcf2["components"][pid]
        ks = idsets.get(pid, {})
        identity_phonemes[pid] = PhonemeIdentitySet(
            phoneme_id=pid,
            canonical=MeasuredAcousticIdentity(
                phoneme_id=pid,
                window_id=m["window_id"],
                f1_hz=float(m["f1"]),
                f2_hz=float(m["f2"]),
                f3_hz=float(m["f3"]),
                # Real committed package has no numeric f0 (context only) and
                # BW/Q are DIAGNOSTIC_ONLY — None, never fabricated.
                f0_hz=None,
                bw1_hz=None, bw2_hz=None, bw3_hz=None,
                q1=None, q2=None, q3=None,
                spectral_env_sha16=pkg["package_sha16"],
                uncertainty={
                    "f1_unc_hz": float(m["f1_unc"]),
                    "f2_unc_hz": float(m["f2_unc"]),
                    "f3_unc_hz": float(m["f3_unc"]),
                },
                observation_context={
                    "f0_context": m["f0_context"],
                    "measurement_method": m["measurement_method"],
                    "register": m["register"],
                    "speaker_id": m["speaker_id"],
                    "speaker_class": m["speaker_class"],
                    "sample_id": m["sample_id"],
                    "n_windows": int(m["n_windows"]),
                    "window_aggregate_hz": extras.get("window_aggregate_hz"),
                    "anchor_vs_window_delta_hz": extras.get("anchor_vs_window_delta_hz"),
                },
            ),
            exemplars=[],
            clusters={},
            distribution={
                "n_windows": float(pkg["n_windows"]),
                "anchor_F1_hz": float(m["f1"]),
                "anchor_F2_hz": float(m["f2"]),
                "anchor_F3_hz": float(m["f3"]),
                "window_aggregate_F1_hz": float(pkg["window_aggregate_hz"]["F1"]),
                "window_aggregate_F2_hz": float(pkg["window_aggregate_hz"]["F2"]),
                "window_aggregate_F3_hz": float(pkg["window_aggregate_hz"]["F3"]),
            },
            uncertainty={
                "f1_unc_hz": float(m["f1_unc"]),
                "f2_unc_hz": float(m["f2_unc"]),
                "f3_unc_hz": float(m["f3_unc"]),
                "quality": float(m["quality"]),
            },
            regimes={
                "chosen_k": int(ks.get("chosen_K", pcf2c.get("chosen_k", 1))),
                "k_choice_reason": (ks.get("k_choice", {}) or {}).get(
                    "reason", "committed EP-02 k_choice"),
            },
            provenance={
                "identity_factory_package_sha16": pkg["package_sha16"],
                "identity_set_package_sha16": pcf2c["package_sha16"],
                "identity_set_id": pcf2c["identity_set_id"],
                "identity_authority": pkg["identity_authority"],
                "canonical_source": (
                    "pcf1_canonical_phonemes.json acoustic_signature."
                    "formants_meas_hz (== geo-lib formants_meas)"
                ),
                "if_gates": pkg["gates"],
                "factory_sources": factory["sources"],
                "protected_surface": factory["protected_surface"],
            },
        )

    identity_metric = compute_identity_metric(factory, idset_out, sources_sha)
    identity = IdentityBundle(phonemes=identity_phonemes, identity_metric=identity_metric)

    # --- 3. geometry (GeometryCandidateSet per phoneme, single-best forbidden)
    geometry_phonemes: Dict[str, GeometryCandidateSet] = {}
    for pid in phonemes:
        s = geo_sets[pid]
        cands = []
        for c in s["candidates"]:
            cands.append(GeometryCandidate(
                candidate_id=c["candidate_id"],
                a19_m2=[float(x) for x in c["a19"]],
                a44_m2=[float(x) for x in c["a44"]],
                objectives={k: float(v) for k, v in c["objective_vector"].items()},
                constraints={k: bool(v.get("ok")) for k, v in c["constraint_status"].items()},
                q_g=float(c["q_g"]),
                solver_status=c["solver_status"],
                provenance={
                    "constraint_status": c["constraint_status"],
                    "solver": c["provenance"],
                    "engine": s["engine"],
                    "policy": s["policy"],
                },
            ))
        geometry_phonemes[pid] = GeometryCandidateSet(
            phoneme_id=pid,
            candidates=cands,
            pareto_frontier=list(s["pareto_ids"]),
            # single_best_forbidden (committed policy) — no selected candidate.
            selected_candidate_id=None,
        )
    geometry = GeometryBundle(phonemes=geometry_phonemes)

    # --- 4. acoustic reference (committed-envelope representation) ----------
    refs: Dict[str, AcousticReference] = {}
    for pid in phonemes:
        c = href["components"][pid]
        hr = c["H_ref"]
        peaks = [float(x) for x in hr["formants_hz"]]
        refs[pid] = AcousticReference(
            phoneme_id=pid,
            geometry_candidate_id=f"geometry_sha16:{c['geometry_sha16']}",
            solver="Webster",
            f1_hz=peaks[0], f2_hz=peaks[1], f3_hz=peaks[2],
            # Full H(f) curves are not committed (git size policy); they are
            # recomputable deterministically (EP06-G02). Envelope sha16s below.
            freq_hz=None, H_real=None, H_imag=None,
            bw1_hz=None, bw2_hz=None, bw3_hz=None,
            solver_version=hr["solver_version"],
            mesh_params=hr["mesh"],
            numerical_tolerance=hr["tolerance"],
            reference_sha16=hr["env_sha16"],
            provenance={
                "source": "reference_acoustic_href.json",
                "solver_id": hr["solver_id"],
                "n_freq": hr["n_freq"],
                "H_ref_formants_hz": peaks,
                "mag_db_sha16": hr["mag_db_sha16"],
                "env_sha16": hr["env_sha16"],
                "geometry_sha16": c["geometry_sha16"],
                "formants_meas_hz": c["formants_meas_hz"],
                "H_ref_dual_KL": c["H_ref_dual"],
                "dual_policy": href["dual_policy"],
                "cross_check_envelope_lsd_db": href_out["cross_check"][pid]["envelope_lsd_db"],
                "full_curve_note": (
                    "full freq/magnitude arrays not committed (git size policy); "
                    "recomputable deterministically (EP06-G02 deterministic rebuild)"
                ),
                "formant_peak_note": (
                    "H_ref envelope peaks vs formants_meas gap recorded in "
                    "reference_acoustic_out.json findings."
                    "H_ref_formant_peaks_vs_formants_meas"
                ),
            },
        )
    acoustic_ref = AcousticReferenceBundle(references=refs)

    # --- 5. measurement provenance ------------------------------------------
    n_win = {pid: int(factory["per_package"][pid]["n_windows"]) for pid in phonemes}
    q_weights = [float(factory["per_package"][pid]["qg_roles"]["aggregation_weight"])
                 for pid in phonemes]
    measurement_prov = [
        MeasurementProvenance(
            corpus_id="opencpop",
            corpus_version="data03_stg2_real_geo/geo_library.npz + dA9_vowel_geo_lib.npz",
            speaker_ids=[factory["per_package"][phonemes[0]]["measured"]["speaker_id"]],
            window_selection={
                "per_phoneme_n_windows": n_win,
                "total_windows": float(sum(n_win.values())),
            },
            measurement_tool=factory["per_package"][phonemes[0]]["measured"]["measurement_method"],
            measurement_params={
                "identity_authority": "geo-lib formants_meas",
                "bw_q": "progressive/diagnostic (not identity hard gates yet)",
                "f4": "diagnostic/conditional (not primary)",
            },
            rejected_windows=[],
            q_g_stats={
                "aggregation_weight_mean": float(sum(q_weights) / len(q_weights)),
            },
            date_utc=ts,
        )
    ]

    # --- 6. inversion provenance --------------------------------------------
    inversion_prov = []
    for pid in phonemes:
        s = geo_sets[pid]
        pv = geo_out["per_vowel"][pid]
        qg = factory["per_package"][pid]["qg_roles"]
        inversion_prov.append(InversionProvenance(
            phoneme_id=pid,
            solver=s["engine"],
            solver_version="v1",
            constraints={
                "positivity": all(bool(c["constraint_status"]["positivity"]["ok"])
                                  for c in s["candidates"]),
                "smoothness": all(bool(c["constraint_status"]["smoothness"]["ok"])
                                  for c in s["candidates"]),
                "passivity": all(bool(c["constraint_status"]["passivity"]["ok"])
                                 for c in s["candidates"]),
                "tube_validity": all(bool(c["constraint_status"]["tube_validity"]["ok"])
                                     for c in s["candidates"]),
            },
            objective_weights={"layer1_F1F2F3": 1.0},
            q_g_contribution={
                "aggregation_weight": float(qg["aggregation_weight"]),
                "inversion_confidence_mean": float(qg["inversion_confidence_mean"]),
            },
            residuals={"best_rel_err_F1F2F3": float(pv["best_rel_err"])},
            pareto_method="10-D articulator family seeds (nelder-mead) + Pareto dominance (single-best forbidden)",
            date_utc=ts,
        ))

    # --- 7. solver provenance (registered dual policy: Webster + KL) --------
    webster_mesh = href["components"][phonemes[0]]["H_ref"]["mesh"]
    webster_tol = href["components"][phonemes[0]]["H_ref"]["tolerance"]
    kl_ref = href["components"][phonemes[0]]["H_ref_dual"]
    solver_prov = [
        SolverProvenance(
            solver="Webster",
            version=href["components"][phonemes[0]]["H_ref"]["solver_id"],
            mesh_params=webster_mesh,
            numerical_tolerance=webster_tol,
            validation_results={
                "role": "primary H_ref (cross-family diagnostic per dual_policy)",
                "cross_family_envelope_lsd_db": {
                    pid: float(href_out["cross_check"][pid]["envelope_lsd_db"])
                    for pid in phonemes
                },
                "classification": "CROSS_FAMILY_DIAGNOSTIC (DEF-01 class gap; NOT an identity gate)",
                "deterministic_rebuild_identical": {
                    pid: bool(href_out["rebuild"][pid]["identical"]) for pid in phonemes
                },
                "source": "reference_acoustic_out.json (EP-06 cross_check + rebuild)",
            },
            date_utc=ts,
        ),
        SolverProvenance(
            solver="KL",
            version=kl_ref["solver_id"],
            mesh_params={
                "n_seg": webster_mesh["n_seg"],
                "note": "state-space resolvent H_kl_ss; waveguide renderer H_wg sampled at 86500 Hz (EP-07)",
            },
            numerical_tolerance={"rel": 1e-9},
            validation_results={
                "role": "certification reference for KLRenderer (H_wg ≈ H_kl_ss dual)",
                "same_family_H_wg_vs_H_kl_ss_shape_lsd_db": {
                    pid: float(kl_out["per_vowel"][pid]["H_wg_vs_H_kl_ss"]["raw_shape_lsd_db"])
                    for pid in phonemes
                },
                "same_family_bar_lsd_db_ep07": float(
                    kl_out["findings"]["same_family_bars"]["lsd_db"]),
                "ep15_renderer_tolerance_lsd_db": 0.01,
                "source": "kl_identity_preservation_out.json (EP-07-rev2 per_vowel H_wg_vs_H_kl_ss)",
            },
            date_utc=ts,
        ),
    ]

    # --- 8. validation (real committed gate results) -------------------------
    ep07_gates = kl_out["gates"]
    if _EP07_GATE_FD_WG not in ep07_gates:
        raise ValueError(f"EP-07 gate key not found: {_EP07_GATE_FD_WG!r}")
    readiness = ep10["readiness"]
    validation = []
    for pid in phonemes:
        g = geo_out["per_vowel"][pid]["validation"]["gates"]
        ep_gates = {canon: bool(g[raw]) for raw, canon in _GEOMETRY_GATE_KEY_MAP.items()}
        ep_gates["EP-G08_FD_WG_agreement"] = bool(ep07_gates[_EP07_GATE_FD_WG])

        ep11_v = ep11["per_vowel"][pid]
        comp_d = float(ep11_v["d_id_final_vs_initial"])
        kl_stage = next(r for r in ep11_v["stages"] if r["stage"] == "H_ref_KL")
        kl_d = float(kl_stage["d_id"])
        kl_row = kl_out["per_vowel"][pid]["H_wg_vs_H_kl_ss"]

        validation.append(ValidationResult(
            phoneme_id=pid,
            ep_gates=ep_gates,
            identity_conservation={
                "composition_d_id": comp_d,
                "composition_bar": 0.35,
                "composition_within_bar": bool(comp_d <= 0.35),
                "KL_family_d_id": kl_d,
                "bar": 0.80,
                "PASS": bool(comp_d <= 0.35 and kl_d <= 0.80),
                "source": "ep11_identity_conservation_out.json (EP-11 v2 real measurement)",
                "note": (
                    "v2 measurement (TransitionModel v2 DR 2026-10-05); the "
                    "demo-era ==0.0 composition requirement is retired by the "
                    "d_id registration DR §6.1 in favor of the registered "
                    "composition bar 0.35"
                ),
            },
            renderer_preservation={
                "H_render_vs_H_ref_LSD": float(kl_row["raw_shape_lsd_db"]),
                "multi_band_errors": {
                    k: float(v) for k, v in kl_row["multi_band_shape_db"].items()
                },
                "pair": "H_wg_vs_H_kl_ss (same-family identity gate)",
                "classification": "SAME_FAMILY_IDENTITY_GATE (bar <= 0.01 dB)",
                "source": "kl_identity_preservation_out.json (EP-07-rev2)",
            },
            perceptual={
                "G1-C": readiness["G1-C"],
                "G1-R": readiness["G1-R"],
                "G1-P": readiness["G1-P"],
                "source": "ep10_perceptual_layer_out.json (EP-10 readiness)",
            },
            provenance={
                "ep_gates_source": (
                    "geometry_inversion_out.json per_vowel gates; EP-G08 from "
                    "kl_identity_preservation_out.json gate EP-07-2; key map "
                    "recorded in evidence_bundle._GEOMETRY_GATE_KEY_MAP"
                ),
                "raw_geometry_gate_keys": dict(g),
            },
            date_utc=ts,
        ))

    hashes = HashBundle(schema_version=EVIDENCE_BUNDLE_SCHEMA)
    return EvidenceBundle(
        manifest=manifest,
        identity=identity,
        geometry=geometry,
        acoustic_reference=acoustic_ref,
        measurement_provenance=measurement_prov,
        inversion_provenance=inversion_prov,
        solver_provenance=solver_prov,
        validation=validation,
        hashes=hashes,
    )


def write_bundle(bundle: EvidenceBundle, out_dir: str) -> str:
    """Write a bundle and finalize the hash chain over ALL content files.

    Unlike to_files() alone, this populates manifest.files with the sha256 of
    every content file and recomputes hashes.json afterwards, so the manifest
    participates in the integrity chain (used for PRODUCTION_EVIDENCE bundles).
    Returns the bundle_sha256.
    """
    bundle.to_files(out_dir)

    # sha256 of every content file as written (manifest included, but the
    # manifest still has empty files -> rewrite manifest, then re-hash).
    def _disk_sha(fname: str) -> str:
        with open(os.path.join(out_dir, fname), "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()

    content_files = [
        "identity.json", "geometry.json", "acoustic_reference.json",
        "measurement_provenance.json", "inversion_provenance.json",
        "solver_provenance.json", "validation.json",
    ]
    bundle.manifest = replace(
        bundle.manifest,
        files={fname: _disk_sha(fname) for fname in content_files},
    )
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(asdict(bundle.manifest), f, indent=1, ensure_ascii=False, default=str)
    bundle._write_hashes(out_dir)
    return bundle.hashes.bundle_sha256


def create_demo_bundle() -> EvidenceBundle:
    """Create a SCHEMA DEMO bundle. NOT measurement evidence.

    All content values are structural stand-ins so the 9-file bundle
    layout, hash chain, and cross-references can be exercised end to end.
    The two sha16 fields are computed from the payload actually embedded
    below (no hand-coded placeholder hashes). Formant/geometry values are
    demo stand-ins, not measured data; the bundle manifest self-declares
    this via demo=True / provenance="SCHEMA_DEMO_NOT_MEASUREMENT".
    The solver cross-check LSD values ARE the real committed EP-06/EP-07
    measurements (see comments below) so the provenance stays internally
    consistent with the rest of the repo.
    """
    now = datetime.now(timezone.utc).isoformat()

    # 1. Manifest (self-declared demo, not measurement evidence)
    manifest = Manifest(
        bundle_id="dss-ep14-demo-20261004",
        component_ids=["a", "i", "u", "e", "o"],
        phoneme_ids=["a", "i", "u", "e", "o"],
        corpus_ids=["opencpop", "opensinger", "avid"],
        notes="EP-14 SCHEMA DEMO bundle (structure example, NOT measurement evidence)",
        demo=True,
        provenance="SCHEMA_DEMO_NOT_MEASUREMENT",
    )

    # 2. Identity (from PCF-1 + EP-02/03)
    # Demo stand-in measurement; spectral_env_sha16 is computed from this
    # exact payload (not a placeholder).
    a_canonical_payload = {
        "phoneme_id": "a", "window_id": "a_001",
        "f0_hz": 120.0, "f1_hz": 645.0, "f2_hz": 1494.0, "f3_hz": 2651.0,
        "bw1_hz": 80.0, "bw2_hz": 120.0, "bw3_hz": 180.0,
        "q1": 8.06, "q2": 12.45, "q3": 14.73,
        "uncertainty": {"f1": 2.1, "f2": 5.3, "f3": 8.7},
        "observation_context": {"f0_regime": "120", "method": "LPC-18"},
    }
    identity = IdentityBundle(
        phonemes={
            "a": PhonemeIdentitySet(
                phoneme_id="a",
                canonical=MeasuredAcousticIdentity(
                    spectral_env_sha16=_sha16_obj(a_canonical_payload),
                    **a_canonical_payload,
                ),
                exemplars=[],
                clusters={},
                distribution={"f1_mean": 645.0, "f1_std": 15.2},
                uncertainty={"f1": 3.1, "f2": 8.4},
                regimes={"120": "observed", "385": "observed"}
            )
        }
    )
    
    # 3. Geometry (from EP-04/Route-B)
    geometry = GeometryBundle(
        phonemes={
            "a": GeometryCandidateSet(
                phoneme_id="a",
                candidates=[
                    GeometryCandidate(
                        candidate_id="a_cand_001",
                        a19_m2=[1.2e-4]*19,
                        a44_m2=[1.2e-4]*44,
                        objectives={"formants": 0.95, "smoothness": 0.88, "CSA": 0.92, "F3": 0.85, "passivity": 1.0, "tube_validity": 1.0},
                        constraints={"positivity": True, "smoothness": True, "passivity": True, "tube_validity": True},
                        q_g=0.92,
                        solver_status="converged",
                        provenance={"solver": "GeometryInversionEngine.v1", "iterations": 150}
                    )
                ],
                pareto_frontier=["a_cand_001"],
                selected_candidate_id="a_cand_001"
            )
        }
    )
    
    # 4. Acoustic Reference (from EP-06)
    # Demo stand-in H(f); reference_sha16 is computed from this exact
    # payload (not a placeholder).
    a_freq_hz = [0.0, 100.0, 200.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0]
    a_H_real = [1.0] * 8
    a_H_imag = [0.0] * 8
    acoustic_ref = AcousticReferenceBundle(
        references={
            "a": AcousticReference(
                phoneme_id="a",
                geometry_candidate_id="a_cand_001",
                solver="FD",
                freq_hz=a_freq_hz,
                H_real=a_H_real,
                H_imag=a_H_imag,
                f1_hz=645.0, f2_hz=1494.0, f3_hz=2651.0,
                bw1_hz=80.0, bw2_hz=120.0, bw3_hz=180.0,
                solver_version="FD-solver.v1",
                mesh_params={"N_seg": 44, "dx": 0.001, "dt": 1e-6},
                numerical_tolerance={"rel": 1e-6, "abs": 1e-9},
                reference_sha16=_sha16_obj(
                    {"freq_hz": a_freq_hz, "H_real": a_H_real, "H_imag": a_H_imag}
                ),
            )
        }
    )
    
    # 5. Measurement Provenance
    measurement_prov = [
        MeasurementProvenance(
            corpus_id="opencpop",
            corpus_version="1.0",
            speaker_ids=[f"spk{i:02d}" for i in range(1, 19)],
            window_selection={"method": "median_LPC18", "n_windows": 2829, "finals": 24},
            measurement_tool="LPC-parselmouth-v4",
            measurement_params={"order": 18, "pre_emphasis": 0.97},
            rejected_windows=[],
            q_g_stats={"mean": 0.89, "std": 0.07}
        )
    ]
    
    # 6. Inversion Provenance
    inversion_prov = [
        InversionProvenance(
            phoneme_id="a",
            solver="GeometryInversionEngine.v1",
            solver_version="1.0",
            constraints={"positivity": True, "smoothness": True, "passivity": True, "tube_validity": True},
            objective_weights={"formants": 1.0, "smoothness": 0.1, "CSA": 0.05, "F3": 0.05, "passivity": 10.0, "tube": 10.0},
            q_g_contribution={"mean": 0.92},
            residuals={"formants": 0.02, "smoothness": 0.08},
            pareto_method="NSGA-II"
        )
    ]
    
    # 7. Solver Provenance
    # Real cross-solver LSD values from the committed EP-06/EP-07-rev2
    # evidence (vowel "a"):
    #   SAME-FAMILY identity gate (bar <= 0.01 dB): KL44 waveguide renderer
    #     H_wg vs KL state-space resolvent H_kl_ss
    #     -> raw_shape_lsd_db = 0.008021216028384038 dB
    #     (kl_identity_preservation_out.json, EP-07-rev2).
    #   CROSS-FAMILY diagnostic (DEF-01 class gap, NOT an identity gate):
    #     KL resolvent vs Webster-ABCD chain
    #     -> envelope_lsd_db = 16.793296194808022 dB raw,
    #        11.049543056745726 dB after bridge correction
    #     (reference_acoustic_out.json EP-06 cross_check +
    #      kl_identity_preservation_out.json EP-07-rev2 bridge residual,
    #      pair H_kl_ss_vs_H_webster).
    # Each pair is recorded ONCE per value; both directions of the
    # same-family pair quote the SAME measurement (no contradiction).
    LSD_SAME_FAMILY_KL_WG_VS_KL_SS = 0.008021216028384038
    LSD_CROSS_FAMILY_KL_SS_VS_WEBSTER_RAW = 16.793296194808022
    LSD_CROSS_FAMILY_KL_SS_VS_WEBSTER_BRIDGE_RESIDUAL = 11.049543056745726
    LSD_CROSS_FAMILY_WG_VS_WEBSTER_RAW = 16.79397921503274
    LSD_CROSS_FAMILY_WG_VS_WEBSTER_BRIDGE_RESIDUAL = 11.04892610037123
    solver_prov = [
        SolverProvenance(
            solver="FD",
            version="FD-solver.v1",
            mesh_params={"N_seg": 44, "dx": 0.001, "dt": 1e-6},
            numerical_tolerance={"rel": 1e-6, "abs": 1e-9},
            validation_results={
                # Same-family pair (identity gate): FD (KL state-space
                # resolvent family) vs KL44 waveguide renderer.
                "FD_vs_KL_LSD": LSD_SAME_FAMILY_KL_WG_VS_KL_SS,
                "FD_vs_KL_classification": "SAME_FAMILY_IDENTITY_GATE (bar <= 0.01 dB)",
                "FD_vs_KL_source": "kl_identity_preservation_out.json (EP-07-rev2, vowel a, H_wg_vs_H_kl_ss)",
                # Cross-family pair (diagnostic only): FD (KL resolvent)
                # vs Webster-ABCD chain.
                "FD_vs_Webster_LSD": LSD_CROSS_FAMILY_KL_SS_VS_WEBSTER_RAW,
                "FD_vs_Webster_LSD_bridge_residual": LSD_CROSS_FAMILY_KL_SS_VS_WEBSTER_BRIDGE_RESIDUAL,
                "FD_vs_Webster_classification": "CROSS_FAMILY_DIAGNOSTIC (DEF-01 class gap; NOT an identity gate)",
                "FD_vs_Webster_source": "reference_acoustic_out.json (EP-06, vowel a, cross_check.envelope_lsd_db)",
            },
        ),
        SolverProvenance(
            solver="KL",
            version="kl44",
            mesh_params={"N_seg": 44, "sample_rate": 86500},
            numerical_tolerance={"rel": 1e-9},
            validation_results={
                # Same pair as FD_vs_KL_LSD above: SAME value, one measurement.
                "KL_vs_FD_LSD": LSD_SAME_FAMILY_KL_WG_VS_KL_SS,
                "KL_vs_FD_classification": "SAME_FAMILY_IDENTITY_GATE (bar <= 0.01 dB)",
                "KL_vs_FD_source": "kl_identity_preservation_out.json (EP-07-rev2, vowel a, H_wg_vs_H_kl_ss)",
                # Cross-family pair (diagnostic only): KL44 waveguide
                # renderer vs Webster-ABCD chain.
                "KL_vs_Webster_LSD": LSD_CROSS_FAMILY_WG_VS_WEBSTER_RAW,
                "KL_vs_Webster_LSD_bridge_residual": LSD_CROSS_FAMILY_WG_VS_WEBSTER_BRIDGE_RESIDUAL,
                "KL_vs_Webster_classification": "CROSS_FAMILY_DIAGNOSTIC (DEF-01 class gap; NOT an identity gate)",
                "KL_vs_Webster_source": "kl_identity_preservation_out.json (EP-07-rev2, vowel a, H_wg_vs_H_webster)",
            },
        ),
    ]
    
    # 8. Validation (EP-05/EP-11)
    validation = [
        ValidationResult(
            phoneme_id="a",
            ep_gates={
                "EP-G01_positivity": True,
                "EP-G02_smoothness": True,
                "EP-G03_passivity": True,
                "EP-G04_tube_validity": True,
                "EP-G05_F1F2F3": True,
                "EP-G06_BW_Q": True,
                "EP-G07_Hf": True,
                "EP-G08_FD_WG_agreement": True,
                "EP-G09_cross_vowel": True,
                "EP-G10_reproducibility": True,
            },
            identity_conservation={
                "composition_d_id": 0.0,
                "KL_family_d_id": 0.18,
                "bar": 0.80,
                "PASS": True
            },
            renderer_preservation={
                "H_render_vs_H_ref_LSD": 0.008,
                "multi_band_errors": {"0-500": 0.001, "500-1500": 0.002, "1500-3000": 0.005, "3000-8000": 0.012}
            },
            perceptual={
                "G1-C": "GREEN",
                "G1-R": "GREEN",
                "G1-P": "INFORMATIVE"
            }
        )
    ]
    
    # 9. Hashes (will be computed on write)
    hashes = HashBundle(schema_version=EVIDENCE_BUNDLE_SCHEMA)
    
    return EvidenceBundle(
        manifest=manifest,
        identity=identity,
        geometry=geometry,
        acoustic_reference=acoustic_ref,
        measurement_provenance=measurement_prov,
        inversion_provenance=inversion_prov,
        solver_provenance=solver_prov,
        validation=validation,
        hashes=hashes
    )


if __name__ == "__main__":
    # Create demo bundle (SCHEMA DEMO — NOT measurement evidence)
    print("WARNING: this writes a SCHEMA DEMO bundle, NOT measurement evidence. "
          "All content values are structural stand-ins.")
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence_bundle_demo")
    bundle = create_demo_bundle()
    bundle.to_files(out_dir)
    print(f"Demo bundle written to {out_dir}")
    
    # Validate
    ok, errors = validate_bundle(out_dir)
    print(f"Validation: {'PASS' if ok else 'FAIL'}")
    for e in errors:
        print(f"  ERROR: {e}")