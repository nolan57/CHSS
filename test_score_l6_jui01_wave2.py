# -*- coding: utf-8 -*-
"""Unit tests for score_l6_jui01_wave2.py — the registered wave-2 scoring
rules of DR s16 (JUI unit-set wave 2) exercised on SYNTHETIC answers against
the real wave-2 package keys.  No real listening data is touched.

Three scenarios (temp artifacts auto-deleted):
  1. healthy            — identity-perfect responder
                          -> PILOT_DIRECTIONAL_PASS (9/9 units, catches 6/6,
                             decomposition all zero)
  2. session_invalid    — always-p1 (position-stereotyped) responder
                          -> NO_VERDICT_SESSIONS_INVALID (catches 3/6)
  3. decomposition      — hei: both presentations SUBSTITUTION;
                          wai: pres1 OTHER + pres2 target (strict rule
                          excludes it); leoi: pres1 target + pres2 OTHER;
                          remaining 6 units both target
                          -> 6/9 recognized (rate 0.6667 < 0.70)
                             -> PILOT_DIRECTIONAL_FAIL; decomposition rates
                                and consistency labels asserted
Plus: CLI smoke incl. the seed-mismatch guard (NO_VERDICT_SEED_MISMATCH) on
temp copies.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import score_l6_jui01_wave2 as S  # noqa: E402

REAL_KEYS = os.path.join(HERE, "rq_gt_pair", "l6_jui01_wave2_keys",
                         "l6_jui01_wave2_keys.json")
SESSION = "l6_jui01_wave2"


def load_keys():
    return json.load(open(REAL_KEYS, encoding="utf-8"))


def identity_answers(keys, dss_override=None, catch_override=None,
                     seed=True):
    """Identity-perfect responder: target character on every trial, with
    optional per-trial override maps {trial_index: answer}."""
    out = []
    for t in keys["trials"]:
        a = t["target_pos"]
        ov = (catch_override if t["kind"] == "catch"
              else dss_override if t["kind"] == "dss" else None)
        if ov and t["trial_index"] in ov:
            a = ov[t["trial_index"]]
        out.append({"trial_index": t["trial_index"], "answer": a})
    payload = {"answers": out, "listener": "TEST",
               "ts": "2026-10-24T00:00:00Z", "semantic": "L6_JUI01_RUN",
               "session": SESSION}
    if seed:
        payload["seed"] = keys["seed"]
    return payload


def find_trials(keys, kind, unit_id=None):
    return [t for t in keys["trials"]
            if t["kind"] == kind and (unit_id is None
                                      or t["unit_id"] == unit_id)]


def distractor_answer(t):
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
    d = res["dss_unit_level"]
    assert d["units_recognized"] == 9 and d["rate"] == 1.0
    assert d["wilson"]["lo"] > 0.6       # 9/9 Wilson CI not degenerate
    for uid, v in d["per_unit"].items():
        assert v["recognized_strict"] is True
        assert v["substitution_rate"] == 0.0 and v["failure_rate"] == 0.0
        assert v["presentation_consistency"] == "consistent"
    assert res["decomposition"]["pooled_substitution_presentations"] == 0.0
    assert res["decomposition"]["pooled_failure_presentations"] == 0.0
    assert res["pa_rule"]["units_clause_pass"] is True
    assert "NOT EVALUABLE" in res["pa_rule"]["natural_margin_clause"]
    print("1 healthy PASS")


def test_2_session_invalid():
    keys = load_keys()
    out = []
    for t in keys["trials"]:
        out.append({"trial_index": t["trial_index"], "answer": "p1"})
    res = S.score_session(keys, {"answers": out, "listener": "TEST",
                                 "semantic": "L6_JUI01_RUN",
                                 "session": SESSION, "seed": keys["seed"]})
    assert res["verdict"] == "NO_VERDICT_SESSIONS_INVALID", res["verdict"]
    assert res["catches"]["correct"] == 3       # 3/6 < 5
    assert res["pilot_directional"] is None
    # a natural-reference guard must NOT exist in the wave-2 scorer
    assert "natural_reference" not in res
    print("2 session_invalid PASS")


def test_3_decomposition_fail():
    keys = load_keys()
    hei = sorted(find_trials(keys, "dss", "jui_唏_hei"),
                 key=lambda t: t["presentation_index"])
    wai = sorted(find_trials(keys, "dss", "jui_唯_wai"),
                 key=lambda t: t["presentation_index"])
    leoi = sorted(find_trials(keys, "dss", "jui_侶_leoi"),
                  key=lambda t: t["presentation_index"])
    ov = {
        # hei: BOTH presentations -> SUBSTITUTION (specific wrong identity)
        hei[0]["trial_index"]: distractor_answer(hei[0]),
        hei[1]["trial_index"]: distractor_answer(hei[1]),
        # wai: pres1 OTHER, pres2 target -> strict rule excludes the unit
        wai[0]["trial_index"]: other_answer(wai[0]),
        # leoi: pres1 target, pres2 OTHER
        leoi[1]["trial_index"]: other_answer(leoi[1]),
    }
    res = S.score_session(keys, identity_answers(keys, dss_override=ov))
    d = res["dss_unit_level"]["per_unit"]
    # strict rule: 6/9 recognized (hei, wai, leoi all excluded)
    assert res["dss_unit_level"]["units_recognized"] == 6
    assert res["dss_unit_level"]["rate"] == round(6 / 9, 4)
    assert d["jui_唏_hei"]["recognized_strict"] is False
    assert d["jui_唏_hei"]["substitution_rate"] == 1.0
    assert d["jui_唏_hei"]["failure_rate"] == 0.0
    assert d["jui_唏_hei"]["presentation_consistency"] == "consistent"
    assert d["jui_唯_wai"]["recognized_strict"] is False
    assert d["jui_唯_wai"]["substitution_rate"] == 0.0
    assert d["jui_唯_wai"]["failure_rate"] == 0.5
    assert d["jui_唯_wai"]["presentation_consistency"] == \
        "inconsistent_second_target_first_non_target"
    assert d["jui_侶_leoi"]["recognized_strict"] is False
    assert d["jui_侶_leoi"]["failure_rate"] == 0.5
    assert d["jui_侶_leoi"]["presentation_consistency"] == \
        "inconsistent_first_target_second_non_target"
    for uid in ("jui_回_wui", "jui_拋_paau", "jui_做_zou", "jui_優_jau",
                "jui_兆_siu", "jui_再_zoi"):
        assert d[uid]["recognized_strict"] is True
    assert res["catches"]["correct"] == 6
    # 6/9 = 0.6667 < 0.70 -> PILOT_DIRECTIONAL_FAIL
    assert res["verdict"] == "PILOT_DIRECTIONAL_FAIL", res["verdict"]
    assert res["pilot_directional"] is True
    assert res["pa_rule"]["units_clause_pass"] is False
    dec = res["decomposition"]["per_unit"]
    assert dec["jui_唏_hei"]["substitution_rate"] == 1.0
    assert dec["jui_唯_wai"]["failure_rate"] == 0.5
    # pooled decomposition: 2 subs + 2 others over 18 presentations
    assert round(res["decomposition"]["pooled_substitution_presentations"],
                 4) == round(2 / 18, 4)
    assert round(res["decomposition"]["pooled_failure_presentations"],
                 4) == round(2 / 18, 4)
    print("3 decomposition_fail PASS")


def test_4_cli_seed_guard():
    """CLI smoke on temp copies: plumbing + seed-mismatch guard."""
    keys = load_keys()
    tmp = tempfile.mkdtemp(prefix="l6_jui01_w2_test_")
    try:
        kpath = os.path.join(tmp, "keys.json")
        apath = os.path.join(tmp, "answers.json")
        opath = os.path.join(tmp, "out.json")
        shutil.copyfile(REAL_KEYS, kpath)
        with open(apath, "w", encoding="utf-8") as f:
            json.dump(identity_answers(keys), f, ensure_ascii=False)
        r = subprocess.run([sys.executable, "-X", "utf8",
                            os.path.join(HERE, "score_l6_jui01_wave2.py"),
                            kpath, apath, opath],
                           capture_output=True, text=True, cwd=HERE)
        assert r.returncode == 0, r.stderr[-500:]
        out = json.load(open(opath, encoding="utf-8"))
        assert out["verdict"] == "PILOT_DIRECTIONAL_PASS"
        # seed-mismatch guard: answers from a different order are not
        # scorable against these keys (DR s15.3 form)
        bad = identity_answers(keys)
        bad["seed"] = keys["seed"] + 1
        with open(apath, "w", encoding="utf-8") as f:
            json.dump(bad, f, ensure_ascii=False)
        r = subprocess.run([sys.executable, "-X", "utf8",
                            os.path.join(HERE, "score_l6_jui01_wave2.py"),
                            kpath, apath, opath],
                           capture_output=True, text=True, cwd=HERE)
        out = json.load(open(opath, encoding="utf-8"))
        assert out["verdict"] == "NO_VERDICT_SEED_MISMATCH", out["verdict"]
        # contract guard
        bad = identity_answers(keys)
        bad["session"] = "WRONG"
        with open(apath, "w", encoding="utf-8") as f:
            json.dump(bad, f, ensure_ascii=False)
        r = subprocess.run([sys.executable, "-X", "utf8",
                            os.path.join(HERE, "score_l6_jui01_wave2.py"),
                            kpath, apath, opath],
                           capture_output=True, text=True, cwd=HERE)
        out = json.load(open(opath, encoding="utf-8"))
        assert out["verdict"] == "ANSWERS_INVALID_SESSION"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("4 cli_seed_guard PASS")


if __name__ == "__main__":
    test_1_healthy()
    test_2_session_invalid()
    test_3_decomposition_fail()
    test_4_cli_seed_guard()
    print("ALL L6-JUI-01 WAVE 2 scorer unit tests PASS")
