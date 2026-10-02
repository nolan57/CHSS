# -*- coding: utf-8 -*-
"""rq_g1c_score: score human g1c_answers.json against the frozen trial keys.

Regenerates the same trial layout as rq_g1c_abx.py (seed 20261002) and
records G1-C perceptual results. Does not change Component identity.

Run:  python -X utf8 rq_g1c_score.py
"""
from __future__ import annotations

import json
import os
import random
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
LISTEN = os.path.join(BASE, "listen_rq_compare")
ANSWERS = os.path.join(LISTEN, "g1c_answers.json")
RESULTS = os.path.join(LISTEN, "g1c_results.json")
OUT = os.path.join(BASE, "rq_g1c_out.json")
PILOT = ["a", "i", "u"]
CANDIDATE_F0 = [120.0, 385.0]
SEED = 20261002


def rebuild_trials():
    rng = random.Random(SEED)
    trials = []
    for v in PILOT:
        for f0 in CANDIDATE_F0:
            render = f"pcf5_d0_{v}_f0{int(f0)}.wav"
            real = "real_ref_1986-11_027.wav" if f0 < 300 else "real_ref_1986-11_024.wav"
            order = [("A", render), ("B", real)]
            if rng.random() < 0.5:
                order = [("A", real), ("B", render)]
            trials.append({
                "trial_id": f"real_{v}_{int(f0)}",
                "type": "which_is_real",
                "A": order[0][1],
                "B": order[1][1],
                "answer_key": "A" if order[0][1].startswith("real") else "B",
                "phoneme": v,
                "f0": f0,
            })
        va, vi = "pcf5_d0_a_f0120.wav", "pcf5_d0_i_f0120.wav"
        order = [("A", va), ("B", vi)]
        if rng.random() < 0.5:
            order = [("A", vi), ("B", va)]
        # identity trial: correct if listener picks the order that matches
        # "A sounds like /a/ and B like /i/" — key is A when A is /a/ file
        key = "A" if order[0][1] == va else "B"
        # For identity we actually asked "does A sound like /a/ and B like /i/?"
        # so the natural correct response when order is a,i is "A" (yes-as-A),
        # and when swapped the listener should not say A matches a/i order.
        # Score: answer A == agreement with presented order as a/i.
        trials.append({
            "trial_id": "distinct_ai_120",
            "type": "vowel_identity",
            "A": order[0][1],
            "B": order[1][1],
            "answer_key": key if False else (
                "A" if order[0][1] == va else "B"
            ),
            "phoneme": "a/i",
            "f0": 120.0,
            "note": "answer A => A is /a/ and B is /i/; answer B => opposite assignment",
        })
    return trials


def main() -> int:
    with open(ANSWERS, encoding="utf-8") as f:
        ans = json.load(f)
    answers = ans.get("answers", [])
    trials = rebuild_trials()

    scored = []
    n_real = n_real_ok = 0
    n_id = n_id_ok = 0
    unsure = 0
    for i, t in enumerate(trials):
        a = answers[i]["answer"] if i < len(answers) else ""
        is_real = t["type"] == "which_is_real"
        if is_real:
            n_real += 1
        else:
            n_id += 1
        if a in ("", None, "unsure"):
            unsure += 1
            ok = False
            mark = "UNSURE"
        else:
            ok = (a == t["answer_key"])
            if ok:
                if is_real:
                    n_real_ok += 1
                else:
                    n_id_ok += 1
            mark = "CORRECT" if ok else "WRONG"
        scored.append({
            "trial_id": t["trial_id"],
            "type": t["type"],
            "A": t["A"],
            "B": t["B"],
            "answer": a,
            "answer_key": t["answer_key"],
            "result": mark,
        })

    # G1-C production bar (Z11/ABX family): >80% on forced-choice where answered;
    # unsure counts as miss for conservative production scoring.
    real_rate = (n_real_ok / n_real) if n_real else 0.0
    id_rate = (n_id_ok / n_id) if n_id else 0.0
    # conservative overall on all trials (unsure = miss)
    n_all = len(trials)
    n_all_ok = n_real_ok + n_id_ok
    overall = n_all_ok / n_all if n_all else 0.0

    # Production-tier historical bar: ABX >80% (G11); pilot PASS_PILOT used ≥0.75
    g1c_pass = (real_rate >= 0.8 and id_rate >= 0.5 and overall >= 0.66)
    # stricter production claim: both which-is-real and identity
    production_claim = (real_rate >= 0.8 and id_rate >= 0.8)

    payload = {
        "gate": "RQ-2 G1-C perceptual (human ABX package)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "listener_answers_ts": ans.get("ts"),
        "trials": scored,
        "scores": {
            "which_is_real": {"n": n_real, "correct": n_real_ok, "rate": round(real_rate, 3)},
            "vowel_identity": {"n": n_id, "correct": n_id_ok, "rate": round(id_rate, 3)},
            "unsure": unsure,
            "overall": {"n": n_all, "correct": n_all_ok, "rate": round(overall, 3)},
        },
        "bars": {
            "G11_ABX": ">80% forced-choice",
            "pilot_PASS_PILOT": ">=0.75 (historical single-listener pilot)",
            "production_claim_requires": "which_is_real >=0.8 AND vowel_identity >=0.8",
        },
        "G1C_PILOT_PASS": bool(g1c_pass),
        "G1C_PRODUCTION_CLAIM": bool(production_claim),
        "production_ready_120_385": bool(production_claim and g1c_pass),
        "scope": "realization quality only; Component identity unchanged",
        "note": "single-listener package; unsure counted as miss (conservative)",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    # fill results schema
    for i, row in enumerate(scored):
        if i < len(RESULTS_PLACEHOLDER):
            pass
    results = {
        "schema": "g1c-results-v1",
        "filled_by": "human listener",
        "answers_file": "g1c_answers.json",
        "answers_ts": ans.get("ts"),
        "trials": scored,
        "summary": {
            "which_is_real_correct": f"{n_real_ok}/{n_real} ({real_rate:.0%})",
            "vowel_identity_correct": f"{n_id_ok}/{n_id} ({id_rate:.0%})",
            "unsure": unsure,
            "G1C_PILOT_PASS": bool(g1c_pass),
            "G1C_PRODUCTION_CLAIM": bool(production_claim),
            "production_ready_recommendation": (
                "FLIP 120/385 only" if production_claim
                else "DO NOT FLIP — pilot/insufficient identity or real-discrimination"
            ),
        },
        "note": "G1-C judges realization quality only; IG-3 remains machine acceptance",
    }
    with open(RESULTS, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1, ensure_ascii=False)

    print("which_is_real", n_real_ok, "/", n_real, f"{real_rate:.0%}")
    print("vowel_identity", n_id_ok, "/", n_id, f"{id_rate:.0%}")
    print("unsure", unsure, "overall", n_all_ok, "/", n_all, f"{overall:.0%}")
    print("G1C_PILOT_PASS", g1c_pass, "PRODUCTION_CLAIM", production_claim)
    return 0 if g1c_pass else 1


# avoid NameError in leftover stub
RESULTS_PLACEHOLDER = []

if __name__ == "__main__":
    raise SystemExit(main())
