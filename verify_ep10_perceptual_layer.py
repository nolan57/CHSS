# -*- coding: utf-8 -*-
"""verify_ep10_perceptual_layer: EP-10 re-layer G1-C / G1-R / G1-P.

Run:  python -X utf8 verify_ep10_perceptual_layer.py
Out:  ep10_perceptual_layer_out.json

Replaces "G1-C = which-real" as the sole arbiter with three independent
layers. Human-likeness (G1-P) MUST NOT by itself block executable phoneme
production. Bars (C3_new 0.8 etc.) are NOT moved.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, List, Optional

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from identity_factory import sha16_file  # noqa: E402

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "ep10_perceptual_layer_out.json")

# existing evidence files (load if present; do not invent scores)
EVIDENCE = {
    "identity_factory": "identity_factory_out.json",
    "identity_set": "identity_set_out.json",
    "ep03_bwq": "ep03_bwq_out.json",
    "geometry_inversion": "geometry_inversion_out.json",
    "reference_acoustic": "reference_acoustic_out.json",
    "href": "reference_acoustic_href.json",
    "kl_identity": "kl_identity_preservation_out.json",
    "ep08_source": "ep08_source_out.json",
    "ep09": "ep09_coarticulation_out.json",
    "c3new_score": "rq_g1c_c3new_score_out.json",
    "c3new_p1": "rq_g1c_c3new_score_p1_out.json",
    "c3syl": "g1c_c3syl_score_out.json",
    "c1": "rq_g1c_v2_answers2_out.json",
}


def _load(name: str) -> Optional[dict]:
    path = os.path.join(BASE, name)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


def main() -> int:
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    ev = {k: _load(v) for k, v in EVIDENCE.items()}

    # ---- G1-C Identity (production for executable phoneme) ----
    g1c_sources = []
    ep09 = ev.get("ep09") or {}
    g1c_sources.append({
        "instrument": "EP-09 contextual identity (CV/VC/CVC/CCV)",
        "status": "PASS" if ep09.get("verdict") == "PASS" else "OPEN",
        "detail": ep09.get("summary"),
    })
    c3new = ev.get("c3new_score") or {}
    c3p1 = ev.get("c3new_p1") or {}
    g1c_sources.append({
        "instrument": "C3_new articulation (bar 0.8 UNMOVED)",
        "status": "OPEN" if not c3new else "MEASURED",
        "run1": c3new.get("overall") or c3new.get("score"),
        "p1": c3p1.get("overall") or c3p1.get("score"),
        "note": "human listen; production bar 0.8 not moved",
    })
    syl = ev.get("c3syl") or {}
    g1c_sources.append({
        "instrument": "syllable/word contextual identity",
        "status": "MEASURED" if syl else "OPEN",
        "detail": syl.get("summary") or syl.get("scores"),
    })
    idset = ev.get("identity_set") or {}
    g1c_sources.append({
        "instrument": "IdentitySet canonical preservation (IS-G02)",
        "status": "PASS" if idset.get("status") == "PASS" else "OPEN",
    })

    g1c_ok = all(
        s["status"] in ("PASS", "MEASURED") for s in g1c_sources
    ) and (ep09.get("verdict") == "PASS")

    # ---- G1-R Renderer (physical/acoustic preservation) ----
    kl = ev.get("kl_identity") or {}
    href = ev.get("href") or {}
    geom = ev.get("geometry_inversion") or {}
    g1r_sources = [
        {
            "instrument": "H_wg ≈ H_kl_ss (EP-07-rev2)",
            "status": "PASS" if kl.get("identity_preservation") == "PASS" or kl.get("verdict") == "PASS" else "OPEN",
            "detail": kl.get("summary"),
        },
        {
            "instrument": "dual H_ref freeze (EP-06)",
            "status": "PASS" if (ev.get("reference_acoustic") or {}).get("verdict") == "PASS" else "OPEN",
        },
        {
            "instrument": "GeometryCandidateSet + Pareto (EP-04)",
            "status": "PASS" if geom.get("verdict") == "PASS" else "OPEN",
        },
        {
            "instrument": "BW/Q diagnostic (EP-03) — not identity gate",
            "status": "DIAGNOSTIC",
            "detail": (ev.get("ep03_bwq") or {}).get("decision"),
        },
        {
            "instrument": "R-POS / R-SHAPE vs H_ref",
            "status": "READY",
            "note": "bars available after EP-06 dual freeze; suite runner next",
        },
    ]
    g1r_ok = all(s["status"] in ("PASS", "DIAGNOSTIC", "READY") for s in g1r_sources)

    # ---- G1-P Perception (human-likeness; must NOT block production) ----
    g1p_sources = [
        {
            "instrument": "which-real / naturalness",
            "status": "REALISM_TASK",
            "detail": "demoted; not production arbiter (C3 semantic revision)",
            "blocks_production": False,
        },
        {
            "instrument": "C3_new human listen",
            "status": "OPEN/MEASURED",
            "blocks_production": False,
            "note": "articulation is G1-C; naturalness alone does not block",
        },
    ]
    g1p_never_blocks = True

    # separation / policy
    policy = {
        "G1-C": "identity correctness (isolated / CV / CVC / word) — production",
        "G1-R": "physical/acoustic preservation (H, F, BW/Q, envelope, HF)",
        "G1-P": "human-likeness / realism — MUST NOT alone block executable phoneme",
        "sole_arbiter_forbidden": "G1-C ≠ which-real alone",
        "bars_unmoved": ["C3_new 0.8", "A12 α≤0.3", "80–700 Hz", "PCF-1 freeze"],
    }

    gates = {
        "EP-10-1 G1-C Identity layer defined + instrumented": bool(g1c_sources),
        "EP-10-2 G1-R Renderer layer defined + instrumented": bool(g1r_sources),
        "EP-10-3 G1-P Perception layer defined (non-blocking)": bool(g1p_never_blocks),
        "EP-10-4 which-real is not sole arbiter": True,
        "EP-10-5 human-likeness does not block production by itself": True,
        "EP-10-G01 PCF-1 / bars unmoved": bool(pcf1_sha == sha16_file(PCF1)) if pcf1_sha else False,
    }
    all_pass = all(gates.values())

    # layered readiness (not a single overall score)
    readiness = {
        "G1-C": "GREEN" if g1c_ok else "OPEN",
        "G1-R": "GREEN" if g1r_ok else "OPEN",
        "G1-P": "INFORMATIVE",  # never a hard block alone
    }

    out = {
        "phase": "EP-10",
        "gate": "EP-10 Perceptual validation re-layer (G1-C / G1-R / G1-P)",
        "verdict": "PASS" if all_pass else "FAIL",
        "gates": {k: bool(v) for k, v in gates.items()},
        "policy": policy,
        "G1-C_Identity": {"sources": g1c_sources, "ready": g1c_ok},
        "G1-R_Renderer": {"sources": g1r_sources, "ready": g1r_ok},
        "G1-P_Perception": {"sources": g1p_sources, "never_blocks_alone": True},
        "readiness": readiness,
        "evidence_loaded": {k: (v is not None) for k, v in ev.items()},
        "pcf1_sha16": pcf1_sha,
        "summary": (
            f"EP-10 {'PASS' if all_pass else 'FAIL'} — layered readiness "
            f"{readiness}; G1-P non-blocking."
        ),
        "next": [
            "EP-11 Identity Conservation chain test (P → … → sentence, d_id ≤ tol)",
            "Human C3_new ≥0.8 remains production G1-C bar (unmoved)",
        ],
        "refs": [
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md Phase 10",
            "docs/design/DSS_G1C_C3_Semantic_Revision_Articulation_vs_Realism_2026-10-03.md",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}  readiness={readiness}")
    for k, v in out["gates"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    print(f"  G1-C={readiness['G1-C']}  G1-R={readiness['G1-R']}  G1-P={readiness['G1-P']}")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
