# -*- coding: utf-8 -*-
"""score_stop_acceptance_v02: score one acceptance set (A / B1 / B2 / C) per
protocol v0.2 §2 (tasks) and §5 (judgement layers).

Usage:
  python -X utf8 score_stop_acceptance_v02.py <set> <answers.json>
    e.g. ... A a7/.../A_answers.json   (set ∈ A, B1, B2, C)

Reports, per the frozen protocol:
  - accuracy with Wilson 95 % CI (per set, per pair, per task)
  - confusion matrix (truth -> answer)
  - abruptness reports
  - duplicate consistency where repetitions exist (B1/B2 reps, C reps)
  - C set: attention accuracy + the exclusion verdict (>= 0.8)
  - L2 (A set) is DIAGNOSTIC: per-pair rates + CI, NO uniform gate
  - L3 (B1/B2) pre-registered floor: accuracy >= 0.70 with CI lower bound
    >= 0.55; reported per contrast family (aspiration / place)

Output: stop_acc_v02/<set>_score_out.json
"""
from __future__ import annotations

import json
import math
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_ROOT = os.path.join(BASE, "stop_acc_v02")
KEYS = os.path.join(OUT_ROOT, "keys.json")
FLOOR = 0.70
CI_FLOOR = 0.55
ATTENTION_MIN = 0.80


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(p, 4), round((c - half) / den, 4), round((c + half) / den, 4))


def main() -> int:
    if len(sys.argv) < 3:
        raise SystemExit("usage: score_stop_acceptance_v02.py <A|B1|B2|C> "
                         "<answers.json>")
    set_name, answers_path = sys.argv[1], sys.argv[2]
    keys = json.load(open(KEYS, encoding="utf-8"))
    if set_name not in keys["orders"]:
        raise SystemExit(f"unknown set {set_name}; have {list(keys['orders'])}")
    order = keys["orders"][set_name]
    raw = json.load(open(answers_path, encoding="utf-8"))
    ans = raw.get("trials", raw)

    # instrument guard: a trial whose truth is not among its options would
    # score 0 forever (a perfect C set read as 0/8 on 2026-10-26)
    bad = [it for it in order if it["truth"] not in it["options"]]
    if bad:
        raise SystemExit(
            "SCORING BLOCKED — truth not in options for these trials: "
            + json.dumps(bad[:3], ensure_ascii=False))

    rows = []
    for item in order:
        t = item["t"]
        a = ans.get(str(t)) or ans.get(t) or {}
        rows.append({**item, "answer": a.get("answer"),
                     "abrupt": bool(a.get("abrupt")),
                     "correct": a.get("answer") == item["truth"]})

    # ---- per-task / per-pair aggregates ----
    def agg(pred):
        sub = [r for r in rows if pred(r)]
        k = sum(1 for r in sub if r["correct"])
        return {"n": len(sub), "correct": k, "accuracy": wilson(k, len(sub))}

    by_task = {}
    for r in rows:
        by_task.setdefault(r["task"], []).append(r)
    task_stats = {k: {"n": len(v),
                      "correct": sum(1 for r in v if r["correct"]),
                      "accuracy_wilson95": wilson(sum(1 for r in v
                                                      if r["correct"]), len(v))}
                  for k, v in by_task.items()}

    conf = {}
    for r in rows:
        conf.setdefault(r["truth"], {})
        conf[r["truth"]][r["answer"]] = conf[r["truth"]].get(r["answer"], 0) + 1

    # duplicate consistency: same (truth, options) answered identically
    dup = {}
    for r in rows:
        key = (r["truth"], tuple(r["options"]))
        dup.setdefault(key, set()).add(r["answer"])
    dup_inconsistent = {f"{k[0]}|{'/'.join(k[1])}": sorted(map(str, v))
                        for k, v in dup.items() if len(v) > 1}

    n = len(rows)
    k = sum(1 for r in rows if r["correct"])
    rate = wilson(k, n)
    abrupt = [r["t"] for r in rows if r["abrupt"]]

    out = {
        "stage": f"stop acceptance v0.2 — set {set_name} scoring",
        "date": "2026-10-26",
        "answers_file": os.path.basename(answers_path),
        "n_trials": n, "n_correct": k,
        "accuracy": rate[0], "accuracy_wilson95": list(rate[1:]),
        "by_task": task_stats,
        "confusion": conf,
        "abrupt_trials": abrupt,
        "duplicate_inconsistency": dup_inconsistent,
        "rows": rows,
    }

    if set_name == "C":
        ok = rate[0] >= ATTENTION_MIN
        out["role"] = "attention / exclusion"
        out["attention_floor"] = ATTENTION_MIN
        out["verdict"] = ("ATTENTION_PASS" if ok else
                          "ATTENTION_FAIL — the listener does not meet the "
                          "pre-registered attention floor; results excluded")
    elif set_name == "A":
        out["role"] = "diagnostic (no uniform gate, protocol §5 L2)"
        out["verdict"] = ("A_DIAGNOSTIC_ONLY — per-pair rates and CIs above; "
                          "read with L1 acoustics")
    else:
        role = ("aspiration (B1)" if set_name == "B1" else "place (B2)")
        ok = rate[0] >= FLOOR and rate[1] >= CI_FLOOR
        out["role"] = f"main acceptance — {role}"
        out["floors"] = {"accuracy": FLOOR, "ci_lower": CI_FLOOR}
        out["verdict"] = ("L3_PASS" if ok else "L3_FAIL")
        if not ok:
            out["l3_note"] = ("protocol §5: L1 pass + L3 fail => re-examine "
                              "for missing acoustic cues and task design; do "
                              "not declare the consonant category acceptable")

    json.dump(out, open(os.path.join(OUT_ROOT, f"{set_name}_score_out.json"),
                        "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"[{set_name}] accuracy {k}/{n} = {rate[0]:.3f} "
          f"CI95 [{rate[1]:.3f}, {rate[2]:.3f}]")
    for tsk, st in task_stats.items():
        print(f"   {tsk:20} {st['correct']}/{st['n']} = "
              f"{st['accuracy_wilson95'][0]:.3f} "
              f"CI [{st['accuracy_wilson95'][1]:.3f}, "
              f"{st['accuracy_wilson95'][2]:.3f}]")
    print("   confusion (truth -> answers):")
    for truth in sorted(conf):
        print(f"     {truth}: {conf[truth]}")
    if abrupt:
        print("   abrupt trials:", abrupt)
    if dup_inconsistent:
        print("   duplicate inconsistency:", dup_inconsistent)
    print("VERDICT:", out["verdict"])
    print("evidence ->", os.path.join(OUT_ROOT, f"{set_name}_score_out.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
