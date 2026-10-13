# -*- coding: utf-8 -*-
"""score_e2_1.py -- E2-1 scorer: validity + readouts + taxonomy candidate.

MECHANICAL executor of docs/design/DSS_E2-1_Local_Da_Verification_DR_
2026-10-13.md sections 5 (A/B readout), 6 (ABX readout), 8 (validity),
9 (outcome taxonomy), 10 (six-factor synthesis).  Per s10 the E2-A/B/C/D
verdict is an EVIDENCE SYNTHESIS, never numeric-gate arithmetic: this scorer
emits the full measurement set + a *descriptive candidate* mapping.  The
candidate is explicitly NOT a substitute for the registered synthesis
judgment, and it is directional single-listener (001) evidence only.

E2-1 specifics vs E2-01: single R target (/da/, 4 frames + 4 sentinels);
X block = 4 x_da (primary) + 4 x_di (INSTRUMENT-POWER CONTROL ONLY -- never
residual evidence, never re-opens the stopped /di/ branch, s12.4) x 2 repeats.

Run: python -X utf8 score_e2_1.py [--answers rq_gt_pair/e2_1/e2_1_answers.json]
Evidence: score_e2_1_out.json
"""
import json
import math
import os
import re
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(BASE, "rq_gt_pair", "e2_1")
KEYS_PATH = os.path.join(PKG, "e2_1_keys", "e2_1_keys.json")
SHEET_PATH = os.path.join(PKG, "g1c_e2_1.html")
DEF_ANSWERS = os.path.join(PKG, "e2_1_answers.json")
OUT = os.path.join(BASE, "score_e2_1_out.json")

# Descriptive bars (operationalizations; recorded, amendable -- same
# precedent as score_e2_01's sentinel bar).  DR s9 words them qualitatively;
# these numerics are the scorer's reading of those words:
#   "near-correct"            acc_da >= 0.75 (6/8)
#   "stable misclass toward A" acc_da <= 0.4  (<=3/8, E2-01's bar)
#   "control high"            acc_di >= 0.75 (6/8)  -- POWER CHECK ONLY
#   "both arms near chance"   acc <= 0.6 for both   (E2-01's band)
#   "stable repeats"          repeat agreement >= 0.5 (below -> E2-D)
#   "stable A/B preference"   p_natural >= 0.75 over the 4 R frames
BAR = {"near_correct": 0.75, "misclass_stable": 0.4, "control_high": 0.75,
       "near_chance": 0.6, "min_repeat_agreement": 0.5,
       "stable_pref": 0.75, "sentinels_min": 3}


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - r) / d, 3), round((c + r) / d, 3)]


def main():
    answers_path = DEF_ANSWERS
    if "--answers" in sys.argv:
        answers_path = sys.argv[sys.argv.index("--answers") + 1]
    keys = json.load(open(KEYS_PATH, encoding="utf-8"))
    ans = json.load(open(answers_path, encoding="utf-8"))
    by_id = {a["trial_id"]: a for a in ans.get("answers", [])}
    trials = keys["trials"]

    # recorded (NOT a validity bar, per s8): answers' sheet sha vs the sha
    # embedded in the package sheet's in-page export block
    sheet_html = open(SHEET_PATH, encoding="utf-8").read()
    m = re.search(r'out\[SH\]="([0-9A-F]+)"', sheet_html)
    embedded_sha = m.group(1) if m else None

    per_trial = []
    missing = []
    for t in trials:
        a = by_id.get(t["trial_id"])
        rec = {"trial_id": t["trial_id"], "position": t["position"],
               "block": t["block"]}
        if a is None or a.get("choice") is None:
            missing.append(t["trial_id"])
            per_trial.append(rec)
            continue
        rec["choice"] = a["choice"]
        if t["block"] == "R":
            rec["chosen_role"] = t["files"].get(a["choice"], {}).get("role")
            rec["target"] = t["target"]
            rec["sentinel"] = bool(t["sentinel"])
        else:
            rec["direction"] = t["direction"]
            rec["repeat"] = t["repeat"]
            rec["pair"] = t["pair"]
            rec["frame_kind"] = t["frame_kind"]
            rec["x_span_segment_id"] = t.get("x_span_segment_id")
            correct = ("a" if t["direction"] == "x_di" else "b")
            rec["correct_choice"] = correct
            rec["correct"] = (a["choice"] == correct)
            if t["direction"] == "x_da":
                rec["misclassified_toward_A"] = (a["choice"] == "a")
        per_trial.append(rec)

    # ---- validity (DR s8) ----
    sent_rows = [r for r in per_trial if r.get("sentinel")]
    n_sent_ok = sum(1 for r in sent_rows if r.get("chosen_role") == "anchor")
    complete = len(missing) == 0 and len(per_trial) == 24
    attested = bool(ans.get("attested"))
    sent_ok = len(sent_rows) == 4 and n_sent_ok >= BAR["sentinels_min"]
    session_valid = bool(complete and attested and sent_ok)

    # ---- readouts (DR s5/s6; no R+X combined score exists, s4) ----
    r_meas = [r for r in per_trial
              if r.get("block") == "R" and not r.get("sentinel")]
    n_nat = sum(1 for r in r_meas if r.get("chosen_role") == "anchor")
    n_ab = len(r_meas)
    ab = {"target": "da", "n": n_ab, "natural_chosen": n_nat,
          "dss_chosen": n_ab - n_nat,
          "p_natural": round(n_nat / n_ab, 3) if n_ab else None,
          "p_dss": round((n_ab - n_nat) / n_ab, 3) if n_ab else None,
          "direction_consistency":
              round(max(n_nat, n_ab - n_nat) / n_ab, 3) if n_ab else None,
          "stable_pref_natural":
              bool(n_ab and n_nat / n_ab >= BAR["stable_pref"]),
          "stable_pref_dss":
              bool(n_ab and (n_ab - n_nat) / n_ab >= BAR["stable_pref"])}
    x_rows = [r for r in per_trial if r.get("block") == "X"]
    abx = {}
    for direction in ("x_da", "x_di"):
        rows = [r for r in x_rows if r.get("direction") == direction]
        k = sum(1 for r in rows if r.get("correct"))
        n = len(rows)
        abx[direction] = {"n": n, "correct": k,
                          "accuracy": round(k / n, 3) if n else None,
                          "misclassification_rate":
                              round(1 - k / n, 3) if n else None,
                          "wilson_95": wilson(k, n),
                          "role": ("PRIMARY (x_da misclassification toward "
                                   "A = /da/ identity residual readout)"
                                   if direction == "x_da" else
                                   "CONTROL ONLY (instrument power check; "
                                   "never residual evidence -- s12.4)")}
    cells = {}
    for r in x_rows:
        cells.setdefault((r["pair"], r["frame_kind"], r["direction"]),
                         []).append(r.get("choice"))
    agree_cells = sum(1 for v in cells.values()
                      if len(v) == 2 and v[0] == v[1])
    agree_n = sum(1 for v in cells.values() if len(v) == 2)
    agreement = round(agree_cells / agree_n, 3) if agree_n else None

    acc_da = abx["x_da"]["accuracy"]
    acc_di = abx["x_di"]["accuracy"]
    stable_ab_natural = ab["stable_pref_natural"]

    # ---- taxonomy candidate (DESCRIPTIVE; DR s9 bands, s10 synthesis) -----
    if agreement is None or agreement < BAR["min_repeat_agreement"]:
        candidate = "E2-D_MEASUREMENT_INADEQUATE"
        candidate_why = ("repeat agreement below bar -> no stable "
                         "measurement (s9: unable to differentiate)")
    elif (acc_da <= BAR["misclass_stable"]
          and acc_di >= BAR["control_high"]):
        candidate = "E2-C_IDENTITY_RESIDUAL"
        candidate_why = ("stable x_da misclassification toward A with "
                         "control high (design has power)")
    elif acc_di <= BAR["near_chance"] and acc_da <= BAR["near_chance"]:
        candidate = "E2-D_MEASUREMENT_INADEQUATE"
        candidate_why = "both arms near chance, control included (s9 literal)"
    elif acc_da >= BAR["near_correct"] and acc_di >= BAR["control_high"]:
        candidate = ("E2-B_PREFERENCE_DIFFERENCE_ONLY" if stable_ab_natural
                     else "E2-A_NO_RESIDUAL")
        candidate_why = ("x_da near-correct + control high; " +
                         ("stable natural A/B preference observed"
                          if stable_ab_natural else
                          "no stable natural preference"))
    else:
        candidate = "SYNTHESIS_REQUIRED_BAND_OUTSIDE_S9_CORNERS"
        candidate_why = ("measurements fall outside the four s9 corners "
                         "(recorded bands in BAR); DR s10 six-factor "
                         "synthesis judgment decides -- never default to "
                         "E2-A")

    out = {
        "gate": "E2-1 scorer (DR s5/s6/s8/s9/s10)",
        "date": datetime.now(timezone.utc).isoformat(),
        "governing_dr":
            "docs/design/DSS_E2-1_Local_Da_Verification_DR_2026-10-13.md",
        "answers_file": os.path.relpath(answers_path, BASE),
        "answers_sheet_sha16": ans.get("answered_sheet_sha16"),
        "sheet_embedded_sha16": embedded_sha,
        "sheet_sha_coherent":
            ans.get("answered_sheet_sha16") == embedded_sha,
        "listener": ans.get("listener"),
        "timestamp_utc": ans.get("timestamp_utc"),
        "validity": {"completeness_ok": complete, "missing": missing,
                     "attested": attested,
                     "sentinels_detected": f"{n_sent_ok}/4",
                     "sentinel_rows": sent_rows,
                     "session_valid": session_valid},
        "readout": {"ab_block": ab, "abx_block": abx,
                    "repeat_agreement": agreement,
                    "repeat_cells": {str(k): v for k, v in cells.items()}},
        "synthesis_factors": {
            "direction_consistency": {
                "x_da_acc": acc_da,
                "x_di_control_acc": acc_di,
                "ab_direction_consistency": ab["direction_consistency"]},
            "above_chance_discrimination": {
                "wilson_95_x_da": abx["x_da"]["wilson_95"],
                "wilson_95_x_di_control": abx["x_di"]["wilson_95"]},
            "effect_magnitude": {"misclassification_rates": {
                "x_da": abx["x_da"]["misclassification_rate"],
                "x_di_control": abx["x_di"]["misclassification_rate"]}},
            "confidence_interval": {"x_da_wilson_95":
                                    abx["x_da"]["wilson_95"]},
            "cross_listener_consistency":
                "NOT COMPUTABLE (single listener 001; directional only; "
                "N>=5 = exploratory lower bound, never absence proof)",
            "replication": {"repeat_agreement": agreement},
        },
        "conventions": {
            "verdict_nature":
                "taxonomy_candidate is a DESCRIPTIVE mapping; the "
                "registered outcome is the DR s10 EVIDENCE SYNTHESIS "
                "(not gates; not arithmetic)",
            "bars_operationalization":
                "DR s9 words the bands qualitatively; BAR records the "
                "scorer's numeric reading (recorded, amendable -- same "
                "precedent as score_e2_01 sentinel bar)",
            "sentinel_operationalization":
                "DR s8 froze no numeric bar; scorer uses >=3/4 intact "
                "preferred (carried from E2-01)",
            "x_di_is_power_control_only":
                "never residual evidence; never re-opens the stopped /di/ "
                "branch (s12.4)",
            "no_combined_score": "R preference and X identity are never "
                                 "mixed (s4)",
            "single_listener_directional": True,
            "forbidden_reading":
                "candidate != verdict; E2-A here never means 'E2-01 was "
                "wrong' (s12.7)",
        },
        "taxonomy_candidate": (candidate if session_valid
                               else "NO_VERDICT_SESSION_INVALID"),
        "taxonomy_why": candidate_why,
        "per_trial": per_trial,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(out["taxonomy_candidate"], "| valid:", session_valid,
          "| acc_da:", acc_da, "| control acc_di:", acc_di,
          "| agree:", agreement, "| pref natural:",
          ab["p_natural"], "| sent:", f"{n_sent_ok}/4")
    return 0


if __name__ == "__main__":
    sys.exit(main())
