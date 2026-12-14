# -*- coding: utf-8 -*-
"""verify_ep13_cpp_runtime: EP-13 C++ Runtime Contract Alignment Gate

Maps frozen Python runtime_contract.py (schema 1, freeze DSS_V4.2_Identity_Geometry_Foundation_2026-10-03)
to C++ Core object graph. Verifies:

  1. Python runtime contract invariants I1-I6 + EP-12 READ/EXECUTE/FORBIDDEN
  2. C++ runtime contract (runtime_contract.h + eng_runtime_contract.cpp) invariants
  3. Cross-language contract alignment: same schema, same invariants, same object graph
  4. PCA-R C++ object model mapping (RuntimeContext, RuntimeState, Timeline, DSSRuntime)
  5. EP-12 Runtime contract compliance: Runtime READ/EXECUTE/FORBIDDEN sets frozen

Writes verify_ep13_cpp_runtime_out.json

Run:  python -X utf8 verify_ep13_cpp_runtime.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import subprocess
import sys
import hashlib
from datetime import datetime, timezone
from typing import Any, Mapping

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "verify_ep13_cpp_runtime_out.json")

# EP-13 requirements (from checklist + DR)
EP13_REQUIREMENTS = {
    "schema_version": 1,
    "foundation_freeze": "DSS_V4.2_Identity_Geometry_Foundation_2026-10-03",
    "invariants": {
        "I1_acoustic_no_f0": True,
        "I2_realization_may_have_f0": True,
        "I3_geometry_not_identity": True,
        "I4_identity_not_harmonic_peaks": True,
        "I5_no_phoneme_wav": True,
        "I6_p1_not_1944": True,
    },
    "ep12_read_set": ["PCF", "IdentitySet", "Geometry", "Acoustic", "SourcePolicy"],
    "ep12_execute_set": ["realization", "trajectory", "timing", "coarticulation", "rendering"],
    "ep12_forbidden_set": [
        "LEARN identity", "INFER identity", "OPTIMIZE identity",
        "MODIFY PCF", "MODIFY Registry"
    ],
}

# Must-match C++ object model fields (from runtime_contract.h / runtime_object_model.h)
CPP_REQUIRED_FIELDS = {
    "IdentityState": ["primitive_id", "ipa", "phoneme_class", "identity_class", "identity_sha16"],
    "GeometryState": ["n_seg", "a44_m2", "a19_m2", "geometry_sha16"],
    "AcousticStateRef": ["f1_hz", "f2_hz", "f3_hz", "bw1_hz", "q1", "env_sha16"],
    "SourceState": ["f0_hz", "tension", "airflow", "omega", "larynx_r", "attack", "voicing", "noise_bias"],
    "RealizationState": ["f0_hz", "f0_t_hz", "f0_t_ms", "alpha", "register_id", "renderer_id", "continuous"],
    "PhonemeObject": ["identity", "geometry", "acoustic", "source", "realization", "contract_schema"],
    "RuntimeContext": ["sample_rate", "audio_format", "target_language", "speaker_id", "style_id", "renderer_id", "f0_regime", "random_seed", "certification_policy"],
    "RuntimeState": ["current_time_ms", "current_frame", "global_f0", "global_energy", "phrase_state", "speaker_state", "source_state", "filter_state", "articulation_state", "renderer_state", "continuity"],
    "ContinuityState": ["oscillator_phase", "source_phase", "filter_memory", "energy", "f0", "articulation", "last_component_id", "last_t_ms"],
    "Timeline": ["duration_ms", "events"],
    "PhonemeComponent": ["identity", "geometry", "acoustic", "source_policy", "realization_template", "component_schema"],
    "PhonemeTrajectory": ["component_id", "duration_ms", "geometry_series", "f0_series", "phase_timeline_ms", "phases", "cv_kind"],
    "AudioBuffer": ["data", "sample_rate", "buf_sha16", "identity_sha16"],
}


def run_python_freeze_gate() -> dict[str, Any]:
    """Run Python verify_runtime_contract_freeze.py and parse output."""
    result = subprocess.run(
        [sys.executable, "-X", "utf8", os.path.join(BASE, "verify_runtime_contract_freeze.py")],
        capture_output=True, cwd=BASE,
    )
    out_path = os.path.join(BASE, "verify_runtime_contract_freeze_out.json")
    if os.path.exists(out_path):
        with open(out_path, "rb") as f:
            content = f.read()
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            text = content.decode("latin-1")
        text = ''.join(c if ord(c) < 128 else '?' for c in text)
        return json.loads(text)
    return {"PASS": False, "error": "Python freeze gate output not found", 
            "stdout": result.stdout.decode("latin-1", errors="replace") if result.stdout else "",
            "stderr": result.stderr.decode("latin-1", errors="replace") if result.stderr else ""}


def build_cpp_gate() -> tuple[bool, str]:
    """Build the C++ eng_runtime_contract.cpp executable."""
    cpp_file = os.path.join(BASE, "cpp", "eng_runtime_contract.cpp")
    out_exe = os.path.join(BASE, "cpp", "eng_runtime_contract.exe")
    
    if not os.path.exists(cpp_file):
        return False, f"C++ source not found: {cpp_file}"
    
    # Use MSVC cl.exe (assumes vcvars already set in environment)
    # Try cl.exe directly
    cmd = [
        "cl", "/std:c++17", "/I.", "/Ithird_party/JUCE-8.0.8/modules",
        "/EHsc", "/W3", "/O2",
        cpp_file,
        f"/Fe{out_exe}"
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=os.path.join(BASE, "cpp"), timeout=60)
        if result.returncode == 0:
            return True, out_exe
        return False, f"Build failed: {result.stderr}"
    except FileNotFoundError:
        # Try with vcvars via batch
        vcvars = r"D:\Applications\VisualStudio\VC\Auxiliary\Build\vcvars64.bat"
        if os.path.exists(vcvars):
            bat_cmd = f'"{vcvars}" && ' + " ".join(cmd)
            result = subprocess.run(bat_cmd, capture_output=True, text=True, shell=True, cwd=os.path.join(BASE, "cpp"), timeout=120)
            if result.returncode == 0:
                return True, out_exe
            return False, f"Build failed (vcvars): {result.stderr}"
        return False, "cl.exe not found and vcvars64.bat not found"
    except subprocess.TimeoutExpired:
        return False, "Build timeout"


def run_cpp_gate(exe_path: str) -> dict[str, Any]:
    """Run the C++ runtime contract verification executable."""
    out_json = os.path.join(BASE, "cpp", "eng_runtime_contract_out.json")
    
    try:
        # Run with stdout/stderr to DEVNULL to avoid encoding issues in subprocess threads
        with open(os.devnull, 'w') as devnull:
            subprocess.run([exe_path], stdout=devnull, stderr=devnull, 
                           cwd=os.path.join(BASE, "cpp"), timeout=30)
        if os.path.exists(out_json):
            with open(out_json, "rb") as f:
                content = f.read()
            try:
                text = content.decode("utf-8")
            except UnicodeDecodeError:
                text = content.decode("latin-1")
            text = ''.join(c if ord(c) < 128 else '?' for c in text)
            return json.loads(text)
        return {"PASS": False, "error": "C++ output JSON not found"}
    except subprocess.TimeoutExpired:
        return {"PASS": False, "error": "C++ gate timeout"}


def verify_cross_language_alignment(py_result: dict, cpp_result: dict) -> dict[str, Any]:
    """Verify Python and C++ contracts are aligned."""
    checks = {}
    
    # 1. Schema version match
    py_schema = py_result.get("contract_schema")
    cpp_schema = cpp_result.get("contract_schema")
    checks["schema_version_match"] = {
        "ok": py_schema == cpp_schema == 1,
        "detail": f"Python={py_schema}, C++={cpp_schema}"
    }
    
    # 2. Foundation freeze match
    py_freeze = py_result.get("foundation_freeze")
    cpp_freeze = cpp_result.get("foundation_freeze")
    checks["foundation_freeze_match"] = {
        "ok": py_freeze == cpp_freeze == "DSS_V4.2_Identity_Geometry_Foundation_2026-10-03",
        "detail": f"Python={py_freeze}, C++={cpp_freeze}"
    }
    
    # 3. Invariants match
    py_inv = py_result.get("phoneme_object_invariants", {}).get("checks", {})
    cpp_inv = cpp_result.get("phoneme_object_invariants", {}).get("checks", [])
    
    # Convert C++ array to dict for comparison
    cpp_inv_dict = {c["id"]: c["ok"] for c in cpp_inv}
    
    invariant_match = True
    mismatches = []
    for inv_id, expected_ok in EP13_REQUIREMENTS["invariants"].items():
        py_ok = py_inv.get(inv_id, {}).get("ok", False)
        cpp_ok = cpp_inv_dict.get(inv_id, False)
        if py_ok != expected_ok or cpp_ok != expected_ok:
            invariant_match = False
            mismatches.append(f"{inv_id}: py={py_ok}, cpp={cpp_ok}, expected={expected_ok}")
    
    checks["invariants_aligned"] = {
        "ok": invariant_match,
        "detail": mismatches if mismatches else "All I1-I6 match across languages"
    }
    
    # 4. Both pass
    checks["both_pass"] = {
        "ok": py_result.get("PASS", False) and cpp_result.get("PASS", False),
        "detail": f"Python={py_result.get('PASS')}, C++={cpp_result.get('PASS')}"
    }
    
    return {
        "checks": checks,
        "PASS": all(c["ok"] for c in checks.values())
    }


def verify_ep12_runtime_contract_compliance(cpp_result: dict) -> dict[str, Any]:
    """Verify EP-12 Runtime Contract compliance from the C++ program's ACTUAL output.

    The C++ gate (eng_runtime_contract.cpp) computes the structural checks for
    real (authority-enum ordinals, read-only registry reference via the actual
    pointer-to-member type) and emits them under ep12_cpp_compliance. Here we
    read those booleans fail-closed (missing output => not ok) and additionally
    require the C++-emitted authority sets to equal the frozen EP-12 sets.
    """
    checks = {}

    compliance = cpp_result.get("ep12_cpp_compliance")
    if not isinstance(compliance, dict):
        compliance = {}

    ep12_items = {
        "read_authority_enum":
            "ReadAuthority must define kPCF..kSourcePolicy (ordinals 0-4)",
        "execute_authority_enum":
            "ExecuteAuthority must define kRealization..kRendering (ordinals 0-4)",
        "forbidden_authority_enum":
            "ForbiddenAuthority must define kLearnIdentity..kModifyRegistry (ordinals 0-4)",
        "registry_ref_read_only":
            "PhonemeInstance::component must be a const PhonemeComponent* "
            "(read-only registry reference)",
    }
    for key, desc in ep12_items.items():
        reported = compliance.get(key)
        checks[key] = {
            "ok": reported is True,
            "detail": f"{desc}; C++ reported {reported!r}"
        }

    # Authority sets: the C++-emitted sets must match the frozen EP-12 sets
    # exactly (computed comparison, not an assertion about the header text).
    sets = cpp_result.get("ep12_authority_sets")
    if not isinstance(sets, dict):
        sets = {}
    for set_name, req_key in (
            ("READ", "ep12_read_set"),
            ("EXECUTE", "ep12_execute_set"),
            ("FORBIDDEN", "ep12_forbidden_set")):
        emitted = sets.get(set_name)
        expected = EP13_REQUIREMENTS[req_key]
        checks[f"{set_name.lower()}_set_match"] = {
            "ok": emitted == expected,
            "detail": f"emitted={emitted!r}, frozen={expected!r}"
        }

    return {
        "checks": checks,
        "PASS": all(c["ok"] for c in checks.values())
    }


def verify_pca_r_cpp_model(cpp_result: dict) -> dict[str, Any]:
    """Verify PCA-R C++ object model from the C++ program's ACTUAL output.

    The C++ gate computes per-type checks (member traits for concrete types,
    abstractness for Renderer/DSSRuntime) and emits them under
    pca_r_cpp_model, plus the full required-field checklist under
    cpp_required_fields. Both are read fail-closed here; the checked field
    names must match CPP_REQUIRED_FIELDS exactly.
    """
    checks = {}

    required_types = [
        "RuntimeContext", "RuntimeState", "ContinuityState", "Timeline",
        "PhonemeComponent", "PhonemeInstance", "ExecutionContext",
        "PhonemeState", "PhonemeTrajectory", "AudioBuffer",
        "Renderer", "DSSRuntime"
    ]

    model = cpp_result.get("pca_r_cpp_model")
    if not isinstance(model, dict):
        model = {}

    for t in required_types:
        reported = model.get(t)
        checks[f"type_{t}"] = {
            "ok": reported is True,
            "detail": f"{t} reported {reported!r} by C++ gate "
                      f"(member traits / interface abstractness)"
        }

    # Field-level: every CPP_REQUIRED_FIELDS entry must be verified by the C++
    # program against the real struct, with the exact same field-name list.
    fields_report_raw = cpp_result.get("cpp_required_fields")
    fields_report = {}
    if isinstance(fields_report_raw, list):
        for r in fields_report_raw:
            if isinstance(r, dict) and "type" in r:
                fields_report[r["type"]] = r

    for type_name, req_fields in CPP_REQUIRED_FIELDS.items():
        rep = fields_report.get(type_name)
        if rep is None:
            checks[f"fields_{type_name}"] = {
                "ok": False,
                "detail": "missing from C++ cpp_required_fields output"
            }
            continue
        checked = rep.get("fields_checked", [])
        missing = rep.get("missing", [])
        ok = (rep.get("ok") is True and not missing
              and checked == req_fields)
        detail = f"missing={missing!r}; C++ checked {len(checked)} fields"
        if checked != req_fields:
            detail += "; field-name list mismatch vs CPP_REQUIRED_FIELDS"
        checks[f"fields_{type_name}"] = {"ok": ok, "detail": detail}

    return {
        "checks": checks,
        "PASS": all(c["ok"] for c in checks.values())
    }


def main() -> int:
    print("=== EP-13 C++ Runtime Contract Alignment ===")
    
    # 1. Run Python freeze gate
    print("\n[1/5] Running Python runtime contract freeze gate...")
    py_result = run_python_freeze_gate()
    py_pass = py_result.get("PASS", False)
    print(f"    Python freeze: {'PASS' if py_pass else 'FAIL'}")
    
    # 2. Build C++ gate
    print("\n[2/5] Building C++ runtime contract gate...")
    build_ok, build_result = build_cpp_gate()
    if not build_ok:
        print(f"    Build FAILED: {build_result}")
        cpp_result = {"PASS": False, "error": build_result}
    else:
        print(f"    Build OK: {build_result}")
        
        # 3. Run C++ gate
        print("\n[3/5] Running C++ runtime contract gate...")
        cpp_result = run_cpp_gate(build_result)
        cpp_pass = cpp_result.get("PASS", False)
        print(f"    C++ gate: {'PASS' if cpp_pass else 'FAIL'}")
    
    # 4. Cross-language alignment
    print("\n[4/5] Verifying cross-language contract alignment...")
    alignment = verify_cross_language_alignment(py_result, cpp_result)
    align_pass = alignment["PASS"]
    for check_id, check in alignment["checks"].items():
        print(f"    {check_id}: {'PASS' if check['ok'] else 'FAIL'} - {check['detail']}")
    
    # 5. EP-12 Runtime contract compliance
    print("\n[5/5] Verifying EP-12 Runtime contract compliance...")
    ep12 = verify_ep12_runtime_contract_compliance(cpp_result)
    ep12_pass = ep12["PASS"]
    for check_id, check in ep12["checks"].items():
        print(f"    {check_id}: {'PASS' if check['ok'] else 'FAIL'} - {check['detail']}")
    
    # 6. PCA-R C++ model
    print("\n[6/6] Verifying PCA-R C++ object model...")
    pca_r = verify_pca_r_cpp_model(cpp_result)
    pca_r_pass = pca_r["PASS"]
    for check_id, check in pca_r["checks"].items():
        print(f"    {check_id}: {'PASS' if check['ok'] else 'FAIL'} - {check['detail']}")
    
    # Overall
    overall_pass = py_pass and cpp_result.get("PASS", False) and align_pass and ep12_pass and pca_r_pass
    
    # Build final evidence
    payload = {
        "gate": "EP-13 C++ Runtime Contract Alignment",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "foundation_freeze": "DSS_V4.2_Identity_Geometry_Foundation_2026-10-03",
        "schema_version": 1,
        "ep13_requirements": EP13_REQUIREMENTS,
        "python_freeze_gate": py_result,
        "cpp_gate": cpp_result,
        "cross_language_alignment": alignment,
        "ep12_runtime_contract_compliance": ep12,
        "pca_r_cpp_model": pca_r,
        "overall_PASS": overall_pass,
        "status": "EP-13 COMPLETED" if overall_pass else "EP-13 FAILED",
        "next": "EP-14 Evidence Bundle Contract" if overall_pass else "Fix alignment failures"
    }
    
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')    
    print(f"\n=== EP-13 Overall: {'PASS' if overall_pass else 'FAIL'} ===")
    print(f"Evidence written to: {OUT}")
    
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())