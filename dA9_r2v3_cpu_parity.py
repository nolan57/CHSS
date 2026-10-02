# -*- coding: utf-8 -*-
"""dA9_r2v3_cpu_parity: device-parity re-run of the C0 arm on CPU.

Purpose (C1 decision record §10 branch): C0 holdout L1 2.5081 was
measured on cuda; r2v4/r2v5 were CPU. Before further objective surgery
the device confound must close — this re-runs C0 unchanged (same loss,
arch, seed, split) on CPU and writes separate evidence so the original
cuda JSON is not overwritten.

Run:  python -X utf8 dA9_r2v3_cpu_parity.py [--smoke]
Writes r2v3_cpu_renderer.pt + r2v3_cpu_out.json
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
os.environ.pop("L4V3_BOX", None)          # force local CPU path

import dA9_r2v3_train as r3               # noqa: E402

SMOKE = "--smoke" in sys.argv
r3.BOX = False
r3.SMOKE = SMOKE
r3.OUT = os.path.join(
    BASE, "r2v3_cpu_smoke_renderer.pt" if SMOKE else "r2v3_cpu_renderer.pt")
r3.OUTJ = os.path.join(
    BASE, "r2v3_cpu_smoke_out.json" if SMOKE else "r2v3_cpu_out.json")

if __name__ == "__main__":
    r3.main()
    # tag the evidence as the parity control
    out = json.load(open(r3.OUTJ, encoding="utf-8"))
    out["component"] = "R2-v3 = C0 arm — CPU DEVICE-PARITY re-run"
    out["purpose"] = ("close the cuda-vs-CPU confound: original C0 "
                      "holdout 2.5081 was device=cuda; r2v4/r2v5 are "
                      "cpu. This arm is loss/arch/seed/split-identical "
                      "to C0, device=cpu.")
    out["pairs_with"] = "r2v3_renderer_out.json (cuda original, frozen)"
    out["device_forced"] = "cpu"
    json.dump(out, open(r3.OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("[parity] tagged", r3.OUTJ)
