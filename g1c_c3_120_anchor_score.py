# -*- coding: utf-8 -*-
"""g1c_c3_120_anchor_score: score the option-C anchor diagnostic.

Diagnostic only — PASS = execution validity; the findings (computed, per the
pre-registered interpretation matrix in
docs/design/DSS_G1C_C3_120_Anchor_Diagnostic_2026-10-04.md) decide whether
the @120 e-attraction is stimulus-side, register/task-side, or unreproduced.

Run:  python -X utf8 g1c_c3_120_anchor_score.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
KEYS = os.path.join(GT, "c3_120_anchor", "g1c_c3_120_anchor_keys.json")
ANS = os.path.join(GT, "c3_120_anchor", "g1c_c3_120_anchor_answers.json")
OUT = os.path.join(BASE, "g1c_c3_120_anchor_score_out.json")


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
            "i": i, "trial_id": t["trial_id"], "kind": t["stimulus_kind"],
            "phoneme": t["answer_key"], "answer": a,
            "result": ("CORRECT" if correct else
                       ("UNSURE" if a in (None, "", "unsure") else "WRONG")),
        })

    def grp(kind):
        g = [r for r in rows if r["kind"] == kind]
        ok = sum(1 for r in g if r["result"] == "CORRECT")
        e_cnt = sum(1 for r in g if r["answer"] == "e")
        return {"ok": ok, "n": len(g), "rate": round(ok / len(g), 2) if g else None,
                "answered_e": e_cnt}

    real, render = grp("real"), grp("render")
    n_real, n_render = real["n"], render["n"]

    # pre-registered interpretation matrix (design doc §3)
    if n_real and real["rate"] >= 0.8 and render["rate"] is not None and render["rate"] <= 0.4:
        reading = "STIMULUS_SIDE"
        meaning = ("listener CAN do vowel identity at 120 Hz on real speech; "
                   "the renders specifically attract 'e' — strengthens "
                   "option (a): @120 renderer realization defect")
    elif n_real and real["rate"] <= 0.4:
        reading = "REGISTER_TASK_SIDE"
        meaning = ("120 Hz vowel identity near chance even on REAL speech — "
                   "the @120 sub-gate task/bar needs re-examination via DR "
                   "(register semantics), NOT a renderer fix")
    elif n_real and real["answered_e"] >= 3:
        reading = "REGISTER_LEVEL_E_ATTRACTION"
        meaning = ("pitch-shifted 120 Hz real speech itself sounds 'e'-like — "
                   "the e-percept is a property of the register")
    elif n_render and render["rate"] >= 0.8:
        reading = "NOT_REPRODUCED"
        meaning = ("previous e-attraction not reproduced — single-listener/"
                   "order artifact suspected; repeat or panel required")
    else:
        reading = "INCONCLUSIVE"
        meaning = "directional only — repeat with more anchors before concluding"

    bias_check = {
        "real_correct_option_letters": sorted({
            r["answer"] for r in rows
            if r["kind"] == "real" and r["result"] == "CORRECT"}),
        "note": "different letters on correct real anchors exclude "
                "button/positional bias",
    }

    execution_ok = bool(answered == len(keys) == 10)
    payload = {
        "gate": "C3_120 anchor diagnostic scoring (option C, diagnostic only)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "answers_ts": ans.get("ts"),
        "rows": rows,
        "real_120": real,
        "render_120": render,
        "reading": reading,
        "meaning": meaning,
        "response_bias_check": bias_check,
        "caveats": [
            "anchors are pitch-SHIFTED real speech; shift artifacts possible",
        ],
        "note": "no gate verdict; C3_new bar 0.8 unmoved; single listener "
                "pre-registered, directional",
        "PASS": execution_ok,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("real_120:", real, "| render_120:", render)
    print("READING:", reading, "—", meaning)
    print("execution_ok", execution_ok)
    return 0 if execution_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
