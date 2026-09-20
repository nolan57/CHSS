"""ENG-SYS-03 performance benchmark harness (engine-level): RTF, per-frame
latency, peak working set on THIS hardware; baseline JSON committed for CI
diffing. Gate: single-voice RTF <= 1.0 (System hard limit).

Run: python verify_eng_sys03_bench.py [parity|fast|both]
Out: eng_sys03_out.json (baseline)
"""
import json
import os
import platform
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    builds = {"parity": "eng_sys03_p.exe", "fast": "eng_sys03_f.exe"}
    sel = list(builds) if which == "both" else [which]
    results, all_ok = [], True
    for b in sel:
        for voices in (1, 16):
            out = os.path.join(CPP, f"sys03_{b}_v{voices}.json")
            t0 = time.time()
            r = subprocess.run(
                [os.path.join(CPP, builds[b]),
                 os.path.join(CPP, "ctrl_assets.bin"),
                 os.path.join(CPP, "b3_src.bin"), str(voices), out],
                capture_output=True, text=True, timeout=3600, cwd=CPP)
            if r.returncode != 0:
                raise RuntimeError(f"{builds[b]} rc={r.returncode} {r.stderr}")
            with open(out) as f:
                d = json.load(f)
            d["wall_driver_s"] = round(time.time() - t0, 1)
            results.append(d)
            if voices == 1:
                all_ok = all_ok and d["rtf_le_1"]

    hw = {"machine": platform.node(), "processor": platform.processor(),
          "python": platform.python_version(),
          "os": platform.platform()}
    res = {"suite": "ENG-SYS-03 engine performance baseline (60 s stream)",
           "ok": all_ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "hardware": hw, "results": results,
           "metrics": {f"{r['build'] if 'build' in r else 'p'}_v{r['voices']}_rtf":
                       r["rtf"] for r in results},
           "notes": "single thread per voice, 16 voices rendered "
                    "sequentially; frame budget 10 ms; RTF<=1.0 gate is the "
                    "System hard limit on single voice; JUCE processBlock "
                    "wrapper pending (plugin integration task)"}
    with open(os.path.join(BASE, "eng_sys03_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    print("[ENG-SYS-03]", "PASS" if all_ok else "FAIL")
    for r in results:
        print(f"  voices={r['voices']}: RTF={r['rtf']:.4f} "
              f"p95={r['frame_us_p95']:.0f}us max={r['frame_us_max']:.0f}us "
              f"mem={r['peak_working_set_mb']}MB")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
