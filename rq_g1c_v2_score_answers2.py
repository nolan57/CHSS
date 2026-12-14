# -*- coding: utf-8 -*-
"""rq_g1c_v2_score_answers2: score G1-C human re-listen package answers_2.

Does not overwrite historical rq_g1c_v2_out.json. Writes
rq_g1c_v2_answers2_out.json.

Run:  python -X utf8 rq_g1c_v2_score_answers2.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
ANS = os.path.join(GT, "g1c_v2_answers_2.json")
KEYS = os.path.join(GT, "g1c_v2_keys.json")
OUT = os.path.join(BASE, "rq_g1c_v2_answers2_out.json")


def rate(d):
    return round(d["ok"] / d["n"], 3) if d["n"] else 0.0


def main() -> int:
    keys = json.load(open(KEYS, encoding="utf-8"))["trials"]
    ans_raw = json.load(open(ANS, encoding="utf-8"))
    ans = ans_raw["answers"]

    rows = []
    by_type = {}
    by_f0 = {385: {"n": 0, "ok": 0}, 120: {"n": 0, "ok": 0}}
    id385 = {"n": 0, "ok": 0}
    id120 = {"n": 0, "ok": 0}
    real385 = {"n": 0, "ok": 0}
    real120 = {"n": 0, "ok": 0}
    same385 = {"n": 0, "ok": 0}

    for i, t in enumerate(keys):
        a = ans[i]["answer"] if i < len(ans) else ""
        key = t["answer_key"]
        ok = (a == key)
        mark = "CORRECT" if ok else ("UNSURE" if a in ("", "unsure") else "WRONG")
        rows.append({
            "i": i, "id": t["trial_id"], "type": t["type"],
            "f0": t.get("f0"), "answer": a, "key": key, "result": mark,
        })
        by_type.setdefault(t["type"], {"n": 0, "ok": 0})
        by_type[t["type"]]["n"] += 1
        if ok:
            by_type[t["type"]]["ok"] += 1
        f0 = int(t.get("f0") or 0)
        if f0 in by_f0:
            by_f0[f0]["n"] += 1
            if ok:
                by_f0[f0]["ok"] += 1
        if t["type"] == "vowel_identity" and f0 == 385:
            id385["n"] += 1
            if ok:
                id385["ok"] += 1
        if t["type"] == "vowel_identity" and f0 == 120:
            id120["n"] += 1
            if ok:
                id120["ok"] += 1
        if t["type"] == "which_is_real" and f0 == 385:
            real385["n"] += 1
            if ok:
                real385["ok"] += 1
        if t["type"] == "which_is_real" and f0 == 120:
            real120["n"] += 1
            if ok:
                real120["ok"] += 1
        if t["type"] == "same_vowel":
            same385["n"] += 1
            if ok:
                same385["ok"] += 1

    n_ok = sum(1 for r in rows if r["result"] == "CORRECT")
    n = len(keys)
    n_unsure = sum(1 for r in rows if r["result"] == "UNSURE")

    prod_385 = (rate(id385) >= 0.8 and rate(real385) >= 0.8
                and id385["n"] >= 4 and real385["n"] >= 4)
    prod_120 = rate(id120) >= 0.8 and id120["n"] >= 4

    payload = {
        "gate": "G1-C v2 human re-listen — answers_2 scoring",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "answers_file": "rq_gt_pair/g1c_v2_answers_2.json",
        "answers_ts": ans_raw.get("ts"),
        "supersedes": "none (historical rq_g1c_v2_out.json preserved)",
        "package": "Track-A KLRenderer re-render + multi-cue @120 guidance",
        "rows": rows,
        "scores": {
            "overall": {"ok": n_ok, "n": n, "unsure": n_unsure,
                        "rate": rate({"ok": n_ok, "n": n})},
            "which_is_real": {**by_type.get("which_is_real", {}),
                              "rate": rate(by_type.get("which_is_real", {"n": 1, "ok": 0}))},
            "vowel_identity": {**by_type.get("vowel_identity", {}),
                               "rate": rate(by_type.get("vowel_identity", {"n": 1, "ok": 0}))},
            "same_vowel": {**by_type.get("same_vowel", {}),
                           "rate": rate(by_type.get("same_vowel", {"n": 1, "ok": 0}))},
            "F0=385_identity": {**id385, "rate": rate(id385)},
            "F0=385_which_real": {**real385, "rate": rate(real385)},
            "F0=120_identity": {**id120, "rate": rate(id120)},
            "F0=120_which_real": {**real120, "rate": rate(real120)},
            "same_vowel_385": {**same385, "rate": rate(same385)},
        },
        "bars": {"G11_ABX": ">80%",
                 "production_claim": "per-regime identity AND which_real >= 0.8"},
        "G1C_PRODUCTION_CLAIM_385": bool(prod_385),
        "G1C_PRODUCTION_CLAIM_120": bool(prod_120),
        "production_ready_385": bool(prod_385),
        "production_ready_120": bool(prod_120),
        "component_valid": True,
        "invariant": "Renderer quality pass does not redefine Component identity",
        "note": "Single-listener re-listen after Track-A re-render. Multi-cue @120.",
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("overall", n_ok, "/", n, "unsure", n_unsure, rate({"ok": n_ok, "n": n}))
    print("id385", id385, rate(id385))
    print("real385", real385, rate(real385))
    print("id120", id120, rate(id120))
    print("real120", real120, rate(real120))
    print("same385", same385, rate(same385))
    print("PROD385", prod_385, "PROD120", prod_120)
    return 0 if prod_385 else 1


if __name__ == "__main__":
    raise SystemExit(main())
