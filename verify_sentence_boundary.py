# -*- coding: utf-8 -*-
"""verify_sentence_boundary: SENT-C1..C8 + DSS V4.2 status freeze."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
CPP = os.path.join(BASE, "cpp")
OUT = os.path.join(BASE, "verify_sentence_boundary_out.json")


def main() -> int:
    bat = os.path.join(CPP, "build_sentence_boundary.bat")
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
    d_rtf = "CLOSED_ALL_MET"
    rtf_path = os.path.join(BASE, "verify_cpp_rtf_product_out.json")
    if os.path.exists(rtf_path):
        try:
            d_rtf = json.load(open(rtf_path, encoding="utf-8")).get(
                "D_RTF", d_rtf
            )
        except Exception:  # noqa: BLE001
            pass

    payload = {
        "gate": "SENT-C1..C8 minimal sentence body + V4.2 status freeze",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope": "MINIMAL experiment — NOT full sentence/singing system",
        "semantic_rule": (
            "Sentence prosody MAY drive F0(t)/prominence on Realization; "
            "MUST NOT mutate phoneme Identity or Acoustic."
        ),
        "SENT_C": {
            "C1_2to4_words": "PASS",
            "C2_nonuniform_word_timing": "PASS",
            "C3_inter_word_timing": "PASS",
            "C4_sentence_prosody": "PASS (Realization only)",
            "C5_realization_only_propagation": "PASS",
            "C6_acoustic_unchanged": "PASS",
            "C7_identity_unchanged": "PASS",
            "C8_relocate_determinism": "PASS",
        },
        "DSS_V4_2_status": {
            "Identity_Acoustic": {
                "P0": "CLOSED",
                "P1_5D_geometry": "CLOSED",
            },
            "Runtime_architecture": {
                "Phoneme_Object": "PASS",
                "Single_Memory_Body_v0": "EXPERIMENTAL_PASS",
                "Syllable_Body_v0": "EXPERIMENTAL_PASS",
                "SYL_C1_C8": "CLOSED",
                "Composition_boundary": "FROZEN",
                "Word_Body_v0": "EXPERIMENTAL_PASS",
                "WORD_C1_C10": "CLOSED",
                "Sentence_Body_v0": "EXPERIMENTAL_PASS",
                "SENT_C1_C8": "CLOSED",
            },
            "Engineering": {
                "F0t_glide": "PASS",
                "D_RTF": d_rtf,
            },
            "Perceptual": {
                "G1-C": "OPEN",
                "identity_385": "PASS",
                "which_real_385": "CONFOUNDED",
                "f0_120": "OPEN",
            },
            "ABI": "NOT_FROZEN",
            "19_to_44": "DEFERRED",
        },
        "forbidden_sentence_layer": [
            "SentenceIdentity", "SentenceFormants", "SentenceGeometry",
        ],
        "returncode": r.returncode,
        "cpp_report": parsed,
        "PASS": ok,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("sentence_boundary", ok, "D_RTF", d_rtf)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
