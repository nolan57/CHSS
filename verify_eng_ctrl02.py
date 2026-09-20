"""ENG-CTRL-02 gate wrapper: C++ B2 battery (direct 6D single-owner map) vs
the Python evidence (v40_b2_results.json). Behavioral tolerances per D1.

Run: python verify_eng_ctrl02.py [parity|fast|both]
Out: eng_ctrl02_out.json
"""
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
TOL = 0.05   # per-axis partial-corr |cpp - py| bound


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    builds = {"parity": "eng_ctrl_p.exe", "fast": "eng_ctrl_f.exe"}
    sel = list(builds) if which == "both" else [which]
    with open(os.path.join(BASE, "v40_b2_results.json"), encoding="utf-8") as f:
        py = json.load(f)

    results, metrics, all_ok = [], {}, True
    for b in sel:
        out = os.path.join(CPP, f"ctrl02_raw_{b}.json")
        t0 = time.time()
        r = subprocess.run(
            [os.path.join(CPP, builds[b]), "b2",
             os.path.join(CPP, "ctrl_assets.bin"),
             os.path.join(CPP, "b3_src.bin"),
             os.path.join(CPP, "b2_src_1s.bin"), out],
            capture_output=True, text=True, timeout=3600, cwd=CPP)
        if r.returncode != 0:
            raise RuntimeError(f"{builds[b]} b2 rc={r.returncode}")
        with open(out, encoding="utf-8") as f:
            d = json.load(f)
        el = time.time() - t0
        gates = d["gates_all"]
        py_g2 = py["gates"]["G2"]
        pairs = [("G2a_f0_F1_pearson", "f0_F1"),
                 ("G2b_tension_F2_pearson", "tension_F2"),
                 ("G2c_larynx_centroid_pearson", "larynx_centroid"),
                 ("G2d_omega_rendered_centroid_pearson",
                  "omega_rendered_centroid")]
        diffs = {}
        for ck, pk in pairs:
            diff = abs(d[ck] - py_g2[pk])
            diffs[ck] = {"cpp": d[ck], "py": py_g2[pk], "abs_diff": diff,
                         "within_tol": diff <= TOL}
        fz_ok = d["G1_forbidden_zero"] == py["gates"]["G1_forbidden_zero"] == 0.0
        ok = all(gates.values()) and fz_ok and \
            all(v["within_tol"] for v in diffs.values())
        results.append({"build": b, "ok": ok, "gates": gates,
                        "cross_engine": diffs, "elapsed_s": round(el, 1)})
        all_ok = all_ok and ok
        metrics.update({k: d[k] for k, _ in pairs})

    out = {"suite": "ENG-CTRL-02 C++ direct 6D single-owner map gates",
           "ok": all_ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "results": results, "metrics": metrics,
           "tolerances": {"per_axis_corr": TOL},
           "notes": "D2 observables (f0->fd F1, tension->fd F2, larynx->fd "
                    "centroid, omega->RENDERED centroid 0.8 s window); "
                    "forbidden columns exact-zero in-engine"}
    with open(os.path.join(BASE, "eng_ctrl02_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("[ENG-CTRL-02]", "PASS" if all_ok else "FAIL")
    for r in results:
        print(f"  {r['build']}: gates={'ALL-PASS' if all(r['gates'].values()) else r['gates']} "
              f"cross-engine={'OK' if all(v['within_tol'] for v in r['cross_engine'].values()) else r['cross_engine']} "
              f"({r['elapsed_s']}s)")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
