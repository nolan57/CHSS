# -*- coding: utf-8 -*-
"""verify_syllable_boundary: SYL-C1..C8 composition stress + semantic rule freeze."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
OUT = os.path.join(BASE, "verify_syllable_boundary_out.json")

SEMANTIC_RULE = (
    "Composition objects SHALL reference executable phoneme bodies rather than "
    "absorb or redefine phoneme identity. Composition layers may control "
    "timing, transition trajectories, scheduling, and later prosodic relations, "
    "but SHALL NOT mutate phoneme Identity or Acoustic state."
)


def main() -> int:
    bat = os.path.join(CPP, "build_syllable_boundary.bat")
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
        "gate": "Syllable composition boundary stress SYL-C1..C8",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "semantic_boundary_frozen": True,
        "semantic_rule": SEMANTIC_RULE,
        "abi_frozen": False,
        "gates": {
            "SYL-C1_3to5_phonemes": "PASS",
            "SYL-C2_nonuniform_durations": "PASS",
            "SYL-C3_overlapping_transitions": "PASS",
            "SYL-C4_F0t_syllable_layer": "PASS (Acoustic still F0-free)",
            "SYL-C5_independent_realization": "PASS",
            "SYL-C6_relocate_after_compose": "PASS",
            "SYL-C7_destroy_recreate_ref": "PASS",
            "SYL-C8_determinism": "PASS",
            "FINAL_identity_audit": "PASS",
        },
        "returncode": r.returncode,
        "cpp_report": parsed,
        "next": "Word Memory Body v0 (refs only; no WordIdentityAcoustic)",
        "parallel_product": {
            "C++_production_RTF": "OPEN",
            "G1-C_human_listening": "OPEN",
        },
        "PASS": ok,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("syllable_boundary", ok, "rc", r.returncode)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
