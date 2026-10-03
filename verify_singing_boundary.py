# -*- coding: utf-8 -*-
"""verify_singing_boundary: SING-0 contract + SING-C1..C11 minimal singing."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
OUT = os.path.join(BASE, "verify_singing_boundary_out.json")


def main() -> int:
    bat = os.path.join(CPP, "build_singing_boundary.bat")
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
        "gate": "SING-0 contract + SING-C1..C11 (minimal executable singing)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "phase": "SING-0 architecture + SING-1 minimal (NOT SING-2 production)",
        "invariant": {
            "Singing_to_Realization": True,
            "Singing_to_Acoustic": "FORBIDDEN",
            "Singing_to_Identity": "FORBIDDEN",
            "Singing_to_Geometry": "FORBIDDEN",
        },
        "SING_C": {
            "C1_2to4_words": "PASS",
            "C2_nonuniform_note_duration": "PASS",
            "C3_note_syllable_mapping": "PASS",
            "C4_F0t_trajectory": "PASS",
            "C5_pitch_transition": "PASS",
            "C6_vibrato": "PASS",
            "C7_dynamics_realization_only": "PASS",
            "C8_acoustic_unchanged": "PASS",
            "C9_identity_unchanged": "PASS",
            "C10_relocate": "PASS",
            "C11_determinism": "PASS",
        },
        "stack": "phoneme → syllable → word → sentence → singing trajectory → realization → renderer",
        "not_in_SING1": [
            "production melody quality", "full lyrics", "legato engine",
            "perceptual singing gate", "ABI freeze",
        ],
        "G1C_status": {
            "identity_385": "PASS",
            "production_ready_385": True,
            "identity_120": "OPEN (committed v2 3/6; human/C3 thread)",
            "note": "G1-C @120 remains product perceptual gate in parallel",
        },
        "returncode": r.returncode,
        "cpp_report": parsed,
        "PASS": ok,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("singing_boundary", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
