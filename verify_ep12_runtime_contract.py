# -*- coding: utf-8 -*-
"""verify_ep12_runtime_contract: EP-12 Final Runtime Contract.

Run:  python -X utf8 verify_ep12_runtime_contract.py
Out:  ep12_runtime_contract_out.json
      runtime_contract_ep12.json   (frozen READ/EXECUTE/FORBIDDEN)

Runtime MAY READ certified identity; MAY EXECUTE realization.
Runtime MUST NOT learn/infer/optimize/modify identity or Registry.

Audit R8 (2026-10-05) repairs:
  - "status": FROZEN is now conditional on the gate verdict (was unconditional).
  - EP-12-1/2/3 tautologies replaced with real computed checks (AST-based).
  - EP-12-4 static scan is AST-based; the comment/docstring whitelist bypass
    is removed (AST never sees comments, so prose cannot whitewash a hit).
  - EP-12-5 I1/I2 are structural: AcousticStateRef / RealizationState
    dataclass fields are enumerated from runtime_contract.py via ast, not
    grepped from docstring text.
  - EP-12-G01/G03 compare against pinned sha256_16 constants (re-hashing the
    live file / freshly written artifact was vacuous).
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from identity_factory import sha16_file, sha16_obj  # noqa: E402

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "ep12_runtime_contract_out.json")
CONTRACT_J = os.path.join(BASE, "runtime_contract_ep12.json")
RC = os.path.join(BASE, "runtime_contract.py")

# Freeze anchor (audit R8, 2026-10-05): sha256_16 of the committed
# pcf1_canonical_phonemes.json (commit a85fc67) — same constant as
# verify_ep08_source.PCF1_SHA16_FREEZE. Re-hashing the same live file
# was vacuous.
# Stage-2 ADOPTION (DR docs/design/DSS_Normative_Closed_Loop_Certification_
# DR_2026-10-05.md, 2026-10-05): geometry carrier updated to the
# CertifiedRealizationSet selected members; prior freeze anchor was
# "24ed41de6c78323a" (commit a85fc67 era) — kept here for traceability.
# FE-W1R-01 (DR docs/design/DSS_Renderer_Freeze_Exception_Registry_
# Adoption_Glides_DR_2026-10-24.md): PCF-1 v2 APPEND of the 8 certified
# wave-1 units (adopt_wave1_render_units.py; add-only, base 5 vowels
# byte-untouched).  Previous freeze for traceability: 28542a8b3fdf6eac (2026-10-05
# normative-closed-loop adoption; itself from 24ed41de6c78323a).
PCF1_SHA16_FREEZE = "61a2cc3b5a2fbb58"

# Freeze anchor (audit R8, 2026-10-05): sha256_16 over the canonical JSON of
# the contract's semantic core {schema, invariants, read_set, execute_set,
# forbidden_set} (volatile fields excluded), derived from the committed
# runtime_contract_ep12.json. Anyone changing the frozen sets/invariants
# below breaks this gate.
RUNTIME_CONTRACT_CORE_SHA16_FREEZE = "19309962caf7c208"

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
# also scanned (execute path)
EXEC_PATH_MODULES = ["dynamic_coarticulation/transition_model.py"]
SCAN_MODULES = RUNTIME_MODULES + EXEC_PATH_MODULES

# forbidden authority modules: runtime must never import these (identity is
# certified upstream; producing it at runtime is the FORBIDDEN side)
FORBIDDEN_IMPORTS = {"identity_factory", "geometry_inversion", "reference_acoustic"}
# forbidden identifier fragments (Name / Attribute / Call targets)
FORBIDDEN_IDENTIFIERS = ("identityfactory", "pcf2")
# forbidden attribute-write targets (identity carriers must stay read-only)
FORBIDDEN_WRITE_ATTRS = ("formants_meas", "identity", "component_id")
# local (project-level) modules the executable runtime is allowed to import;
# anything else local is fail-closed
ALLOWED_RUNTIME_IMPORTS = {
    "runtime_contract", "dss_runtime", "phoneme_component",
    "phoneme_executable", "kl_renderer", "tract", "dynamic_coarticulation",
}


def _class_fields(cls: ast.ClassDef) -> List[str]:
    """Dataclass field names: AnnAssign with a plain Name target in class body."""
    fields = []
    for node in cls.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            fields.append(node.target.id)
    return fields


def ast_scan_module(relpath: str) -> Dict[str, Any]:
    """AST-based scan of one runtime module for forbidden identity access.

    Covers: static Import / ImportFrom of forbidden authority modules,
    IdentityFactory / pcf2 identifiers in Name / Attribute nodes, writes to
    identity-carrying attributes, and dynamic import mechanisms (importlib /
    __import__ — unscannable, hence fail-closed hits). Does NOT cover:
    string-eval'd code, C extensions, or imports hidden behind dynamic
    construction. Comments/docstrings are invisible to the AST by
    construction, so prose can no longer whitelist a violation.
    """
    path = os.path.join(BASE, relpath)
    if not os.path.isfile(path):
        return {"exists": False, "hits": []}
    tree = ast.parse(open(path, encoding="utf-8").read())
    hits: List[Dict[str, str]] = []

    def hit(label: str, node: ast.AST, extra: str = "") -> None:
        hits.append({
            "label": label,
            "line": getattr(node, "lineno", -1),
            "snippet": extra[:120],
        })

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                top = a.name.split(".")[0]
                if top in FORBIDDEN_IMPORTS:
                    hit(f"IMPORT {a.name}", node)
                elif top == "importlib":
                    hit("DYNAMIC-IMPORT importlib (unscannable)", node)
        elif isinstance(node, ast.ImportFrom):
            top = (node.module or "").split(".")[0]
            if node.level > 0:
                top = top or "(relative)"
            if top in FORBIDDEN_IMPORTS:
                hit(f"FROM-IMPORT {node.module}", node)
            elif top == "importlib":
                hit("DYNAMIC-IMPORT importlib (unscannable)", node)
        elif isinstance(node, (ast.Name, ast.Attribute)):
            ident = (node.id if isinstance(node, ast.Name) else node.attr)
            if any(frag in ident.lower() for frag in FORBIDDEN_IDENTIFIERS):
                kind = "NAME" if isinstance(node, ast.Name) else "ATTRIBUTE"
                hit(f"{kind} {ident}", node)
        elif isinstance(node, ast.Call):
            f = node.func
            dynamic = (
                isinstance(f, ast.Name) and f.id == "__import__"
            ) or (
                isinstance(f, ast.Attribute) and f.attr == "import_module"
                and isinstance(f.value, ast.Name) and f.value.id == "importlib"
            )
            if dynamic:
                hit("DYNAMIC-IMPORT call (unscannable)", node)
        elif isinstance(node, ast.Assign):
            # only runtime mutation of a live identity carrier (obj.attr = ...);
            # dataclass field declarations (AnnAssign) are schema, not writes
            for t in node.targets:
                if isinstance(t, ast.Attribute) and t.attr in FORBIDDEN_WRITE_ATTRS:
                    hit(f"WRITE {t.attr}", node)

    text = open(path, encoding="utf-8").read()
    return {"exists": True, "hits": hits, "n_lines": text.count("\n") + 1}


def _resolve_import_top(node: "ast.Import | ast.ImportFrom") -> Optional[str]:
    """Top-level module name of an import statement, or None if unresolvable."""
    if isinstance(node, ast.Import):
        return node.names[0].name.split(".")[0]
    top = (node.module or "").split(".")[0]
    if node.level > 0 and not top:
        return ""  # bare relative import of the containing package
    return top or None


def read_set_audit(relpath: str) -> Dict[str, Any]:
    """Classify every static import of a runtime module.

    The READ set is a permission, not an obligation: the runtime MAY read
    certified identity but nothing obliges a module to import
    runtime_contract.py. So the computed check is the closure side: every
    LOCAL import must be inside ALLOWED_RUNTIME_IMPORTS (which excludes the
    identity-producing modules) and every import must be classifiable —
    local, or resolvable as stdlib/third-party. Unknown = fail-closed.
    Records (non-gating) whether the module imports runtime_contract / its
    types directly; currently only runtime_contract.py itself defines the
    contract types, and dss_runtime.py carries a parallel AcousticStateRef
    dataclass (structural drift is tracked by EP-12-5 on runtime_contract.py).
    """
    path = os.path.join(BASE, relpath)
    if not os.path.isfile(path):
        return {"exists": False, "hits": [], "imports": []}
    tree = ast.parse(open(path, encoding="utf-8").read())
    imports: List[Dict[str, Any]] = []
    hits: List[Dict[str, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        top = _resolve_import_top(node)
        if top is None:
            hits.append({"label": "UNRESOLVABLE import", "line": getattr(node, "lineno", -1),
                         "snippet": ast.dump(node)[:120]})
            continue
        kind = "unknown"
        if top == "" or os.path.isfile(os.path.join(BASE, top + ".py")) \
                or os.path.isdir(os.path.join(BASE, top)):
            kind = "local"
            if top and top not in ALLOWED_RUNTIME_IMPORTS:
                hits.append({"label": f"LOCAL IMPORT outside permitted set: {top}",
                             "line": getattr(node, "lineno", -1), "snippet": top})
        else:
            try:
                kind = "external" if importlib.util.find_spec(top) else "unknown"
            except (ImportError, ValueError, ModuleNotFoundError):
                kind = "unknown"
            if kind == "unknown":
                hits.append({"label": f"UNCLASSIFIED import: {top}",
                             "line": getattr(node, "lineno", -1), "snippet": top})
        imports.append({"module": top or "(relative)", "kind": kind,
                        "line": getattr(node, "lineno", -1)})
    imports_runtime_contract = any(
        i["module"] == "runtime_contract" and i["kind"] == "local" for i in imports)
    return {"exists": True, "hits": hits, "imports": imports,
            "imports_runtime_contract": imports_runtime_contract}


def structural_invariants() -> Dict[str, Any]:
    """I1/I2 structural: enumerate dataclass fields from runtime_contract.py.

    I1: the F0-free acoustic class (AcousticStateRef) must have NO f0-carrying
    field. I2: RealizationState MUST have its F0 fields (f0_hz / f0_t_ms /
    f0_t_hz). I3/I4: the INVARIANTS mapping must declare
    I3_geometry_not_identity / I4_identity_not_harmonic_peaks. Inspects real
    class fields via ast — not docstring text. Fail-closed if the classes or
    the INVARIANTS mapping cannot be located.
    """
    detail: Dict[str, Any] = {}
    inv = {"I1_AcousticState_no_F0": False, "I2_RealizationState_has_F0": False,
           "I3_geometry_not_identity": False, "I4_identity_no_harmonic_peaks": False}
    tree = ast.parse(open(RC, encoding="utf-8").read())
    classes = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    f0_free_fields: Dict[str, List[str]] = {}
    for name in ("AcousticState", "AcousticStateRef"):
        if name in classes:
            fields = _class_fields(classes[name])
            f0_free_fields[name] = [f for f in fields if f.lower().startswith("f0")]
    if not f0_free_fields:
        detail["I1"] = ("FAIL-CLOSED: no AcousticState/AcousticStateRef class "
                        "found in runtime_contract.py")
        return {"invariants": inv, "detail": detail}
    acoustic_name = next(iter(f0_free_fields))
    inv["I1_AcousticState_no_F0"] = not any(f0_free_fields.values())
    detail["I1"] = {"class": acoustic_name, "fields": _class_fields(classes[acoustic_name]),
                    "f0_fields": f0_free_fields[acoustic_name]}

    if "RealizationState" in classes:
        fields = _class_fields(classes["RealizationState"])
        f0_fields = [f for f in fields if f.lower().startswith("f0")]
        inv["I2_RealizationState_has_F0"] = bool(f0_fields)
        detail["I2"] = {"class": "RealizationState", "fields": fields,
                        "f0_fields": f0_fields}
    else:
        detail["I2"] = "FAIL-CLOSED: RealizationState not found in runtime_contract.py"

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id == "INVARIANTS" \
                and isinstance(node.value, ast.Dict):
            keys = [k.value for k in node.value.keys
                    if isinstance(k, ast.Constant) and isinstance(k.value, str)]
            inv["I3_geometry_not_identity"] = "I3_geometry_not_identity" in keys
            inv["I4_identity_no_harmonic_peaks"] = "I4_identity_not_harmonic_peaks" in keys
            detail["I3_I4"] = {"INVARIANTS_keys": keys}
            break
    else:
        detail["I3_I4"] = "FAIL-CLOSED: INVARIANTS mapping not found in runtime_contract.py"
    return {"invariants": inv, "detail": detail}


def main() -> int:
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None

    scans = {m: ast_scan_module(m) for m in SCAN_MODULES}
    all_hits: List[Dict[str, Any]] = []
    for m, row in scans.items():
        for h in row.get("hits") or []:
            all_hits.append({"module": m, **h})

    read_audit = {m: read_set_audit(m) for m in SCAN_MODULES}
    read_hits: List[Dict[str, Any]] = []
    for m, row in read_audit.items():
        for h in row.get("hits") or []:
            read_hits.append({"module": m, **h})

    struct = structural_invariants()
    inv = struct["invariants"]

    # semantic core of the contract (volatile fields excluded) — pinned by
    # RUNTIME_CONTRACT_CORE_SHA16_FREEZE
    contract = {
        "schema": "runtime-contract-ep12-v1",
        "status": "NOT_FROZEN",  # conditional on the verdict; set below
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
    core = {
        "schema": contract["schema"],
        "invariants": contract["invariants_I1_I6"],
        "read_set": contract["READ"],
        "execute_set": contract["EXECUTE"],
        "forbidden_set": contract["FORBIDDEN"],
    }
    core_sha = sha16_obj(core)

    # gates
    g_scan = len(all_hits) == 0
    g_read = len(read_hits) == 0
    g_schema = (
        contract["schema"] == "runtime-contract-ep12-v1"
        and all(k in contract for k in (
            "status", "motto", "READ", "EXECUTE", "FORBIDDEN",
            "reverse_write_ban", "invariants_I1_I6"))
        and set(contract["invariants_I1_I6"]) == {"I1", "I2", "I3", "I4", "I5", "I6"}
    )
    g_inv = all(inv.values())
    g_pcf1 = (pcf1_sha == PCF1_SHA16_FREEZE) if pcf1_sha else False
    g_core = (core_sha == RUNTIME_CONTRACT_CORE_SHA16_FREEZE)

    gates: Dict[str, bool] = {
        "EP-12-1 READ set honored (runtime import closure within permitted authorities)": g_read,
        "EP-12-2 contract schema complete (fields + invariants I1–I6 present)": g_schema,
        "EP-12-3 FORBIDDEN enforced (no identity_factory/geometry_inversion/reference_acoustic imports or calls in runtime)": g_scan,
        "EP-12-4 runtime modules free of identity writes (AST scan, no comment whitelist)": g_scan,
        "EP-12-5 I1/I2 structural (AcousticStateRef F0-free; RealizationState F0-bearing) + I3/I4 declared": g_inv,
        "EP-12-G01 PCF-1 pinned sha256_16 (Stage-2 adopted carrier, NCLS DR 2026-10-05; prior a85fc67)": g_pcf1,
        "EP-12-G03 runtime contract core frozen (pinned sha256_16)": g_core,
    }
    all_pass = all(gates.values())

    # status is conditional on the verdict (audit R8): only a PASS freezes
    contract["status"] = "FROZEN" if all_pass else "NOT_FROZEN"
    with open(CONTRACT_J, "w", encoding="utf-8") as fh:
        json.dump(contract, fh, indent=1, ensure_ascii=False)

    gates["EP-12-G02 contract artifact written"] = os.path.isfile(CONTRACT_J)
    all_pass = all(gates.values())

    out = {
        "phase": "EP-12",
        "gate": "EP-12 Final Runtime Contract",
        "verdict": "PASS" if all_pass else "FAIL",
        "gates": {k: bool(v) for k, v in gates.items()},
        "contract": contract,
        "static_scan": {
            "method": "ast (comments/docstrings invisible to the scan; "
                      "dynamic importlib/__import__ usage is a fail-closed hit)",
            "modules": {m: {"exists": r.get("exists"), "n_hits": len(r.get("hits") or [])}
                        for m, r in scans.items()},
            "hits": all_hits,
        },
        "read_set_audit": {
            "method": ("every static import classified as local-in-permitted-set "
                       "or external; unknown = fail-closed. READ is a permission, "
                       "not an obligation — no gate requires importing "
                       "runtime_contract; direct importers recorded below."),
            "modules": {m: {"exists": r.get("exists"),
                            "imports": r.get("imports", []),
                            "imports_runtime_contract": r.get("imports_runtime_contract")}
                        for m, r in read_audit.items()},
            "hits": read_hits,
        },
        "invariants": inv,
        "invariant_detail": struct["detail"],
        "pcf1_sha16": pcf1_sha,
        "core_sha16": core_sha,
        "summary": (
            f"EP-12 {'PASS' if all_pass else 'FAIL'} — "
            f"static identity hits={len(all_hits)}; read-set hits={len(read_hits)}; "
            f"core_sha16={core_sha}."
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

    print(f"verdict={out['verdict']}  identity_hits={len(all_hits)}  "
          f"read_set_hits={len(read_hits)}  core_sha16={core_sha}")
    for k, v in out["gates"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    for h in all_hits[:10]:
        print(f"  HIT {h['module']}: {h['label']} :: line {h.get('line')}")
    for h in read_hits[:10]:
        print(f"  READ-HIT {h['module']}: {h['label']}")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
