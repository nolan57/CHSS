# -*- coding: utf-8 -*-
"""run_all_gates: one-command regression — runs every gate in the correct order
and reports a composite PASS/FAIL.

Gates (in execution order):
  1. verify_render_envelope_gate    — FE-AE-01 continuity + RC-SLOPE
  2. verify_a8_place_cue            — burst place-cue presence
  3. verify_polyu_similarity        — PolyU burst centroid calibration
  4. verify_l1_stop_acoustics       — L1 acoustic measurements (centroid + VOT)
  5. verify_corpus_similarity       — corpus-referenced similarity
  6. dA9_zw00b_yue_cv_gate          — Cantonese CV registry schema
  7. verify_dA9a_dimension_audit    — dimension/unit consistency

Usage:
  python -X utf8 run_all_gates.py           # run all
  python -X utf8 run_all_gates.py --quick   # skip slow gates (corpus, audit)

Composite verdict reads each gate's committed evidence JSON (verdict field).
PARTIAL counts as not-passed for the composite: ALL_GATES_PASS requires every
gate clean; rc=0 alone never overrides an explicit FAIL/PARTIAL verdict.
Out:  all_gates_out.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "all_gates_out.json")

# (name, script, evidence JSON, always-run)
# Evidence filenames are explicit: most gate scripts write <name>_out.json
# without the verify_ prefix, so "<script>_out.json" does not resolve.
GATES = [
    ("envelope_gate", "verify_render_envelope_gate.py",
     "verify_render_envelope_gate_out.json", True),
    ("a8_place_cue", "verify_a8_place_cue.py",
     "a8_place_cue_out.json", True),
    ("polyu_similarity", "verify_polyu_similarity.py",
     "polyu_similarity_out.json", True),
    ("l1_stop_acoustics", "verify_l1_stop_acoustics.py",
     "l1_stop_acoustics_out.json", True),
    ("zw00b_registry", "dA9_zw00b_yue_cv_gate.py",
     "dA9_zw00b_out.json", True),
    ("corpus_similarity", "verify_corpus_similarity.py",
     "corpus_similarity_out.json", False),
    ("dimension_audit", "verify_dA9a_dimension_audit.py",
     "dA9a_dimension_audit_out.json", False),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true",
                    help="skip slow gates (corpus similarity, dimension audit)")
    args = ap.parse_args()

    results = {}
    t_start = time.time()
    for name, script, evid, always in GATES:
        if args.quick and not always:
            results[name] = {"status": "SKIPPED (--quick)"}
            continue
        script_path = os.path.join(BASE, script)
        if not os.path.exists(script_path):
            results[name] = {"status": "SCRIPT_MISSING", "script": script}
            continue
        t0 = time.time()
        try:
            r = subprocess.run(
                [sys.executable, "-X", "utf8", script_path],
                capture_output=True, text=True, timeout=900, cwd=BASE)
            elapsed = round(time.time() - t0, 1)
            # parse verdict from the evidence JSON if it exists
            evid_path = os.path.join(BASE, evid)
            verdict = "UNKNOWN"
            if os.path.exists(evid_path):
                try:
                    ev = json.load(open(evid_path, encoding="utf-8"))
                    verdict = (ev.get("verdict") or ev.get("status")
                               or ev.get("gate", ""))
                except Exception:
                    pass
            v_up = verdict.upper()
            if "FAIL" in v_up:
                status = "FAIL"
            elif "PARTIAL" in v_up:
                status = "PARTIAL"
            elif "PASS" in v_up:
                status = "PASS"
            elif r.returncode == 0:
                status = "PASS (rc=0, no explicit verdict)"
            else:
                status = f"FAIL (rc={r.returncode})"
            results[name] = {"status": status, "verdict": verdict[:120],
                             "elapsed_s": elapsed, "returncode": r.returncode}
        except subprocess.TimeoutExpired:
            results[name] = {"status": "TIMEOUT", "elapsed_s": 900}
        except Exception as e:
            results[name] = {"status": "ERROR", "detail": str(e)[:200]}

    n_pass = sum(1 for r in results.values() if r.get("status") == "PASS")
    n_fail = sum(1 for r in results.values()
                 if r.get("status") in ("FAIL", "TIMEOUT", "ERROR",
                                        "SCRIPT_MISSING")
                 or r.get("status", "").startswith("FAIL (rc="))
    n_partial = sum(1 for r in results.values() if r.get("status") == "PARTIAL")
    n_skip = sum(1 for r in results.values() if "SKIPPED" in r.get("status", ""))
    n_total = len(GATES) - n_skip
    elapsed = round(time.time() - t_start, 1)

    all_pass = n_fail == 0 and n_partial == 0 and n_pass == n_total
    out = {
        "tool": "run_all_gates — composite regression",
        "date": time.strftime("%Y-%m-%d %H:%M"),
        "mode": "quick" if args.quick else "full",
        "results": results,
        "summary": {"pass": n_pass, "fail": n_fail, "partial": n_partial,
                    "skipped": n_skip,
                    "total": n_total, "elapsed_s": elapsed},
        "verdict": ("ALL_GATES_PASS" if all_pass else
                    f"GATES_FAIL ({n_fail + n_partial}/{n_total} not passed)"),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for name, r in results.items():
        print(f"  {name:22} {r['status']:12} {r.get('verdict', '')[:60]:60} "
              f"{r.get('elapsed_s', '')}")
    print(f"\n{out['verdict']}  ({elapsed}s)")
    print("evidence ->", OUT)
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
