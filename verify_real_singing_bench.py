# -*- coding: utf-8 -*-
"""verify_real_singing_bench: run Real-Singing Benchmark v0 (RS-C1–C6)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "verify_real_singing_bench_out.json")
BENCH = os.path.join(BASE, "real_singing_bench", "bench_out.json")


def main() -> int:
    r = subprocess.run(
        [sys.executable, "-X", "utf8",
         os.path.join(BASE, "real_singing_benchmark.py")],
        capture_output=True, text=True, cwd=BASE,
    )
    bench = None
    if os.path.exists(BENCH):
        bench = json.load(open(BENCH, encoding="utf-8"))
    summary = (bench or {}).get("summary", {})
    payload = {
        "gate": "Real-Singing Benchmark v0 (SING-1→SING-2 baseline)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "role": "baseline evaluation — NOT production gate",
        "returncode": r.returncode,
        "n_clips": (bench or {}).get("n_clips"),
        "summary": summary,
        "principle": (
            "Real REFERENCE → DSS representation/realization consistency; "
            "not gold-waveform sample match; no harmonic-peak injection into AcousticState"
        ),
        "evidence_layers": ["representation", "runtime", "acoustic", "perceptual"],
        "RS_C6_human": "OPEN — real_singing_bench/listen_rs.html",
        "G1C_120": "on other path — wait, do not redo",
        "PASS_MACHINE": bool(
            summary.get("RS_C4_acoustic_identity", {}).get("PASS")
            and (summary.get("RS_C1_F0_trajectory", {}).get("mean_corr") or 0) > 0.3
        ),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("RS bench", payload["n_clips"], "machine",
          payload["PASS_MACHINE"], "rc", r.returncode)
    return 0 if r.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
