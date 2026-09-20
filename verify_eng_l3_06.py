"""ENG-L3-06 gate wrapper: C++ stability guards + A6 60 s invasive sweep,
diffed against the Python evidence (v40_a6_results.json).

Run: python verify_eng_l3_06.py [parity|fast|both]
Out: eng_l3_06_out.json
"""
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    builds = {"parity": "eng_l306_p.exe", "fast": "eng_l306_f.exe"}
    sel = list(builds) if which == "both" else [which]
    with open(os.path.join(BASE, "v40_a6_results.json"), encoding="utf-8") as f:
        py = json.load(f)

    results, all_ok = [], True
    for b in sel:
        t0 = time.time()
        ru = subprocess.run([os.path.join(CPP, builds[b]), "unit",
                             os.path.join(CPP, f"l306_unit_{b}.json")],
                            capture_output=True, text=True, timeout=120,
                            cwd=CPP)
        rs = subprocess.run([os.path.join(CPP, builds[b]), "sweep",
                             os.path.join(CPP, "a6_probes.bin"),
                             os.path.join(CPP, f"l306_sweep_{b}.json")],
                            capture_output=True, text=True, timeout=3600,
                            cwd=CPP)
        if ru.returncode or rs.returncode:
            raise RuntimeError(f"{builds[b]} rc unit={ru.returncode} "
                               f"sweep={rs.returncode}")
        with open(os.path.join(CPP, f"l306_unit_{b}.json")) as f:
            unit = json.load(f)
        with open(os.path.join(CPP, f"l306_sweep_{b}.json")) as f:
            sweep = json.load(f)
        el = time.time() - t0
        py_sweep = py["sweep"]
        g4 = sweep["total_s"] >= 60.0 - 0.01
        probe_diffs = []
        for i, p in enumerate(sweep["probes"]):
            pp = py_sweep["probes"][i]
            pok = p["finite"] and p["nan_count"] == 0 and p["tail_growth"] < 4.0
            g4 = g4 and pok
            probe_diffs.append({
                "label": pp["label"], "cpp_growth": p["tail_growth"],
                "py_growth": pp["tail_growth"], "finite": p["finite"],
                "nan_count": p["nan_count"], "max_abs": p["max_abs"],
                "ok": pok})
        gates = {"squash_bounded": unit["gates"]["squash_bounded"],
                 "nan_guard": unit["gates"]["nan_guard"],
                 "limiter": unit["gates"]["limiter"], "sweep_60s": g4}
        ok = all(gates.values())
        results.append({"build": b, "ok": ok, "gates": gates,
                        "total_s": sweep["total_s"], "probes": probe_diffs,
                        "elapsed_s": round(el, 1)})
        all_ok = all_ok and ok

    out = {"suite": "ENG-L3-06 C++ stability guards + A6 60s sweep",
           "ok": all_ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "results": results,
           "metrics": {"total_s": results[0]["total_s"] if results else 0.0},
           "notes": "probe battery = exact A6 construction (exported "
                    "deterministic sources); C++ renders in double (Python "
                    "float32) — stability properties are the gate (D1); "
                    "guards are branch-only/zero-alloc (D4)"}
    with open(os.path.join(BASE, "eng_l3_06_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("[ENG-L3-06]", "PASS" if all_ok else "FAIL")
    for r in results:
        print(f"  {r['build']}: {r['gates']} total={r['total_s']:.1f}s "
              f"({r['elapsed_s']}s)")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
