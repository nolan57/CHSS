"""ENG-CTRL-01 gate wrapper: runs the C++ B1 battery (eng_ctrl_{p,f}.exe b1)
and diffs the emitted v40_b1-schema metrics against the Python evidence
(v40_b1_results.json). Cross-engine agreement is behavioral (D1): leak and
correlation metrics compared with documented tolerances; in-engine booleans
(bit-identical geometry, masked-Z freeze, analytic Jacobian leak) must hold
exactly.

Run: python verify_eng_ctrl01.py [parity|fast|both]
Out: eng_ctrl01_out.json
"""
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")

# cross-engine behavioral tolerances (documented; D1 double-vs-float32 head)
TOL = {"corr": 0.05, "leak_cents": 1.0}


def run(exe):
    out = os.path.join(CPP, "ctrl01_raw.json")
    t0 = time.time()
    r = subprocess.run([os.path.join(CPP, exe), "b1",
                        os.path.join(CPP, "ctrl_assets.bin"),
                        os.path.join(CPP, "b2_src_1s.bin"), out],
                       capture_output=True, text=True, timeout=3600,
                       cwd=CPP)
    if r.returncode != 0:
        raise RuntimeError(f"{exe} b1 rc={r.returncode}: {r.stderr[:400]}")
    with open(out, encoding="utf-8") as f:
        return json.load(f), time.time() - t0


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    builds = {"parity": "eng_ctrl_p.exe", "fast": "eng_ctrl_f.exe"}
    sel = list(builds) if which == "both" else [which]
    with open(os.path.join(BASE, "v40_b1_results.json"), encoding="utf-8") as f:
        py = json.load(f)

    results, metrics = [], {}
    all_ok = True
    for b in sel:
        d, el = run(builds[b])
        gates = d["gates_all"]
        ok = all(gates.values())
        # behavioral cross-engine diff vs the Python evidence numbers
        diffs = {}
        py_leak = py["gates"]["G1_forbidden_leak_cents"]
        diffs["G1_forbidden_leak_cents"] = {
            "cpp": d["G1_forbidden_leak_cents"], "py": py_leak,
            "both_lt_5c": d["G1_forbidden_leak_cents"] < 5.0 and py_leak < 5.0}
        for k, pk in [("G2_tension_f2_corr", "G2_tension_f2_corr"),
                      ("G2_larynx_centroid_corr", "G2_larynx_centroid_corr")]:
            diffs[k] = {"cpp": d[k], "py": py["gates"][pk],
                        "abs_diff": abs(d[k] - py["gates"][pk]),
                        "within_tol": abs(d[k] - py["gates"][pk]) <= TOL["corr"]}
        base_ok = all(v["within_tol"] if "within_tol" in v else v["both_lt_5c"]
                      for v in diffs.values())
        results.append({"build": b, "ok": ok and base_ok, "gates": gates,
                        "cross_engine": diffs, "elapsed_s": round(el, 1)})
        all_ok = all_ok and ok and base_ok
        metrics.update({k: d[k] for k in
                        ("G1_forbidden_leak_cents", "G2_tension_f2_corr",
                         "G2_larynx_centroid_corr")})

    out = {"suite": "ENG-CTRL-01 C++ causal head (W_head*W_cause) gates",
           "ok": all_ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "results": results, "metrics": metrics,
           "tolerances": TOL,
           "notes": "cross-engine behavioral (D1): corr |d|<=0.05 vs v40_b1; "
                    "in-engine bit gates exact; fd solver = C++ state-space "
                    "resolvent port (complex LU), 2 Hz grid"}
    with open(os.path.join(BASE, "eng_ctrl01_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("[ENG-CTRL-01]", "PASS" if all_ok else "FAIL")
    for r in results:
        print(f"  {r['build']}: gates={'ALL-PASS' if all(r['gates'].values()) else r['gates']} "
              f"cross-engine={'OK' if all((v.get('within_tol', v.get('both_lt_5c', True))) for v in r['cross_engine'].values()) else r['cross_engine']} "
              f"({r['elapsed_s']}s)")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
