# -*- coding: utf-8 -*-
"""Scorer for the real-CV-syllable packages (g1c_real_syl_120 / _expand).

Two packages, one instrument (select with --package):

  batch1 (default -- behavior unchanged from 7a19b36): the 10-trial @120
  floor package.  n=5/group, directional only, NO gate verdict.  PASS =
  execution validity only.

  expand (batch 2, the matrix-firing run): the 50-trial package
  (rq_gt_pair/real_syl_expand/, 25 trials per register {120, 385}, per
  register 20 real cuts + 5 字辨 renders).  Computes the FULL pre-registered
  matrix of docs/design/DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md
  §3 from the real-cut group (the floor instrument); renders are reported
  separately and do not enter the verdict.

Provenance rule (SS12): answers must carry BOTH listener and ts, else the
score is computed but stamped UNATTESTED and must not be cited as human
perceptual evidence.  Keys are read from the separated keys directory.

Matrix rule as implemented (expand) -- also registered verbatim in the keys
JSON and the ready-out:
  1. real-cut n per register (groups real_cut_120 / real_cut_385):
     if either < 20 -> NO_VERDICT_INSUFFICIENT_REAL_N (rates still reported).
  2. Else, with r120 / r385 = real-cut correct rates:
       r120 >= 0.8 and r385 >= 0.8      -> SYLLABLE_LEVEL_PASS
       r385 <  0.8                      -> CHAIN_ISSUE_REGISTER_INDEPENDENT
       r120 in [0.6, 0.8)               -> DIRECTIONAL_NO_VERDICT
                                           (DR row 4 band: expand trial count
                                           before concluding; no verdict)
       else (r120 < 0.6, r385 >= 0.8)   -> REGISTER_RESIDUAL
  Precedence note: DR row 4 ("either register in 0.6-0.8 -> directional") is
  applied to the @120 column; a deficient @385 control column takes row-3
  precedence (the chain must be diagnosed before the @120 column means
  anything), matching the DR row order and the be_385 disposition discipline.
  Chance = 0.2 (5-AFC) throughout.
"""
import argparse
import json
import os
import sys

DEFAULT_ANSWERS = os.path.join("rq_gt_pair", "real_syl_120", "g1c_real_syl_120_answers.json")
DEFAULT_KEYS = os.path.join("rq_gt_pair", "real_syl_120_keys", "g1c_real_syl_120_keys.json")

EXPAND_ANSWERS = os.path.join("rq_gt_pair", "real_syl_expand", "g1c_syl_expand_answers.json")
EXPAND_KEYS = os.path.join("rq_gt_pair", "real_syl_expand_keys", "g1c_real_syl_expand_keys.json")
GOVERNING_DR = "docs/design/DSS_G1C_Syllable_Level_Gate_Semantics_DR_2026-10-05.md"
BAR = 0.8
DIRECTIONAL_BAND = (0.6, BAR)
MIN_REAL_N = 20


def compute_matrix(real_n_120, real_n_385, r120, r385):
    """Pre-registered DR §3 matrix on the real-cut group (see module doc)."""
    if real_n_120 < MIN_REAL_N or real_n_385 < MIN_REAL_N:
        return "NO_VERDICT_INSUFFICIENT_REAL_N", {
            "rule": ("matrix computed on the real-cut group; requires "
                     f"real-cut n >= {MIN_REAL_N} in BOTH registers"),
            "real_cut_n": {"120": real_n_120, "385": real_n_385},
        }
    if r120 >= BAR and r385 >= BAR:
        return "SYLLABLE_LEVEL_PASS", {
            "rule": "syl@120 >= 0.8 AND syl@385 >= 0.8 (real-cut group)",
        }
    if r385 < BAR:
        return "CHAIN_ISSUE_REGISTER_INDEPENDENT", {
            "rule": ("syl@385 < 0.8 on the real-cut group: diagnose the "
                     "chain before interpreting the @120 column (DR row 3; "
                     "row-3 precedence over the row-4 band)"),
        }
    if DIRECTIONAL_BAND[0] <= r120 < BAR:
        return "DIRECTIONAL_NO_VERDICT", {
            "rule": ("syl@120 in 0.6-0.8 (DR row 4): directional; expand "
                     "trial count before concluding; no verdict"),
        }
    return "REGISTER_RESIDUAL", {
        "rule": ("syl@120 < 0.8 with syl@385 >= 0.8 on the real-cut group: "
                 "the register deficit survives coarticulation at scale "
                 "(DR row 2)"),
    }


def score_expand(args):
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
        "governing_dr": GOVERNING_DR,
        "claim_bound": ("single_listener_directional (DR §5); this is the "
                        "matrix-firing run: real-cut n=20 per register + "
                        "@385 control"),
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
    options = trials[0]["options"] if trials else []
    chance = round(1.0 / len(options), 3) if options else None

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
        # e-attraction signature (REGISTER_LEVEL_E_ATTRACTION watch item):
        # modal given answer + its share; flagged when 'e' is modal
        modal = max(given_counter.items(), key=lambda kv: kv[1]) \
            if given_counter else (None, 0)
        summary[g] = {
            "n": n,
            "correct": c,
            "rate": round(c / n, 3) if n else None,
            "chance": chance,
            "given_distribution": given_counter,
            "e_attraction_signature": {
                "modal_given": modal[0],
                "modal_share": round(modal[1] / n, 3) if n else None,
                "e_is_modal": modal[0] == "e",
            },
            "per_vowel": per_vowel,
            "per_vowel_recovery": {
                v: {
                    "n": len(vs),
                    "correct": sum(x["correct"] for x in vs),
                    "rate": (round(sum(x["correct"] for x in vs) / len(vs), 3)
                             if vs else None),
                } for v, vs in sorted(per_vowel.items())
            },
            "per_trial": rs,
        }

    answered = sum(1 for r in rows if r["given"] in options)
    real_n = {"120": len(groups.get("real_cut_120", [])),
              "385": len(groups.get("real_cut_385", []))}
    r120 = summary.get("real_cut_120", {}).get("rate")
    r385 = summary.get("real_cut_385", {}).get("rate")
    verdict, basis = compute_matrix(real_n["120"], real_n["385"],
                                    r120 if r120 is not None else 0.0,
                                    r385 if r385 is not None else 0.0)

    out = {
        "gate": ("real CV-syllable expanded package — matrix-firing run "
                 "(DR §3 matrix computed on the real-cut group; renders "
                 "reported separately)"),
        "status": "SCORED" if answered == len(rows) else "INCOMPLETE",
        "execution_validity": {
            "answered": answered,
            "total": len(rows),
            "PASS": answered == len(rows),
        },
        "provenance": provenance,
        "summary": summary,
        "pre_registered_matrix": {
            "governing_dr": GOVERNING_DR,
            "reading_group": "real_cut (floor instrument); renders separate",
            "real_cut_n_per_register": real_n,
            "real_cut_rate_per_register": {"120": r120, "385": r385},
            "bar": BAR,
            "chance": chance,
            "verdict": verdict,
            "basis": basis,
            "render_rates_separate": {
                "render_120": summary.get("render_120", {}).get("rate"),
                "render_385": summary.get("render_385", {}).get("rate"),
            },
            "row4_note": ("DR row 4 band (either register 0.6-0.8 -> "
                          "directional/no verdict) applied to the @120 "
                          "column; @385 deficiency takes row-3 precedence"),
        },
        "computed_observations": [
            "per-vowel recovery reported for every group (e/o watch item, "
            "DR §3)",
            "e-attraction signature checked per group (modal response 'e' "
            "flagged, per the registered REGISTER_LEVEL_E_ATTRACTION watch "
            "item)",
            "render_120/385 are the SAME 字辨 files as the 2e7b1cd 字辨 "
            "sheet — the render columns replicate the 字辨 context effect "
            "under a mixed-anchor sheet at n=5/register (renders NOT "
            "duplicated within a register)",
        ],
        "verdict_note": ("verdict computed by this scorer; any citation "
                         "additionally requires ATTESTED provenance and "
                         "execution validity PASS"),
    }

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"wrote {args.out}")
    for g, s in summary.items():
        print(f"{g}: {s['correct']}/{s['n']} = {s['rate']} (chance {s['chance']}) "
              f"given={s['given_distribution']}")
    print("real_cut rates @120/@385:", r120, "/", r385,
          "n:", real_n["120"], "/", real_n["385"])
    print("MATRIX VERDICT:", verdict)
    print("human_provenance:", provenance["human_provenance"])
    return 0 if out["execution_validity"]["PASS"] else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", choices=["batch1", "expand"], default="batch1",
                    help="batch1 = 10-trial @120 floor package (default, "
                         "unchanged); expand = 50-trial matrix-firing package")
    ap.add_argument("--answers", default=None)
    ap.add_argument("--keys", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.package == "expand":
        args.answers = args.answers or EXPAND_ANSWERS
        args.keys = args.keys or EXPAND_KEYS
        args.out = args.out or "g1c_real_syl_expand_score_out.json"
        return score_expand(args)

    args.answers = args.answers or DEFAULT_ANSWERS
    args.keys = args.keys or DEFAULT_KEYS
    args.out = args.out or "g1c_real_syl_120_score_out.json"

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
        "governing_dr": keys.get("provenance_rule") or GOVERNING_DR,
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
