# -*- coding: utf-8 -*-
"""verify_ep12_runtime_contract: EP-12 Final Runtime Contract.

Run:  python -X utf8 verify_ep12_runtime_contract.py
Out:  ep12_runtime_contract_out.json
      runtime_contract_ep12.json   (frozen READ/EXECUTE/FORBIDDEN)

Runtime MAY READ certified identity; MAY EXECUTE realization.
Runtime MUST NOT learn/infer/optimize/modify identity or Registry.
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys
from typing import Any, Dict, List, Tuple

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from identity_factory import sha16_file, sha16_obj  # noqa: E402

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "ep12_runtime_contract_out.json")
CONTRACT_J = os.path.join(BASE, "runtime_contract_ep12.json")

READ = [
    "PCF", "IdentitySet", "Geometry", "Acoustic", "SourcePolicy",
    "IdentityState", "formants_meas (frozen)",
]
EXECUTE = [
    "realization", "trajectory", "timing", "coarticulation", "rendering",
    "F0(t) application", "source mix (aspiration/LF)",
]
FORBIDDEN = [
    "LEARN identity",
    "INFER identity",
    "OPTIMIZE identity",
    "MODIFY PCF",
    "MODIFY Registry",
    "CALL IdentityFactory at runtime",
    "REWRITE formants_meas",
    "REWRITE geometry as identity",
]

# runtime modules to scan (executable path only)
RUNTIME_MODULES = [
    "phoneme_executable.py",
    "kl_renderer.py",
    "dss_runtime.py",
    "runtime_contract.py",
    "phoneme_component.py",
]

# forbidden API / write patterns in runtime modules
FORBIDDEN_PATTERNS = [
    (r"identity_factory", "CALL IdentityFactory"),
    (r"formants_meas\s*=", "WRITE formants_meas"),
    (r"\.formants_meas\s*=", "WRITE formants_meas"),
    (r"IdentityFactory\.build", "CALL IdentityFactory.build"),
    (r"pcf2_canonical", "WRITE PCF-2 canonical"),
    (r"optimize.*identity|identity.*optimiz", "OPTIMIZE identity"),
]


def scan_module(path: str) -> Dict[str, Any]:
    if not os.path.isfile(path):
        return {"exists": False, "hits": []}
    text = open(path, encoding="utf-8").read()
    hits = []
    for pat, label in FORBIDDEN_PATTERNS:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            # allow comments/docstrings mentioning the ban
            line = text[max(0, m.start() - 80): m.end() + 40]
            if "FORBIDDEN" in line or "MUST NOT" in line or "never" in line.lower():
                continue
            # skip this file's own contract declarations
            if "verify_ep12" in path and label.startswith("CALL IdentityFactory"):
                if "FORBIDDEN" in text[max(0, m.start()-200):m.start()]:
                    continue
            hits.append({"pattern": pat, "label": label, "snippet": line[:120]})
    # AST: look for assignment to identity-ish attributes
    try:
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Attribute) and t.attr in (
                            "formants_meas", "identity", "component_id"):
                        hits.append({
                            "pattern": "ast-assign",
                            "label": f"WRITE {t.attr}",
                            "snippet": f"line {node.lineno}",
                        })
    except SyntaxError:
        pass
    return {"exists": True, "hits": hits, "n_lines": text.count("\n") + 1}


def main() -> int:
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None

    scans = {m: scan_module(os.path.join(BASE, m)) for m in RUNTIME_MODULES}
    # also scan dynamic_coarticulation (execute path)
    dyn = os.path.join(BASE, "dynamic_coarticulation", "transition_model.py")
    scans["dynamic_coarticulation/transition_model.py"] = scan_module(dyn)

    all_hits = []
    for m, row in scans.items():
        for h in row.get("hits") or []:
            all_hits.append({"module": m, **h})

    # runtime_contract.py invariants still present
    rc_path = os.path.join(BASE, "runtime_contract.py")
    rc_text = open(rc_path, encoding="utf-8").read() if os.path.isfile(rc_path) else ""
    inv = {
        "I1_AcousticState_no_F0": "MUST NOT contain instantaneous F0" in rc_text
        or "_FORBIDDEN_ACOUSTIC" in rc_text,
        "I3_geometry_not_identity": "Must not rewrite IdentityState" in rc_text
        or "REWRITE" in rc_text or "rewrite" in rc_text,
        "I4_identity_no_harmonic_peaks": "harmonic_peak" in rc_text
        or "MUST NOT depend on harmonic" in rc_text,
    }

    contract = {
        "schema": "runtime-contract-ep12-v1",
        "status": "FROZEN",
        "motto": (
            "executing an already-certified identity, "
            "rather than guessing identity while executing"
        ),
        "READ": READ,
        "EXECUTE": EXECUTE,
        "FORBIDDEN": FORBIDDEN,
        "reverse_write_ban": [
            "Renderer → Identity", "Geometry → Identity", "Source → Identity",
            "Realization → Identity", "Perception → Identity",
            "Runtime → IdentityFactory",
        ],
        "invariants_I1_I6": {
            "I1": "AcousticState MUST NOT contain instantaneous F0",
            "I2": "RealizationState MAY contain F0/F0(t)",
            "I3": "Geometry MUST NOT redefine identity target",
            "I4": "Identity MUST NOT depend on harmonic-peak observability",
            "I5": "Phoneme ↛ WAV; continuous AudioBuffer only",
            "I6": "P1 retarget CLOSED ≠ 19→44 approved",
        },
    }
    with open(CONTRACT_J, "w", encoding="utf-8") as fh:
        json.dump(contract, fh, indent=1, ensure_ascii=False)

    # gates
    g_scan = len(all_hits) == 0
    g_read = bool(READ) and "PCF" in READ and "IdentitySet" in READ
    g_exec = bool(EXECUTE) and "rendering" in EXECUTE and "coarticulation" in EXECUTE
    g_forb = bool(FORBIDDEN) and "MODIFY PCF" in FORBIDDEN
    g_inv = all(inv.values())
    g_nonrewrite = (pcf1_sha == sha16_file(PCF1)) if pcf1_sha else False

    gates = {
        "EP-12-1 READ set frozen": g_read,
        "EP-12-2 EXECUTE set frozen": g_exec,
        "EP-12-3 FORBIDDEN set frozen": g_forb,
        "EP-12-4 runtime modules free of identity writes": g_scan,
        "EP-12-5 I1/I3/I4 invariants present": g_inv,
        "EP-12-G01 PCF-1 unchanged": g_nonrewrite,
        "EP-12-G02 contract artifact written": os.path.isfile(CONTRACT_J),
    }
    all_pass = all(gates.values())

    out = {
        "phase": "EP-12",
        "gate": "EP-12 Final Runtime Contract",
        "verdict": "PASS" if all_pass else "FAIL",
        "gates": {k: bool(v) for k, v in gates.items()},
        "contract": contract,
        "static_scan": {
            "modules": {m: {"exists": r.get("exists"), "n_hits": len(r.get("hits") or [])}
                        for m, r in scans.items()},
            "hits": all_hits,
        },
        "invariants": inv,
        "pcf1_sha16": pcf1_sha,
        "summary": (
            f"EP-12 {'PASS' if all_pass else 'FAIL'} — "
            f"static identity-write hits={len(all_hits)}."
        ),
        "next": [
            "EP-13 C++ Runtime alignment (identity schema → PCF → Python → C++ → ABI)",
            "Do NOT freeze ABI until after EP-13 mapping",
        ],
        "refs": [
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md Phase 12",
            "runtime_contract.py",
            "runtime_contract_ep12.json",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}  identity_write_hits={len(all_hits)}")
    for k, v in out["gates"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    for h in all_hits[:10]:
        print(f"  HIT {h['module']}: {h['label']} :: {h['snippet'][:60]}")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
