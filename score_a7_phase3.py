# -*- coding: utf-8 -*-
"""score_a7_phase3: score the phase-3 listening answers (ruling CR-2026-10-26-003).

Usage:  python -X utf8 score_a7_phase3.py a7_phase3_answers.json

Reports (all pre-registered):
  - identification rate over the 24 main trials (acceptance floor 0.90)
  - abruptness reports (acceptance: none)
  - catch consistency (3 duplicate pairs — attention check)
  - the place x aspiration confusion matrix (phase-4 trigger diagnosis)
"""
from __future__ import annotations

import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
KEYS_DEFAULT = os.path.join(BASE, "a7_phase3", "keys.json")


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("answers")
    ap.add_argument("--tag", default="a7_phase3",
                    help="which batch (a7_phase3 = pre-A8, a7_phase3b = "
                         "place-shaped bursts)")
    a = ap.parse_args()
    answers_path = a.answers
    keys_path = os.path.join(BASE, a.tag, "keys.json")
    out_path = os.path.join(BASE, f"{a.tag}_out.json")
    assert os.path.exists(keys_path), keys_path
    if not answers_path or not os.path.exists(answers_path):
        raise SystemExit("usage: python -X utf8 score_a7_phase3.py "
                         "<a7_phase3_answers.json>")
    keys = json.load(open(keys_path, encoding="utf-8"))
    ans = json.load(open(answers_path, encoding="utf-8"))["trials"]
    rows = []
    for t in keys["trials"]:
        a = ans.get(str(t["trial"])) or ans.get(t["trial"]) or {}
        rows.append({"trial": t["trial"], "truth": t["truth"], "stop": t["stop"],
                     "f0": t["f0"], "catch": bool(t.get("catch")),
                     "answer": a.get("answer"), "abrupt": bool(a.get("abrupt")),
                     "correct": a.get("answer") == t["truth"]})
    main_rows = [r for r in rows if not r["catch"]]
    n = len(main_rows)
    n_ok = sum(1 for r in main_rows if r["correct"])
    abrupt = [r["trial"] for r in rows if r["abrupt"]]
    # catch consistency: same truth, same answer expected
    by_truth = {}
    for r in rows:
        if r["catch"]:
            by_truth.setdefault(r["truth"], []).append(r["answer"])
    for r in main_rows:
        if r["truth"] in by_truth:
            by_truth[r["truth"]].append(r["answer"])
    catch_consistent = {k: (len(set(v)) == 1) for k, v in by_truth.items()
                        if len(v) > 1}
    # confusion matrix: truth (stop) -> answers
    conf = {}
    for r in main_rows:
        conf.setdefault(r["truth"], {})
        conf[r["truth"]][r["answer"]] = conf[r["truth"]].get(r["answer"], 0) + 1
    rate = n_ok / max(n, 1)
    pass_id = rate >= keys["acceptance"]["identification_min"]
    pass_ab = len(abrupt) == 0
    verdict = ("PHASE3_PASS — stop identity carried, no abruptness reports"
               if (pass_id and pass_ab) else
               "PHASE3_FAIL — " + ", ".join(
                   ([f"identification {rate:.3f} < 0.90"] if not pass_id else [])
                   + ([f"abruptness reported on {len(abrupt)} trial(s)"]
                      if not pass_ab else []))
               + (" | phase-4 trigger: perceptual level-cap measurement"
                  if not pass_id and pass_ab else ""))
    out = {
        "stage": "A7 phase 3 — stop identification acceptance",
        "answers_file": os.path.basename(answers_path),
        "n_main": n, "n_correct": n_ok, "identification_rate": round(rate, 4),
        "acceptance_floor": keys["acceptance"]["identification_min"],
        "abrupt_trials": abrupt,
        "catch_consistency": catch_consistent,
        "confusion": conf,
        "rows": rows,
        "verdict": verdict,
    }
    json.dump(out, open(out_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"identification {n_ok}/{n} = {rate:.3f} (floor 0.90) "
          f"-> {'PASS' if pass_id else 'FAIL'}")
    print(f"abruptness reports: {len(abrupt)} {abrupt}")
    print(f"catch consistency: {catch_consistent}")
    print("confusion (truth -> answers):")
    for k in ("ba", "pa", "da", "ta", "ga", "ka"):
        if k in conf:
            print(f"  {k}: {conf[k]}")
    print("VERDICT:", verdict)
    print("evidence ->", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
