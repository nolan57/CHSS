# -*- coding: utf-8 -*-
"""Unit tests for score_l6_dvi02.py — the registered decision logic of DR
docs/design/DSS_L6_DVI02_P2P3_Extended_Dimension_DR_2026-10-06.md section 7, exercised on
SYNTHETIC answers against the real package keys. No real listening data is
touched (scoring real answers happens only after the listening round).

Six scenarios (temp package per scenario, auto-deleted):
  1. flat_valid            — all valid, all curves flat
                           -> UNLOCALIZED_RESIDUAL(P2); UNLOCALIZED_RESIDUAL(P3)
                              + cross-pair BOTH_PAIRS_UNLOCALIZED
  2. localized_d6_p2       — P2-D6 bidirectional (D5 core flat, D7 demoted)
                           -> DIMENSION_LOCALIZED(P2, D6); UNLOCALIZED_RESIDUAL(P3)
                              + MIXED reading + D7 RECORDED_ONLY check
  3. partial_panel         — answers missing for s03/s04
                           -> NO_VERDICT_PANEL_INCOMPLETE
  4. one_way_and_invalid_path_and_continuation
                           — P2: D5 core localizes, reverse is a registered
                             degenerate (no reverse evidence) -> terminal
                             UNLOCALIZED_RESIDUAL(P2) + ONE_WAY_CANDIDATE(P2, D5),
                             D6/D7 recorded-only (stop rule is core-keyed);
                             P3: D5 core INVALID_PATH -> D6 fails -> D7
                             bidirectional -> DIMENSION_LOCALIZED(P3, D7)
  5. sessions_invalid      — s01 answered by an always-'a' responder
                           -> NO_VERDICT_SESSIONS_INVALID (s01)
  6. construction_invalid  — s03 keys tampered CONSTRUCTION_INVALID
                           -> NO_VERDICT_CONSTRUCTION_INVALID
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCORER = os.path.join(HERE, "score_l6_dvi02.py")
REAL_KEYS = os.path.join(HERE, "rq_gt_pair", "l6_dvi02", "l6_dvi02_keys")

P2 = "P2"
P3 = "P3"


def identity_ans(k):
    """Convention-I-admissible responder: identity-correct on catches, 'a'
    elsewhere (flat morph curves; P(foil|lam) = 0 at every lam)."""
    out = []
    for i, t in enumerate(k["trials"]):
        if t["kind"] == "catch":
            a = "b" if t["answer_key"] == t["foil_pos"] else "a"
        else:
            a = "a"
        out.append({"trial_index": i, "answer": a})
    return {"answers": out, "listener": "TEST", "ts": "2026-10-06T00:00:00Z",
            "semantic": "L6_DVI02_RUN", "synthetic": True}


def rule_ans(k, morph_rule):
    out = []
    for i, t in enumerate(k["trials"]):
        if t["kind"] == "catch":
            a = "b" if t["answer_key"] == t["foil_pos"] else "a"
        elif t["kind"] == "morph":
            a = morph_rule(t)
        else:
            a = "a"
        out.append({"trial_index": i, "answer": a})
    return {"answers": out, "listener": "TEST", "ts": "2026-10-06T00:00:00Z",
            "semantic": "L6_DVI02_RUN", "synthetic": True}


MONO = lambda t: "b" if t.get("lam") == 1.0 else "a"          # P0=0, P1=1
INVPATH = lambda t: "b" if t.get("lam") == 0.0 else "a"        # P0=1 > 0.35


def build_pkg(tmp, answers_by_session, tamper=None):
    pkg = os.path.join(tmp, "pkg")
    keys_dir = os.path.join(pkg, "l6_dvi02_keys")
    if os.path.exists(pkg):
        shutil.rmtree(pkg)   # scenarios share tmp; never leak prior answers
    os.makedirs(keys_dir, exist_ok=True)
    for kf in glob.glob(os.path.join(REAL_KEYS, "*_keys.json")):
        k = json.load(open(kf, encoding="utf-8"))
        sid = k["session"]
        if tamper:
            tamper(sid, k)
        with open(os.path.join(keys_dir, os.path.basename(kf)), "w",
                  encoding="utf-8") as f:
            json.dump(k, f, ensure_ascii=False, indent=1)
        if sid in answers_by_session:
            with open(os.path.join(pkg, f"{sid}_answers.json"), "w",
                      encoding="utf-8") as f:
                json.dump(answers_by_session[sid], f, indent=1)
    return pkg, keys_dir


def run_scorer(pkg, keys_dir, out_json):
    r = subprocess.run([sys.executable, "-X", "utf8", SCORER,
                        pkg, keys_dir, out_json],
                       capture_output=True, text=True, cwd=HERE)
    if r.returncode != 0:
        raise AssertionError(f"scorer failed: {r.stderr[-2000:]}")
    return json.load(open(out_json, encoding="utf-8"))


def load_all():
    out = {}
    for kf in glob.glob(os.path.join(REAL_KEYS, "*_keys.json")):
        k = json.load(open(kf, encoding="utf-8"))
        out[k["session"]] = k
    return out


def main():
    K = load_all()
    failures = []

    def check(name, cond, detail=""):
        status = "PASS" if cond else "FAIL"
        print(f"[{status}] {name} {detail}")
        if not cond:
            failures.append(name)

    with tempfile.TemporaryDirectory() as tmp:
        # ---- scenario 1: flat_valid ----
        ans = {sid: identity_ans(k) for sid, k in K.items() if k["trials"]}
        pkg, kd = build_pkg(tmp, ans)
        o = run_scorer(pkg, kd, os.path.join(tmp, "o1.json"))
        check("s1 verdict", o["verdict"] ==
              "UNLOCALIZED_RESIDUAL(P2); UNLOCALIZED_RESIDUAL(P3)", o["verdict"])
        check("s1 cross-pair", o["cross_pair_synthesis"] and
              o["cross_pair_synthesis"]["reading"] == "BOTH_PAIRS_UNLOCALIZED")
        check("s1 factorial recorded", o["factorial_sessions"].get(P2, {})
              .get("answers_present") is True)

        # ---- scenario 2: P2-D6 bidirectional localization ----
        ans = {sid: identity_ans(k) for sid, k in K.items() if k["trials"]}
        ans["s03_p2_d6_i_to_e"] = rule_ans(K["s03_p2_d6_i_to_e"], MONO)
        ans["s04_p2_d6_e_to_i"] = rule_ans(K["s04_p2_d6_e_to_i"], MONO)
        pkg, kd = build_pkg(tmp, ans)
        o = run_scorer(pkg, kd, os.path.join(tmp, "o2.json"))
        check("s2 verdict", o["verdict"] ==
              "DIMENSION_LOCALIZED(P2, D6); UNLOCALIZED_RESIDUAL(P3)",
              o["verdict"])
        pa = o["pair_adjudication"][P2]
        check("s2 candidate", pa["candidate_dim"] == "D6")
        check("s2 D5 not localizing (flat core)",
              pa["ordered_walk"]["D5"]["status"] == "ADJUDICATED_NOT_LOCALIZING")
        check("s2 D7 recorded-only", pa["ordered_walk"]["D7"]["status"]
              == "RECORDED_ONLY")
        check("s2 cross-pair mixed", o["cross_pair_synthesis"]["reading"]
              == "MIXED_ONE_LOCALIZED_ONE_RESIDUAL")

        # ---- scenario 3: partial panel ----
        ans = {sid: identity_ans(k) for sid, k in K.items() if k["trials"]}
        del ans["s03_p2_d6_i_to_e"]
        del ans["s04_p2_d6_e_to_i"]
        pkg, kd = build_pkg(tmp, ans)
        o = run_scorer(pkg, kd, os.path.join(tmp, "o3.json"))
        check("s3 verdict", o["verdict"].startswith("NO_VERDICT_PANEL_INCOMPLETE"),
              o["verdict"])
        check("s3 missing listed", set(o["missing_answer_sessions"]) ==
              {"s03_p2_d6_i_to_e", "s04_p2_d6_e_to_i"})

        # ---- scenario 4: one-way D5 (P2) + INVALID_PATH continuation (P3) ----
        ans = {sid: identity_ans(k) for sid, k in K.items() if k["trials"]}
        ans["s01_p2_d5_i_to_e"] = rule_ans(K["s01_p2_d5_i_to_e"], MONO)
        # s02 (P2-D5 reverse) is a registered degenerate package -> no answers
        ans["s07_p3_d5_o_to_u"] = rule_ans(K["s07_p3_d5_o_to_u"], INVPATH)
        ans["s11_p3_d7_o_to_u"] = rule_ans(K["s11_p3_d7_o_to_u"], MONO)
        ans["s12_p3_d7_u_to_o"] = rule_ans(K["s12_p3_d7_u_to_o"], MONO)
        pkg, kd = build_pkg(tmp, ans)
        o = run_scorer(pkg, kd, os.path.join(tmp, "o4.json"))
        pa2 = o["pair_adjudication"][P2]
        check("s4 P2 terminal", pa2["terminal"] == "UNLOCALIZED_RESIDUAL(P2)",
              pa2["terminal"])
        check("s4 P2 one-way sub-status", pa2["sub_status"] ==
              "ONE_WAY_CANDIDATE(P2, D5)", str(pa2["sub_status"]))
        check("s4 P2 D6/D7 recorded-only",
              pa2["ordered_walk"]["D6"]["status"] == "RECORDED_ONLY" and
              pa2["ordered_walk"]["D7"]["status"] == "RECORDED_ONLY")
        pa3 = o["pair_adjudication"][P3]
        check("s4 P3 terminal", pa3["terminal"] == "DIMENSION_LOCALIZED(P3, D7)",
              pa3["terminal"])
        check("s4 P3 D5 INVALID_PATH adjudicated",
              pa3["ordered_walk"]["D5"]["status"] == "ADJUDICATED_NOT_LOCALIZING")
        check("s4 P3 D6 adjudicated-not-localizing",
              pa3["ordered_walk"]["D6"]["status"] == "ADJUDICATED_NOT_LOCALIZING")
        check("s4 cross-pair mixed", o["cross_pair_synthesis"]["reading"]
              == "MIXED_ONE_LOCALIZED_ONE_RESIDUAL")

        # ---- scenario 5: sessions invalid (always-'a' responder) ----
        ans = {sid: identity_ans(k) for sid, k in K.items() if k["trials"]}
        ans["s01_p2_d5_i_to_e"] = rule_ans(
            K["s01_p2_d5_i_to_e"], lambda t: "a")
        for t_i, t in enumerate(K["s01_p2_d5_i_to_e"]["trials"]):
            if t["kind"] == "catch":
                ans["s01_p2_d5_i_to_e"]["answers"][t_i]["answer"] = "a"
        pkg, kd = build_pkg(tmp, ans)
        o = run_scorer(pkg, kd, os.path.join(tmp, "o5.json"))
        check("s5 verdict", o["verdict"] ==
              "NO_VERDICT_SESSIONS_INVALID (s01_p2_d5_i_to_e)", o["verdict"])

        # ---- scenario 6: construction invalid ----
        def tamper(sid, k):
            if sid == "s03_p2_d6_i_to_e":
                k["construction_separability"]["status"] = "CONSTRUCTION_INVALID"
        ans = {sid: identity_ans(k) for sid, k in K.items() if k["trials"]}
        pkg, kd = build_pkg(tmp, ans, tamper=tamper)
        o = run_scorer(pkg, kd, os.path.join(tmp, "o6.json"))
        check("s6 verdict", o["verdict"].startswith(
            "NO_VERDICT_CONSTRUCTION_INVALID"), o["verdict"])
        check("s6 session listed", "s03_p2_d6_i_to_e" in
              o["construction_invalid_sessions"])

    print()
    if failures:
        print("FAILED:", failures)
        return 1
    print("ALL 6 SCENARIOS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
