# -*- coding: utf-8 -*-
"""score_b1b: score the B1b re-run (randomised options + practice).

Usage:
  python -X utf8 score_b1b.py <B1b_answers.json>
  python -X utf8 score_b1b.py <answers.json> --keys stop_acc_v02/B1p55/keys.json \
      --out stop_acc_v02/B1p55_score_out.json

Reports accuracy with Wilson 95 % CI, the confusion matrix, and — critically
for this re-run — the OPTION-POSITION distribution, so a position strategy can
be ruled in or out directly. Verdict uses the protocol's L3 floor
(accuracy >= 0.70 with CI lower bound >= 0.55).

Multi-session note (2026-10-30): the B1b stimuli are byte-identical across all
sessions (built 2026-10-26 21:30, never re-rendered), so per-session evidence
files are scored separately (score_b1b_s{1,2,3}_out.json) and pooled by
score_b1b_pool.py. Do not overwrite one shared evidence file per session.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
KEYS = os.path.join(BASE, "stop_acc_v02", "B1b", "keys.json")
OUT = os.path.join(BASE, "stop_acc_v02", "B1b_score_out.json")
FLOOR, CI_FLOOR = 0.70, 0.55


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(p, 4), round((c - half) / den, 4), round((c + half) / den, 4))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("answers")
    ap.add_argument("--keys", default=KEYS)
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()
    keys = json.load(open(args.keys, encoding="utf-8"))
    ans = json.load(open(args.answers, encoding="utf-8"))
    ans = ans.get("trials", ans)
    rows, pos = [], {0: 0, 1: 0}
    for it in keys["orders"]:
        a = ans.get(str(it["t"])) or ans.get(it["t"]) or {}
        v = a.get("answer")
        idx = it["options"].index(v) if v in it["options"] else None
        if idx in pos:
            pos[idx] += 1
        rows.append({**it, "answer": v, "correct": v == it["truth"]})
    n = len(rows)
    k = sum(1 for r in rows if r["correct"])
    rate = wilson(k, n)
    conf = {}
    for r in rows:
        conf.setdefault(r["truth"], {})
        conf[r["truth"]][r["answer"]] = conf[r["truth"]].get(r["answer"], 0) + 1
    ok = rate[0] >= FLOOR and rate[1] >= CI_FLOOR
    out = {
        "stage": "B1b re-run (aspiration 2AFC, randomised options, practice)",
        "answers_file": os.path.basename(args.answers),
        "n": n, "correct": k, "accuracy": rate[0],
        "wilson95": [rate[1], rate[2]],
        "option_position_counts": pos,
        "confusion": conf,
        "floors": {"accuracy": FLOOR, "ci_lower": CI_FLOOR},
        "verdict": "L3_PASS" if ok else "L3_FAIL",
        "rows": rows,
    }
    json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{os.path.basename(args.answers)}: accuracy {k}/{n} = {rate[0]:.3f} "
          f"CI95 [{rate[1]:.3f}, {rate[2]:.3f}]")
    print("option-position counts:", pos)
    for t in sorted(conf):
        print(f"  {t}: {conf[t]}")
    print("VERDICT:", out["verdict"])
    print("evidence ->", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
