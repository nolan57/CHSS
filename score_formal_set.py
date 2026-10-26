# -*- coding: utf-8 -*-
"""score_formal_set: score any set produced by build_stop_acceptance_formal.py
(A-asp / A-place / B1 / B2 / B1b / B2b / B3...), per the frozen thresholds.

Usage:  python -X utf8 score_formal_set.py <set_dir_name> <answers.json>
        e.g. ... B2b stop_acc_v02/B2b/B2b_answers.json

B3 is scored differently: intelligibility fill-in (exact / contains match) and
the 1-7 naturalness distribution; it is an L4 probe, not an identity gate.
"""
from __future__ import annotations

import json
import math
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(BASE, "stop_acc_v02")
FLOOR, CI_FLOOR = 0.70, 0.55
ATTENTION_MIN = 0.80


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(p, 4), round((c - half) / den, 4), round((c + half) / den, 4))


def main() -> int:
    if len(sys.argv) < 3:
        raise SystemExit("usage: score_formal_set.py <set> <answers.json>")
    set_name, ans_path = sys.argv[1], sys.argv[2]
    kdir = os.path.join(ROOT, set_name)
    keys = json.load(open(os.path.join(kdir, "keys.json"), encoding="utf-8"))
    raw = json.load(open(ans_path, encoding="utf-8"))
    ans_build = raw.get("build") if isinstance(raw, dict) else None
    ans = raw.get("trials", raw) if isinstance(raw, dict) else raw
    # BUILD-FINGERPRINT GUARD (2026-10-26): a rebuilt sheet is a DIFFERENT
    # instrument (different shuffle). Without this check, answers from one build
    # scored against another build's keys produced nonsense -- including answers
    # that were not even among the trial's options.
    if keys.get("build_id"):
        if not ans_build:
            raise SystemExit(
                "SCORING BLOCKED — the answers file carries no build id "
                f"(keys build {keys['build_id']}). Re-export from the current "
                "sheet, or re-score the matching build.")
        if ans_build != keys["build_id"]:
            raise SystemExit(
                "SCORING BLOCKED — BUILD MISMATCH: answers build "
                f"{ans_build} vs keys build {keys['build_id']}. The sheet was "
                "rebuilt after these answers were recorded; the trial order and "
                "option orders differ, so the answers cannot be mapped. "
                "Re-listen on the current sheet.")
    orders = keys["orders"]
    is_b3 = keys.get("kind") == "B3"

    if not is_b3:
        bad = [o for o in orders if o["options"] and o["truth"] not in o["options"]]
        if bad:
            raise SystemExit("SCORING BLOCKED — truth not in options: "
                             + json.dumps(bad[:3], ensure_ascii=False))

    rows = []
    for o in orders:
        a = ans.get(str(o["t"])) or ans.get(o["t"]) or {}
        rows.append({**o, "answer": a.get("answer"),
                     "naturalness": a.get("naturalness")})

    out = {"stage": f"formal-set scoring — {set_name}", "mode": keys.get("mode"),
           "build_id": keys.get("build_id"), "answers_build": ans_build,
           "per_cell_reps": keys.get("per_cell_reps"),
           "answers_file": os.path.basename(ans_path)}

    if is_b3:
        def norm(s):
            return (s or "").strip().lower().replace("1", "")
        hits_exact = [r for r in rows if norm(r["answer"]) == norm(r["truth"])]
        hits_contains = [r for r in rows
                         if norm(r["truth"]) in norm(r["answer"])]
        nat = [r["naturalness"] for r in rows
               if isinstance(r["naturalness"], (int, float))]
        out.update({
            "role": "L4 naturalness probe (NOT a stop-identity gate)",
            "n": len(rows),
            "intelligibility_exact": len(hits_exact),
            "intelligibility_contains": len(hits_contains),
            "naturalness_mean": round(sum(nat) / len(nat), 3) if nat else None,
            "naturalness_scores": nat,
            "rows": rows,
            "verdict": "L4_REPORTED",
        })
        print(f"[{set_name}] intelligibility exact {len(hits_exact)}/{len(rows)}, "
              f"contains {len(hits_contains)}/{len(rows)}; "
              f"naturalness mean {out['naturalness_mean']} (n={len(nat)})")
        json.dump(out, open(os.path.join(ROOT, f"{set_name}_score_out.json"),
                            "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("evidence ->", os.path.join(ROOT, f"{set_name}_score_out.json"))
        return 0

    n = len(rows)
    k = sum(1 for r in rows if r["answer"] == r["truth"])
    rate = wilson(k, n)
    by_task, by_cell = {}, {}
    for r in rows:
        by_task.setdefault(r["task"], []).append(r)
        by_cell.setdefault(f"{r['task']}|{r['truth']}", []).append(r)
    conf = {}
    for r in rows:
        conf.setdefault(r["truth"], {})
        conf[r["truth"]][r["answer"]] = conf[r["truth"]].get(r["answer"], 0) + 1
    pos = {}
    for r in rows:
        if r["answer"] in r["options"]:
            i = r["options"].index(r["answer"])
            pos[i] = pos.get(i, 0) + 1

    task_stats = {t: {"n": len(v),
                      "correct": sum(1 for x in v if x["answer"] == x["truth"]),
                      "wilson95": list(wilson(sum(1 for x in v
                                                 if x["answer"] == x["truth"]),
                                             len(v)))}
                  for t, v in by_task.items()}
    cell_stats = {c: {"n": len(v),
                      "correct": sum(1 for x in v if x["answer"] == x["truth"])}
                  for c, v in by_cell.items()}
    ok = rate[0] >= FLOOR and rate[1] >= CI_FLOOR
    out.update({
        "role": "main acceptance (L3)" if set_name.upper().startswith(("B1", "B2"))
                else "diagnostic (L2)",
        "n": n, "correct": k, "accuracy": rate[0],
        "wilson95": [rate[1], rate[2]],
        "by_task": task_stats, "by_cell": cell_stats,
        "option_position_counts": pos,
        "confusion": conf,
        "floors": {"accuracy": FLOOR, "ci_lower": CI_FLOOR},
        "verdict": ("L3_PASS" if ok else "L3_FAIL")
        if set_name.upper().startswith(("B1", "B2")) else "L2_DIAGNOSTIC",
        "rows": rows,
    })
    json.dump(out, open(os.path.join(ROOT, f"{set_name}_score_out.json"),
                        "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[{set_name}] accuracy {k}/{n} = {rate[0]:.3f} "
          f"CI95 [{rate[1]:.3f}, {rate[2]:.3f}]  verdict {out['verdict']}")
    for t, st in task_stats.items():
        print(f"   {t:18} {st['correct']}/{st['n']} "
              f"[{st['wilson95'][1]:.3f},{st['wilson95'][2]:.3f}]")
    print("   cells:", {c: f"{v['correct']}/{v['n']}"
                        for c, v in sorted(cell_stats.items())})
    print("   option positions:", pos)
    for t in sorted(conf):
        print(f"   {t}: {conf[t]}")
    print("evidence ->", os.path.join(ROOT, f"{set_name}_score_out.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
