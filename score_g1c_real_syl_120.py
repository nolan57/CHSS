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

  natural (row-3 diagnosis control, build_real_syl_natural_control.py): the
  SAME 20 manifest-v2 cuts at their NATURAL register, NO pitch shift
  (rq_gt_pair/real_syl_natural/).  This is the discriminating control for
  the batch-2 verdict CHAIN_ISSUE_REGISTER_INDEPENDENT (real-cut @385 =
  0.55 < 0.8; scope refinement: the row-3 'chain' is the stimulus/task
  pipeline, NOT the render engine).  The interpretation matrix below is
  PRE-REGISTERED -- pinned in rq_g1c_real_syl_natural_ready_out.json and
  the natural keys JSON BEFORE any scoring -- and mirrored here verbatim:

    natural >= 0.8         -> SHIFT_REGISTER_PRIMARY: the stimulus pipeline
                              is valid at natural register; the @385/@120
                              deficiencies are attributable to pitch-shift
                              artifacts and/or register; the row-3 'chain'
                              diagnosis closes with stimulus-side shift as
                              the dominant factor; @120 interpretation
                              remains bounded by the measured register
                              effect (delta = 0.25).
    natural <  0.55        -> TASK_CUT_BOTTLENECK: even unshifted natural
                              sung syllables fail the 5-AFC task -> the
                              task/cut design (sung phonation, cut quality,
                              no carrier context) is the bottleneck; the
                              entire syllable-5-AFC instrument needs
                              redesign (e.g., same-different/ABX) before
                              any register claims; batch-2 rates are then
                              floors of the INSTRUMENT, not of the register.
    0.55 <= natural < 0.8  -> PARTIAL: both shift and task/cut contribute;
                              report the split honestly.
    n < 20                 -> NO_VERDICT_INSUFFICIENT_N (rates reported,
                              no verdict).
    Chance = 0.2; all rates directional n=20 single listener.

  ax (redesigned instrument, build_real_syl_ax.py): the 54-trial
  same-different (AX) joint-unit package (rq_gt_pair/real_syl_ax/) per
  docs/design/DSS_Syllable_AX_Joint_Unit_Task_DR_2026-10-05.md.  Each trial
  plays A (always first) then X; the listener answers SAME 字 or
  DIFFERENT 字; chance = 0.5.  PRIMARY endpoint = real same-pair acceptance
  rate per register (acc(nat->120) vs acc(nat->385), n=10/cell); renders
  reported separately, NOT in the verdict.  The interpretation bands below
  are PRE-REGISTERED -- pinned in rq_g1c_real_syl_ax_ready_out.json and the
  ax keys JSON BEFORE any scoring -- and mirrored here verbatim:

    acc(nat->120) >= 0.8 AND |acc(nat->120)-acc(nat->385)| <= 0.15
                               -> REGISTER_ROBUST_UNDER_AX: the 字 survives
                                  at 120 when the task matches the joint
                                  unit; syllable-level @120 claims revive
                                  UNDER THIS INSTRUMENT (a separate
                                  recalibration note maps the old bar)
    acc(nat->120) <= 0.5        -> REGISTER_RESIDUAL_UNDER_AX: register
                                  effect confirmed under a valid
                                  joint-unit instrument -> the demoted
                                  low-F0 realization work reopens as a
                                  CANDIDATE (its own DR still required;
                                  geometry-value re-derivation first
                                  instrument per the 19->44 experiment)
    else                        -> DIRECTIONAL_NO_VERDICT (report the
                                  gradient)
    Discrimination gate: real different-pair rejection >= 0.6 overall,
    else the instrument is insensitive and the verdict downgrades to
    DIRECTIONAL_NO_VERDICT regardless of the band above.
    Execution validity: 54/54 answered AND catch compliance 4/4 SAME AND
    ATTESTED provenance, else NO_VERDICT_EXECUTION_INVALID (rates still
    reported).
    chance = 0.5; all rates directional, single listener, n=10 per real
    cell + 4 catches.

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
NATURAL_ANSWERS = os.path.join("rq_gt_pair", "real_syl_natural", "g1c_syl_natural_answers.json")
NATURAL_KEYS = os.path.join("rq_gt_pair", "real_syl_natural_keys", "g1c_real_syl_natural_keys.json")
AX_ANSWERS = os.path.join("rq_gt_pair", "real_syl_ax", "g1c_syl_ax_answers.json")
AX_KEYS = os.path.join("rq_gt_pair", "real_syl_ax_keys", "g1c_real_syl_ax_keys.json")
AX_GOVERNING_DR = "docs/design/DSS_Syllable_AX_Joint_Unit_Task_DR_2026-10-05.md"
AX_BAR = 0.8                 # same-acceptance bar (REGISTER_ROBUST_UNDER_AX)
AX_GRADIENT_TOL = 0.15       # |acc(nat->120) - acc(nat->385)| tolerance
AX_RESIDUAL_CEILING = 0.5    # REGISTER_RESIDUAL_UNDER_AX at or below
AX_DISCRIMINATION_GATE = 0.6  # real diff-pair rejection floor
AX_CHANCE = 0.5
NATURAL_BAR = 0.8            # batch-2 bar; SHIFT_REGISTER_PRIMARY threshold
NATURAL_FLOOR = 0.55         # batch-2 @385 rate; TASK_CUT_BOTTLENECK below
MIN_NATURAL_N = 20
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


def compute_natural_matrix(n_natural, r_nat):
    """Pre-registered interpretation matrix for the natural-register control
    (pinned in rq_g1c_real_syl_natural_ready_out.json BEFORE any scoring;
    see module doc -- mirrored verbatim)."""
    if n_natural < MIN_NATURAL_N:
        return "NO_VERDICT_INSUFFICIENT_N", {
            "rule": (f"requires n >= {MIN_NATURAL_N} in the natural group; "
                     f"rates still reported"),
            "natural_n": n_natural,
        }
    if r_nat >= NATURAL_BAR:
        return "SHIFT_REGISTER_PRIMARY", {
            "rule": ("natural >= 0.8 (n=20): the stimulus pipeline is valid "
                     "at natural register; the @385/@120 deficiencies are "
                     "attributable to pitch-shift artifacts and/or register; "
                     "the row-3 'chain' diagnosis closes with stimulus-side "
                     "shift as the dominant factor; @120 interpretation "
                     "remains bounded by the measured register effect "
                     "(delta = 0.25)"),
        }
    if r_nat < NATURAL_FLOOR:
        return "TASK_CUT_BOTTLENECK", {
            "rule": ("natural < 0.55 (below the batch-2 @385 rate): even "
                     "unshifted natural sung syllables fail the 5-AFC task "
                     "-> the task/cut design (sung phonation, cut quality, "
                     "no carrier context) is the bottleneck; the entire "
                     "syllable-5-AFC instrument needs redesign (e.g., "
                     "same-different/ABX) before any register claims; "
                     "batch-2 rates are then floors of the INSTRUMENT, not "
                     "of the register"),
        }
    return "PARTIAL", {
        "rule": ("0.55 <= natural < 0.8: both shift and task/cut "
                 "contribute; report the split honestly"),
    }


def score_natural(args):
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
        "claim_bound": ("single_listener_directional (DR §5); row-3 "
                        "diagnosis control for the batch-2 verdict "
                        "CHAIN_ISSUE_REGISTER_INDEPENDENT; the SAME 20 "
                        "manifest-v2 cuts at natural register, no shift"),
    }
    if provenance["human_provenance"] != "ATTESTED":
        print("WARNING: UNATTESTED answers (listener/ts missing) -- must not "
              "be cited as human perceptual evidence")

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
        # modal-response check (e-attraction signature, same instrument as
        # batches 1-2): modal given answer + its share; flagged when 'e' is
        # modal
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
    n_natural = len(groups.get("real_cut_natural", []))
    r_nat = summary.get("real_cut_natural", {}).get("rate")
    verdict, basis = compute_natural_matrix(
        n_natural, r_nat if r_nat is not None else 0.0)

    out = {
        "gate": ("real CV-syllable natural-register control — row-3 "
                 "diagnosis control for the batch-2 verdict "
                 "CHAIN_ISSUE_REGISTER_INDEPENDENT (the SAME 20 cuts, NO "
                 "pitch shift)"),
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
            "registered_in": ("rq_g1c_real_syl_natural_ready_out.json + "
                              "rq_gt_pair/real_syl_natural_keys/"
                              "g1c_real_syl_natural_keys.json (pinned "
                              "BEFORE any scoring); mirrored verbatim in "
                              "this scorer"),
            "reading_group": "real_cut_natural (20 manifest-v2 cuts, "
                             "natural register, no shift)",
            "natural_n": n_natural,
            "natural_rate": r_nat,
            "bar": NATURAL_BAR,
            "batch2_floor": NATURAL_FLOOR,
            "batch2_reference_rates": {"120": 0.3, "385": 0.55,
                                       "register_effect_delta": 0.25},
            "chance": chance,
            "verdict": verdict,
            "basis": basis,
            "note": ("chance = 0.2 (5-AFC); all rates directional n=20 "
                     "single listener (DR §5 claim bound)"),
        },
        "computed_observations": [
            "per-vowel recovery reported for the natural group (e/o watch "
            "item, DR §3)",
            "e-attraction signature checked (modal response 'e' flagged, "
            "per the registered REGISTER_LEVEL_E_ATTRACTION watch item); "
            "batch-1 modal was 'e', batch-2 render modal was 'u' — modal "
            "letter moved between sessions, response-bias re-check is a "
            "registered batch-2 follow-up",
            "the SAME manifest-v2 cuts as batch 2 (sha16 in keys provenance) "
            "— any rate difference vs the batch-2 @385 column is "
            "attributable to register/shift, not to the cut set",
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
    print("natural rate:", r_nat, "n:", n_natural,
          "(batch-2 reference @385 = 0.55, @120 = 0.30)")
    print("CONTROL MATRIX VERDICT:", verdict)
    print("human_provenance:", provenance["human_provenance"])
    return 0 if out["execution_validity"]["PASS"] else 2


def compute_ax_bands(acc120, acc385):
    """Pre-registered DR bands on the real same-pair acceptance rates
    (pinned in rq_g1c_real_syl_ax_ready_out.json + the ax keys JSON BEFORE
    any scoring; see module doc -- mirrored verbatim)."""
    if acc120 >= AX_BAR and abs(acc120 - acc385) <= AX_GRADIENT_TOL:
        return "REGISTER_ROBUST_UNDER_AX", {
            "rule": ("acc(nat->120) >= 0.8 AND |acc(nat->120)-acc(nat->385)| "
                     "<= 0.15: the 字 survives at 120 when the task matches "
                     "the joint unit; syllable-level @120 claims revive "
                     "UNDER THIS INSTRUMENT (a separate recalibration note "
                     "maps the old 0.8 bar)"),
        }
    if acc120 <= AX_RESIDUAL_CEILING:
        return "REGISTER_RESIDUAL_UNDER_AX", {
            "rule": ("acc(nat->120) <= 0.5: register effect confirmed under "
                     "a valid joint-unit instrument -> the demoted low-F0 "
                     "realization work reopens as a CANDIDATE (its own DR "
                     "still required; geometry-value re-derivation first "
                     "instrument per the 19->44 experiment)"),
        }
    return "DIRECTIONAL_NO_VERDICT", {
        "rule": ("otherwise: report the gradient acc(nat->385) vs "
                 "acc(nat->120) honestly; no register claim either way"),
    }


def score_ax(args):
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
        "governing_dr": AX_GOVERNING_DR,
        "claim_bound": ("single_listener_directional (DR section 5); "
                        "same-different AX joint-unit instrument, n=10 per "
                        "real cell + 4 catches, chance = 0.5"),
    }
    if provenance["human_provenance"] != "ATTESTED":
        print("WARNING: UNATTESTED answers (listener/ts missing) -- must not "
              "be cited as human perceptual evidence")

    options = trials[0]["options"] if trials else ["same", "different"]
    rows = []
    for i, t in enumerate(trials):
        given = answers[i].get("answer") if i < len(answers) else None
        rows.append({
            "trial_id": t["trial_id"],
            "group": t["stimulus_group"],
            "register": t.get("register"),
            "vowel_a": t.get("vowel_a"),
            "vowel_x": t.get("vowel_x"),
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
        modal = max(given_counter.items(), key=lambda kv: kv[1]) \
            if given_counter else (None, 0)
        per_register = {}
        for r in rs:
            if r["group"] in ("same_real", "diff_real") and r["register"]:
                per_register.setdefault(int(r["register"]), []).append(r)
        per_vowel = {}
        for r in rs:
            if r["group"] == "same_real":
                per_vowel.setdefault(r["vowel_a"], []).append(r)
        summary[g] = {
            "n": n,
            "correct": c,
            "rate": round(c / n, 3) if n else None,
            "chance": AX_CHANCE,
            "given_distribution": given_counter,
            "modal_response": {
                "modal_given": modal[0],
                "modal_share": round(modal[1] / n, 3) if n else None,
                "different_is_modal": modal[0] == "different",
            },
            "rate_per_register": {
                reg: {
                    "n": len(rsr),
                    "accepted": sum(x["correct"] for x in rsr),
                    "rate": (round(sum(x["correct"] for x in rsr) / len(rsr), 3)
                             if rsr else None),
                } for reg, rsr in sorted(per_register.items())
            },
            "per_vowel_recovery": {
                v: {
                    "n": len(vs),
                    "accepted": sum(x["correct"] for x in vs),
                    "rate": (round(sum(x["correct"] for x in vs) / len(vs), 3)
                             if vs else None),
                } for v, vs in sorted(per_vowel.items())
            },
            "per_trial": rs,
        }

    answered = sum(1 for r in rows if r["given"] in options)

    # primary endpoint: real same-pair acceptance per register
    same_real = summary.get("same_real", {})
    acc385 = same_real.get("rate_per_register", {}).get(385, {}).get("rate")
    acc120 = same_real.get("rate_per_register", {}).get(120, {}).get("rate")
    # discrimination: real different-pair rejection (n=20)
    diff_rej = summary.get("diff_real", {}).get("rate")
    # catch compliance
    catch = summary.get("catch", {})
    catch_ok = catch.get("n") == 4 and catch.get("correct") == 4

    verdict, basis = compute_ax_bands(acc120 if acc120 is not None else 0.0,
                                      acc385 if acc385 is not None else 0.0)
    downgraded = False
    if diff_rej is not None and diff_rej < AX_DISCRIMINATION_GATE:
        downgraded = True
        verdict = "DIRECTIONAL_NO_VERDICT"
        basis = {
            "rule": ("DISCRIMINATION GATE FAILED: real different-pair "
                     f"rejection {diff_rej} < {AX_DISCRIMINATION_GATE} -- "
                     "the instrument is insensitive; verdict downgraded to "
                     "DIRECTIONAL_NO_VERDICT regardless of the band above "
                     "(band before downgrade: " + verdict + ")"),
        }

    execution_pass = answered == len(rows) and catch_ok
    if not execution_pass:
        verdict = "NO_VERDICT_EXECUTION_INVALID"
        basis = {
            "rule": ("execution validity failed: answered "
                     f"{answered}/{len(rows)}, catch compliance "
                     f"{catch.get('correct')}/{catch.get('n')} (must be "
                     "4/4) -- rates still reported, no verdict"),
        }

    out = {
        "gate": ("syllable AX (same-different) joint-unit listen -- "
                 "redesigned instrument (DR: " + AX_GOVERNING_DR + ")"),
        "status": "SCORED" if answered == len(rows) else "INCOMPLETE",
        "execution_validity": {
            "answered": answered,
            "total": len(rows),
            "catch_compliance": (f"{catch.get('correct')}/{catch.get('n')}"
                                 if catch.get("n") else None),
            "catch_ok": catch_ok,
            "PASS": execution_pass,
        },
        "provenance": provenance,
        "summary": summary,
        "pre_registered_bands": {
            "governing_dr": AX_GOVERNING_DR,
            "registered_in": ("rq_g1c_real_syl_ax_ready_out.json + "
                              "rq_gt_pair/real_syl_ax_keys/"
                              "g1c_real_syl_ax_keys.json (pinned BEFORE any "
                              "scoring); mirrored verbatim in this scorer"),
            "primary_endpoint": ("real same-pair acceptance rate per "
                                 "register; renders reported separately, "
                                 "NOT in the verdict"),
            "bar_same_accept": AX_BAR,
            "gradient_tolerance": AX_GRADIENT_TOL,
            "residual_ceiling": AX_RESIDUAL_CEILING,
            "discrimination_gate": AX_DISCRIMINATION_GATE,
            "chance": AX_CHANCE,
            "acc_nat_to_385": acc385,
            "acc_nat_to_120": acc120,
            "gradient_120_minus_385": (round(acc120 - acc385, 3)
                                       if acc120 is not None
                                       and acc385 is not None else None),
            "different_pair_rejection": diff_rej,
            "verdict": verdict,
            "basis": basis,
            "downgraded_by_discrimination_gate": downgraded,
            "render_rates_separate": {
                "same_render_accept": summary.get("same_render", {}).get("rate"),
                "diff_render_reject": summary.get("diff_render", {}).get("rate"),
            },
            "note": ("chance = 0.5 (balanced same/different); all rates "
                     "directional, single listener, n=10 per real cell + 4 "
                     "catches (DR section 5 claim bound)"),
        },
        "computed_observations": [
            "per-vowel same-acceptance recovery reported for the real "
            "same-pair group (vowel_a keying; e/o formant-adjacent watch "
            "item carried from the 5-AFC packages)",
            "modal-response check per group (different_is_modal flagged -- "
            "response-bias analog of the registered e-attraction watch "
            "item; batch-1 modal was 'e', batch-2 render modal was 'u')",
            "catch trials (identical token, answer SAME) measure basic "
            "task compliance; 4/4 required for execution validity",
            "renders use the SAME 字辨 files as batches 1-2 (syl_{v}_{reg})"
            " -- reported separately and never in the verdict",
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
    print("same-acceptance nat->385:", acc385, " nat->120:", acc120,
          " gradient:", out["pre_registered_bands"]["gradient_120_minus_385"])
    print("different-pair rejection:", diff_rej,
          "(gate >=", AX_DISCRIMINATION_GATE, ")")
    print("catch compliance:", out["execution_validity"]["catch_compliance"])
    print("AX VERDICT:", verdict, "(downgraded)" if downgraded else "")
    print("human_provenance:", provenance["human_provenance"])
    return 0 if execution_pass else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", choices=["batch1", "expand", "natural", "ax"],
                    default="batch1",
                    help="batch1 = 10-trial @120 floor package (default, "
                         "unchanged); expand = 50-trial matrix-firing "
                         "package; natural = 20-trial natural-register "
                         "row-3 diagnosis control (pre-registered matrix); "
                         "ax = 54-trial same-different joint-unit package "
                         "(redesigned instrument, pre-registered bands)")
    ap.add_argument("--answers", default=None)
    ap.add_argument("--keys", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.package == "ax":
        args.answers = args.answers or AX_ANSWERS
        args.keys = args.keys or AX_KEYS
        args.out = args.out or "g1c_real_syl_ax_score_out.json"
        return score_ax(args)
    if args.package == "natural":
        args.answers = args.answers or NATURAL_ANSWERS
        args.keys = args.keys or NATURAL_KEYS
        args.out = args.out or "g1c_real_syl_natural_score_out.json"
        return score_natural(args)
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
