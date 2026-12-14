# -*- coding: utf-8 -*-
"""g1c_c3_confusion: per-vowel confusion matrix + error directions from C3 answers.

Diagnostic only — does not change production bars.
Writes g1c_c3_confusion_out.json

Run:  python -X utf8 g1c_c3_confusion.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
OUT = os.path.join(BASE, "g1c_c3_confusion_out.json")

PACKS = [
    {
        "tag": "c3_re",
        "f0_regime": "natural_high_234_412",
        "keys": os.path.join(GT, "c3_re", "g1c_c3_re_keys.json"),
        "answers": os.path.join(GT, "g1c_c3_re_answers.json"),
    },
    {
        "tag": "c3_120",
        "f0_regime": "matched_120",
        "keys": os.path.join(GT, "c3_120", "g1c_c3_120_keys.json"),
        "answers": os.path.join(GT, "g1c_c3_120_answers.json"),
    },
]


def analyze_pack(p):
    keys = json.load(open(p["keys"], encoding="utf-8"))["trials"]
    ans = json.load(open(p["answers"], encoding="utf-8"))["answers"]
    rows = []
    # confusion: for each trial, what did the listener pick as "real"?
    # If they picked the render file -> render→real (false alarm)
    # If they picked the real file -> real hit
    for i, t in enumerate(keys):
        a = ans[i]["answer"] if i < len(ans) else ""
        # which file was chosen
        chosen = t["A"] if a == "A" else (t["B"] if a == "B" else None)
        truth_real = t["A"] if str(t["A"]).startswith("real") else t["B"]
        truth_render = t["B"] if str(t["A"]).startswith("real") else t["A"]
        if chosen is None:
            outcome = "UNSURE"
            error_dir = None
        elif chosen == truth_real:
            outcome = "HIT_REAL"
            error_dir = None
        elif chosen == truth_render:
            # they said render is real
            outcome = "RENDER_CALLED_REAL"
            error_dir = "render→real"
        else:
            outcome = "OTHER"
            error_dir = None
        rows.append({
            "i": i, "phoneme": t.get("phoneme"),
            "answer": a, "chosen": chosen,
            "truth_real": truth_real, "truth_render": truth_render,
            "outcome": outcome, "error_direction": error_dir,
        })

    n = len(rows)
    hit = sum(1 for r in rows if r["outcome"] == "HIT_REAL")
    r2r = sum(1 for r in rows if r["error_direction"] == "render→real")
    unsure = sum(1 for r in rows if r["outcome"] == "UNSURE")

    by_v = {}
    for r in rows:
        v = r["phoneme"]
        by_v.setdefault(v, {"hit": 0, "render→real": 0, "unsure": 0, "n": 0})
        by_v[v]["n"] += 1
        if r["outcome"] == "HIT_REAL":
            by_v[v]["hit"] += 1
        elif r["error_direction"] == "render→real":
            by_v[v]["render→real"] += 1
        elif r["outcome"] == "UNSURE":
            by_v[v]["unsure"] += 1

    return {
        "tag": p["tag"],
        "f0_regime": p["f0_regime"],
        "rows": rows,
        "summary": {
            "n": n, "hit_real": hit,
            "render_called_real": r2r,
            "unsure": unsure,
            "hit_rate": round(hit / n, 3) if n else 0.0,
        },
        "confusion_by_vowel": by_v,
        "note": (
            "render→real means listener selected the render as the real "
            "recording (false alarm on realism)."
        ),
    }


def main() -> int:
    packs = [analyze_pack(p) for p in PACKS]
    payload = {
        "gate": "G1-C C3 confusion matrix / error directions (diagnostic)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "production_bars_unchanged": True,
        "packs": packs,
        "comparison": {
            "c3_120_hit_rate": packs[1]["summary"]["hit_rate"],
            "c3_re_hit_rate": packs[0]["summary"]["hit_rate"],
            "delta_re_minus_120": round(
                packs[0]["summary"]["hit_rate"] - packs[1]["summary"]["hit_rate"], 3),
        },
        "PASS": True,
        "note": "Diagnostic only. Does not alter G1-C freeze (0.4 FAIL / 0.8 PASS).",
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    for p in packs:
        print("===", p["tag"], p["f0_regime"], p["summary"])
        for v, c in p["confusion_by_vowel"].items():
            print(" ", v, c)
        for r in p["rows"]:
            print("  row", r["phoneme"], r["outcome"], r["error_direction"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
