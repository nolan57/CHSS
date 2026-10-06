# -*- coding: utf-8 -*-
"""L6-DVI-01 scorer — executes the registered decision logic (DR section 7).

Reads the six session answer files + keys, computes per (session, dim, lambda)
P(foil-side attribution) pooled over reps, applies DIR-1/2/3 with the
registered session-validity and endpoint-sanity gates, and emits the three
permitted terminal states (DIMENSION_LOCALIZED / MULTI_DIMENSIONAL_RESIDUAL /
UNLOCALIZED_RESIDUAL, +BIAS_FLAG). Cells missing lambda=1 (registered s3
stimulus losses) are reported as not evaluable per DIR-1, never silently
imputed. Natural-control and DSS-probe lines are descriptive only.
"""
import json
import os
import glob
from datetime import datetime, timezone

GT = "rq_gt_pair"
PKG = os.path.join(GT, "l6_dvi01")
KEYS = os.path.join(PKG, "l6_dvi01_keys")
OUT = "score_l6_dvi01_out.json"
DR = "docs/design/DSS_L6_DVI01_Dimension_Isolation_ABX_DR_2026-10-06.md"

CORE = {"s1_p1_e_to_a", "s3_p2_i_to_e", "s5_p3_o_to_u"}
REVERSE = {"s2_p1_a_to_e", "s4_p2_e_to_i", "s6_p3_u_to_o"}
DIMS = ["D1", "D3", "D2"]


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
        # catches
        catch_ok = catch_n = 0
        morph = {}   # (dim, lam) -> [foil_attr...]
        nat = []     # (lam, foil_attr, expected)
        dss = []     # (pitch, foil_attr)
        side = {"a": 0, "b": 0}
        for i, t in enumerate(trials):
            an = ans.get(i)
            if an not in ("a", "b"):
                continue
            side[an] += 1
            if t["kind"] == "catch":
                catch_n += 1
                if an == t["answer_key"]:
                    catch_ok += 1
            elif t["kind"] == "morph":
                fa = 1 if an == t["foil_pos"] else 0
                morph.setdefault((t["dim"], t["lam"]), []).append(fa)
            elif t["kind"] == "nat_ctrl":
                # foil-side attribution of the processed anchor
                fa = 1 if an == t["foil_pos"] else 0
                nat.append((t["lam"], fa, t.get("answer_key")))
            elif t["kind"] == "dss":
                dss.append((t.get("pitch"), 1 if an == t["foil_pos"] else 0))
        sess_valid = (listener not in (None, "")) and catch_n > 0 and \
                     catch_ok >= 5 and catch_ok == catch_n  # sheet hard-blocks; all answered
        sess_valid = (listener not in (None, "")) and catch_ok >= 5
        if not sess_valid:
            all_valid = False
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
            "catches": f"{catch_ok}/{catch_n}", "session_valid": sess_valid,
            "side_balance": side, "core": k["core"], "pair": k["pair"],
            "direction": k["direction"],
            "registered_losses": [l["ikey"] for l in k.get("stimulus_losses", [])],
            "dims": dims_out,
            "natural_control": [
                {"lam": lam, "foil_attribution": fa, "expected_side": exp}
                for (lam, fa, exp) in sorted(nat)],
            "dss_probe_foil_attribution": [
                {"pitch": p2, "foil_attribution": fa} for (p2, fa) in sorted(dss)],
        }

    # ---- verdict per DR section 7 ----
    core_pass = {d: [] for d in DIMS}
    core_dir_detail = {}
    for sid in sorted(CORE):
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
        s = sessions[sid]
        for dim in DIMS:
            ev = s["dims"][dim]
            ok = ev["dir_evaluable"] and ev.get("DIR1_pass") and ev.get("DIR2_pass") \
                 and ev.get("DIR3_pass") and not ev.get("INVALID_PATH")
            rev_pass[dim].append(bool(ok))

    n_core_pass = {d: sum(core_pass[d]) for d in DIMS}
    # same-dimension criterion: >= 2 of 3 core directions
    localized = [d for d in DIMS if n_core_pass[d] >= 2]
    # multi-dimensional: >= 2 dimensions pass on the same core direction
    per_direction = {sid: [d for d in DIMS if core_dir_detail[f"{sid}:{d}"]["pass"]]
                     for sid in sorted(CORE)}
    multi = any(len(v) >= 2 for v in per_direction.values())
    bias = any(sum(rev_pass[d]) >= 2 and n_core_pass[d] <= 1 for d in DIMS)

    core_valid = all(sessions[s]["session_valid"] for s in sorted(CORE))
    if not all_valid or not core_valid:
        # DR section 6: catches >= 5/6 required, else session INVALID. With the
        # core sessions invalid no terminal state may be issued (PR-8
        # precedent: archived INVALID, no verdict, diagnosis + re-run).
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
        "scorer": "L6-DVI-01 registered decision logic (DR section 7); "
                  "scorer written AFTER package, rules registered BEFORE any listening",
        "date": datetime.now(timezone.utc).isoformat(),
        "governing_dr": DR, "package_commit": "92f989c",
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
        print(sid, "valid:", s["session_valid"], "catches:", s["catches"],
              "side:", s["side_balance"])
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
