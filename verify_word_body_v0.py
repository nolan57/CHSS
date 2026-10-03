# -*- coding: utf-8 -*-
"""verify_word_body_v0: Word Memory Body v0 gates (experimental)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
OUT = os.path.join(BASE, "verify_word_body_v0_out.json")


def main() -> int:
    bat = os.path.join(CPP, "build_word_body.bat")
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
        "gate": "Word Memory Body v0 (experimental)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "EXPERIMENTAL_PASS",
        "abi_frozen": False,
        "v0_fields": [
            "Header", "Syllable refs/offsets", "Inter-syllable timing",
            "Stress/prominence", "Word schedule", "Scratch",
        ],
        "forbidden": ["WordIdentityAcoustic", "WordFormants", "WordGeometry"],
        "layering": {
            "Phoneme": "Identity/Geometry/Acoustic/Source/Realization",
            "Syllable": "timing/transition/schedule",
            "Word": "syllable relation/stress/word timing",
            "Sentence": "word relation/prosody/timing (future)",
            "Singing": "F0 trajectory/musical timing (future)",
        },
        "semantic_rule": (
            "Composition objects SHALL reference executable bodies; "
            "SHALL NOT mutate phoneme Identity or Acoustic state."
        ),
        "returncode": r.returncode,
        "cpp_report": parsed,
        "parallel_product": {
            "C++_production_RTF": "OPEN",
            "G1-C_human_listening": "OPEN",
        },
        "PASS": ok,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("word_v0", ok, "rc", r.returncode)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
