# -*- coding: utf-8 -*-
"""rq_g1c_followup_score: score g1c_followup_answers.json against frozen keys."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
LISTEN = os.path.join(BASE, "listen_rq_compare")
KEYS = os.path.join(LISTEN, "g1c_followup_keys.json")
ANS = os.path.join(LISTEN, "g1c_followup_answers.json")
OUT = os.path.join(BASE, "rq_g1c_followup_out.json")


def main() -> int:
    keys = json.load(open(KEYS, encoding="utf-8"))["trials"]
    ans = json.load(open(ANS, encoding="utf-8"))["answers"]
    rows = []
    n_ok = 0
    by_f0 = {385: {"n": 0, "ok": 0}, 120: {"n": 0, "ok": 0}}
    unsure = 0
    swapped_pairs = []
    for i, t in enumerate(keys):
        a = ans[i]["answer"] if i < len(ans) else ""
        key = t["answer_key"]
        if a in ("", "unsure", None):
            mark, ok = "UNSURE", False
            unsure += 1
        else:
            ok = a == key
            mark = "CORRECT" if ok else "WRONG"
            if ok:
                n_ok += 1
        f0 = int(t["f0"])
        by_f0[f0]["n"] += 1
        if ok:
            by_f0[f0]["ok"] += 1
        rows.append({
            "i": i, "trial_id": t["trial_id"], "target": t["target"], "f0": f0,
            "answer": a, "key": key, "result": mark,
            "A": t["A"], "B": t["B"],
        })

    # detect systematic a/i inversion at 385
    # pure /a/ vs /i/ pair presentations at 385 (same file pair, both orders)
    ai385 = [r for r in rows if r["f0"] == 385 and r["target"] in ("/a/", "/i/")
             and {os.path.basename(r["A"]), os.path.basename(r["B"])}
             == {"pcf5_d0_a_f0385.wav", "pcf5_d0_i_f0385.wav"}]
    ai385_swap = len(ai385) >= 2 and all(r["result"] == "WRONG" for r in ai385)

    ai120 = [r for r in rows if r["f0"] == 120 and r["target"] in ("/a/", "/i/")]
    ai120_ok = sum(1 for r in ai120 if r["result"] == "CORRECT")

    n = len(keys)
    payload = {
        "gate": "G1-C follow-up vowel identity (which-is-target)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "answers_ts": json.load(open(ANS, encoding="utf-8")).get("ts"),
        "n_trials": n,
        "n_answers": len(ans),
        "rows": rows,
        "scores": {
            "overall": {"ok": n_ok, "n": n, "rate": round(n_ok / n, 3) if n else 0},
            "F0=385": {"ok": by_f0[385]["ok"], "n": by_f0[385]["n"],
                       "rate": round(by_f0[385]["ok"] / by_f0[385]["n"], 3) if by_f0[385]["n"] else 0},
            "F0=120": {"ok": by_f0[120]["ok"], "n": by_f0[120]["n"],
                       "rate": round(by_f0[120]["ok"] / by_f0[120]["n"], 3) if by_f0[120]["n"] else 0},
            "unsure_or_missing": unsure,
            "a_i_at_385": {"ok": sum(1 for r in ai385 if r['result']=='CORRECT'),
                           "n": len(ai385),
                           "systematic_inversion": ai385_swap},
            "a_i_at_120": {"ok": ai120_ok, "n": len(ai120)},
        },
        "reading": {
            "which_is_real_prior": "6/6 — naturalness gap obvious",
            "identity_385": "FAIL — /a/ vs /i/ systematically inverted (listener swapped labels)",
            "identity_120": "PARTIAL — /a/ vs /i/ and /a/ vs /u/ often correct; /u/ weak; 1 trial missing",
            "note": "385 clips are ~0.6 s; historical 385 ABX 6/6 used known-template ABX, not which-is-target",
        },
        "G1C_PRODUCTION_CLAIM": False,
        "production_ready": False,
        "component_valid": True,
        "invariant": "perceptual identity fail = realization quality, not Component FAIL",
        "D3-R2": "HOLD",
        "next": (
            "do not flip production_ready; "
            "if identity at 385 is required, run longer-stimulus / known-template ABX "
            "(historical protocol) rather than which-is-target on 0.6 s clips"
        ),
    }
    json.dump(payload, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    # refresh g1c_results.json summary
    results = {
        "schema": "g1c-results-v2",
        "filled_by": "human listener",
        "package": "listen_rq_compare",
        "main_g1c": {
            "which_is_real": "6/6",
            "vowel_identity_120": "0/3 UNSURE",
            "file": "rq_g1c_out.json",
        },
        "followup_identity": {
            "overall": payload["scores"]["overall"],
            "F0=385": payload["scores"]["F0=385"],
            "F0=120": payload["scores"]["F0=120"],
            "a_i_at_385_systematic_inversion": ai385_swap,
            "file": "rq_g1c_followup_out.json",
        },
        "summary": {
            "G1C_PRODUCTION_CLAIM": False,
            "production_ready_recommendation": "DO NOT FLIP",
            "component_valid": True,
        },
        "note": "G1-C judges realization quality only; IG-3 remains machine acceptance",
    }
    json.dump(results, open(os.path.join(LISTEN, "g1c_results.json"), "w", encoding="utf-8"),
              indent=1, ensure_ascii=False)

    print("overall", n_ok, "/", n, "385", by_f0[385], "120", by_f0[120],
          "ai385_invert", ai385_swap, "prod", False)
    return 1  # production claim not met


if __name__ == "__main__":
    raise SystemExit(main())
