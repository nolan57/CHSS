# -*- coding: utf-8 -*-
"""score_burst_level_sweep: read the burst level-cap sweep.

Usage:  python -X utf8 score_burst_level_sweep.py <LVL_answers.json>

Pre-registered reading (build_burst_level_sweep.py docstring):
  - per-offset 3AFC accuracy with Wilson 95 % CI (chance 1/3)
  - the level cap = the LOWEST offset whose CI LOWER bound exceeds 1/3
  - if no offset qualifies -> the cue is not a level problem; the next
    hypothesis is the burst spectral mapping (protocol §5)
"""
from __future__ import annotations

import json
import math
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
KEYS = os.path.join(BASE, "stop_acc_v02", "LVL", "keys.json")
OUT = os.path.join(BASE, "stop_acc_v02", "LVL_score_out.json")
CHANCE = 1.0 / 3.0


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(p, 4), round((c - half) / den, 4), round((c + half) / den, 4))


def main() -> int:
    if len(sys.argv) < 2:
        raise SystemExit("usage: score_burst_level_sweep.py <answers.json>")
    keys = json.load(open(KEYS, encoding="utf-8"))
    ans = json.load(open(sys.argv[1], encoding="utf-8"))
    ans = ans.get("trials", ans)
    rows = []
    for it in keys["orders"]:
        a = ans.get(str(it["t"])) or ans.get(it["t"]) or {}
        rows.append({**it, "answer": a.get("answer"),
                     "correct": a.get("answer") == it["truth"]})
    by_level = {}
    for r in rows:
        by_level.setdefault(r["level_db"], []).append(r)
    stats = {}
    for lvl in sorted(by_level):
        sub = by_level[lvl]
        k = sum(1 for r in sub if r["correct"])
        p, lo, hi = wilson(k, len(sub))
        stats[lvl] = {"n": len(sub), "correct": k, "accuracy": p,
                      "wilson95": [lo, hi],
                      "above_chance": bool(lo > CHANCE)}
    cap = next((lvl for lvl in sorted(stats) if stats[lvl]["above_chance"]),
               None)
    out = {
        "stage": "burst level-cap sweep (v0.2 §5 diagnostic)",
        "answers_file": os.path.basename(sys.argv[1]),
        "chance": round(CHANCE, 4),
        "per_level": stats,
        "level_cap_db": cap,
        "verdict": (f"LEVEL_CAP_FOUND at {cap:+d} dB — the place cue becomes "
                    f"discriminable from this offset upward; set the "
                    f"production burst level accordingly and re-run B2"
                    if cap is not None else
                    "NO_LEVEL_CAP — raising the burst does not make place "
                    "discriminable, so the deficit is NOT level: next "
                    "hypothesis = burst spectral mapping / temporal resolution "
                    "(protocol §5 're-examine the stimulus design')"),
        "rows": rows,
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{'offset':>8} {'correct':>9} {'acc':>6} {'CI95':>16} above_chance")
    for lvl, st in stats.items():
        print(f"{lvl:>+7}d {st['correct']:>4}/{st['n']:<4} {st['accuracy']:>6.3f} "
              f"[{st['wilson95'][0]:.3f},{st['wilson95'][1]:.3f}]   "
              f"{st['above_chance']}")
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
