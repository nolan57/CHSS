#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Scorer for the HEAD-vs-frozen plosive deployment A/B adjudication (ABdeploy).

Validates the answer export against the keys (build fingerprints both arms),
enforces the listener-metadata gate (listener_id + exported_at REQUIRED — the
registered B1b metadata-gap lesson), decodes the blind 甲/乙 arm map, and tallies
per-token arm preference + 无法分辨 rate + the overall preference.

This is a DEPLOYMENT-ADJUDICATION tally, not an L3 acceptance gate: no threshold,
no pass/fail. Run:
  python -X utf8 score_stop_adjudication_ab.py --answers stop_acc_v02/ABdeploy/ABdeploy_answers.json --out stop_acc_v02/ABdeploy_score_out.json
"""
import argparse
import hashlib
import json
import os
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
SET = "ABdeploy"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--set", default=SET,
                    help=f"junction set name (default {SET}; use ABtongue for the alveolar re-check)")
    args = ap.parse_args()
    set_name = args.set

    root = os.path.join(BASE, "stop_acc_v02")
    keys = json.load(open(os.path.join(root, set_name, "keys.json"), encoding="utf-8"))
    ans = json.load(open(args.answers, encoding="utf-8"))

    # ---- fingerprint + metadata gates --------------------------------------
    # Schema note (erratum 2026-10-31): the first sheet build (3a1603a3ec6c)
    # emitted ex() without `var o={}`, so `o` resolved to the <pre id='o'>
    # element (named element access) and overall/listener_id/exported_at were
    # exported NESTED under trials alongside the numeric trial keys. The scorer
    # decodes BOTH schemas: meta at top level (intended) or nested in trials
    # (observed); trials = numeric keys only.
    trials_raw = ans.get("trials") or {}
    nested = trials_raw if isinstance(trials_raw, dict) else {}

    def meta(field):
        v = ans.get(field)
        if v is None:
            v = nested.get(field)
        return v

    listener_id = meta("listener_id")
    exported_at = meta("exported_at")
    overall = meta("overall")
    trials = {k: v for k, v in trials_raw.items() if str(k).isdigit()}

    errors = []
    if ans.get("build") != keys["build_id"]:
        errors.append(f"build mismatch: answers {ans.get('build')} != keys {keys['build_id']}")
    if ans.get("frozen") != keys["frozen_arm"]["build_id"]:
        errors.append("frozen-arm fingerprint mismatch")
    if ans.get("head") != keys["head_arm"]["build_id"]:
        errors.append("head-arm fingerprint mismatch")
    if not listener_id:
        errors.append("listener_id missing (registered metadata-gap rule)")
    if not exported_at:
        errors.append("exported_at missing")
    if errors:
        print("REJECT — " + "; ".join(errors))
        return 2
    per_token, missing, unspecified = {}, 0, 0
    for t, rec in sorted(trials.items(), key=lambda kv: int(kv[0])):
        key = keys["trials"][int(t) - 1]
        if key["t"] != int(t):
            print(f"REJECT — trial order mismatch at t={t}")
            return 2
        tok, jia = key["tok"], key["jia_is"]
        choice = (rec or {}).get("choice")
        if choice is None:
            missing += 1
            continue
        row = per_token.setdefault(tok, {"frozen": 0, "head": 0, "none": 0, "n": 0})
        row["n"] += 1
        if choice == "无法分辨":
            row["none"] += 1
            unspecified += 1
        elif choice == "甲":
            row[jia] += 1
        elif choice == "乙":
            row["head" if jia == "frozen" else "frozen"] += 1
        else:
            print(f"REJECT — unknown choice {choice!r} at t={t}")
            return 2

    per_token_out = {}
    for tok, r in per_token.items():
        decided = r["frozen"] + r["head"]
        per_token_out[tok] = {
            **r,
            "frozen_share_of_decided": (r["frozen"] / decided) if decided else None,
            "none_rate": r["none"] / r["n"] if r["n"] else None,
        }

    out = {
        "stage": f"plosive deployment A/B adjudication ({set_name}) — tally, NOT an L3 gate",
        "scored_at": datetime.now().isoformat(timespec="seconds"),
        "answers_file": args.answers.replace("\\", "/"),
        "listener_id": listener_id,
        "exported_at": exported_at,
        "build_id": keys["build_id"],
        "frozen_arm": keys["frozen_arm"]["build_id"],
        "head_arm": keys["head_arm"]["build_id"],
        "export_schema_note": ("sheet 3a1603a3ec6c emitted meta fields nested under trials "
                                "(ex() missing `var o={}` → named-element-access on <pre id='o'>); "
                                "scorer decodes both schemas; builder JS fixed post-adjudication"),
        "n_trials": len(keys["trials"]),
        "n_answered": len(trials) - missing,
        "n_missing": missing,
        "unspecified_rate": (unspecified / (len(trials) - missing)) if (len(trials) - missing) else None,
        "per_token": per_token_out,
        "overall": overall,
        "comment": (overall or {}).get("comment") if isinstance(overall, dict) else None,
        "caveat": ("single-listener adjudication tally; multiple listeners pool by re-running "
                    "the scorer per answers file and aggregating — no threshold registered"),
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("wrote", args.out)
    for tok, r in per_token_out.items():
        print(f"  {tok}: frozen={r['frozen']} head={r['head']} "
              f"无法分辨={r['none']}/{r['n']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
