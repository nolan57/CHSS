# -*- coding: utf-8 -*-
"""rq_g1c_f0_strat_score: score F0-stratified diagnostic by band.

Diagnostic only — production bars unchanged.
Writes rq_g1c_f0_strat_score_out.json

Run:  python -X utf8 rq_g1c_f0_strat_score.py
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
C3 = os.path.join(BASE, "rq_gt_pair", "c3_f0strat")
ANS = os.path.join(C3, "g1c_f0strat_answers.json")
KEYS = os.path.join(C3, "g1c_f0strat_keys.json")
OUT = os.path.join(BASE, "rq_g1c_f0_strat_score_out.json")


def main() -> int:
    if not os.path.exists(ANS):
        print("MISSING", ANS)
        return 2
    keys = json.load(open(KEYS, encoding="utf-8"))["trials"]
    ans_raw = json.load(open(ANS, encoding="utf-8"))
    ans = ans_raw["answers"]

    rows = []
    by_f0 = {}
    by_band = {}
    for i, t in enumerate(keys):
        a = ans[i]["answer"] if i < len(ans) else ""
        key = t["answer_key"]
        correct = (a == key)
        mark = "CORRECT" if correct else ("UNSURE" if a in ("", "unsure") else "WRONG")
        f0 = t.get("f0")
        band = t.get("band")
        rows.append({
            "i": i, "id": t["trial_id"], "f0": f0, "band": band,
            "phoneme": t.get("phoneme"), "answer": a, "key": key, "result": mark,
        })
        by_f0.setdefault(f0, {"n": 0, "ok": 0})
        by_f0[f0]["n"] += 1
        if correct:
            by_f0[f0]["ok"] += 1
        by_band.setdefault(band, {"n": 0, "ok": 0, "f0s": []})
        by_band[band]["n"] += 1
        by_band[band]["f0s"].append(f0)
        if correct:
            by_band[band]["ok"] += 1

    def rate(d):
        return round(d["ok"] / d["n"], 3) if d.get("n") else 0.0

    f0_curve = [
        {"f0": f0, "ok": d["ok"], "n": d["n"], "rate": rate(d)}
        for f0, d in sorted(by_f0.items(), key=lambda x: (x[0] is None, x[0]))
    ]
    band_curve = [
        {"band": b, "ok": d["ok"], "n": d["n"], "rate": rate(d)}
        for b, d in by_band.items()
    ]

    # monotonic drop check (hit rate vs F0, Spearman-like rank)
    rates = [r["rate"] for r in f0_curve if r["f0"] is not None]
    f0s = [r["f0"] for r in f0_curve if r["f0"] is not None]
    monotonic_drop = all(rates[i] >= rates[i + 1] - 1e-9 for i in range(len(rates) - 1)) \
        if len(rates) >= 2 else None

    payload = {
        "gate": "G1-C F0-stratified realism diagnostic (score)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "production_bars_unchanged": True,
        "answers_ts": ans_raw.get("ts"),
        "rows": rows,
        "curve_by_f0": f0_curve,
        "curve_by_band": band_curve,
        "monotonic_drop_with_f0": monotonic_drop,
        "known_anchors": {
            "c3_120_matched": 0.8,
            "c3_re_natural_234_412": 0.4,
        },
        "note": (
            "Diagnostic only. G1-C freeze remains: @120 PASS 0.8 / "
            "natural high-F0 FAIL 0.4 / overall OPEN."
        ),
        "PASS": True,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("by F0:")
    for r in f0_curve:
        print(" ", r)
    print("by band:")
    for r in band_curve:
        print(" ", r)
    print("monotonic_drop", monotonic_drop)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
