# -*- coding: utf-8 -*-
"""rq_rrc1_c3_score: score β=-1 matched C3 (natural + @120) and classify Case A/B/C.

Writes rq_rrc1_c3_score_out.json

Run:  python -X utf8 rq_rrc1_c3_score.py
"""
from __future__ import annotations
from pathlib import Path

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

# Project-level semantic label applied to the whole which-real family
# (semantic revision DR, labeling event 2026-10-03T15:16:10Z). Emitted by the
# scorer so re-scoring never drops it (credibility-audit repair 2026-10-04).
SEMANTIC_LABEL = {
    "which_real_family": "REALISM_TASK",
    "authority": (
        "docs/design/DSS_G1C_C3_Semantic_Revision_Articulation_vs_Realism_"
        "2026-10-03.md"
    ),
    "effective": "label-only; scores unchanged; new C3 from next version",
    "labeled_at": "2026-10-03T15:16:10Z",
}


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

    # regression evidence is REQUIRED (credibility-audit repair 2026-10-04:
    # was optional with C1 defaulting True — fail loudly instead).
    if not os.path.exists(REG):
        raise SystemExit(
            f"FATAL: missing regression evidence {REG} — refusing to score "
            f"C3 without the C1/RQD regression record (fail-closed)"
        )
    reg = json.load(open(REG, encoding="utf-8"))
    c1_pass = bool(reg.get("C1_identity", {}).get("PASS", False))
    rqd = reg.get("RQD_regression", {}).get("aggregate", {})

    # Case classification — single computed ladder (audit repair: the prior
    # dual ladder contained a dead `or True` branch)
    if not c1_pass:
        case, meaning = "C", "C1 changed — reject / redesign aspiration"
    elif nat["PASS"] and n120["PASS"]:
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
        "perceptual_power": {
            "listeners": 1,
            "listener": "principal",
            "pre_registered": True,
            "status": "SINGLE_LISTENER_PRE_REGISTERED",
            "claim_bound": (
                "directional result; add listeners before any production claim"
            ),
        },
        "semantic_label": SEMANTIC_LABEL,
        "G1C_status": {
            "baseline_c3_re": "0.4 FAIL (pre-β)",
            "baseline_c3_120": "0.8 PASS (pre-β)",
            "rrc1_nat": nat,
            "rrc1_120": n120,
            "overall": "OPEN until case resolved + @120 regression complete",
        },
        "PASS": bool(nat["PASS"] and n120["PASS"] and c1_pass),
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    for p in packs:
        print(p["tag"], p["score"])
        for r in p["rows"]:
            print(" ", r["i"], r["phoneme"], r["result"],
                  "ans", r["answer"], "key", r["key"])
    print("CASE", case, "—", meaning)
    return 0 if payload["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
