"""ENG-CTRL-04 gate wrapper: frame control-parameter streaming API parity
(bit-identical streaming vs offline, parity build; interpolation overshoot;
zero-allocation audit) + block timing.

Run: python verify_eng_ctrl04.py [parity|fast]
Out: eng_ctrl04_out.json
"""
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "parity"
    builds = {"parity": "eng_ctrl_p.exe", "fast": "eng_ctrl_f.exe"}
    exe = builds[which]
    out = os.path.join(CPP, "ctrl04_raw.json")
    t0 = time.time()
    r = subprocess.run([os.path.join(CPP, exe), "frameparity",
                        os.path.join(CPP, "ctrl_assets.bin"),
                        os.path.join(CPP, "b3_src.bin"), out],
                       capture_output=True, text=True, timeout=600, cwd=CPP)
    if r.returncode != 0:
        raise RuntimeError(f"{exe} frameparity rc={r.returncode}")
    with open(out) as f:
        d = json.load(f)
    el = time.time() - t0
    ok = all(d["gates_all"].values())

    res = {"suite": "ENG-CTRL-04 frame control streaming API (10 ms frames)",
           "ok": ok, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "build": which,
           "results": [{"build": which, "ok": ok, "gates": d["gates_all"],
                         "elapsed_s": round(el, 1)}],
           "metrics": {k: v for k, v in d.items() if k != "gates_all"},
           "notes": "P1 constant script: streaming == plain offline chain "
                    "BIT-IDENTICAL; P2 framed script: streaming == offline "
                    "frame-rendered BIT-IDENTICAL; I3 interp hull+endpoint "
                    "(1 LSB tolerance); A4 zero heap allocation across a "
                    "full streaming render (operator-new counter); lock-free "
                    "SPSC frame queue (D4)"}
    with open(os.path.join(BASE, "eng_ctrl04_out.json"), "w",
              encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    print("[ENG-CTRL-04]", "PASS" if ok else "FAIL", d["gates_all"],
          f"({el:.1f}s, block max {d['P1_block_us_max']} us)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
