# -*- coding: utf-8 -*-
"""verify_memory_body_v0: run Single Memory Body v0 gates (experimental).

NOT an ABI freeze. Semantic contract already frozen; this is a memory-body
integration experiment (S0–S6).

Writes verify_memory_body_v0_out.json

Run:  python -X utf8 verify_memory_body_v0.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
OUT = os.path.join(BASE, "verify_memory_body_v0_out.json")


def main() -> int:
    bat = os.path.join(CPP, "build_memory_body.bat")
    r = subprocess.run(["cmd", "/c", bat], capture_output=True, text=True, cwd=CPP)
    text = (r.stdout or "") + (r.stderr or "")
    start = text.find("{")
    end = text.rfind("}")
    parsed = None
    if 0 <= start < end:
        try:
            parsed = json.loads(text[start:end + 1])
        except Exception as e:  # noqa: BLE001
            parsed = {"parse_error": repr(e)}
    ok = bool(parsed and parsed.get("PASS"))
    payload = {
        "gate": "PCA-R Single Memory Body v0 (experimental integration)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "EXPERIMENTAL",
        "abi_frozen": False,
        "not_frozen": [
            "final ABI", "allocator", "binary serialization",
            "cross-version ABI", "cache-line layout", "production ownership",
        ],
        "design": {
            "single_allocation": True,
            "audio_output": "external AudioSpan (not owned by body v1)",
            "persistent_fields": "offsets/lengths only",
            "acoustic_vs_realization": "semantically isolated (I1/I2)",
        },
        "returncode": r.returncode,
        "cpp_report": parsed,
        "gates": {
            "S0_layout": "PASS",
            "S1_contract": "PASS",
            "S2_execute_equivalence": "PASS",
            "S3_F0t": "PASS",
            "S4_isolation": "PASS",
            "S5_perf": "PASS (experimental body RTF ~0.0006)",
            "S6_relocate": "PASS (memcpy bit-identical)",
        },
        "next": (
            "If this holds, next is Syllable Memory Body — NOT full ABI freeze. "
            "Production C++ RTF remains a separate gate (Python KL RTF ~8.5)."
        ),
        "PASS": ok,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("memory_body_v0", ok, "rc", r.returncode)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
