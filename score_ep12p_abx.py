# -*- coding: utf-8 -*-
"""score_ep12p_abx: score EP-12-P ABX answers against keys.

Run:  python -X utf8 score_ep12p_abx.py --answers path/to/answers.json
Out:  ep12p_abx_score_out.json

answers.json format:
  {"answers": {"abx_c3_re_p1_a": "A", "abx_c3_re_p1_i": "B", ...}}
Unanswered / "unsure" trials are excluded from the rate.
SOFT gate only — not production acceptance.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

KEYS = os.path.join(BASE, "rq_gt_pair", "ep12p_abx", "g1c_ep12p_abx_keys.json")
OUT = os.path.join(BASE, "ep12p_abx_score_out.json")
BAR = 0.70


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", required=True, help="JSON with answers map")
    args = ap.parse_args()
    keys = json.load(open(KEYS, encoding="utf-8"))
    ans_doc = json.load(open(args.answers, encoding="utf-8"))
    answers = ans_doc.get("answers") or ans_doc

    n_ok = n_scored = n_unsure = 0
    per = []
    for t in keys["trials"]:
        tid = t["trial_id"]
        got = answers.get(tid)
        if got in (None, "", "unsure"):
            n_unsure += 1
            per.append({"trial_id": tid, "got": got, "expected": t["expected"],
                        "scored": False})
            continue
        n_scored += 1
        ok = (str(got).upper() == str(t["expected"]).upper())
        n_ok += int(ok)
        per.append({"trial_id": tid, "got": got, "expected": t["expected"],
                    "scored": True, "ok": ok})

    rate = (n_ok / n_scored) if n_scored else None
    out = {
        "phase": "EP-12-P",
        "gate": "EP-12-P ABX score (SOFT)",
        "verdict": "EVIDENCE_SCORED" if n_scored else "NO_SCORED_TRIALS",
        "claim": "NOT production perception acceptance",
        "n_trials": keys["n_trials"],
        "n_scored": n_scored,
        "n_unsure_or_missing": n_unsure,
        "n_correct": n_ok,
        "rate_same_source": rate,
        "soft_bar": BAR,
        "meets_soft_bar": (rate is not None and rate >= BAR),
        "listener": ans_doc.get("listener", "unspecified"),
        "pre_registered": True,
        "n_limit_note": "single-listener unless panel declared (credibility audit)",
        "trials": per,
        "next": [
            "If soft bar met: keep as evidence; solidify only in EP-14 DR",
            "Add panel / more listeners before any hard claim",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(f"scored={n_scored}/{keys['n_trials']} correct={n_ok} rate={rate} "
          f"soft_bar={BAR} meets={out['meets_soft_bar']}")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
