# -*- coding: utf-8 -*-
"""score_e2e01.py -- E2E-01 (E1) scorer: validity + readout + Case route.

MECHANICAL executor of docs/design/DSS_E2E01_Rendering_Evaluation_DR_2026-10-08.md
sections 8 (session validity) and 9 (readout and routing).  Amendment 1 A1.6
results-language boundary is embedded in the output.

Run: python -X utf8 score_e2e01.py [--answers rq_gt_pair/e2e01/001/e2e01_answers.json]
Evidence: score_e2e01_out.json
"""
import json
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
KEYS_PATH = os.path.join(BASE, "rq_gt_pair", "e2e01", "e2e01_keys",
                         "e2e01_keys.json")
DEF_ANSWERS = os.path.join(BASE, "rq_gt_pair", "e2e01", "001",
                           "e2e01_answers.json")
OUT = os.path.join(BASE, "score_e2e01_out.json")

# DR s9 decision bands (routing conventions, NOT gates)
BOTH_POOR_MAX = 3.0
CASE_A_MIN_DELTA = 1.0
CASE_B_MAX_DELTA = 0.5

RESULTS_LANGUAGE = (
    "Targets were selected under the preregistered R1 residual-containing "
    "operational definition (Amendment 1 A1.6); E1 perception determines "
    "whether they exhibit different product-level quality. This output is "
    "NOT a statement that the residual is proven by selection.")


def arm_role(trial, slot):
    return trial["arms"][slot]["role"]

def main():
    answers_path = DEF_ANSWERS
    if "--answers" in sys.argv:
        answers_path = sys.argv[sys.argv.index("--answers") + 1]
    keys = json.load(open(KEYS_PATH, encoding="utf-8"))
    ans = json.load(open(answers_path, encoding="utf-8"))
    by_id = {a["trial_id"]: a for a in ans.get("answers", [])}
    trials = keys["trials"]

    per_trial = []
    validity = {"completeness": True, "missing": [],
                "attested": bool(ans.get("attested"))}
    for t in trials:
        a = by_id.get(t["trial_id"])
        rec = {"trial_id": t["trial_id"], "position": t["position"],
               "kind": t["kind"]}
        if a is None:
            validity["completeness"] = False
            validity["missing"].append(t["trial_id"])
            per_trial.append(rec)
            continue
        if t["kind"] == "primary":
            rec["q1"] = a.get("q1")
            rec["q2_a"] = a.get("q2_a")
            rec["q2_b"] = a.get("q2_b")
            for fld in ("q1", "q2_a", "q2_b"):
                if rec[fld] is None:
                    validity["completeness"] = False
                    validity["missing"].append(f"{t['trial_id']}:{fld}")
            if rec["q1"] in ("a", "b"):
                rec["q1_preferred_role"] = arm_role(t, rec["q1"])
            slot_dss = next(s for s in ("a", "b")
                            if arm_role(t, s) == t["q2_target_role"])
            slot_nat = next(s for s in ("a", "b")
                            if arm_role(t, s) == "natural")
            rec["q2_dss"] = rec.get("q2_" + slot_dss)
            rec["q2_natural"] = rec.get("q2_" + slot_nat)
            rec["category"] = t["category"]
            rec["sentinel"] = t["sentinel"] is not None
        else:
            rec["q2"] = a.get("q2")
            if rec["q2"] is None:
                validity["completeness"] = False
                validity["missing"].append(f"{t['trial_id']}:q2")
            rec["bridge_role"] = t["arms"]["x"]["role"]
        per_trial.append(rec)

    # DR s8 validity
    sent = [r for r in per_trial
            if r.get("sentinel") and r.get("q1") in ("a", "b")]
    sent_rows = []
    for r in sent:
        ok = (r["q1_preferred_role"] == "natural"
              and r["q2_dss"] is not None and r["q2_dss"] <= 2)
        sent_rows.append({"trial_id": r["trial_id"], "category": r["category"],
                          "q1_preferred_role": r["q1_preferred_role"],
                          "q2_degraded": r["q2_dss"], "detected": bool(ok)})
    n_det = sum(1 for r in sent_rows if r["detected"])
    valid = (validity["completeness"] and validity["attested"]
             and len(sent_rows) == 3 and n_det >= 2)

    out = {
        "gate": "E2E-01 scorer (DR s8/s9)",
        "date": datetime.now(timezone.utc).isoformat(),
        "governing_dr":
            "docs/design/DSS_E2E01_Rendering_Evaluation_DR_2026-10-08.md",
        "answers_file": os.path.relpath(answers_path, BASE),
        "answers_sheet_sha16": ans.get("answered_sheet_sha16"),
        "listener": ans.get("listener"),
        "validity": {
            "completeness_ok": validity["completeness"],
            "missing": validity["missing"],
            "attested": validity["attested"],
            "sentinel_detected": f"{n_det}/3",
            "sentinel_rows": sent_rows,
            "session_valid": bool(valid),
        },
        "conventions": {
            "q2_readout": "per-trial Q2 = rating of the role named in "
                          "keys q2_target_role (dss); blindness preserved "
                          "on the sheet",
            "sentinel_exclusion": "sentinel trials are excluded from "
                                  "category means (their DSS arm is the "
                                  "registered degradation, not a DSS "
                                  "rendering); they score validity only",
            "results_language": RESULTS_LANGUAGE,
        },
        "per_trial": per_trial,
    }

    if not valid:
        out["verdict"] = ("NO_VERDICT_EXECUTION_INVALID"
                          if not (validity["completeness"]
                                  and validity["attested"])
                          else "NO_VERDICT_SESSION_INVALID")
        out["readout"] = None
    else:
        prim = [r for r in per_trial
                if r["kind"] == "primary" and not r.get("sentinel")]
        means = {}
        for cat in ("known-residual", "mixed", "normal"):
            vals = [r["q2_dss"] for r in prim
                    if r["category"] == cat and r["q2_dss"] is not None]
            means[cat] = {"n": len(vals),
                          "mean_q2_dss": (round(sum(vals) / len(vals), 3)
                                          if vals else None)}
        q1_rates = {}
        for cat in ("known-residual", "mixed", "normal"):
            rows = [r for r in per_trial
                    if r.get("category") == cat and "q1_preferred_role" in r]
            wins = sum(1 for r in rows
                       if r["q1_preferred_role"] == "natural")
            q1_rates[cat] = {"n": len(rows), "p_natural_preferred":
                             (round(wins / len(rows), 3) if rows else None)}
        m_res = means["known-residual"]["mean_q2_dss"]
        m_nor = means["normal"]["mean_q2_dss"]
        delta = (round(m_nor - m_res, 3)
                 if (m_res is not None and m_nor is not None) else None)
        bridge = {}
        for role in ("jui_dss", "jui_natural"):
            vals = [r["q2"] for r in per_trial
                    if r["kind"] == "bridge" and r.get("bridge_role") == role
                    and r.get("q2") is not None]
            bridge[role] = {"n": len(vals),
                            "mean_q2": (round(sum(vals) / len(vals), 3)
                                        if vals else None)}
        if (m_nor is not None and m_res is not None
                and m_nor <= BOTH_POOR_MAX and m_res <= BOTH_POOR_MAX):
            verdict = "E2E1_CASE_C"
        elif delta is not None and delta >= CASE_A_MIN_DELTA:
            verdict = "E2E1_CASE_A"
        elif delta is not None and delta < CASE_B_MAX_DELTA:
            verdict = "E2E1_CASE_B"
        else:
            verdict = "E2E1_DIRECTIONAL_BAND"
        out["readout"] = {
            "q2_means_excl_sentinels": means,
            "delta_normal_minus_residual": delta,
            "q1_corroboration": q1_rates,
            "bridge_descriptive": bridge,
            "bands": {"both_poor_max": BOTH_POOR_MAX,
                      "case_a_min_delta": CASE_A_MIN_DELTA,
                      "case_b_max_delta": CASE_B_MAX_DELTA},
        }
        out["verdict"] = verdict

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    delta_s = (out.get("readout") or {}).get("delta_normal_minus_residual")
    print(out["verdict"], "| valid:", out["validity"]["session_valid"],
          "| delta:", delta_s)
    return 0


if __name__ == "__main__":
    sys.exit(main())


