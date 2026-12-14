# -*- coding: utf-8 -*-
"""g1c_c3syl_score: score the syllable-context identification diagnostic.

Diagnostic only — PASS = execution validity; findings computed per the
pre-registered matrix in docs/design/DSS_Syllable_Context_Identification_
Diagnostic_2026-10-04.md.

Run:  python -X utf8 g1c_c3syl_score.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
KEYS = os.path.join(GT, "c3syl", "g1c_c3syl_keys.json")
ANS = os.path.join(GT, "c3syl", "g1c_c3syl_answers.json")
OUT = os.path.join(BASE, "g1c_c3syl_score_out.json")


def main() -> int:
    keys = json.load(open(KEYS, encoding="utf-8"))["trials"]
    ans = json.load(open(ANS, encoding="utf-8"))
    amap = {a["trial_index"]: a.get("answer") for a in ans["answers"]}

    rows, answered = [], 0
    for i, t in enumerate(keys):
        a = amap.get(i)
        correct = bool(a == t["answer_key"])
        answered += bool(a)
        rows.append({
            "i": i, "trial_id": t["trial_id"], "register": t["register"],
            "phoneme": t["answer_key"], "answer": a, "correct": correct,
        })

    def grp(reg):
        g = [r for r in rows if r["register"] == reg]
        return {"ok": sum(1 for r in g if r["correct"]), "n": len(g),
                "rate": round(sum(1 for r in g if r["correct"]) / len(g), 2)
                if g else None}

    r120, r385 = grp("120"), grp("385")

    # per-vowel recovery @120 (watch item: e/o from the corroboration)
    per_vowel_120 = {}
    for v in ("a", "i", "u", "e", "o"):
        g = [r for r in rows if r["register"] == "120" and r["phoneme"] == v]
        if g:
            per_vowel_120[v] = ("CORRECT" if g[0]["correct"]
                                else f"WRONG->{g[0]['answer']}")

    # pre-registered matrix (design doc §3)
    if r385["rate"] is not None and r385["rate"] < 1.0:
        reading = "CHAIN_ISSUE_REGISTER_INDEPENDENT"
        meaning = ("385 Hz syllables not perfect — diagnose the syllable "
                   "render path before interpreting the 120 column")
    elif r120["rate"] is not None and r120["rate"] >= 0.8:
        reading = "HYPOTHESIS_CONFIRMED"
        meaning = ("CV context restores vowel identity at 120 Hz — @120 gate "
                   "semantics move to syllable/word level (DR); C1–C8 "
                   "articulation unblocks at syllable level")
    elif r120["rate"] is not None and r120["rate"] <= 0.6:
        reading = "NOT_CONFIRMED"
        meaning = ("register deficit survives coarticulation — fundamental "
                   "low-F0 realization work (A/B) required before @120 claims")
    else:
        reading = "DIRECTIONAL"
        meaning = "0.6–0.8 — expand trial count before concluding"

    execution_ok = bool(answered == len(keys) == 10)
    payload = {
        "gate": "C3-syllable context identification scoring (diagnostic only)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "answers_ts": ans.get("ts"),
        "rows": rows,
        "syl_120": r120,
        "syl_385": r385,
        "per_vowel_120": per_vowel_120,
        "reading": reading,
        "meaning": meaning,
        "note": "no gate verdict; C3_new bar 0.8 unmoved; single listener "
                "pre-registered; renders only (no real-syllable anchors in v1)",
        "PASS": execution_ok,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("syl@120:", r120, "| syl@385:", r385)
    print("per-vowel @120:", per_vowel_120)
    print("READING:", reading, "—", meaning)
    print("execution_ok", execution_ok)
    return 0 if execution_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
