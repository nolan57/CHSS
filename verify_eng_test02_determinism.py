"""ENG-TEST-02: determinism check — same-seed repeat runs (5x, each CLI
invocation IS a separate process) -> SHA-256-identical render buffers, in
BOTH parity and fast builds (A17/D1 within-engine contract).

Run: python verify_eng_test02_determinism.py
Out: eng_test02_out.json
"""
import hashlib
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
N_RUNS = 5


def main():
    builds = {"parity": "eng_ctrl_p.exe", "fast": "eng_ctrl_f.exe"}
    results, all_ok = [], True
    for b, exe in builds.items():
        hashes = []
        t0 = time.time()
        for i in range(N_RUNS):
            out = os.path.join(CPP, f"det_render_{b}_{i}.bin")
            r = subprocess.run(
                [os.path.join(CPP, exe), "detrender",
                 os.path.join(CPP, "ctrl_assets.bin"),
                 os.path.join(CPP, "b2_src_1s.bin"), out],
                capture_output=True, text=True, timeout=600, cwd=CPP)
            if r.returncode != 0:
                raise RuntimeError(f"{exe} detrender rc={r.returncode}")
            with open(out, "rb") as f:
                hashes.append(hashlib.sha256(f.read()).hexdigest())
            os.remove(out)
        identical = len(set(hashes)) == 1
        results.append({"build": b, "n_runs": N_RUNS,
                        "n_processes": N_RUNS,   # every CLI run is its own OS process
                        "sha256_identical": identical,
                        "sha256": hashes[0],
                        "elapsed_s": round(time.time() - t0, 1)})
        all_ok = all_ok and identical

    out = {"suite": "ENG-TEST-02 determinism (A17 within-engine, C++ renders)",
           "ok": all_ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "results": results,
           "metrics": {"runs_per_build": N_RUNS,
                       "cross_process": True},
           "notes": "fixed script (B1 head, tension=0.7, 1 s voiced, "
                    "damping, oral) rendered by 5 independent process "
                    "invocations per build; failure = blocking defect"}
    with open(os.path.join(BASE, "eng_test02_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("[ENG-TEST-02]", "PASS" if all_ok else "FAIL")
    for r in results:
        print(f"  {r['build']}: 5/5 SHA-256 identical = "
              f"{r['sha256_identical']} ({r['sha256'][:16]}...)")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
