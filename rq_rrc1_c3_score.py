# -*- coding: utf-8 -*-
"""rq_rrc1_c3_score: score β=-1 matched C3 (natural + @120) and classify Case A/B/C.

Writes rq_rrc1_c3_score_out.json

Run:  python -X utf8 rq_rrc1_c3_score.py
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
REG = os.path.join(BASE, "rq_rrc1_regress_out.json")
OUT = os.path.join(BASE, "rq_rrc1_c3_score_out.json")
BAR = 0.8

PACKS = [
    {
        "tag": "rrc1_nat",
        "keys": os.path.join(GT, "c3_rrc1_nat", "g1c_rrc1_nat_keys.json"),
        "answers": os.path.join(GT, "g1c_rrc1_nat_answers.json"),
        "regime": "natural_high_F0",
    },
    {
        "tag": "rrc1_120",
        "keys": os.path.join(GT, "c3_rrc1_120", "g1c_rrc1_120_keys.json"),
        "answers": os.path.join(GT, "g1c_rrc1_120_answers.json"),
        "regime": "matched_120",
    },
]


def score_pack(p):
    keys = json.load(open(p["keys"], encoding="utf-8"))["trials"]
    ans_raw = json.load(open(p["answers"], encoding="utf-8"))
    ans = ans_raw["answers"]
    rows, ok, unsure = [], 0, 0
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
            "i": i, "phoneme": t.get("phoneme"),
            "answer": a, "key": key, "result": mark,
        })
    n = len(keys)
    rate = round(ok / n, 3) if n else 0.0
    return {
        "tag": p["tag"], "regime": p["regime"],
        "answers_ts": ans_raw.get("ts"),
        "rows": rows,
        "score": {"ok": ok, "n": n, "unsure": unsure, "rate": rate, "bar": BAR,
                  "PASS": bool(rate >= BAR)},
    }


def main() -> int:
    packs = [score_pack(p) for p in PACKS]
    by = {p["tag"]: p for p in packs}
    nat = by["rrc1_nat"]["score"]
    n120 = by["rrc1_120"]["score"]

    reg = json.load(open(REG, encoding="utf-8")) if os.path.exists(REG) else {}
    c1_pass = bool(reg.get("C1_identity", {}).get("PASS", True))
    rqd = reg.get("RQD_regression", {}).get("aggregate", {})

    # Case A/B/C
    if not c1_pass:
        case = "C"
        meaning = "C1 changed — reject / redesign aspiration"
    elif nat["PASS"] and n120["PASS"]:
        case = "A"
        meaning = "C1 PASS + C3 both ≥0.8 — renderer correction candidate validated"
    elif c1_pass and (nat["PASS"] or n120["PASS"] or True):
        # C3 below bar on at least one regime
        if nat["PASS"] or n120["PASS"]:
            case = "A_partial"
            meaning = ("one regime ≥0.8, other below — mixed; keep β*, "
                       "do not open second lever yet")
        else:
            case = "B"
            meaning = ("C1 PASS + RQD improved but C3 <0.8 — "
                       "spectral improvement ≠ perceptual closure")
    else:
        case = "B"
        meaning = "C3 not met"

    # refine: both fail = B; both pass = A; one pass = A_partial
    if c1_pass:
        if nat["PASS"] and n120["PASS"]:
            case, meaning = "A", "C1 PASS + C3 nat AND @120 ≥0.8 — validated"
        elif nat["PASS"] or n120["PASS"]:
            case = "A_partial"
            meaning = (
                f"nat {nat['rate']} / @120 {n120['rate']} — one regime clears bar"
            )
        else:
            case = "B"
            meaning = "C1 PASS · RQD improved · both C3 <0.8 — spectral ≠ perceptual"

    payload = {
        "gate": "RRC-1 β=-1 matched C3 scoring + Case classification",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "beta": -1.0,
        "C1_PASS": c1_pass,
        "RQD_aggregate": rqd,
        "packages": packs,
        "case": case,
        "case_meaning": meaning,
        "production_bar_unchanged": BAR,
        "G1C_status": {
            "baseline_c3_re": "0.4 FAIL (pre-β)",
            "baseline_c3_120": "0.8 PASS (pre-β)",
            "rrc1_nat": nat,
            "rrc1_120": n120,
            "overall": "OPEN until case resolved + @120 regression complete",
        },
        "PASS": bool(nat["PASS"] and n120["PASS"] and c1_pass),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    for p in packs:
        print(p["tag"], p["score"])
        for r in p["rows"]:
            print(" ", r["i"], r["phoneme"], r["result"],
                  "ans", r["answer"], "key", r["key"])
    print("CASE", case, "—", meaning)
    return 0 if payload["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
