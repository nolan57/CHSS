# -*- coding: utf-8 -*-
"""score_e2_01.py -- E2-01 (E2-1) scorer: validity + readouts + taxonomy.

MECHANICAL executor of docs/design/DSS_E2-01_Local_DiDa_Verification_DR_2026-10-08.md
sections 5-6 (readouts), 8 (validity), 9 (outcome taxonomy), 10 (synthesis).
Per DR s10/s23 the E2-A/B/C/D verdict is an EVIDENCE SYNTHESIS, not a numeric
gate: this scorer emits the full measurement set + a *descriptive pilot
candidate* mapping.  The candidate is explicitly NOT a substitute for the
registered synthesis judgment.

Run: python -X utf8 score_e2_01.py [--answers rq_gt_pair/e2_01/001/e2_01_answers.json]
Evidence: score_e2_01_out.json
"""
import json
import math
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
KEYS_PATH = os.path.join(BASE, "rq_gt_pair", "e2_01", "e2_01_keys",
                         "e2_01_keys.json")
DEF_ANSWERS = os.path.join(BASE, "rq_gt_pair", "e2_01", "001",
                           "e2_01_answers.json")
OUT = os.path.join(BASE, "score_e2_01_out.json")

PILOT_DESCRIPTIVE = {
    "note": "descriptive pilot mapping only (DR s10: synthesis, not gates)",
    "abx_near_normal_acc": 0.8,
    "abx_biased_acc": 0.4,
    "stable_repeat_agreement": 0.75,
}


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
            correct = ("a" if t["direction"] == "x_di" else "b")
            rec["correct_choice"] = correct
            rec["correct"] = (a["choice"] == correct)
        per_trial.append(rec)

    sent_rows = [r for r in per_trial if r.get("sentinel")]
    n_sent_ok = sum(1 for r in sent_rows if r.get("chosen_role") == "anchor")
    complete = len(missing) == 0 and len(per_trial) == 40
    attested = bool(ans.get("attested"))
    sent_ok = len(sent_rows) == 4 and n_sent_ok >= 3   # s8 operationalization
    session_valid = bool(complete and attested and sent_ok)

    # ---- readouts (DR s5/s6) ----
    r_meas = [r for r in per_trial
              if r.get("block") == "R" and not r.get("sentinel")]
    ab = {}
    for tgt in ("di", "da"):
        rows = [r for r in r_meas if r.get("target") == tgt]
        nat = sum(1 for r in rows if r.get("chosen_role") == "anchor")
        n = len(rows)
        ab[tgt] = {"n": n, "anchor_chosen": nat, "dss_chosen": n - nat,
                   "p_anchor": round(nat / n, 3) if n else None}
    x_rows = [r for r in per_trial if r.get("block") == "X"]
    abx = {}
    for direction in ("x_di", "x_da"):
        rows = [r for r in x_rows if r.get("direction") == direction]
        k = sum(1 for r in rows if r.get("correct"))
        n = len(rows)
        abx[direction] = {"n": n, "correct": k,
                          "accuracy": round(k / n, 3) if n else None,
                          "misclassification_rate":
                              round(1 - k / n, 3) if n else None,
                          "wilson_95": wilson(k, n)}
    cells = {}
    for r in x_rows:
        cells.setdefault((r["pair"], r["frame_kind"], r["direction"]),
                         []).append(r.get("choice"))
    agree_cells = sum(1 for v in cells.values()
                      if len(v) == 2 and v[0] == v[1])
    agree_n = sum(1 for v in cells.values() if len(v) == 2)
    agreement = round(agree_cells / agree_n, 3) if agree_n else None

    acc_di = abx["x_di"]["accuracy"]
    acc_da = abx["x_da"]["accuracy"]
    mean_acc = round((acc_di + acc_da) / 2, 3)
    stable_ab = any((v["p_anchor"] is not None and v["n"] >= 6
                     and (v["p_anchor"] >= 0.75 or v["p_anchor"] <= 0.25))
                    for v in ab.values())

    # ---- taxonomy candidate (DESCRIPTIVE; DR s10 = synthesis, not gates) ---
    if agreement is not None and agreement < 0.5:
        candidate = "E2-D_MEASUREMENT_INADEQUATE"
    elif acc_di <= 0.4 or acc_da <= 0.4:
        candidate = "E2-C_IDENTITY_RESIDUAL"
    elif mean_acc <= 0.6:
        candidate = "E2-D_MEASUREMENT_INADEQUATE"
    elif stable_ab:
        candidate = "E2-B_PREFERENCE_DIFFERENCE_ONLY"
    else:
        candidate = "E2-A_NO_RESIDUAL"

    out = {
        "gate": "E2-01 scorer (DR s5/s6/s8/s9)",
        "date": datetime.now(timezone.utc).isoformat(),
        "governing_dr":
            "docs/design/DSS_E2-01_Local_DiDa_Verification_DR_2026-10-08.md",
        "answers_file": os.path.relpath(answers_path, BASE),
        "answers_sheet_sha16": ans.get("answered_sheet_sha16"),
        "listener": ans.get("listener"),
        "validity": {"completeness_ok": complete, "missing": missing,
                     "attested": attested,
                     "sentinels_detected": f"{n_sent_ok}/4",
                     "sentinel_rows": sent_rows,
                     "session_valid": session_valid},
        "readout": {"ab_block": ab, "abx_block": abx,
                    "repeat_agreement": agreement,
                    "mean_abx_accuracy": mean_acc,
                    "stable_ab_preference": stable_ab},
        "synthesis_factors": {
            "direction_consistency": {"x_di_acc": acc_di,
                                      "x_da_acc": acc_da},
            "above_chance_discrimination": {
                "wilson_95_x_di": abx["x_di"]["wilson_95"],
                "wilson_95_x_da": abx["x_da"]["wilson_95"]},
            "effect_magnitude": {"misclassification_rates": {
                "x_di": abx["x_di"]["misclassification_rate"],
                "x_da": abx["x_da"]["misclassification_rate"]}},
            "cross_listener_consistency":
                "NOT COMPUTABLE (single listener; N>=5 = exploratory lower "
                "bound, never absence proof)",
            "replication": {"repeat_agreement": agreement},
        },
        "conventions": {
            "verdict_nature":
                "taxonomy_candidate is a DESCRIPTIVE pilot mapping; the "
                "registered outcome is the DR s10 EVIDENCE SYNTHESIS "
                "(not gates; not 5/6 arithmetic)",
            "sentinel_operationalization":
                "DR s8 froze no numeric bar; scorer uses >=3/4 detected "
                "(operationalization; recorded; amendable)",
            "permitted_statement_abx_normal_with_preference":
                "No stable identity residual was demonstrated under ABX, "
                "although a local perceptual preference difference was "
                "observed. (never: /di/ identity proven normal)",
            "abx_anomaly_never_implies_cause": True,
        },
        "taxonomy_candidate": (candidate if session_valid
                               else "NO_VERDICT_SESSION_INVALID"),
        "per_trial": per_trial,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(out["taxonomy_candidate"], "| valid:", session_valid,
          "| acc_di:", acc_di, "acc_da:", acc_da, "| agreement:", agreement)
    return 0


if __name__ == "__main__":
    sys.exit(main())

