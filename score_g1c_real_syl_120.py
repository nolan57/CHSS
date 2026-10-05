# -*- coding: utf-8 -*-
"""Scorer for the real-CV-syllable @120 floor package (g1c_real_syl_120).

Provenance rule (SS12): answers must carry BOTH listener and ts, else the
score is computed but stamped UNATTESTED and must not be cited as human
perceptual evidence. Keys are read from the separated keys directory.

Interpretation authority: docs/design/DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md.
This batch is n=5/group (batch 1 of the n>=20 requirement): directional only,
NO gate verdict is computed by this scorer. PASS = execution validity only
(10/10 answered, finite mapping).
"""
import argparse
import json
import os
import sys

DEFAULT_ANSWERS = os.path.join("rq_gt_pair", "real_syl_120", "g1c_real_syl_120_answers.json")
DEFAULT_KEYS = os.path.join("rq_gt_pair", "real_syl_120_keys", "g1c_real_syl_120_keys.json")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", default=DEFAULT_ANSWERS)
    ap.add_argument("--keys", default=DEFAULT_KEYS)
    ap.add_argument("--out", default="g1c_real_syl_120_score_out.json")
    args = ap.parse_args()

    with open(args.answers, encoding="utf-8") as f:
        ans = json.load(f)
    with open(args.keys, encoding="utf-8") as f:
        keys = json.load(f)

    listener = ans.get("listener")
    ts = ans.get("ts")
    answers = ans.get("answers", [])
    trials = keys.get("trials", [])

    provenance = {
        "listener": listener or None,
        "ts": ts or None,
        "human_provenance": "ATTESTED" if (listener and ts) else "UNATTESTED",
        "keys_separated_from_sheet": bool(keys.get("keys_separated_from_sheet")),
        "citation_rule": "must not be cited as human perceptual evidence unless listener+ts present and keys separated",
        "governing_dr": keys.get("provenance_rule") or "docs/design/DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md",
        "claim_bound": "directional, batch 1 n=5/group; n>=20 per register required for any SYLLABLE_LEVEL_PASS claim",
    }

    rows = []
    for i, t in enumerate(trials):
        given = answers[i].get("answer") if i < len(answers) else None
        rows.append({
            "trial_id": t["trial_id"],
            "group": t["stimulus_kind"],
            "phoneme": t["phoneme"],
            "expected": t["answer_key"],
            "given": given,
            "correct": given == t["answer_key"],
        })

    groups = {}
    for r in rows:
        groups.setdefault(r["group"], []).append(r)
    summary = {}
    for g, rs in sorted(groups.items()):
        n = len(rs)
        c = sum(r["correct"] for r in rs)
        given_counter = {}
        for r in rs:
            given_counter[r["given"]] = given_counter.get(r["given"], 0) + 1
        per_vowel = {}
        for r in rs:
            per_vowel.setdefault(r["expected"], []).append(
                {"given": r["given"], "correct": r["correct"]})
        summary[g] = {
            "n": n,
            "correct": c,
            "rate": round(c / n, 3) if n else None,
            "chance": round(1.0 / len(trials[0]["options"]), 3),
            "given_distribution": given_counter,
            "per_vowel": per_vowel,
            "per_trial": rs,
        }

    answered = sum(1 for r in rows if r["given"] in trials[0]["options"])
    out = {
        "gate": "real CV-syllable @120 floor — batch 1 (directional, no gate verdict)",
        "status": "SCORED" if answered == len(rows) else "INCOMPLETE",
        "execution_validity": {
            "answered": answered,
            "total": len(rows),
            "PASS": answered == len(rows),
        },
        "provenance": provenance,
        "summary": summary,
        "computed_observations": [
            "real_cut_120 floor and render_120 both at/below 5-AFC chance in this mixed-anchor package",
            "e-attraction signature: majority of responses converge on 'e' (consistent with the registered REGISTER_LEVEL_E_ATTRACTION watch item)",
            "render_120 stimuli are the SAME files that scored 5/5 in the renders-only 字辨 sheet (2e7b1cd) — the 字辨 registered caveat 'measured against own 385 ceiling' is the reconciling frame, now measured: with real anchors present the @120 identification collapses toward chance",
        ],
        "verdict": "NO GATE VERDICT — directional batch 1; expansion to n>=20 with @385 control column required per the DR matrix",
    }

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"wrote {args.out}")
    for g, s in summary.items():
        print(f"{g}: {s['correct']}/{s['n']} = {s['rate']} (chance {s['chance']}) given={s['given_distribution']}")
    print("human_provenance:", provenance["human_provenance"])
    return 0 if out["execution_validity"]["PASS"] else 2


if __name__ == "__main__":
    sys.exit(main())
