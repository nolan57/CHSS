"""ENG-CTRL-03 gate wrapper: C++ B3 monotonicity-protocol battery vs the
Python evidence (v40_b3_results.json). Compares per-axis Spearman rho,
flip fraction, and pass verdicts (D5 machine-diff keys).

Run: python verify_eng_ctrl03.py [parity|fast|both]
Out: eng_ctrl03_out.json
"""
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
TOL_RHO = 0.05     # per-axis |rho_cpp - rho_py|
TOL_FLIP = 0.05    # absolute flip-fraction bound


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    builds = {"parity": "eng_ctrl_p.exe", "fast": "eng_ctrl_f.exe"}
    sel = list(builds) if which == "both" else [which]
    with open(os.path.join(BASE, "v40_b3_results.json"), encoding="utf-8") as f:
        py = json.load(f)

    results, metrics, all_ok = [], {}, True
    for b in sel:
        out = os.path.join(CPP, f"ctrl03_raw_{b}.json")
        t0 = time.time()
        r = subprocess.run(
            [os.path.join(CPP, builds[b]), "b3",
             os.path.join(CPP, "ctrl_assets.bin"),
             os.path.join(CPP, "b3_src.bin"), out],
            capture_output=True, text=True, timeout=7200, cwd=CPP)
        if r.returncode != 0:
            raise RuntimeError(f"{builds[b]} b3 rc={r.returncode}")
        with open(out, encoding="utf-8") as f:
            d = json.load(f)
        el = time.time() - t0
        axes = {int(k): v for k, v in d["axes"].items()}
        diffs = {}
        verdicts_match = True
        for ax in range(6):
            py_ax = py["axes"][str(ax)]
            c_rho, p_rho = axes[ax]["rho"], py_ax["rho"]
            c_flip = axes[ax]["local_nonmonotonic_frac"]
            same_pass = bool(axes[ax]["pass"]) == bool(py_ax["pass"])
            verdicts_match = verdicts_match and same_pass
            if "bit_identical" in py_ax or "bit_identical" in axes[ax]:
                ok_ax = same_pass and axes[ax].get("bit_identical", False)
            else:
                ok_ax = (abs(c_rho - p_rho) <= TOL_RHO and
                         c_flip <= TOL_FLIP and same_pass)
            diffs[f"axis{ax}"] = {
                "rho_cpp": c_rho, "rho_py": p_rho,
                "flips_cpp": c_flip, "flips_py":
                    py_ax.get("local_nonmonotonic_frac", 0.0),
                "pass_match": same_pass, "ok": ok_ax}
        ok = verdicts_match and all(v["ok"] for v in diffs.values()) and \
            all(axes[ax]["pass"] for ax in range(6))
        results.append({"build": b, "ok": ok, "axes": diffs,
                        "gates": d["gates"], "elapsed_s": round(el, 1)})
        all_ok = all_ok and ok
        metrics.update({f"B3_axis{ax}_rho": axes[ax]["rho"] for ax in range(6)})

    out = {"suite": "ENG-CTRL-03 C++ monotonicity protocol gates",
           "ok": all_ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "results": results, "metrics": metrics,
           "tolerances": {"rho": TOL_RHO, "flips": TOL_FLIP},
           "notes": "20-step pre-decoupled sweeps x 6 dims; omega via 0.8 s "
                    "rendered centroid (D2); forbidden axes bit-identical "
                    "in-engine; cross-talk matrix in raw JSON"}
    with open(os.path.join(BASE, "eng_ctrl03_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("[ENG-CTRL-03]", "PASS" if all_ok else "FAIL")
    for r in results:
        print(f"  {r['build']}: verdicts_match+axes="
              f"{'OK' if r['ok'] else r['axes']} ({r['elapsed_s']}s)")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
