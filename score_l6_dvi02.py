# -*- coding: utf-8 -*-
"""L6-DVI-02 scorer — executes the registered decision logic of DR
docs/design/DSS_L6_DVI02_P2P3_Extended_Dimension_DR_2026-10-06.md (section 7).

Carried from the parent protocol (L6-DVI-01, Amendments 1-7 in force):
Amendment-5 dual-convention session validity (convention S at the ceil(5/6*n)
bar, else convention I admissible iff catches >= bar AND 'b' used at least
once AND zero 'b' on target-identity catches), DIR-1/2/3 monotonicity rules,
INVALID_PATH endpoint sanity, convention-I measurement object
P(foil-IDENTITY attribution | pair, dim, lambda).

DVI-02 additions (registered BEFORE any listening):
  - ONE dim per session; per-pair ORDERED adjudication D5 -> D6 -> D7 with
    stop-at-localization keyed to the CORE session (DR section 7 step 3):
    the first core-localizing dim becomes the candidate; later dims of that
    pair are demoted to recorded-only (reported, never adjudicated).
  - Terminal states per pair (the only permitted): DIMENSION_LOCALIZED(pair,
    dim) requires the candidate to pass DIR-1..3 in BOTH directions
    (bidirectional carrier evidence, Amendment-7 standard);
    otherwise UNLOCALIZED_RESIDUAL(pair) with the optional non-replacing
    sub-status ONE_WAY_CANDIDATE(pair, dim).
  - REVERSE_ONLY_PASS diagnostic (the one-way suspect class; DVI-01
    BIAS_FLAG adaptation; cannot fire a terminal suspension because the stop
    rule is core-keyed).
  - Cross-pair synthesis only after BOTH pairs reach a terminal state.
  - Guards: NO_VERDICT_CONSTRUCTION_INVALID (construction-separability
    failure, DR section 5a), NO_VERDICT_PANEL_INCOMPLETE (missing answers
    among adjudication sessions), NO_VERDICT_SESSIONS_INVALID.
  - Factorial (register-385) sessions and DEGENERATE_PACKAGE sessions are
    descriptive/recorded-only: they never enter the panel denominator.
"""
import glob
import json
import math
import os
import sys
from datetime import datetime, timezone

GT = "rq_gt_pair"
PKG = os.path.join(GT, "l6_dvi02")
KEYS = os.path.join(PKG, "l6_dvi02_keys")
OUT = "score_l6_dvi02_out.json"
DR = "docs/design/DSS_L6_DVI02_P2P3_Extended_Dimension_DR_2026-10-06.md"

if len(sys.argv) > 1:
    PKG = sys.argv[1]
    KEYS = os.path.join(PKG, "l6_dvi02_keys")
if len(sys.argv) > 2:
    KEYS = sys.argv[2]
if len(sys.argv) > 3:
    OUT = sys.argv[3]

PAIRS = ("P2", "P3")
DIMS = ["D5", "D6", "D7"]          # registered evaluation order (DR section 3)
DIR1_MIN_DP = 0.40
DIR2_DROP_MAX = 0.30
INVALID_PATH_P0 = 0.35


def catch_threshold(n_catches):
    """Registered validity bar >= ceil(5/6 * n) (10 catches -> 9)."""
    if n_catches <= 0:
        return 99
    return max(5, math.ceil(5 * n_catches / 6))


def wilson(k, n, z=1.959964):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (round(p, 4), round(max(0.0, c - h), 4), round(min(1.0, c + h), 4))


def dir_evaluable(curve):
    return 0.0 in curve and 1.0 in curve


def dir_rules(curve):
    """DR section 7 DIR-1/2/3 + endpoint sanity on P(foil attribution | lam).
    curve: {lam: p}. Returns the evaluation dict."""
    ev = {}
    if not dir_evaluable(curve):
        ev["dir_evaluable"] = False
        return ev
    ev["dir_evaluable"] = True
    p0, p1 = curve[0.0], curve[1.0]
    ev["DIR1_dp"] = round(p1 - p0, 4)
    ev["DIR1_pass"] = bool(p1 - p0 >= DIR1_MIN_DP)
    lams = sorted(curve)
    adj = [curve[l2] - curve[l1] for l1, l2 in zip(lams, lams[1:])]
    ev["DIR2_adjacent"] = [round(x, 4) for x in adj]
    ev["DIR2_pass"] = bool(sum(1 for x in adj if x >= 0) >= 3
                           and all(x > -DIR2_DROP_MAX for x in adj))
    ev["DIR3_pass"] = (bool(min(p0, p1) <= curve[0.5] <= max(p0, p1))
                       if 0.5 in curve else None)
    ev["endpoint_sanity_P0"] = round(p0, 4)
    ev["INVALID_PATH"] = bool(p0 > INVALID_PATH_P0)
    return ev


def main():
    keys_files = sorted(glob.glob(os.path.join(KEYS, "*_keys.json")))
    sessions = {}          # sid -> session scoring record
    missing_answers = []   # adjudication sessions without answers
    missing_keys = []
    invalid_sessions = []
    construction_invalid = []
    degenerate = []
    factorial = {}         # pair -> descriptive record

    for kf in keys_files:
        k = json.load(open(kf, encoding="utf-8"))
        sid = k["session"]
        if k.get("session_status") == "DEGENERATE_PACKAGE":
            degenerate.append({"session": sid, "pair": k.get("pair"),
                               "dim": k.get("dim"),
                               "measured": k.get("construction_separability")})
            continue
        sep_status = (k.get("construction_separability") or {}).get("status")
        if sep_status == "CONSTRUCTION_INVALID":
            construction_invalid.append(sid)
        pair, dim, kind = k["pair"], k.get("dim"), k.get("kind", "main")
        af = os.path.join(PKG, f"{sid}_answers.json")
        if kind == "factorial":
            if not os.path.exists(af):
                factorial[pair] = {"session": sid, "answers_present": False,
                                   "note": "registered factorial session "
                                           "(descriptive; not in panel "
                                           "denominator)"}
                continue
            # descriptive D5 curve at register 385 (no terminal role)
            a = json.load(open(af, encoding="utf-8"))
            ans = {x["trial_index"]: x["answer"] for x in a["answers"]}
            conv = resolve_convention(k["trials"], ans)
            factorial[pair] = {"session": sid, "answers_present": True,
                               "convention": conv["convention"],
                               "session_valid": conv["valid"],
                               "listener": a.get("listener"),
                               "note": "descriptive F0xresonance interaction "
                                       "evidence only (DR sections 5b/8)"}
            continue
        if not os.path.exists(af):
            missing_answers.append(sid)
            continue
        a = json.load(open(af, encoding="utf-8"))
        ans = {x["trial_index"]: x["answer"] for x in a["answers"]}
        conv = resolve_convention(k["trials"], ans)
        listener = a.get("listener")
        valid = conv["valid"] and listener not in (None, "")
        if not valid:
            invalid_sessions.append(sid)
        # curve for the session's single dim under the resolved convention
        cells = {}
        morph_b = []
        for i, t in enumerate(k["trials"]):
            an = ans.get(i)
            if an not in ("a", "b"):
                continue
            if t["kind"] != "morph":
                continue
            if conv["convention"] == "S":
                fa = 1 if an == t["foil_pos"] else 0
            else:
                fa = 1 if an == "b" else 0
            cells.setdefault(t["lam"], []).append(fa)
            if conv["convention"] == "I" and an == "b":
                morph_b.append({"lam": t["lam"], "trial_id": t["trial_id"]})
        curve = {lam: sum(v) / len(v) for lam, v in sorted(cells.items())}
        detail = {"curve_kn": {str(lam): f"{sum(v)}/{len(v)}"
                               for lam, v in sorted(cells.items())},
                  "curve_p": {str(lam): round(p, 4)
                              for lam, p in sorted(curve.items())},
                  "wilson": {str(lam): wilson(sum(v), len(v))
                             for lam, v in sorted(cells.items())}}
        detail.update(dir_rules(curve))
        sessions[sid] = {
            "session": sid, "pair": pair, "dim": dim, "core": k["core"],
            "direction": k["direction"], "kind": kind,
            "listener": listener, "convention": conv["convention"],
            "convention_S_catches": conv["S"], "convention_I_catches": conv["I"],
            "convention_I_detail": conv["I_detail"],
            "catch_threshold": conv["thr"], "session_valid": valid,
            "n_answered": sum(1 for v in ans.values() if v in ("a", "b")),
            "n_trials": len(k["trials"]),
            "registered_losses": [l.get("ikey") for l in
                                  k.get("stimulus_losses", [])],
            "construction_separability_status": sep_status,
            "dim_detail": detail, "morph_foil_attribution_cells": morph_b,
            "natural_control": nat_control_lines(k["trials"], ans, conv),
            "dss_probe_foil_attribution": dss_lines(k["trials"], ans, conv),
        }

    # ---- registered ordered adjudication (DR section 7) ----
    adjudication_sessions = set()   # the main sessions expected
    for kf in keys_files:
        k = json.load(open(kf, encoding="utf-8"))
        if k.get("kind", "main") == "main" and \
                k.get("session_status") != "DEGENERATE_PACKAGE":
            adjudication_sessions.add(k["session"])
    missing_sessions = sorted(set(missing_answers))

    def sess_ok(sid):
        s = sessions.get(sid)
        return bool(s and s["session_valid"] and s["construction_separability_status"]
                    != "CONSTRUCTION_INVALID")

    def cell_pass(sid):
        """True iff the session's dim passes DIR-1..3 with no INVALID_PATH."""
        s = sessions.get(sid)
        if not s or not s["session_valid"]:
            return False
        d = s["dim_detail"]
        return bool(d.get("dir_evaluable") and d.get("DIR1_pass")
                    and d.get("DIR2_pass") and d.get("DIR3_pass")
                    and not d.get("INVALID_PATH"))

    pair_out = {}
    for pair in PAIRS:
        dims_state = {}
        candidate = None
        terminal = None
        substatus = None
        for dim in DIMS:
            core_sid = next((sid for sid, s in sessions.items()
                             if s["pair"] == pair and s["dim"] == dim
                             and s["core"]), None)
            rev_sid = next((sid for sid, s in sessions.items()
                            if s["pair"] == pair and s["dim"] == dim
                            and not s["core"]), None)
            st = {"core_session": core_sid, "reverse_session": rev_sid}
            if candidate is not None:
                # stop-at-localization (DR section 7 step 3): later dims are
                # reported (the sessions were listened to) but never adjudicated
                st["status"] = "RECORDED_ONLY"
                st["reason"] = (f"stop-at-localization: {candidate} is the "
                                f"pair candidate")
                dims_state[dim] = st
                continue
            if core_sid is None:
                st["status"] = "NOT_EVALUABLE"
                st["reason"] = ("core session missing from the package "
                                "(degenerate package / registered loss)")
                dims_state[dim] = st
                continue
            if not sess_ok(core_sid):
                st["status"] = "NOT_EVALUABLE"
                st["reason"] = "core session invalid or construction-invalid"
                dims_state[dim] = st
                continue
            rev_ok = bool(rev_sid and sess_ok(rev_sid))
            rev_note = None if rev_ok else \
                ("reverse session missing/invalid/degenerate — bidirectional "
                 "evidence unavailable for this dim")
            cp = cell_pass(core_sid)
            rp = cell_pass(rev_sid) if rev_ok else False
            st["core_pass"] = cp
            st["reverse_pass"] = rp if rev_ok else None
            st["reverse_evidence"] = "evaluable" if rev_ok else "unavailable"
            if cp:
                candidate = dim
                if rp:
                    terminal = f"DIMENSION_LOCALIZED({pair}, {dim})"
                    st["status"] = "ADJUDICATED_LOCALIZING_BIDIRECTIONAL"
                else:
                    terminal = f"UNLOCALIZED_RESIDUAL({pair})"
                    substatus = f"ONE_WAY_CANDIDATE({pair}, {dim})"
                    st["status"] = "ADJUDICATED_ONE_WAY"
                    st["reverse_note"] = rev_note
                # no break: later dims are labeled RECORDED_ONLY by the loop
            elif rev_ok and sessions[rev_sid]["dim_detail"].get("dir_evaluable") \
                    and cell_pass(rev_sid):
                st["status"] = "ADJUDICATED_REVERSE_ONLY_PASS"
                st["note"] = "one-way suspect class (recorded diagnostic)"
            else:
                st["status"] = "ADJUDICATED_NOT_LOCALIZING"
                if rev_note:
                    st["reverse_note"] = rev_note
            dims_state[dim] = st
        if candidate is None and terminal is None:
            terminal = f"UNLOCALIZED_RESIDUAL({pair})"
        pair_out[pair] = {"ordered_walk": dims_state, "candidate_dim": candidate,
                          "terminal": terminal, "sub_status": substatus}

    # ---- guards (DR section 7) ----
    verdict = None
    if construction_invalid:
        verdict = ("NO_VERDICT_CONSTRUCTION_INVALID (" +
                   ", ".join(sorted(construction_invalid)) + ")")
    elif missing_answers:
        verdict = (f"NO_VERDICT_PANEL_INCOMPLETE ({len(adjudication_sessions) -
                    len(missing_answers)}/{len(adjudication_sessions)} "
                   f"adjudication sessions answered; missing: " +
                   ", ".join(missing_answers) + ")")
    elif invalid_sessions:
        verdict = "NO_VERDICT_SESSIONS_INVALID (" + ", ".join(sorted(invalid_sessions)) + ")"
    else:
        both_terminal = all(pair_out[p]["terminal"] for p in PAIRS)
        if both_terminal:
            terms = {p: pair_out[p]["terminal"] for p in PAIRS}
            loc = [p for p in PAIRS if terms[p].startswith("DIMENSION_LOCALIZED")]
            if len(loc) == 2:
                d2 = terms[loc[0]].split(", ")[1][:-1]
                d1 = terms[loc[1]].split(", ")[1][:-1]
                reading = ("SAME_DIMENSION_CARRIER" if d1 == d2
                           else "PAIR_SPECIFIC_CARRIERS")
            elif len(loc) == 1:
                reading = "MIXED_ONE_LOCALIZED_ONE_RESIDUAL"
            else:
                reading = "BOTH_PAIRS_UNLOCALIZED"
            verdict = (f"{terms['P2']}; {terms['P3']}")
            pair_out["_cross_pair_synthesis"] = {
                "emitted": True, "reading": reading, "note":
                    "descriptive synthesis (DR section 7 step 5); both pairs "
                    "terminal"}
        else:
            verdict = "NO_VERDICT_INCOMPLETE_ADJUDICATION"

    out = {"scorer": "L6-DVI-02 registered decision logic (DR section 7): "
                     "per-pair ordered adjudication D5->D6->D7 with "
                     "stop-at-localization keyed to the core session; "
                     "bidirectional DIMENSION_LOCALIZED terminal; "
                     "Amendment-5 dual-convention session validity carried",
           "date": datetime.now(timezone.utc).isoformat(),
           "governing_dr": DR, "package_registered_at_head": "b0b75ac",
           "single_listener_pilot": "directional only (existing convention)",
           "sessions": sessions,
           "missing_answer_sessions": missing_answers,
           "invalid_sessions": invalid_sessions,
           "construction_invalid_sessions": construction_invalid,
           "degenerate_packages": degenerate,
           "factorial_sessions": factorial,
           "pair_adjudication": {p: v for p, v in pair_out.items()
                                 if p in PAIRS},
           "cross_pair_synthesis": pair_out.get("_cross_pair_synthesis"),
           "verdict": verdict}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", OUT)
    for sid, s in sorted(sessions.items()):
        d = s["dim_detail"]
        print(sid, "conv:", s["convention"], "valid:", s["session_valid"],
              "I:", s["convention_I_catches"], "curve:", d.get("curve_kn"),
              "DIR1:", d.get("DIR1_pass"), d.get("DIR1_dp"),
              "INVALID_PATH:", d.get("INVALID_PATH"))
    for p in PAIRS:
        print(p, "->", pair_out[p]["terminal"],
              pair_out[p].get("sub_status") or "")
    print("cross-pair:", pair_out.get("_cross_pair_synthesis"))
    print("VERDICT:", verdict)
    return 0


def resolve_convention(trials, ans):
    """Amendment-5 dual-convention session validity (carried)."""
    s_ok = s_n = i_ok = i_n = b_used = b_on_tgt = 0
    i_foil_ok = i_foil_n = i_tgt_ok = i_tgt_n = 0
    for i, t in enumerate(trials):
        an = ans.get(i)
        if an not in ("a", "b") or t["kind"] != "catch":
            continue
        s_n += 1
        if an == t["answer_key"]:
            s_ok += 1
        foil_id = (t["answer_key"] == t["foil_pos"])
        i_n += 1
        if (an == "b") == foil_id:
            i_ok += 1
        if an == "b":
            b_used += 1
            if not foil_id:
                b_on_tgt += 1
        if foil_id:
            i_foil_n += 1
            i_foil_ok += 1 if an == "b" else 0
        else:
            i_tgt_n += 1
            i_tgt_ok += 1 if an == "a" else 0
    thr = catch_threshold(s_n)
    convention = None
    if s_n and s_ok >= thr:
        convention = "S"
    elif i_n and i_ok >= thr and b_used >= 1 and b_on_tgt == 0:
        convention = "I"
    return {"convention": convention, "valid": convention is not None,
            "thr": thr, "S": f"{s_ok}/{s_n}", "I": f"{i_ok}/{i_n}",
            "I_detail": {"foil_identity_catches": f"{i_foil_ok}/{i_foil_n}",
                         "target_identity_catches": f"{i_tgt_ok}/{i_tgt_n}",
                         "b_on_target_identity_catch": b_on_tgt}}


def nat_control_lines(trials, ans, conv):
    out = []
    for i, t in enumerate(trials):
        an = ans.get(i)
        if an not in ("a", "b") or t["kind"] != "nat_ctrl":
            continue
        fa = 1 if (an == t["foil_pos"] if conv["convention"] == "S"
                   else an == "b") else 0
        out.append({"lam": t["lam"], "foil_attribution": fa,
                    "answer_key": t.get("answer_key")})
    return sorted(out, key=lambda r: (r["lam"],))


def dss_lines(trials, ans, conv):
    out = []
    for i, t in enumerate(trials):
        an = ans.get(i)
        if an not in ("a", "b") or t["kind"] != "dss":
            continue
        fa = 1 if (an == t["foil_pos"] if conv["convention"] == "S"
                   else an == "b") else 0
        out.append({"pitch": t.get("pitch"), "foil_attribution": fa})
    return sorted(out, key=lambda r: str(r["pitch"]))


if __name__ == "__main__":
    raise SystemExit(main())
