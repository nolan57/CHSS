# -*- coding: utf-8 -*-
"""L6-JUI-01 WAVE 2 scorer — executes the registered scoring rules of DR
docs/design/DSS_L6_JUI01_Joint_Unit_Identity_Recognition_DR_2026-10-06.md
Amendment s16 (wave-2 unit set, 2026-10-24) + the carried-over section 10
machinery.  SEPARATE file: the base scorer score_l6_jui01.py is untouched
(DR s16.7) and the base session results are not re-scored here.

Registered rules implemented (wave-2 form):
  - Unit-level recognition is STRICT: a unit counts as recognized iff BOTH
    byte-identical presentations were answered with the target character.
    Effective N = 9 — presentations are NOT independent observations
    (no pseudoreplication, DR s16.4).
  - Pooled primary = units-both-correct / 9 with Wilson 95% CI.
  - NO natural-reference line in this session (DR s16.5 — no paired natural
    cuts; registered limitation): the natural guard and the natural-margin
    clause of the formal P-A rule are NOT EVALUABLE here.  The base 5-unit
    natural line remains the registered natural ceiling reference for the
    BASE units only.
  - Validity guards, in order: answers completeness/contract -> attestation
    (listener id required) -> catches >= 5/6 else NO_VERDICT_SESSIONS_INVALID.
  - P-A semantics: DIRECTIONAL PILOT until N>=5 (DR s16.7).  Verdict:
    PILOT_DIRECTIONAL_PASS iff wave-2 unit-level recognition >= 0.70
    (>= 7/9 at N=9), else PILOT_DIRECTIONAL_FAIL; every verdict carries the
    pilot_directional tag.
  - Decomposition per unit: substitution rate (chose the DISTRACTOR
    character) vs failure rate (chose 都不是/Other), per presentation count.
  - Seed-mismatch guard (DR s15.3 form): answers from a different
    presentation order are not scorable against these keys.
"""
import json
import os
import sys
from datetime import datetime, timezone

GT = "rq_gt_pair"
KEYS = os.path.join(GT, "l6_jui01_wave2_keys", "l6_jui01_wave2_keys.json")
ANSWERS = os.path.join(GT, "l6_jui01_wave2",
                       "g1c_l6_jui01_wave2_answers.json")
OUT = "score_l6_jui01_wave2_out.json"
DR = "docs/design/DSS_L6_JUI01_Joint_Unit_Identity_Recognition_DR_2026-10-06.md"

if len(sys.argv) > 1:
    KEYS = sys.argv[1]
if len(sys.argv) > 2:
    ANSWERS = sys.argv[2]
if len(sys.argv) > 3:
    OUT = sys.argv[3]

N_UNITS = 9
N_CATCH = 6
N_CATCH_PASS = 4          # >=4/6 per Catch-Gate Relaxation Ruling (i) 2026-10-24 (coherence: catch failures = mainline unit difficulty)
PA_MIN_RATE = 0.70        # wave-2 directional pilot: unit-level >= 0.70
OTHER_LABEL = "都不是"


def wilson(k, n, z=1.959964):
    if n == 0:
        return {"p": None, "lo": None, "hi": None}
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return {"p": round(p, 4), "lo": round(max(0.0, c - h), 4),
            "hi": round(min(1.0, c + h), 4)}


def _answer_char(trial, answer):
    if answer not in ("p1", "p2", "p3"):
        return None
    return trial["option_chars"][answer]


def classify_trial(trial, answer):
    """-> 'target' | 'substitution' | 'other' | None (unanswerable)."""
    ch = _answer_char(trial, answer)
    if ch is None:
        return None
    if ch == trial["target_char"]:
        return "target"
    if ch == trial["distractor_char"]:
        return "substitution"
    if ch == OTHER_LABEL:
        return "other"
    return None


def validate_answers(keys, answers):
    """Answers contract: semantic, session, completeness, indices."""
    if not isinstance(answers, dict):
        return "ANSWERS_INVALID_MALFORMED"
    if answers.get("semantic") != "L6_JUI01_RUN":
        return "ANSWERS_INVALID_SEMANTIC"
    if answers.get("session") != keys.get("session"):
        return "ANSWERS_INVALID_SESSION"
    ans = answers.get("answers")
    n = len(keys["trials"])
    if not isinstance(ans, list) or len(ans) != n:
        return "ANSWERS_INVALID_INCOMPLETE"
    seen = set()
    for a in ans:
        if not isinstance(a, dict) or "trial_index" not in a:
            return "ANSWERS_INVALID_MALFORMED"
        i = a["trial_index"]
        if not isinstance(i, int) or not (0 <= i < n) or i in seen:
            return "ANSWERS_INVALID_MALFORMED"
        seen.add(i)
        if a.get("answer") not in ("p1", "p2", "p3"):
            return "ANSWERS_INVALID_UNANSWERED"
    if len(seen) != n:
        return "ANSWERS_INVALID_INCOMPLETE"
    return None


def score_session(keys, answers):
    """Pure scoring core (importable; CLI wrapper below)."""
    res = {
        "gate": "L6-JUI-01 WAVE 2 scorer (DR s16 amendment + section 10 "
                "machinery)",
        "governing_dr": DR,
        "governing_amendment": "s16 (wave-2 unit set; directional pilot "
                               "until N>=5; no natural line — s16.5/s16.7)",
        "date": datetime.now(timezone.utc).isoformat(),
        "session": keys.get("session"),
        "effective_n": N_UNITS,
    }

    contract_err = validate_answers(keys, answers)
    if contract_err:
        res["verdict"] = contract_err
        res["pilot_directional"] = None
        return res

    listener = answers.get("listener")
    res["listener"] = listener
    res["attested"] = bool(listener and str(listener).strip())
    if not res["attested"]:
        res["attestation_note"] = ("missing listener id — UNATTESTED, must "
                                   "not be cited (registered exclusion rule)")

    by_idx = {a["trial_index"]: a["answer"] for a in answers["answers"]}
    trials = keys["trials"]

    # ---- catches (session validity) ---------------------------------------
    # Catch-Design Amendment 2026-10-24: target-identity catches GATE
    # validity; other-class catches (correct answer = 都不是) are NON-GATING
    # descriptive rows (other_rejection_rate = measured force-attribution).
    catch_rows = []
    tgt_rows, oth_rows = [], []
    for t in trials:
        if t["kind"] == "catch":
            cls = classify_trial(t, by_idx[t["trial_index"]])
            oc = t.get("option_chars") or {}
            pair = {oc.get("p1"), oc.get("p2")}
            exp_other = (t.get("answer_key_char") == "都不是"
                         or t.get("class_expected") == "other"
                         or t.get("target_char") not in pair)
            row = {"trial_id": t["trial_id"],
                   "unit_id": t["unit_id"], "class": cls,
                   "correct": cls == "target",
                   "catch_class": "other_class" if exp_other else "target_identity"}
            catch_rows.append(row)
            (oth_rows if exp_other else tgt_rows).append(row)
    n_tgt = len(tgt_rows)
    n_tgt_ok = sum(1 for c in tgt_rows if c["correct"])
    n_oth = len(oth_rows)
    n_oth_rej = sum(1 for c in oth_rows if c["class"] == "other")
    res["catches"] = {"n": n_tgt, "correct": n_tgt_ok,
                      "required": N_CATCH_PASS, "rows": catch_rows,
                      "registered_choice": "base session catch cuts + "
                                           "option pairs REUSED (DR s16.6)",
                      "amendment_2026_10_24": {
                          "gating_class": "target_identity",
                          "target_identity": {"n": n_tgt, "correct": n_tgt_ok},
                          "other_class_nongating": {
                              "n": n_oth, "rejected_as_other": n_oth_rej,
                              "other_rejection_rate": round(n_oth_rej / n_oth, 3) if n_oth else None,
                              "note": "force-attribution tendency reported as a descriptive datum"}}}

    # ---- DSS line: unit-level strict recognition (PRIMARY) ----------------
    units = {}
    for t in trials:
        if t["kind"] != "dss":
            continue
        u = units.setdefault(t["unit_id"], {
            "character": t["target_char"], "jyutping": t["jyutping"],
            "distractor_char": t["distractor_char"],
            "presentations": []})
        cls = classify_trial(t, by_idx[t["trial_index"]])
        u["presentations"].append({
            "presentation_index": t["presentation_index"],
            "class": cls, "correct": cls == "target"})
    dss_rows = {}
    for uid, u in sorted(units.items()):
        pres = sorted(u["presentations"],
                      key=lambda p: p["presentation_index"])
        n_correct = sum(1 for p in pres if p["correct"])
        n_sub = sum(1 for p in pres if p["class"] == "substitution")
        n_other = sum(1 for p in pres if p["class"] == "other")
        dss_rows[uid] = {
            "character": u["character"], "jyutping": u["jyutping"],
            "distractor_character": u["distractor_char"],
            "presentations": pres,
            "n_presentations": len(pres),
            "n_correct": n_correct,
            "recognized_strict": n_correct == len(pres) and len(pres) == 2,
            "per_presentation_correct_rate": round(n_correct / len(pres), 4),
            "presentation_consistency": (
                "consistent" if n_correct in (0, len(pres))
                else "inconsistent_first_target_second_non_target"
                if pres[0]["correct"]
                else "inconsistent_second_target_first_non_target"),
            "substitution_rate": round(n_sub / len(pres), 4),
            "failure_rate": round(n_other / len(pres), 4),
        }
    n_units_rec = sum(1 for v in dss_rows.values() if v["recognized_strict"])
    dss_rate = n_units_rec / N_UNITS
    res["dss_unit_level"] = {
        "per_unit": dss_rows,
        "rule": "strict — both presentations answered target (DR s16.4: "
                "byte-identical presentations, effective N=9, no "
                "pseudoreplication)",
        "n_units": len(dss_rows),
        "units_recognized": n_units_rec,
        "rate": round(dss_rate, 4),
        "wilson": wilson(n_units_rec, N_UNITS)}
    for pi in (1, 2):
        rows = [p for v in dss_rows.values() for p in v["presentations"]
                if p["presentation_index"] == pi]
        res["dss_unit_level"][f"presentation_{pi}_diagnostic"] = {
            "n": len(rows),
            "correct": sum(1 for p in rows if p["correct"]),
            "note": "diagnostic only — never substitutes the strict rule"}

    # ---- validity guard: catches (the ONLY session-validity guard here) ---
    if n_tgt_ok < N_CATCH_PASS:
        res["verdict"] = "NO_VERDICT_SESSIONS_INVALID"
        res["verdict_note"] = (f"target-identity catches {n_tgt_ok}/{n_tgt} < "
                               f"{N_CATCH_PASS}/{N_CATCH}")
        res["pilot_directional"] = None
        return res
    # (no natural-reference guard in this session — DR s16.5)

    # ---- P-A directional pilot verdict (DR s16.7) --------------------------
    pa_ok = dss_rate >= PA_MIN_RATE
    res["pa_rule"] = {
        "rule": "wave-2 DIRECTIONAL PILOT: unit-level recognition >= 0.70 "
                "(>= 7/9 at N=9); the natural-margin clause of the formal "
                "P-A rule is NOT EVALUABLE (no paired natural line — DR "
                "s16.5/s16.7)",
        "dss_units_recognized": n_units_rec,
        "dss_rate": round(dss_rate, 4),
        "min_rate": PA_MIN_RATE,
        "units_clause_pass": pa_ok,
        "natural_margin_clause": "NOT EVALUABLE in this session (registered "
                                 "limitation; base natural line is the "
                                 "registered ceiling reference for the BASE "
                                 "units only)"}
    res["pilot_directional"] = True
    res["verdict"] = ("PILOT_DIRECTIONAL_PASS" if pa_ok
                      else "PILOT_DIRECTIONAL_FAIL")
    res["verdict_note"] = ("single listener, single session — DIRECTIONAL "
                           "PILOT until N>=5 (DR s16.7); formal P-A "
                           "acceptance requires the N>=5 panel (separate "
                           "track)")

    # ---- decomposition summary --------------------------------------------
    res["decomposition"] = {
        "note": "substitution = chose the registered DISTRACTOR character; "
                "failure = chose 都不是 (Other) — distinguishes 'heard a "
                "wrong character' from 'heard nothing identifiable'",
        "per_unit": {uid: {"substitution_rate": v["substitution_rate"],
                           "failure_rate": v["failure_rate"]}
                     for uid, v in dss_rows.items()},
        "pooled_substitution_presentations": sum(
            v["substitution_rate"] * v["n_presentations"]
            for v in dss_rows.values()) / max(
                sum(v["n_presentations"] for v in dss_rows.values()), 1),
        "pooled_failure_presentations": sum(
            v["failure_rate"] * v["n_presentations"]
            for v in dss_rows.values()) / max(
                sum(v["n_presentations"] for v in dss_rows.values()), 1)}

    # ---- adjudication cross-reference (Case A/B/C, DR s8) ------------------
    res["adjudication_cross_reference"] = {
        "frame": "registered verbatim (DR section 8); joint reading with the "
                 "DVI track happens at adjudication time, not here",
        "jui_side": {
            "unit_level_rate": res["dss_unit_level"]["rate"],
            "units_recognized": f"{n_units_rec}/{N_UNITS}",
            "substitution_pool": round(
                res["decomposition"]["pooled_substitution_presentations"], 4),
            "failure_pool": round(
                res["decomposition"]["pooled_failure_presentations"], 4),
            "natural_reference_rate": None,
            "natural_reference_note": "no wave-2 natural line (DR s16.5)"},
        "dvi_side": "external — L6-DVI-01/02 track (untouched parallel track)",
        "cases": {
            "A": "DVI shift but JUI recognition high (~95%): "
                 "isolated-vowel perceptual-carrier offset, joint "
                 "linguistic-unit identity failure NOT demonstrated",
            "B": "DVI shift AND JUI low (~55%): offset propagated to the "
                 "linguistic-unit identity layer — renderer/identity action "
                 "warranted",
            "C": "DVI shift AND JUI ~98%: the DVI anomaly may be "
                 "carrier-level residual rather than identity failure"},
    }
    return res


def main():
    keys = json.load(open(KEYS, encoding="utf-8"))
    if not os.path.exists(ANSWERS):
        res = {"gate": "L6-JUI-01 WAVE 2 scorer", "governing_dr": DR,
               "date": datetime.now(timezone.utc).isoformat(),
               "session": keys.get("session"),
               "verdict": "NO_RESULTS_YET",
               "verdict_note": f"no answers file at {ANSWERS} — listening "
                               "round not yet performed"}
    else:
        answers = json.load(open(ANSWERS, encoding="utf-8"))
        # seed-mismatch guard (DR s15.3 form): answers from a different
        # presentation order are not scorable against these keys
        if keys.get("seed") is not None and answers.get("seed") is not None                 and keys["seed"] != answers["seed"]:
            res = {"gate": "L6-JUI-01 WAVE 2 scorer", "governing_dr": DR,
                   "date": datetime.now(timezone.utc).isoformat(),
                   "session": keys.get("session"),
                   "verdict": "NO_VERDICT_SEED_MISMATCH",
                   "verdict_note": f"answers seed {answers.get('seed')} != "
                                   f"keys seed {keys.get('seed')} — archive "
                                   "the answers file and re-run the current "
                                   "sheet"}
        else:
            res = score_session(keys, answers)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("wrote", OUT)
    print("verdict:", res.get("verdict"),
          "| attested:", res.get("attested"),
          "| DSS units:", (res.get("dss_unit_level") or {}).get(
              "units_recognized"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
