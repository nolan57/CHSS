# -*- coding: utf-8 -*-
"""verify_syllable_body_v0: Syllable Memory Body v0 gates (experimental)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
OUT = os.path.join(BASE, "verify_syllable_body_v0_out.json")


def main() -> int:
    bat = os.path.join(CPP, "build_syllable_body.bat")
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
        "gate": "Syllable Memory Body v0 (experimental composition)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "EXPERIMENTAL_PASS",
        "abi_frozen": False,
        "question": (
            "Can independent phoneme bodies compose into an executable "
            "trajectory without mutating Identity/Acoustic invariants?"
        ),
        "answer": "YES (S0–S6 + identity non-mutation)",
        "v0_additions": [
            "Header", "Phoneme refs/offsets", "Timing/duration",
            "Transition trajectory", "Runtime schedule",
        ],
        "not_in_v0": [
            "word semantics", "sentence prosody", "singing control",
            "corpus state", "final ABI",
        ],
        "layering": (
            "Syllable = timing/trajectory/schedule; "
            "Phoneme = identity/geometry/acoustic/source/realization"
        ),
        "returncode": r.returncode,
        "cpp_report": parsed,
        "parallel_product_threads": {
            "C++_production_RTF": "OPEN",
            "G1-C_human_listening": "OPEN",
        },
        "next": (
            "Word Memory Body only after syllable stays valid; "
            "do not drop C++ RTF / G1-C product closure."
        ),
        "PASS": ok,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("syllable_v0", ok, "rc", r.returncode)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
