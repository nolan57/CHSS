# -*- coding: utf-8 -*-
"""Unit tests for score_l6_jui01.py — the registered scoring rules of DR
docs/design/DSS_L6_JUI01_Joint_Unit_Identity_Recognition_DR_2026-10-06.md (section 10),
exercised on SYNTHETIC answers against the real package keys. No real
listening data is touched (scoring real answers happens only after the
listening round).

Four scenarios (temp artifacts auto-deleted):
  1. healthy            — identity-perfect responder
                          -> PILOT_DIRECTIONAL_PASS (5/5 units, natural 5/5,
                             catches 6/6, decomposition all zero)
  2. baseline_unhealthy — natural reference answered wrong on 2 units
                          -> NO_VERDICT_BASELINE_UNHEALTHY
  3. session_invalid    — always-p1 (position-stereotyped) responder
                          -> NO_VERDICT_SESSIONS_INVALID (catches 3/6)
  4. decomposition      — ba: target+substitution, di: other+target,
                          bu/de/bo: both target
                          -> 3/5 recognized (strict), ba substitution 0.5,
                             di failure 0.5, verdict PILOT_DIRECTIONAL_FAIL
Also: CLI smoke run on temp copies (plumbing), temp dir deleted.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import score_l6_jui01 as S  # noqa: E402

REAL_KEYS = os.path.join(HERE, "rq_gt_pair", "l6_jui01_keys",
                         "l6_jui01_keys.json")


def load_keys():
    return json.load(open(REAL_KEYS, encoding="utf-8"))


def identity_answers(keys, natural_override=None, dss_override=None,
                     catch_override=None):
    """Identity-perfect responder: target character on every trial, with
    optional per-trial-kind override maps {trial_index: answer}."""
    out = []
    for t in keys["trials"]:
        a = t["target_pos"]
        ov = (catch_override if t["kind"] == "catch"
              else natural_override if t["kind"] == "natural_reference"
              else dss_override if t["kind"] == "dss" else None)
        if ov and t["trial_index"] in ov:
            a = ov[t["trial_index"]]
        out.append({"trial_index": t["trial_index"], "answer": a})
    return {"answers": out, "listener": "TEST", "ts": "2026-10-06T00:00:00Z",
            "semantic": "L6_JUI01_RUN", "session": "l6_jui01"}


def find_trials(keys, kind, unit_id=None):
    return [t for t in keys["trials"]
            if t["kind"] == kind and (unit_id is None
                                      or t["unit_id"] == unit_id)]


def distractor_answer(t):
    """The position whose option char is the DISTRACTOR character."""
    for p, ch in t["option_chars"].items():
        if ch == t["distractor_char"]:
            return p
    raise AssertionError("no distractor position")


def other_answer(t):
    for p, ch in t["option_chars"].items():
        if ch == "都不是":
            return p
    raise AssertionError("no other position")


def test_1_healthy():
    keys = load_keys()
    res = S.score_session(keys, identity_answers(keys))
    assert res["verdict"] == "PILOT_DIRECTIONAL_PASS", res["verdict"]
    assert res["pilot_directional"] is True
    assert res["attested"] is True
    assert res["catches"]["correct"] == 6
    assert res["natural_reference"]["units_correct"] == 5
    d = res["dss_unit_level"]
    assert d["units_recognized"] == 5 and d["rate"] == 1.0
    assert d["wilson"]["lo"] > 0.4       # 5/5 Wilson CI not degenerate
    for uid, v in d["per_unit"].items():
        assert v["recognized_strict"] is True
        assert v["substitution_rate"] == 0.0 and v["failure_rate"] == 0.0
        assert v["presentation_consistency"] == "consistent"
    assert res["decomposition"]["pooled_substitution_presentations"] == 0.0
    assert res["decomposition"]["pooled_failure_presentations"] == 0.0
    assert res["pa_rule"]["units_clause_pass"] and \
        res["pa_rule"]["margin_clause_pass"]
    print("1 healthy PASS")


def test_2_baseline_unhealthy():
    keys = load_keys()
    nat = find_trials(keys, "natural_reference")
    ov = {}
    for t in nat[:2]:                    # two natural units answered wrong
        ov[t["trial_index"]] = distractor_answer(t)
    res = S.score_session(keys, identity_answers(keys, natural_override=ov))
    assert res["verdict"] == "NO_VERDICT_BASELINE_UNHEALTHY", res["verdict"]
    assert res["natural_reference"]["units_correct"] == 3
    assert res["pilot_directional"] is None
    assert res["catches"]["correct"] == 6       # session itself was fine
    print("2 baseline_unhealthy PASS")


def test_3_session_invalid():
    keys = load_keys()
    out = []
    for t in keys["trials"]:
        out.append({"trial_index": t["trial_index"], "answer": "p1"})
    res = S.score_session(keys, {"answers": out, "listener": "TEST",
                                 "semantic": "L6_JUI01_RUN",
                                 "session": "l6_jui01"})
    assert res["verdict"] == "NO_VERDICT_SESSIONS_INVALID", res["verdict"]
    assert res["catches"]["correct"] == 3       # 3/6 < 5
    assert res["pilot_directional"] is None
    print("3 session_invalid PASS")


def test_4_decomposition():
    keys = load_keys()
    ba = find_trials(keys, "dss", "jui_ba")
    di = find_trials(keys, "dss", "jui_di")
    assert len(ba) == 2 and len(di) == 2
    ba_sorted = sorted(ba, key=lambda t: t["presentation_index"])
    di_sorted = sorted(di, key=lambda t: t["presentation_index"])
    ov = {
        # ba: first presentation target, second SUBSTITUTION
        ba_sorted[1]["trial_index"]: distractor_answer(ba_sorted[1]),
        # di: first presentation OTHER (都不是), second target
        di_sorted[0]["trial_index"]: other_answer(di_sorted[0]),
    }
    res = S.score_session(keys, identity_answers(keys, dss_override=ov))
    d = res["dss_unit_level"]["per_unit"]
    assert res["dss_unit_level"]["units_recognized"] == 3   # strict rule
    assert d["jui_ba"]["recognized_strict"] is False
    assert d["jui_ba"]["substitution_rate"] == 0.5
    assert d["jui_ba"]["failure_rate"] == 0.0
    assert d["jui_di"]["recognized_strict"] is False
    assert d["jui_di"]["substitution_rate"] == 0.0
    assert d["jui_di"]["failure_rate"] == 0.5
    for uid in ("jui_bu", "jui_de", "jui_bo"):
        assert d[uid]["recognized_strict"] is True
        assert d[uid]["presentation_consistency"] == "consistent"
    # ba: pres1 target, pres2 substitution -> first-presentation was target
    assert d["jui_ba"]["presentation_consistency"] == \
        "inconsistent_first_target_second_non_target"
    # di: pres1 other (not target), pres2 target -> second-presentation target
    assert d["jui_di"]["presentation_consistency"] == \
        "inconsistent_second_target_first_non_target"
    assert res["natural_reference"]["units_correct"] == 5
    assert res["catches"]["correct"] == 6
    # 3/5 = 0.6 < 0.70 -> P-A units clause fails -> PILOT_DIRECTIONAL_FAIL
    assert res["verdict"] == "PILOT_DIRECTIONAL_FAIL", res["verdict"]
    assert res["pa_rule"]["units_clause_pass"] is False
    assert res["pa_rule"]["margin_clause_pass"] is False
    assert res["decomposition"]["per_unit"]["jui_ba"]["substitution_rate"] == 0.5
    print("4 decomposition PASS")


def test_5_cli_plumbing_and_guards():
    """CLI smoke on temp copies: file plumbing + answers-contract guard."""
    keys = load_keys()
    tmp = tempfile.mkdtemp(prefix="l6_jui01_test_")
    try:
        kpath = os.path.join(tmp, "keys.json")
        apath = os.path.join(tmp, "answers.json")
        opath = os.path.join(tmp, "out.json")
        shutil.copyfile(REAL_KEYS, kpath)
        with open(apath, "w", encoding="utf-8") as f:
            json.dump(identity_answers(keys), f, ensure_ascii=False)
        r = subprocess.run([sys.executable, "-X", "utf8",
                            os.path.join(HERE, "score_l6_jui01.py"),
                            kpath, apath, opath],
                           capture_output=True, text=True, cwd=HERE)
        assert r.returncode == 0, r.stderr[-500:]
        out = json.load(open(opath, encoding="utf-8"))
        assert out["verdict"] == "PILOT_DIRECTIONAL_PASS"
        # malformed answers -> contract guard
        bad = identity_answers(keys)
        bad["semantic"] = "WRONG"
        with open(apath, "w", encoding="utf-8") as f:
            json.dump(bad, f, ensure_ascii=False)
        r = subprocess.run([sys.executable, "-X", "utf8",
                            os.path.join(HERE, "score_l6_jui01.py"),
                            kpath, apath, opath],
                           capture_output=True, text=True, cwd=HERE)
        out = json.load(open(opath, encoding="utf-8"))
        assert out["verdict"] == "ANSWERS_INVALID_SEMANTIC"
        # unattested (no listener) -> numbers still computed, tag set
        un = identity_answers(keys)
        un["listener"] = ""
        with open(apath, "w", encoding="utf-8") as f:
            json.dump(un, f, ensure_ascii=False)
        r = subprocess.run([sys.executable, "-X", "utf8",
                            os.path.join(HERE, "score_l6_jui01.py"),
                            kpath, apath, opath],
                           capture_output=True, text=True, cwd=HERE)
        out = json.load(open(opath, encoding="utf-8"))
        assert out["attested"] is False
        assert "UNATTESTED" in out["attestation_note"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("5 cli_plumbing_and_guards PASS")


if __name__ == "__main__":
    test_1_healthy()
    test_2_baseline_unhealthy()
    test_3_session_invalid()
    test_4_decomposition()
    test_5_cli_plumbing_and_guards()
    print("ALL L6-JUI-01 scorer unit tests PASS")
