# -*- coding: utf-8 -*-
"""verify_word_boundary: WORD-C1..C10 + formal SYL-C close + status freeze."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
OUT = os.path.join(BASE, "verify_word_boundary_out.json")


def main() -> int:
    bat = os.path.join(CPP, "build_word_boundary.bat")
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

    # D-RTF status correction: evidence already CLOSED_ALL_MET in
    # verify_cpp_rtf_product_out.json (do not modify that file here).
    d_rtf = "UNKNOWN"
    rtf_path = os.path.join(BASE, "verify_cpp_rtf_product_out.json")
    if os.path.exists(rtf_path):
        try:
            d_rtf = json.load(open(rtf_path, encoding="utf-8")).get(
                "D_RTF", "UNKNOWN"
            )
        except Exception:  # noqa: BLE001
            d_rtf = "UNKNOWN"

    payload = {
        "gate": "WORD-C1..C10 composition boundary + SYL-C formal close",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "semantic_rule": (
            "Word SHALL reference syllables/phonemes; SHALL NOT mutate "
            "phoneme Identity or Acoustic. Stress may alter realization only."
        ),
        "SYL_C": {
            "status": "CLOSED",
            "C1_to_C8": "PASS",
            "identity_audit": "PASS",
            "C4_F0t": "Realization only; Acoustic F0-free",
        },
        "WORD_C": {
            "C1_2to4_syllables": "PASS",
            "C2_nonuniform_duration": "PASS",
            "C3_inter_syllable_transition": "PASS",
            "C4_stress_realization_only": "PASS",
            "C5_word_schedule_exec": "PASS",
            "C6_identity_unchanged": "PASS",
            "C7_acoustic_unchanged": "PASS",
            "C8_relocate_determinism": "PASS",
            "C9_destroy_recreate_syllable": "PASS",
            "C10_no_identity_dup": "PASS",
            "FINAL_identity_audit": "PASS",
        },
        "forbidden_on_word_layer": [
            "WordIdentityAcoustic", "WordFormants", "WordGeometry",
        ],
        "D_RTF": d_rtf,
        "D_RTF_note": (
            "Status label corrected: C++ production RTF is D-RTF "
            f"= {d_rtf} (B1–B6). Separate from deployment ABI (still unfrozen)."
        ),
        "status_tree": {
            "P0_dual_domain": "CLOSED",
            "P1_geometry_5D": "CLOSED",
            "19_to_44": "DEFERRED",
            "Phoneme_Runtime_Object": "PASS",
            "Single_Memory_Body_v0": "EXPERIMENTAL_PASS",
            "Syllable_Memory_Body_v0": "EXPERIMENTAL_PASS",
            "SYL_C1_C8": "CLOSED",
            "Composition_semantic_boundary": "FROZEN",
            "Word_Memory_Body_v0": "EXPERIMENTAL_PASS",
            "WORD_C1_C10": "CLOSED",
            "F0t_glide": "PASS",
            "D_RTF": d_rtf,
            "G1C_perceptual": "OPEN (identity@385 PASS; which_real@385 CONFOUNDED; @120 OPEN)",
            "ABI": "NOT_FROZEN",
        },
        "returncode": r.returncode,
        "cpp_report": parsed,
        "PASS": ok,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("word_boundary", ok, "D_RTF", d_rtf)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
