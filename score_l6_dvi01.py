# -*- coding: utf-8 -*-
"""L6-DVI-01 scorer — executes the registered decision logic (DR section 7)
with the Amendment-5 dual-convention session-validity rule.

Amendment 5 (registered in the DR, post-first-listening): each session is
first scored under the sheet-side convention S (correct iff answer ==
answer_key); if catches < 5/6 it is re-scored under the identity convention I
('a' := target-word attribution, 'b' := foil-word attribution), admissible
only if catches >= 5/6 under I AND 'b' is used at least once AND zero 'b'
falls on target-identity catches (a side-blind stereotypy caps at 3/6 under I
because the three foil-identity catches demand the button a side-blind
strategy cannot know to press). If neither convention is admissible the
session is INVALID.

All scored (morph) curves are computed under the RESOLVED convention; under I
the curve is P(answer='b' | dim, lambda) = P(foil-IDENTITY attribution),
which is the DR section-6 measurement object (the A/B side is mechanical).
DIR-1/2/3, endpoint sanity, INVALID_PATH, and the section-7 verdict table
apply verbatim, unchanged. Cells missing lambda=1 (registered s3 stimulus
losses) are reported as not evaluable per DIR-1, never silently imputed.
Natural-control and DSS-probe lines are descriptive only.
"""
import json
import math
import os
import sys
import glob
from datetime import datetime, timezone

GT = "rq_gt_pair"
PKG = os.path.join(GT, "l6_dvi01")
KEYS = os.path.join(PKG, "l6_dvi01_keys")
OUT = "score_l6_dvi01_out.json"
DR = "docs/design/DSS_L6_DVI01_Dimension_Isolation_ABX_DR_2026-10-06.md"

# Optional CLI overrides for re-scored package generations (v2 panel sheets):
#   python -X utf8 score_l6_dvi01.py [pkg_dir] [keys_dir] [out_json]
if len(sys.argv) > 1:
    PKG = sys.argv[1]
    KEYS = os.path.join(PKG, "l6_dvi01_keys")
if len(sys.argv) > 2:
    KEYS = sys.argv[2]
if len(sys.argv) > 3:
    OUT = sys.argv[3]

CORE = {"s1_p1_e_to_a", "s3_p2_i_to_e", "s5_p3_o_to_u"}
REVERSE = {"s2_p1_a_to_e", "s4_p2_e_to_i", "s6_p3_u_to_o"}
DIMS = ["D1", "D3", "D2"]


def catch_threshold(n_catches):
    """Registered validity bar >= 5/6, scaled with the catch count
    (v1: 6 catches -> 5; v2 panel sheets: 10 catches -> 9). Same ~83% bar."""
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


def main():
    sessions = {}
    all_valid = True
    for kf in sorted(glob.glob(os.path.join(KEYS, "*_keys.json"))):
        k = json.load(open(kf, encoding="utf-8"))
        sid = k["session"]
        af = os.path.join(PKG, f"{sid}_answers.json")
        if not os.path.exists(af):
            print(f"MISSING answers for {sid}")
            all_valid = False
            continue
        a = json.load(open(af, encoding="utf-8"))
        ans = {x["trial_index"]: x["answer"] for x in a["answers"]}
        listener = a.get("listener")
        trials = k["trials"]
        n_ans = sum(1 for i in range(len(trials)) if ans.get(i) in ("a", "b"))

        # ---- Amendment-5 dual-convention catch scoring ----
        s_ok = s_n = 0            # convention S (sheet-side)
        i_ok = i_n = 0            # convention I (identity)
        i_foil_n = i_foil_ok = 0
        i_tgt_n = i_tgt_ok = 0
        b_used = 0
        b_on_tgt_catch = 0
        for i, t in enumerate(trials):
            an = ans.get(i)
            if an not in ("a", "b"):
                continue
            if t["kind"] == "catch":
                s_n += 1
                if an == t["answer_key"]:
                    s_ok += 1
                foil_id = (t["answer_key"] == t["foil_pos"])
                i_n += 1
                if foil_id:
                    i_foil_n += 1
                    if an == "b":
                        i_foil_ok += 1
                    else:
                        pass
                else:
                    i_tgt_n += 1
                    if an == "a":
                        i_tgt_ok += 1
                    if an == "b":
                        b_on_tgt_catch += 1
                if (an == "b") == foil_id:
                    i_ok += 1
                if an == "b":
                    b_used += 1
        conv_s = f"{s_ok}/{s_n}"
        conv_i = f"{i_ok}/{i_n}"
        # resolve convention (Amendment-5 rule 1); validity bar scales with
        # the catch count (5/6 -> v1:5, v2 panel sheets (10 catches): 9)
        thr = catch_threshold(s_n)
        if s_n > 0 and s_ok >= thr:
            convention = "S"
        elif (i_n > 0 and i_ok >= thr and b_used >= 1 and b_on_tgt_catch == 0):
            convention = "I"
        else:
            convention = None
        sess_valid = (listener not in (None, "")) and convention is not None
        if not sess_valid:
            all_valid = False

        # ---- scored trials under the RESOLVED convention ----
        # foil attribution: S -> answer == foil_pos ; I -> answer == 'b'
        morph = {}   # (dim, lam) -> [foil_attr...]
        nat = []     # (lam, foil_attr, expected)
        dss = []     # (pitch, foil_attr)
        side = {"a": 0, "b": 0}
        morph_b_cells = []  # record any 'b' on morph trials (diagnostic)
        for i, t in enumerate(trials):
            an = ans.get(i)
            if an not in ("a", "b"):
                continue
            side[an] += 1
            if t["kind"] == "catch":
                continue
            if convention == "S":
                fa = 1 if an == t["foil_pos"] else 0
            else:
                fa = 1 if an == "b" else 0
            if t["kind"] == "morph":
                morph.setdefault((t["dim"], t["lam"]), []).append(fa)
                if convention == "I" and an == "b":
                    morph_b_cells.append({"dim": t["dim"], "lam": t["lam"],
                                          "trial_id": t["trial_id"]})
            elif t["kind"] == "nat_ctrl":
                nat.append((t["lam"], fa, t.get("answer_key")))
            elif t["kind"] == "dss":
                dss.append((t.get("pitch"), fa))

        # per-dim P(lambda)
        dims_out = {}
        for dim in DIMS:
            pts = {lam: vs for (d2, lam), vs in morph.items() if d2 == dim}
            lams = sorted(pts)
            curve = {str(lam): {"k": sum(pts[lam]), "n": len(pts[lam]),
                                "wilson": wilson(sum(pts[lam]), len(pts[lam]))}
                     for lam in lams}
            ev = {"curve": curve, "dir_evaluable": 1.0 in pts}
            if 1.0 in pts and 0.0 in pts:
                p = {lam: (sum(v) / len(v) if v else None) for lam, v in pts.items()}
                p0, p1 = p[0.0], p[1.0]
                ev["DIR1_pass"] = bool(p1 - p0 >= 0.40)
                ev["DIR1_dp"] = round(p1 - p0, 4)
                adj = [p.get(l2, p.get(l1)) - p[l1]
                       for l1, l2 in zip(lams, lams[1:]) if l1 in p and l2 in p]
                drops = [x for x in adj if x < 0]
                ev["DIR2_pass"] = bool(sum(1 for x in adj if x >= 0) >= 3 and
                                       all(x > -0.30 for x in drops))
                ev["DIR2_adjacent"] = [round(x, 4) for x in adj]
                if 0.5 in p:
                    ev["DIR3_pass"] = bool(min(p0, p1) <= p[0.5] <= max(p0, p1))
                    ev["DIR3_p05"] = round(p[0.5], 4)
                else:
                    ev["DIR3_pass"] = None
                ev["endpoint_sanity_P0"] = round(p0, 4)
                ev["INVALID_PATH"] = bool(k["core"] and p0 > 0.35)
            dims_out[dim] = ev
        sessions[sid] = {
            "listener": listener, "n_answered": n_ans, "n_trials": len(trials),
            "convention": convention,
            "convention_S_catches": conv_s,
            "convention_I_catches": conv_i,
            "catch_threshold": thr,
            "convention_I_detail": {
                "foil_identity_catches": f"{i_foil_ok}/{i_foil_n}",
                "target_identity_catches": f"{i_tgt_ok}/{i_tgt_n}",
                "b_on_target_identity_catch": b_on_tgt_catch,
            },
            "session_valid": sess_valid,
            "side_balance": side, "core": k["core"], "pair": k["pair"],
            "direction": k["direction"],
            "registered_losses": [l["ikey"] for l in k.get("stimulus_losses", [])],
            "dims": dims_out,
            "morph_foil_attribution_cells": morph_b_cells,
            "natural_control": [
                {"lam": lam, "foil_attribution": fa, "answer_key": exp}
                for (lam, fa, exp) in sorted(nat)],
            "dss_probe_foil_attribution": [
                {"pitch": p2, "foil_attribution": fa} for (p2, fa) in sorted(dss)],
        }

    # ---- verdict per DR section 7 (curves under the resolved convention) ----
    # PARTIAL-panel guard: missing sessions are skipped from the verdict; any
    # missing session forces a non-terminal verdict (DR requires all core+reverse
    # sessions for terminal states).
    missing_sessions = sorted((set(CORE) | set(REVERSE)) - set(sessions))
    core_pass = {d: [] for d in DIMS}
    core_dir_detail = {}
    for sid in sorted(CORE):
        if sid not in sessions:
            continue
        s = sessions[sid]
        for dim in DIMS:
            ev = s["dims"][dim]
            ok = ev["dir_evaluable"] and ev.get("DIR1_pass") and ev.get("DIR2_pass") \
                 and ev.get("DIR3_pass") and not ev.get("INVALID_PATH")
            core_pass[dim].append(bool(ok))
            core_dir_detail[f"{sid}:{dim}"] = {
                "pass": bool(ok),
                "DIR1": ev.get("DIR1_pass"), "DIR2": ev.get("DIR2_pass"),
                "DIR3": ev.get("DIR3_pass"),
                "INVALID_PATH": ev.get("INVALID_PATH"),
                "dir_evaluable": ev["dir_evaluable"]}
    rev_pass = {d: [] for d in DIMS}
    for sid in sorted(REVERSE):
        if sid not in sessions:
            continue
        s = sessions[sid]
        for dim in DIMS:
            ev = s["dims"][dim]
            ok = ev["dir_evaluable"] and ev.get("DIR1_pass") and ev.get("DIR2_pass") \
                 and ev.get("DIR3_pass") and not ev.get("INVALID_PATH")
            rev_pass[dim].append(bool(ok))

    n_core_pass = {d: sum(core_pass[d]) for d in DIMS}
    localized = [d for d in DIMS if n_core_pass[d] >= 2]
    per_direction = {sid: [d for d in DIMS if core_dir_detail.get(f"{sid}:{d}", {}).get("pass")]
                     for sid in sorted(CORE)}
    multi = any(len(v) >= 2 for v in per_direction.values())
    bias = any(sum(rev_pass[d]) >= 2 and n_core_pass[d] <= 1 for d in DIMS)

    core_valid = all(sessions[s]["session_valid"] for s in sessions
                     if s in CORE)
    partial_panel = bool(missing_sessions) or not all_valid
    if partial_panel:
        # DR: terminal states require ALL core+reverse sessions present and
        # valid; a partial panel emits per-session curves only.
        verdict = (f"NO_VERDICT_PANEL_INCOMPLETE ({len(sessions)}/"
                   f"{len(set(CORE) | set(REVERSE))} sessions; missing: "
                   + ", ".join(missing_sessions) + ")")
    elif not core_valid:
        # DR section 6 + Amendment 5: neither convention admissible -> session
        # INVALID; with core sessions invalid no terminal state may be issued
        # (PR-8 precedent: archived INVALID, no verdict, diagnosis + re-run).
        verdict = "NO_VERDICT_SESSIONS_INVALID"
    elif localized and not bias:
        if len(localized) == 1 and not multi:
            verdict = f"DIMENSION_LOCALIZED({localized[0]})"
        elif len(localized) >= 2 and multi:
            verdict = "MULTI_DIMENSIONAL_RESIDUAL"
        else:
            verdict = "MULTI_DIMENSIONAL_RESIDUAL" if multi else \
                      f"DIMENSION_LOCALIZED({localized[0]})"
    elif bias:
        verdict = "BIAS_FLAG + UNLOCALIZED_RESIDUAL"
    else:
        verdict = "UNLOCALIZED_RESIDUAL"

    out = {
        "scorer": "L6-DVI-01 registered decision logic (DR section 7) with "
                  "Amendment-5 dual-convention rule (DR section 15); scorer "
                  "written AFTER package, rules registered BEFORE any listening "
                  "(A5 dual-convention registered post-first-listening per DR "
                  "section 15, admissibility fixed from catch-structure only)",
        "date": datetime.now(timezone.utc).isoformat(),
        "governing_dr": DR, "package_commit": "92f989c",
        "supersedes_convention_S_scoring": "3f3681c (NO_VERDICT_SESSIONS_INVALID "
            "under the sheet-side convention; on record, not erased)",
        "single_listener_pilot": "directional only (existing convention)",
        "sessions": sessions,
        "core_dir_detail": core_dir_detail,
        "core_pass_counts": n_core_pass,
        "reverse_pass_counts": {d: sum(rev_pass[d]) for d in DIMS},
        "all_sessions_valid": all_valid,
        "verdict": verdict,
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", OUT)
    for sid, s in sessions.items():
        print(sid, "conv:", s["convention"], "valid:", s["session_valid"],
              "S:", s["convention_S_catches"], "I:", s["convention_I_catches"],
              "I-detail:", s["convention_I_detail"], "side:", s["side_balance"])
        for dim in DIMS:
            ev = s["dims"][dim]
            curve = {lam: f"{v['k']}/{v['n']}" for lam, v in ev["curve"].items()}
            print("   ", dim, curve,
                  "DIR1:", ev.get("DIR1_pass"), ev.get("DIR1_dp"),
                  "DIR2:", ev.get("DIR2_pass"), "DIR3:", ev.get("DIR3_pass"),
                  "INVALID_PATH:", ev.get("INVALID_PATH"),
                  "" if ev["dir_evaluable"] else "(lambda=1 lost - not evaluable)")
    print("core_pass:", n_core_pass, "verdict:", verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
