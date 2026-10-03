# -*- coding: utf-8 -*-
"""rq_g1c_c3_rebuilt_score: score c3_re + c3_120 (pyin-matched) answers.

Writes rq_g1c_c3_rebuilt_score_out.json.

Run:  python -X utf8 rq_g1c_c3_rebuilt_score.py
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
BUILD = os.path.join(BASE, "rq_g1c_taskb_c3_rebuild_out.json")
OUT = os.path.join(BASE, "rq_g1c_c3_rebuilt_score_out.json")

PACKS = [
    {
        "tag": "c3_re",
        "keys": os.path.join(GT, "c3_re", "g1c_c3_re_keys.json"),
        "answers": os.path.join(GT, "g1c_c3_re_answers.json"),
        "metric": "valid_real_render_discrimination",
        "feeds": "production_ready_385",
    },
    {
        "tag": "c3_120",
        "keys": os.path.join(GT, "c3_120", "g1c_c3_120_keys.json"),
        "answers": os.path.join(GT, "g1c_c3_120_answers.json"),
        "metric": "valid_real_render_discrimination_120",
        "feeds": "production_ready_120",
    },
]


def score_pack(p, build):
    keys = json.load(open(p["keys"], encoding="utf-8"))["trials"]
    ans_raw = json.load(open(p["answers"], encoding="utf-8"))
    ans = ans_raw["answers"]
    pkg = (build.get("packages", {}) or {}).get(p["tag"], {})
    matched_ok = bool(pkg.get("all_matched_ok"))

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
            "i": i, "id": t["trial_id"], "phoneme": t.get("phoneme"),
            "answer": a, "key": key, "result": mark,
            "validity": "VALID" if matched_ok else "INVALID_CONFOUNDED",
        })
    n = len(keys)
    rate = round(ok / n, 3) if n else 0.0
    bar = 0.8
    passed = bool(matched_ok and rate >= bar)
    return {
        "tag": p["tag"],
        "answers_ts": ans_raw.get("ts"),
        "matched_stimuli": matched_ok,
        "rows": rows,
        "score": {
            "ok": ok, "n": n, "unsure": unsure, "rate": rate, "bar": bar,
            "validity": "VALID" if matched_ok else "INVALID_CONFOUNDED",
            "PASS": passed,
        },
        "feeds": p["feeds"],
    }


def main() -> int:
    build = json.load(open(BUILD, encoding="utf-8")) if os.path.exists(BUILD) else {}
    packs = []
    for p in PACKS:
        if not os.path.exists(p["answers"]):
            packs.append({"tag": p["tag"], "error": "missing answers"})
            continue
        packs.append(score_pack(p, build))

    by = {p.get("tag"): p for p in packs}
    re_ok = by.get("c3_re", {}).get("score", {}).get("PASS", False)
    r120_ok = by.get("c3_120", {}).get("score", {}).get("PASS", False)

    # C1 identity @385 remains PASS 6/6 (answers_2)
    c1_385 = True
    prod_385 = bool(c1_385 and re_ok)
    prod_120 = bool(r120_ok)

    payload = {
        "gate": "G1-C C3 rebuilt packages — c3_re + c3_120 scoring",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "supersedes": (
            "production_ready_385 from old c3/ (HPS octave INVALID_CONFOUNDED)"
        ),
        "packages": packs,
        "production_gate": {
            "formula": "identity >= 0.8 AND valid_real_render_discrimination >= 0.8",
            "C1_identity_385": "PASS 6/6 (answers_2, unchanged)",
            "C3_c3_re": by.get("c3_re", {}).get("score"),
            "C3_c3_120": by.get("c3_120", {}).get("score"),
            "production_ready_385": prod_385,
            "production_ready_120": prod_120,
            "G1C_385_120_closed": bool(prod_385 and prod_120),
            "note": (
                "Only pyin-matched c3_re/c3_120 may feed production. "
                "Old c3/ 4/5 is a response fact, not realism evidence."
            ),
        },
        "PASS": bool(prod_385 and prod_120),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    for p in packs:
        s = p.get("score") or {}
        print(p.get("tag"), s.get("ok"), "/", s.get("n"),
              "rate", s.get("rate"), "PASS", s.get("PASS"),
              "matched", p.get("matched_stimuli"))
        for r in p.get("rows", []):
            print(" ", r["i"], r["phoneme"], r["result"],
                  "ans", r["answer"], "key", r["key"])
    print("production_ready_385", prod_385, "production_ready_120", prod_120)
    return 0 if payload["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
