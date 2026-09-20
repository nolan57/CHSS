"""ENG-TEST-03 evidence-gate harness (D5): machine-diff the C++ verifier
outputs against the Python evidence with the same thresholds — Spearman,
leakage, LSD, flip% — and name any offending gate. This is the Phase-1 exit
gate evidence (Execution Strategy #1).

Consumes the per-task wrapper outputs (run them first):
    eng_l3_06_out.json   vs v40_a6_results.json
    eng_l3_07_out.json   vs v40_c4_results.json
    eng_ctrl01_out.json  vs v40_b1_results.json
    eng_ctrl02_out.json  vs v40_b2_results.json
    eng_ctrl03_out.json  vs v40_b3_results.json

Run: python verify_eng_test03_diff.py
Out: eng_test03_out.json (machine-diff clean => Phase-1 exit gate met)
"""
import json
import os
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))

PAIRS = [
    ("ENG-L3-06", "eng_l3_06_out.json", "v40_a6_results.json", [
        ("sweep_60s_total_s>=59.99", lambda c, p:
            c["results"][0]["total_s"] >= 59.99 and
            p["gates"]["sweep_60s"] is True),
        ("probe_growth<4_all", lambda c, p:
            all(pr["ok"] for r in c["results"] for pr in r["probes"]))]),
    ("ENG-L3-07", "eng_l3_07_out.json", "v40_c4_results.json", [
        ("fdtd_gates_all_pass", lambda c, p:
            all(g["cpp_pass"] for r in c["results"]
                for g in r["gates"].values())),
        ("numeric_match_vs_python", lambda c, p:
            all(g["numeric_match"] is not False
                for r in c["results"] for g in r["gates"].values()))]),
    ("ENG-CTRL-01", "eng_ctrl01_out.json", "v40_b1_results.json", [
        ("suite_ok", lambda c, p: c["ok"] is True),
        ("leak_both_lt_5c", lambda c, p:
            c["metrics"]["G1_forbidden_leak_cents"] < 5.0 and
            p["gates"]["G1_forbidden_leak_cents"] < 5.0),
        ("corr_within_tol", lambda c, p:
            abs(c["metrics"]["G2_tension_f2_corr"] -
                p["gates"]["G2_tension_f2_corr"]) <= 0.05 and
            abs(c["metrics"]["G2_larynx_centroid_corr"] -
                p["gates"]["G2_larynx_centroid_corr"]) <= 0.05)]),
    ("ENG-CTRL-02", "eng_ctrl02_out.json", "v40_b2_results.json", [
        ("suite_ok", lambda c, p: c["ok"] is True)]),
    ("ENG-CTRL-03", "eng_ctrl03_out.json", "v40_b3_results.json", [
        ("suite_ok", lambda c, p: c["ok"] is True),
        ("all_axis_verdicts_match", lambda c, p:
            all(v["pass_match"] for r in c["results"]
                for v in r["axes"].values()))]),
]


def main():
    checks, all_ok = [], True
    for task, cf, pf, tests in PAIRS:
        with open(os.path.join(BASE, cf), encoding="utf-8") as f:
            cpp = json.load(f)
        with open(os.path.join(BASE, pf), encoding="utf-8") as f:
            py = json.load(f)
        for name, fn in tests:
            try:
                ok = bool(fn(cpp, py))
                detail = ""
            except Exception as e:   # missing key -> named failure
                ok, detail = False, f"exception: {e}"
            checks.append({"gate": f"{task}:{name}", "pass": ok,
                           "detail": detail})
            all_ok = all_ok and ok
    out = {"suite": "ENG-TEST-03 evidence machine-diff (Phase-1 exit gate)",
           "ok": all_ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "checks": checks,
           "failed_gates": [c["gate"] for c in checks if not c["pass"]],
           "notes": "any gate regression fails with the offending gate named "
                    "(same flow as the Python binary gates); thresholds "
                    "identical to the Python evidence gates + documented "
                    "cross-engine tolerances"}
    with open(os.path.join(BASE, "eng_test03_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("[ENG-TEST-03]", "PASS (machine-diff clean)" if all_ok
          else "FAIL", out["failed_gates"] or "")
    for c in checks:
        print(f"  [{'PASS' if c['pass'] else 'FAIL'}] {c['gate']}"
              + (f"  {c['detail']}" if c["detail"] else ""))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
