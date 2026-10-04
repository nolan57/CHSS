# -*- coding: utf-8 -*-
"""rq_g1c_c3new_score: score C3_new articulation / phoneme-agreement.

Bar 0.8 UNCHANGED. semantic_label = ARTICULATION_IDENTITY.
Does not re-grade historical which-real (REALISM_TASK).

Run:  python -X utf8 rq_g1c_c3new_score.py [--suffix _p1]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suffix", default="",
                    help="package/sheet suffix, e.g. _p1 (re-run on "
                    "production-aspiration stimuli)")
    args = ap.parse_args()
    sfx = args.suffix
    C3NEW = os.path.join(BASE, "rq_gt_pair", f"c3new{sfx}")
    KEYS = os.path.join(C3NEW, f"g1c_c3new{sfx}_keys.json")
    ANS = os.path.join(C3NEW, f"g1c_c3new{sfx}_answers.json")
    OUT = os.path.join(BASE, f"rq_g1c_c3new_score{sfx}_out.json")


def main() -> int:
    keys = json.load(open(KEYS, encoding="utf-8"))
    if not os.path.exists(ANS):
        print("no answers yet", ANS)
        return 1
    ans = json.load(open(ANS, encoding="utf-8"))
    rows = []
    ok = 0
    unsure = 0
    by_src = {}
    for t in keys["trials"]:
        i = t["trial_index"] if "trial_index" in t else None
        # keys trials have no index field in builder — use order
    # map answers by trial_index
    amap = {}
    for a in ans.get("answers", []):
        amap[a.get("trial_index")] = a.get("answer")
    for idx, t in enumerate(keys["trials"]):
        got = amap.get(idx)
        key = t["answer_key"]
        if got in (None, "", "unsure"):
            res = "UNSURE"
            unsure += 1
        elif got == key:
            res = "CORRECT"
            ok += 1
        else:
            res = "WRONG"
        rows.append({
            "i": idx, "trial_id": t["trial_id"], "phoneme": t["phoneme"],
            "source": t.get("source"), "answer": got, "key": key, "result": res,
        })
        src = t.get("source", "all")
        by_src.setdefault(src, {"ok": 0, "n": 0})
        by_src[src]["n"] += 1
        if res == "CORRECT":
            by_src[src]["ok"] += 1

    n = len(rows)
    rate = ok / n if n else 0.0
    bar = float(keys.get("bar", 0.8))
    payload = {
        "gate": "G1-C C3_new articulation / phoneme-agreement",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "semantic_label": keys.get("semantic_label", "ARTICULATION_IDENTITY"),
        "bar": bar,
        "bar_unchanged": True,
        "rows": rows,
        "score": {"ok": ok, "n": n, "unsure": unsure, "rate": rate,
                  "PASS": bool(n > 0 and rate >= bar)},
        "by_source": {
            k: {"ok": v["ok"], "n": v["n"], "rate": v["ok"] / max(1, v["n"])}
            for k, v in by_src.items()
        },
        "perceptual_power": {
            "listeners": 1,
            "listener": "principal",
            "pre_registered": True,
            "status": "SINGLE_LISTENER_PRE_REGISTERED",
            "claim_bound": (
                "directional result; add listeners before any production claim"
            ),
        },
        "historical_which_real": "REALISM_TASK — not re-graded here",
        "PASS": bool(n > 0 and rate >= bar),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("C3_new", payload["score"], "by_src", payload["by_source"])
    return 0 if payload["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
