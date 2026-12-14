# -*- coding: utf-8 -*-
"""verify_smoke.py - fast engineering smoke tier (< 10 s, no torch).

This is the DSS counterpart of CHIMERA's "one command runs everything" loop.
It does NOT replace any acceptance gate: it only guards the frozen contracts
and the repository hygiene that the full gate suites assume.

Checks
  PHN_DIM          frozen Stage-2 vocabulary = 58 (stg2_cloud_prep.py)
  A12_RESIDUAL     residual form y = y_dsp + alpha*dy with a declared ceiling
                   (m6_resnet.ALPHA_MAX == phoneme_component.A12_ALPHA_MAX;
                   the value is a component parameter, not a policy lock)
  GEOMETRY_19_44   data_pipeline/bspline_44x19.npy shape/sums/non-negativity
  RUNTIME_DEFAULTS dss_runtime.RuntimeContext: sample_rate 44100, yue primary
  DETERMINISM      the project RNG convention is bit-reproducible
  EVIDENCE_JSON    canonical gate evidence parses and carries a PASS verdict
  REPO_HYGIENE     no build artifacts / >1 MB binaries tracked in git
  IMPORTS          core renderer modules compile

Usage
  python -X utf8 verify_smoke.py [--out verify_smoke_out.json]
Exit code 0 = PASS, 1 = FAIL. Writes the evidence JSON next to the script.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
CHECKS = []

BUILD_EXTS = (".exe", ".obj", ".pdb", ".ilk", ".dll", ".lib", ".onnx",
              ".pyc", ".pyo")
WEIGHT_EXTS = (".pth", ".pt", ".npz", ".bin")
CORE_MODULES = [
    "dss_runtime.py", "dss_config.py", "dss_model_v6.py",
    "phoneme_executable.py", "phoneme_component.py", "kl_renderer.py",
    "render_sentence_runtime.py", "render_audition_runtime.py",
    "tract/tract_geometry.py", "tract/source_interface.py",
]


def ck(cid, ok, detail):
    CHECKS.append({"id": cid, "ok": bool(ok), "detail": str(detail)})
    print(("PASS " if ok else "FAIL ") + cid + ": " + str(detail))


def _read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8", errors="replace") as f:
        return f.read()


def _literal_assign(tree, name):
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    return ast.literal_eval(node.value)
    return None


def check_phn_dim():
    tree = ast.parse(_read("stg2_cloud_prep.py"))
    initials = _literal_assign(tree, "INITIALS")
    finals = _literal_assign(tree, "FINALS")
    fallback = _literal_assign(tree, "FALLBACK")
    if initials is None or finals is None or fallback is None:
        ck("PHN_DIM", False, "could not parse INITIALS/FINALS/FALLBACK")
        return
    vocab = set(initials) | {f for f in finals if f not in fallback} | set(fallback.values())
    dim = len(vocab) + 2  # SP + AP
    ck("PHN_DIM", dim == 58, "derived PHN_DIM=%d (frozen contract = 58)" % dim)


def check_alpha():
    """C3, revised 2026-12-14 (charter 1.0 §7 item 3: A12's numeric cap is no
    longer a hard lock; the residual form is).

    What is frozen is the composition — `y_final = y_dsp + alpha * dy`, a true
    residual, not a compensatory override — and that alpha is bounded by a
    ceiling the component DECLARES. The ceiling's value is a component
    parameter: it may move with the L4 component decision, as long as the two
    declarations agree and the parameterisation keeps alpha inside it.
    """
    src = _read("m6_resnet.py")
    val = _literal_assign(ast.parse(src), "ALPHA_MAX")
    decl = _literal_assign(ast.parse(_read("phoneme_component.py")), "A12_ALPHA_MAX")
    numeric = (isinstance(val, (int, float)) and isinstance(decl, (int, float)))
    bounded = ("ALPHA_MAX * torch.sigmoid" in src
               and "y_final = y_dsp + alpha * dy" in src)
    ok = (numeric and bounded and 0.0 < float(val) <= 1.0
          and float(decl) == float(val))
    ck("A12_RESIDUAL", ok,
       "y_final=y_dsp+alpha*dy, bounded sigmoid, declared ceiling "
       "m6_resnet.ALPHA_MAX=%r == phoneme_component.A12_ALPHA_MAX=%r "
       "(component parameter, not a policy lock)" % (val, decl))


def check_geometry():
    try:
        import numpy as np
    except Exception as e:  # pragma: no cover
        ck("GEOMETRY_19_44", False, "numpy unavailable: %s" % e)
        return
    path = os.path.join(ROOT, "data_pipeline", "bspline_44x19.npy")
    if not os.path.exists(path):
        ck("GEOMETRY_19_44", False, "missing data_pipeline/bspline_44x19.npy")
        return
    b = np.load(path)
    rows = b.sum(axis=1)
    ok = (b.shape == (44, 19) and float(b.min()) >= -1e-9
          and abs(float(rows.mean()) - 1.0) < 1e-3)
    ck("GEOMETRY_19_44", ok, "shape=%s row_sum_mean=%.6f min=%.3g"
       % (b.shape, float(rows.mean()), float(b.min())))


def check_runtime():
    try:
        sys.path.insert(0, ROOT)
        import dss_runtime
        ctx = dss_runtime.RuntimeContext()
        ok = (ctx.sample_rate == 44100 and ctx.target_language == "yue"
              and ctx.renderer_id == "kl44")
        ck("RUNTIME_DEFAULTS", ok,
           "sr=%d lang=%s renderer=%s"
           % (ctx.sample_rate, ctx.target_language, ctx.renderer_id))
    except Exception as e:  # pragma: no cover
        ck("RUNTIME_DEFAULTS", False, "import failed: %s" % e)


def check_determinism():
    try:
        import numpy as np
    except Exception as e:  # pragma: no cover
        ck("DETERMINISM", False, "numpy unavailable: %s" % e)
        return
    a = np.random.default_rng(20261022).standard_normal(4096)
    b = np.random.default_rng(20261022).standard_normal(4096)
    ck("DETERMINISM", bool(np.array_equal(a, b)),
       "default_rng(seed) reproducible; first=%.6f" % float(a[0]))


def check_evidence():
    path = os.path.join(ROOT, "verify_v42_c1_joint_graph_out.json")
    if not os.path.exists(path):
        ck("EVIDENCE_JSON", False, "missing verify_v42_c1_joint_graph_out.json")
        return
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        ck("EVIDENCE_JSON", False, "unparseable: %s" % e)
        return
    verdict = next((d[k] for k in ("PASS", "pass", "all_pass", "ok") if k in d), None)
    complete = (d.get("passed") == d.get("total")) if "passed" in d else True
    ck("EVIDENCE_JSON", verdict is True and complete,
       "canonical joint-graph evidence parses; verdict=%r passed=%r/%r"
       % (verdict, d.get("passed"), d.get("total")))


def check_hygiene():
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT,
                             capture_output=True)
    except Exception as e:  # pragma: no cover
        ck("REPO_HYGIENE", True, "git unavailable, skipped: %s" % e)
        return
    if out.returncode != 0:
        ck("REPO_HYGIENE", True, "git unavailable, skipped")
        return
    files = [p.decode("utf-8", "replace") for p in out.stdout.split(b"\0") if p]
    bad = []
    for rel in files:
        ext = os.path.splitext(rel)[1].lower()
        try:
            size = os.path.getsize(os.path.join(ROOT, rel))
        except OSError:
            size = 0
        if ext in BUILD_EXTS or (ext in WEIGHT_EXTS and size > 1024 * 1024):
            bad.append("%s (%.1f MB)" % (rel, size / 1048576.0))
    ck("REPO_HYGIENE", not bad,
       "%d tracked files, %d violations%s"
       % (len(files), len(bad), (": " + "; ".join(bad[:5])) if bad else ""))


def check_imports():
    import py_compile
    bad = []
    for rel in CORE_MODULES:
        p = os.path.join(ROOT, rel)
        try:
            py_compile.compile(p, doraise=True,
                               cfile=os.path.join(ROOT, "__pycache__",
                                                  "smoke_" + rel.replace("/", "_") + "c"))
        except Exception as e:
            bad.append("%s: %s" % (rel, e))
    ck("IMPORTS", not bad, "%d core modules compile%s"
       % (len(CORE_MODULES), ("; " + bad[0]) if bad else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "verify_smoke_out.json"))
    args = ap.parse_args()
    t0 = time.time()
    check_phn_dim()
    check_alpha()
    check_geometry()
    check_runtime()
    check_determinism()
    check_evidence()
    check_hygiene()
    check_imports()
    passed = all(c["ok"] for c in CHECKS)
    payload = {
        "gate": "engineering smoke tier (fast contract + hygiene)",
        "schema": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 3),
        "checks": CHECKS,
        "PASS": passed,
    }
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, indent=1)
    print("\nSMOKE %s (%d/%d) in %.2fs -> %s"
          % ("PASS" if passed else "FAIL",
             sum(c["ok"] for c in CHECKS), len(CHECKS),
             payload["elapsed_s"], args.out))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
