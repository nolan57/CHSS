# -*- coding: utf-8 -*-
"""test_score_abx_positional: unit test for the Amendment-4 scorer change
(score_g1c_real_syl_120.py --package abx): answers are POSITIONAL
(第一个参考 / 第二个参考) and the keys map position -> vowel per trial
(pos1_vowel / pos2_vowel), because anchor play order is counterbalanced
A-B vs B-A.  A synthetic mini-session including a B-A order trial must
attribute X to the vowel at the CHOSEN POSITION, not to the fixed side;
an archived-style keys file (no pos1_vowel/pos2_vowel) must keep the old
fixed A-B behavior (byte-compatible fallback).

Run: python -X utf8 test_score_abx_positional.py
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import score_g1c_real_syl_120 as scorer  # noqa: E402


def make_trial(i, group, pair, true_v, x_side, pitch, answer_key,
               pos1_v=None, pos2_v=None, play_order=None):
    t = {
        "trial_id": f"lab_{i:02d}", "group": group, "anchor_pair": pair,
        "x_source": "dss", "true_source_vowel": true_v, "x_side": x_side,
        "pitch_cond": pitch, "answer_key": answer_key,
    }
    if pos1_v is not None:
        t["pos1_vowel"] = pos1_v
        t["pos2_vowel"] = pos2_v
        t["play_order"] = play_order
    return t


def run_case(tmp, name, trials, answers, expect):
    raise NotImplementedError


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="abx_pos_test_")
    results = []
    try:
        # ---- Case 1: Amendment-4 keys, B-A order trial ----
        # P5 pair (a, u).  Trial 1: play_order BA -> pos1=u, pos2=a;
        # true vowel u sits at POSITION 1 (answer_key 'a').  Trial 2:
        # play_order AB -> pos1=a, pos2=u; true u at position 2 ('b').
        # Answers: trial1 'a' (chose first ref)  -> must attribute u
        #          (the OLD fixed-side code would attribute 'a' here);
        #          trial2 'b' (chose second ref) -> must attribute u.
        trials = [
            make_trial(1, "dss_abx_natf0", "P5", "u", "b", "natf0", "a",
                       pos1_v="u", pos2_v="a", play_order="BA"),
            make_trial(2, "dss_abx_natf0", "P5", "u", "b", "natf0", "b",
                       pos1_v="a", pos2_v="u", play_order="AB"),
        ]
        answers = ["a", "b"]
        keys = {
            "keys_separated_from_sheet": True,
            "anchor_pairs": [{"pair_id": "P5", "a_vowel": "a",
                              "b_vowel": "u"}],
            "anchor_play_order_amendment4": {"balance_per_group": {
                "dss_abx_natf0": {"AB": 1, "BA": 1}}},
            "trials": trials,
        }
        # catches: 5 correct + 1 wrong so the session stays valid
        for j in range(6):
            trials.append(make_trial(
                3 + j, "catch", "P5", "a", "a", None, "a",
                pos1_v="a", pos2_v="u", play_order="AB"))
        kd = os.path.join(tmp, "c1")
        os.makedirs(kd)
        keys_path = os.path.join(kd, "keys.json")
        with open(keys_path, "w", encoding="utf-8") as f:
            json.dump(keys, f)
        # catches: 5 correct + 1 wrong so the session stays valid
        catch_answers = ["a", "a", "a", "a", "a", "b"]
        all_answers = answers + ["a", "a", "a", "a", "a", "b"]
        with open(ans_path := os.path.join(kd, "answers.json"), "w",
                  encoding="utf-8") as f:
            json.dump({"listener": "TEST", "ts": "2026-10-06T00:00:00Z",
                       "answers": [{"trial_index": i, "answer": a}
                                   for i, a in enumerate(all_answers)]}, f)
        out_path = os.path.join(kd, "out.json")
        scorer.score_abx(argparse.Namespace(
            keys=keys_path, answers=ans_path, out=out_path))
        out = json.load(open(out_path, encoding="utf-8"))
        assert out["provenance"]["sessions"][0]["session_valid"]
        # both measured trials correct -> dss_abx_natf0 = 2/2, and the
        # attribution map: trial1 given 'b' -> pos2 'a'?  No: trial1 true
        # is u with answer_key 'b' (BA: u is at position... wait.
        cells = out["cells"]
        assert cells["dss_abx_natf0"]["identified"] == 2 and cells["dss_abx_natf0"]["n"] == 2, cells
        # confusion matrix must attribute BOTH trials to 'u' (true vowel)
        conf = out["confusion_matrix_per_anchor_pair"]["P5"]["u"]
        assert conf["n"] == 2 and conf["identified"] == 2, conf
        assert conf["attributed"] == {"u": 2}, conf
        # play-order block carried into the score output
        assert out["play_order_check"]["balance_per_group"][
            "dss_abx_natf0"] == {"AB": 1, "BA": 1}
        results.append("Case1 (BA-order positional attribution + "
                       "confusion matrix): PASS")

        # ---- Case 2: B-A trial answered by POSITION when the vowel is at
        #      position 1 (the decisive regression: old code would map
        #      given 'a' -> pair a_vowel 'a' regardless of position) ----
        trials = [
            make_trial(1, "dss_abx_385", "P5", "u", "b", "385", "a",
                       pos1_v="u", pos2_v="a", play_order="BA"),
        ]
        answers = ["a"]   # chose FIRST reference = u -> correct
        keys = {
            "keys_separated_from_sheet": True,
            "anchor_pairs": [{"pair_id": "P5", "a_vowel": "a",
                              "b_vowel": "u"}],
            "trials": trials,
        }
        for j in range(6):
            trials.append(make_trial(
                2 + j, "catch", "P5", "a", "a", None, "a",
                pos1_v="u", pos2_v="a", play_order="BA"))
        kd = os.path.join(tmp, "c2")
        os.makedirs(kd)
        keys_path = os.path.join(kd, "keys.json")
        with open(keys_path, "w", encoding="utf-8") as f:
            json.dump(keys, f)
        all_answers = answers + ["a", "a", "a", "a", "a", "b"]
        with open(ans_path := os.path.join(kd, "answers.json"), "w",
                  encoding="utf-8") as f:
            json.dump({"listener": "TEST", "ts": "2026-10-06T00:00:00Z",
                       "answers": [{"trial_index": i, "answer": a}
                                   for i, a in enumerate(all_answers)]}, f)
        out_path = os.path.join(kd, "out.json")
        scorer.score_abx(argparse.Namespace(
            keys=keys_path, answers=ans_path, out=out_path))
        out = json.load(open(out_path, encoding="utf-8"))
        cells = out["cells"]
        assert cells["dss_abx_385"]["identified"] == 1 and cells["dss_abx_385"]["n"] == 1, cells
        conf = out["confusion_matrix_per_anchor_pair"]["P5"]["u"]
        assert conf["attributed"] == {"u": 1}, conf
        results.append("Case2 (BA trial, given 'a' -> pos1 vowel u, not "
                       "fixed side vowel a): PASS")

        # ---- Case 3: archived-style keys (no pos fields) fall back to
        #      the fixed A-B mapping (byte-identical prior behavior) ----
        trials = [
            make_trial(1, "dss_abx_natf0", "P5", "u", "b", "natf0", "b"),
        ]
        answers = ["b"]   # fixed order: 'b' = side b = vowel u
        keys = {
            "keys_separated_from_sheet": True,
            "anchor_pairs": [{"pair_id": "P5", "a_vowel": "a",
                              "b_vowel": "u"}],
            "trials": trials,
        }
        for j in range(6):
            trials.append(make_trial(2 + j, "catch", "P5", "a", "a",
                                     None, "a"))
        kd = os.path.join(tmp, "c3")
        os.makedirs(kd)
        keys_path = os.path.join(kd, "keys.json")
        with open(keys_path, "w", encoding="utf-8") as f:
            json.dump(keys, f)
        all_answers = answers + ["a", "a", "a", "a", "a", "b"]
        with open(ans_path := os.path.join(kd, "answers.json"), "w",
                  encoding="utf-8") as f:
            json.dump({"listener": "TEST", "ts": "2026-10-06T00:00:00Z",
                       "answers": [{"trial_index": i, "answer": a}
                                   for i, a in enumerate(all_answers)]}, f)
        out_path = os.path.join(kd, "out.json")
        scorer.score_abx(argparse.Namespace(
            keys=keys_path, answers=ans_path, out=out_path))
        out = json.load(open(out_path, encoding="utf-8"))
        conf = out["confusion_matrix_per_anchor_pair"]["P5"]["u"]
        assert conf["attributed"] == {"u": 1}, conf
        assert out["play_order_check"].get("note"), out["play_order_check"]
        results.append("Case3 (archived-keys fallback, position == side): "
                       "PASS")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for r in results:
        print(r)
    print("ALL SCORER POSITIONAL UNIT TESTS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
