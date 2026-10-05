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
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping, Optional, Sequence

# ---------------------------------------------------------------------------
# Contract version
# ---------------------------------------------------------------------------
EVIDENCE_BUNDLE_SCHEMA = 1
EVIDENCE_BUNDLE_VERSION = "1.0"
FOUNDATION_FREEZE = "DSS_V4.2_Identity_Geometry_Foundation_2026-10-03"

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

# ---------------------------------------------------------------------------
# 2. IDENTITY
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class MeasuredAcousticIdentity:
    """Single-window measurement (from EP-03)."""
    phoneme_id: str
    window_id: str
    f0_hz: float
    f1_hz: float
    f2_hz: float
    f3_hz: float
    bw1_hz: float
    bw2_hz: float
    bw3_hz: float
    q1: float
    q2: float
    q3: float
    spectral_env_sha16: str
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
    identity_metric: Mapping[str, Any] = field(default_factory=dict)  # d_id config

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
    solver_status: str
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
    """H_ref(f) from forward solver (EP-06)."""
    phoneme_id: str
    geometry_candidate_id: str
    solver: str  # "FD" | "Webster" | "KL"
    freq_hz: Sequence[float]
    H_real: Sequence[float]
    H_imag: Sequence[float]
    f1_hz: float
    f2_hz: float
    f3_hz: float
    bw1_hz: float
    bw2_hz: float
    bw3_hz: float
    solver_version: str
    mesh_params: Mapping[str, Any] = field(default_factory=dict)
    numerical_tolerance: Mapping[str, float] = field(default_factory=dict)
    reference_sha16: str = ""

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