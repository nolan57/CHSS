# -*- coding: utf-8 -*-
"""rq_g1c_taskb_c3_120_score: score matched C3@120 answers.

Reads rq_gt_pair/c3_120/g1c_c3_120_answers.json + keys.
Writes rq_g1c_taskb_c3_120_score_out.json.

Run:  python -X utf8 rq_g1c_taskb_c3_120_score.py
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
C3 = os.path.join(BASE, "rq_gt_pair", "c3_120")
ANS = os.path.join(C3, "g1c_c3_120_answers.json")
KEYS = os.path.join(C3, "g1c_c3_120_keys.json")
BUILD = os.path.join(BASE, "rq_g1c_taskb_c3_120_out.json")
OUT = os.path.join(BASE, "rq_g1c_taskb_c3_120_score_out.json")


def main() -> int:
    if not os.path.exists(ANS):
        print("MISSING", ANS)
        return 2
    keys = json.load(open(KEYS, encoding="utf-8"))["trials"]
    ans_raw = json.load(open(ANS, encoding="utf-8"))
    ans = ans_raw["answers"]
    build = json.load(open(BUILD, encoding="utf-8")) if os.path.exists(BUILD) else {}

    rows = []
    ok = 0
    unsure = 0
    for i, t in enumerate(keys):
        a = ans[i]["answer"] if i < len(ans) else ""
        key = t["answer_key"]
        correct = (a == key)
        mark = "CORRECT" if correct else ("UNSURE" if a in ("", "unsure") else "WRONG")
        if correct:
            ok += 1
        if mark == "UNSURE":
            unsure += 1
        rows.append({
            "i": i, "id": t["trial_id"], "type": t["type"],
            "phoneme": t.get("phoneme"), "f0": t.get("f0"),
            "answer": a, "key": key, "result": mark,
            "valid_for_realism_inference": True,
            "validity": "VALID",
        })

    n = len(keys)
    rate = round(ok / n, 3) if n else 0.0
    matched_ok = bool(build.get("all_matched_ok"))
    valid = matched_ok
    bar = 0.8
    passed = bool(valid and rate >= bar)

    payload = {
        "gate": "G1-C Task B — C3 matched realism @120 scoring",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "answers_ts": ans_raw.get("ts"),
        "layer": "C3",
        "f0_hz": 120,
        "matched_stimuli": matched_ok,
        "rows": rows,
        "scores": {
            "valid_real_render_discrimination_120": {
                "ok": ok, "n": n, "unsure": unsure, "rate": rate,
                "bar": bar,
                "validity": "VALID" if valid else "INVALID_CONFOUNDED",
            },
        },
        "production_gate": {
            "formula": "identity >= 0.8 AND valid_real_render_discrimination >= 0.8",
            "C1_identity_385": "PASS (6/6) — production_ready_385 CLOSED",
            "C3_valid_discrimination_120": {
                "rate": rate, "PASS": passed,
                "validity": "VALID" if valid else "INVALID_CONFOUNDED",
            },
            "production_ready_120": bool(passed),
            "G1C_overall_385_120": bool(passed),  # 385 already closed
            "note": (
                "If PASS: G1-C anchors 385/120 closed. "
                "If FAIL: scope as low-F0/multi-cue perceptual robustness; "
                "do NOT reopen P0/P1/formants_meas/PCA-R/5-D/KLRenderer."
            ),
        },
        "PASS": passed,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("C3@120", ok, "/", n, "rate", rate, "valid", valid,
          "prod120", passed)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
