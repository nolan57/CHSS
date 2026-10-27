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

GATES = [
    ("envelope_gate", "verify_render_envelope_gate.py", True),
    ("a8_place_cue", "verify_a8_place_cue.py", True),
    ("polyu_similarity", "verify_polyu_similarity.py", True),
    ("l1_stop_acoustics", "verify_l1_stop_acoustics.py", True),
    ("zw00b_registry", "dA9_zw00b_yue_cv_gate.py", True),
    ("corpus_similarity", "verify_corpus_similarity.py", False),
    ("dimension_audit", "verify_dA9a_dimension_audit.py", False),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true",
                    help="skip slow gates (corpus similarity, dimension audit)")
    args = ap.parse_args()

    results = {}
    t_start = time.time()
    for name, script, always in GATES:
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
            evid = script.replace(".py", "_out.json")
            evid_path = os.path.join(BASE, evid)
            verdict = "UNKNOWN"
            if os.path.exists(evid_path):
                try:
                    ev = json.load(open(evid_path, encoding="utf-8"))
                    verdict = (ev.get("verdict") or ev.get("status")
                               or ev.get("gate", ""))
                except Exception:
                    pass
            if "PASS" in verdict.upper():
                status = "PASS"
            elif "FAIL" in verdict.upper():
                status = "FAIL"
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

    n_pass = sum(1 for r in results.values() if "PASS" in r.get("status", ""))
    n_fail = sum(1 for r in results.values() if "FAIL" in r.get("status", ""))
    n_skip = sum(1 for r in results.values() if "SKIPPED" in r.get("status", ""))
    n_total = len(GATES) - n_skip
    elapsed = round(time.time() - t_start, 1)

    all_pass = n_fail == 0 and n_pass == n_total
    out = {
        "tool": "run_all_gates — composite regression",
        "date": time.strftime("%Y-%m-%d %H:%M"),
        "mode": "quick" if args.quick else "full",
        "results": results,
        "summary": {"pass": n_pass, "fail": n_fail, "skipped": n_skip,
                    "total": n_total, "elapsed_s": elapsed},
        "verdict": ("ALL_GATES_PASS" if all_pass else
                    f"GATES_FAIL ({n_fail}/{n_total} failed)"),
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
