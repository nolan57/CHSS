# -*- coding: utf-8 -*-
"""verify_p7_2s_perchar: Path-7 X1 — per-char diagnostic run (plan R8).

Owner ruling 2026-10-10 (consonant plan §8): X1 first; X2/X3/X4 locked.
X1 answers "where do the errors concentrate" BEFORE any spec-completion
spend: covered vs bare-vowel-fallback subsets, per-initial recall, and
predicted-class marginals (the evaluation-mapping check). The labial
0.000 anomaly is an observation here; root-cause judgment stays with the
registered decision matrix (consonant plan §4 X1), not with this script.

Protocol identity with P7-2 run 2 is enforced by REUSING
verify_p7_2_rendered's render/feature/kNN functions (R6 render + R7
acceptance, kNN k=3, real-only z-score, no rendered refit) and by the
fail-closed pre-run freeze verification V1–V3:

  V1 frozen instrument   P7-1 evidence verdict PASS, sha16 == the value
                         recorded by C-INV-0, protocol pins (k, cv, classes)
  V2 frozen sample map   p7_testset sha16 == 7df45416cad4b806; every row's
                         ini_group re-derived from ini; label sets match
  V3 runtime contract    renderer/runtime file shas recorded; R6/R7
                         constants equal the P7-2 evidence protocol block

Execution-validity gates (measurement only; accuracy stays baseline):
  X1-S scorable >= 0.90 · X1-R determinism 8/8 · X1-C dump completeness
  X1-D exact reproduction of the P7-2 run-2 confusion matrices + rounded
       accuracies (deterministic re-render; mismatch voids X1)

Writes verify_p7_2s_perchar_out.json.
"""
import hashlib
import json
import os
import sys
import time
import warnings

import numpy as np

warnings.filterwarnings("ignore")
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import verify_p7_2_rendered as p2                    # noqa: E402
import verify_p7_0_testset as p0                     # noqa: E402
import render_characters as rc                       # noqa: E402
import verify_p7_1_instrument as p1                  # noqa: E402

TESTSET = os.path.join(BASE, "p7_testset.json")
P71_OUT = os.path.join(BASE, "verify_p7_1_instrument_out.json")
P72_OUT = os.path.join(BASE, "verify_p7_2_rendered_out.json")
CINV_OUT = os.path.join(BASE, "analyze_consonant_coverage_out.json")
RC_PATH = os.path.join(BASE, "render_characters.py")
DSSR_PATH = os.path.join(BASE, "dss_runtime.py")
OUT = os.path.join(BASE, "verify_p7_2s_perchar_out.json")

TESTSET_SHA_PIN = "7df45416cad4b806"
MIN_SCORABLE = 0.90
DETERMINISM_N = 8


def sha16(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def main():
    t0 = time.time()

    # ---------- V1: frozen instrument --------------------------------
    if not (os.path.exists(P71_OUT) and os.path.exists(CINV_OUT)
            and os.path.exists(P72_OUT)):
        print("[x1] ABORT: required evidence file missing (V1)")
        return 1
    with open(P71_OUT, encoding="utf-8") as f:
        p71 = json.load(f)
    with open(CINV_OUT, encoding="utf-8") as f:
        cinv = json.load(f)
    with open(P72_OUT, encoding="utf-8") as f:
        p72 = json.load(f)
    v1_ok = True
    v1_detail = []
    if not p71.get("verdict", {}).get("pass"):
        v1_ok = False
        v1_detail.append("P7-1 verdict not PASS")
    p71_sha = sha16(P71_OUT)
    if p71_sha != cinv["authority"]["p7_1_sha16"]:
        v1_ok = False
        v1_detail.append(f"P7-1 evidence sha {p71_sha} != C-INV-0 "
                         f"{cinv['authority']['p7_1_sha16']}")
    if p71.get("protocol", {}).get("knn_k") != 3:
        v1_ok = False
        v1_detail.append("P7-1 knn_k != 3")
    tf = p71["tiers"]["tier_f_nucleus"]
    ti = p71["tiers"]["tier_i_inigroup"]
    if not (tf["cv_acc"] >= 0.70 and ti["cv_acc"] >= 0.55):
        v1_ok = False
        v1_detail.append("P7-1 cv below thresholds")
    v1_detail.append(f"sha {p71_sha}; cv F {tf['cv_acc']} / I {ti['cv_acc']}")
    print(f"[x1] V1 instrument {'OK' if v1_ok else 'FAIL'}: "
          f"{'; '.join(v1_detail)}", flush=True)

    # ---------- V2: frozen sample mapping ----------------------------
    with open(TESTSET, encoding="utf-8") as f:
        ts = json.load(f)
    holdout = ts["holdout"]
    v2_ok = sha16(TESTSET) == TESTSET_SHA_PIN
    v2_detail = [f"testset sha {sha16(TESTSET)} (pin {TESTSET_SHA_PIN})"]
    if not v2_ok:
        v2_detail.append("TESTSET SHA MISMATCH")
    bad_map = []
    for r in holdout:
        expect = p0.INIT_GROUP.get(r["ini"], "zero" if r["ini"] == "" else None)
        if r["ini_group"] != expect:
            bad_map.append(r["char"])
    scored = [r for r in holdout if r["nucleus"] in p1.FINALS6]
    if bad_map or len(holdout) != 517 or len(scored) != 514:
        v2_ok = False
    v2_detail.append(f"holdout {len(holdout)} scored {len(scored)}; "
                     f"label-mapping re-derivation mismatches {len(bad_map)}")
    print(f"[x1] V2 sample-map {'OK' if v2_ok else 'FAIL'}: "
          f"{'; '.join(v2_detail)}", flush=True)

    # ---------- V3: runtime contract ---------------------------------
    rc_sha, dssr_sha = sha16(RC_PATH), sha16(DSSR_PATH)
    proto = p72.get("protocol", {})
    v3_ok = True
    v3_detail = []
    for name, got, want in [
        ("SEED", p2.SEED, 20261010),
        ("PREFIX_S", p2.PREFIX_S, 0.140),
        ("ONSET_S", p2.ONSET_S, 0.115),
        ("K", p2.K, 3),
        ("MIN_SCORABLE(p2)", p2.MIN_SCORABLE, 0.90),
        ("Args.f0", p2.Args.f0, 200.0),
        ("Args.vow_dur", p2.Args.vow_dur, 220.0),
        ("Args.citation", p2.Args.citation, True),
        ("proto.plan_revision", proto.get("plan_revision"), "R7"),
        ("proto.knn_k", proto.get("knn_k"), 3),
        ("proto.thr.S", proto.get("thresholds", {}).get("P7-2-S"), 0.90),
        ("classes_match", p72.get("metrics", {}).get("classes", {})
         .get("ini_group"), list(p1.GROUPS)),
    ]:
        if got != want:
            v3_ok = False
            v3_detail.append(f"{name}: {got} != {want}")
    v3_detail.insert(0, f"rc sha {rc_sha}; dss_runtime sha {dssr_sha}")
    p72_base = {
        "acc_nucleus": p72["metrics"]["acc_nucleus"],
        "acc_ini_group": p72["metrics"]["acc_ini_group"],
        "confusion_f": p72["metrics"]["confusion_nucleus_rows_true"],
        "confusion_i": p72["metrics"]["confusion_inigroup_rows_true"],
    }
    print(f"[x1] V3 contract {'OK' if v3_ok else 'FAIL'}: "
          f"{'; '.join(v3_detail)}", flush=True)

    if not (v1_ok and v2_ok and v3_ok):
        print("[x1] ABORT: freeze verification failed — no rendering done")
        return 1

    # ---------- instrument (same block as P7-2 run 2) ----------------
    anns, tf_all, ti_all = p1.collect_candidates()
    tf_sel, _ = p1.select(tf_all, p1.CAP_F)
    ti_sel, _ = p1.select(ti_all, p1.CAP_I)
    cls_f = {c: i for i, c in enumerate(p1.FINALS6)}
    cls_i = {c: i for i, c in enumerate(p1.GROUPS)}
    Xf, yf, Xi, yi = [], [], [], []
    for c in tf_sel:
        ysig = p1.read_span(c["wav"], c["s"], c["e"])
        f = p1.tier_f_feat(ysig) if ysig is not None else None
        if f is not None:
            Xf.append(f)
            yf.append(cls_f[c["cls"]])
    for c in ti_sel:
        ysig = p1.read_span(c["wav"], c["t0"] - 0.140, c["t0"] + 0.100)
        if ysig is not None and len(ysig) > int(0.200 * p1.SR):
            ysig = ysig[: int(0.200 * p1.SR)]
        f = p1.tier_i_feat(ysig)
        if f is not None:
            Xi.append(f)
            yi.append(cls_i[c["cls"]])
    Xf, yf = np.asarray(Xf, np.float64), np.asarray(yf)
    Xi, yi = np.asarray(Xi, np.float64), np.asarray(yi)
    exp_f, exp_i = tf["n"], ti["n"]
    if len(Xf) != exp_f or len(Xi) != exp_i:
        print(f"[x1] ABORT: train population mismatch (F {len(Xf)} != "
              f"{exp_f}, I {len(Xi)} != {exp_i})")
        return 1
    print(f"[x1] instrument: Tier-F {len(Xf)} / Tier-I {len(Xi)} "
          f"(ties P7-1 evidence)", flush=True)

    # ---------- render + per-char dump (P7-2 loop + rows) ------------
    rc.load_assets()
    onkeys = set(json.load(open(os.path.join(BASE, "dA9_registry.json"),
                                encoding="utf-8"))["onsets"])
    taxonomy = {}
    confusion_f = np.zeros((6, 6), dtype=int)
    confusion_i = np.zeros((7, 7), dtype=int)
    percls_f = {c: [0, 0] for c in p1.FINALS6}
    percls_i = {c: [0, 0] for c in p1.GROUPS}
    n_holdout = len(holdout)
    n_oos = n_render_fail = n_unscored = n_scorable = 0
    n_ok_f = n_ok_i = n_ok_joint = 0
    rendered_chars = []
    stored = {}
    perchar = []

    def bump(code, k=1):
        taxonomy[code] = taxonomy.get(code, 0) + k

    for idx, r in enumerate(holdout):
        nuc = r["nucleus"]
        if nuc not in p1.FINALS6:
            n_oos += 1
            bump("OUT_OF_SCOPE_NUC")
            continue
        y441 = p2.render_one(r["char"])
        if y441 is None:
            n_render_fail += 1
            n_unscored += 1
            bump("UNSCORED")
            continue
        ff, fi = p2.rendered_feats(y441, r["ini"])
        if ff is None or fi is None:
            n_unscored += 1
            bump("UNSCORED")
            if idx < DETERMINISM_N:
                stored[r["char"]] = p2.to16k(y441)
            continue
        pf = int(p2.knn_predict(Xf, yf, ff[None, :], 6)[0])
        pi = int(p2.knn_predict(Xi, yi, fi[None, :], 7)[0])
        pred_nuc = p1.FINALS6[pf]
        pred_grp = p1.GROUPS[pi]
        true_grp = r["ini_group"]
        subset = "zero" if not r["ini"] else (
            "covered" if r["ini"] in onkeys else "fallback")
        n_scorable += 1
        rendered_chars.append(r["char"])
        if idx < DETERMINISM_N:
            stored[r["char"]] = p2.to16k(y441)
        ti_ = cls_f[nuc]
        tg_ = cls_i[true_grp]
        confusion_f[ti_, pf] += 1
        confusion_i[tg_, pi] += 1
        percls_f[nuc][1] += 1
        percls_i[true_grp][1] += 1
        f_ok = pred_nuc == nuc
        i_ok = pred_grp == true_grp
        if f_ok:
            n_ok_f += 1
            percls_f[nuc][0] += 1
        else:
            bump(f"NUC_SUB_{nuc}->{pred_nuc}")
        if i_ok:
            n_ok_i += 1
            percls_i[true_grp][0] += 1
        else:
            bump(f"INIT_SUB_{true_grp}->{pred_grp}")
        if f_ok and i_ok:
            n_ok_joint += 1
            bump("JOINT_OK")
        elif f_ok:
            bump("NUC_ONLY_OK")
        elif i_ok:
            bump("INIT_ONLY_OK")
        else:
            bump("BOTH_WRONG")
        perchar.append({
            "char": r["char"], "py": r["py"], "ini": r["ini"] or "(zero)",
            "ini_group": true_grp, "nucleus": nuc, "subset": subset,
            "pred_ini_group": pred_grp, "pred_nucleus": pred_nuc,
            "init_ok": bool(i_ok), "nuc_ok": bool(f_ok),
        })
        if (idx + 1) % 50 == 0:
            print(f"[x1] rendered {idx + 1}/{n_holdout} "
                  f"({time.time() - t0:.0f}s)", flush=True)

    n_scored = n_scorable + n_unscored + n_render_fail
    scorable_rate = n_scorable / n_scored if n_scored else 0.0
    acc_f = n_ok_f / n_scorable if n_scorable else 0.0
    acc_i = n_ok_i / n_scorable if n_scorable else 0.0
    acc_j = n_ok_joint / n_scorable if n_scorable else 0.0
    bump("TONE_NOT_MEASURED", n_scored)
    print(f"[x1] scored {n_scored} scorable {n_scorable} "
          f"({scorable_rate:.3f}); acc nuc {acc_f:.3f} ini {acc_i:.3f} "
          f"joint {acc_j:.3f}", flush=True)

    # ---------- determinism ------------------------------------------
    det_fail = []
    for r in holdout[:DETERMINISM_N]:
        if r["char"] not in stored:
            continue
        y_again = p2.render_one(r["char"])
        if y_again is None or not np.array_equal(p2.to16k(y_again),
                                                 stored[r["char"]]):
            det_fail.append(r["char"])
    n_det = len(stored)
    det_pass = (n_det > 0 and not det_fail)

    # ---------- readings ---------------------------------------------
    def subset_recall(name, key):
        rows = [r for r in perchar if r["subset"] == name]
        n = len(rows)
        ok = sum(1 for r in rows if r["init_ok"])
        return {"n": n, "init_recall": round(ok / n, 4) if n else None,
                "nuc_recall": round(sum(1 for r in rows if r["nuc_ok"]) / n,
                                    4) if n else None}

    subsets = {s: subset_recall(s, s) for s in ("covered", "fallback", "zero")}
    cov, fb = subsets["covered"]["init_recall"], \
        subsets["fallback"]["init_recall"]
    delta = round((cov or 0) - (fb or 0), 4)
    if fb is not None and cov is not None:
        if fb <= 0.05 and delta >= 0.15:
            branch = "H1_H2_confirmed_renderer_gap_dominant"
        elif (cov is not None) and cov < 0.15:
            branch = "H3_confirmed_event_quality_or_domain_shift_dominant"
        else:
            branch = "MIXED_both_registered"
    else:
        branch = "NONSCORABLE"

    per_ini = {}
    for r in perchar:
        d = per_ini.setdefault(r["ini"], [0, 0])
        d[1] += 1
        d[0] += 1 if r["init_ok"] else 0
    per_initial = {k: {"n": v[1], "init_recall": round(v[0] / v[1], 4)}
                   for k, v in sorted(per_ini.items())}

    marginals = {p1.GROUPS[c]: int(confusion_i[:, c].sum())
                 for c in range(7)}
    never_predicted = [g for g, v in marginals.items() if v == 0]

    lab_rows = [r for r in perchar if r["ini_group"] == "labial"]
    lab_sub = {}
    for r in lab_rows:
        lab_sub[r["subset"]] = lab_sub.get(r["subset"], 0) + 1
    lab_dest = {}
    for r in lab_rows:
        if not r["init_ok"]:
            lab_dest[r["pred_ini_group"]] = \
                lab_dest.get(r["pred_ini_group"], 0) + 1
    labial_anomaly = {
        "observation": {
            "n": len(lab_rows),
            "init_recall": round(sum(1 for r in lab_rows if r["init_ok"])
                                 / len(lab_rows), 4) if lab_rows else None,
            "subset_composition": lab_sub,
            "error_destinations": dict(sorted(lab_dest.items(),
                                              key=lambda x: -x[1])),
            "predicted_labial_marginal": marginals.get("labial"),
        },
        "interpretation": "withheld — root-cause judgment only via the "
                          "registered decision-matrix branch + eval-mapping "
                          "readings (consonant plan s4/s8)",
        "required_validation": "per-char confusion matrix, covered/fallback "
                               "grouping, evaluation mapping — all computed "
                               "in this run",
    }

    # ---------- gates -------------------------------------------------
    s_pass = scorable_rate >= MIN_SCORABLE
    c_pass = n_scored + n_oos == n_holdout and len(rendered_chars) == n_scorable
    dump_pass = len(perchar) == n_scorable
    conf_i_match = confusion_i.tolist() == p72_base["confusion_i"]
    conf_f_match = confusion_f.tolist() == p72_base["confusion_f"]
    acc_match = (round(acc_f, 4) == p72_base["acc_nucleus"]
                 and round(acc_i, 4) == p72_base["acc_ini_group"])
    x1d = conf_i_match and conf_f_match and acc_match
    checks = {
        "V1_frozen_instrument": {"pass": v1_ok, "detail": "; ".join(v1_detail)},
        "V2_frozen_sample_mapping": {"pass": v2_ok,
                                     "detail": "; ".join(v2_detail)},
        "V3_runtime_contract": {"pass": v3_ok, "detail": "; ".join(v3_detail)},
        "X1-S_scorable": {"pass": bool(s_pass),
                          "detail": f"{n_scorable}/{n_scored} = "
                                    f"{scorable_rate:.3f} (>= {MIN_SCORABLE})"},
        "X1-R_determinism": {"pass": bool(det_pass),
                             "detail": f"{n_det} rows, "
                                       f"{len(det_fail)} mismatch"},
        "X1-C_dump_completeness": {"pass": bool(dump_pass),
                                   "detail": f"{len(perchar)} rows == "
                                             f"scorable {n_scorable}"},
        "X1-D_reproduction": {
            "pass": bool(x1d),
            "detail": f"acc {'==' if acc_match else '!='} P7-2 "
                      f"({round(acc_f, 4)}/{round(acc_i, 4)} vs "
                      f"{p72_base['acc_nucleus']}/"
                      f"{p72_base['acc_ini_group']}); conf_i "
                      f"{'==' if conf_i_match else '!='}; conf_f "
                      f"{'==' if conf_f_match else '!='}"},
    }
    ok = all(v["pass"] for v in checks.values())
    for k, v in checks.items():
        print(f"[x1] {'PASS' if v['pass'] else 'FAIL'} {k}: {v['detail']}",
              flush=True)

    rec_i = {c: round(percls_i[c][0] / percls_i[c][1], 4)
             if percls_i[c][1] else None for c in p1.GROUPS}
    out = {
        "component": "X1 per-char diagnostic (Path-7 R8)",
        "plan": "docs/design/DSS_Path7_Phoneme_Intelligibility_Plan_"
                "2026-10-10.md (R8); decision matrix: docs/design/"
                "DSS_Consonant_Modeling_Experiment_Plan_2026-10-10.md s4/s8",
        "protocol": {
            "plan_revision": "R8",
            "render": "identical to P7-2 run 2 (functions reused from "
                      "verify_p7_2_rendered: R6 render, R7 acceptance)",
            "instrument": "P7-1 populations + R5 v2 features, kNN k=3, "
                          "real-only z-score, no rendered refit",
            "dump": "per-char rows: ini, group, nucleus, subset "
                    "(covered/fallback/zero), predictions, ok flags",
        },
        "freeze_verification": {
            "V1_instrument_sha16": p71_sha,
            "V1_instrument_recorded_by": "analyze_consonant_coverage_out.json",
            "V2_testset_sha16": sha16(TESTSET),
            "V2_testset_pin": TESTSET_SHA_PIN,
            "V3_render_characters_sha16": rc_sha,
            "V3_dss_runtime_sha16": dssr_sha,
        },
        "data": {
            "n_holdout": n_holdout, "n_scored": n_scored,
            "n_out_of_scope_nuc": n_oos, "n_render_fail": n_render_fail,
            "n_unscored": n_unscored, "n_scorable": n_scorable,
            "scorable_rate": round(scorable_rate, 4),
            "determinism_fail": det_fail,
        },
        "metrics": {
            "acc_nucleus": round(acc_f, 4),
            "acc_ini_group": round(acc_i, 4),
            "acc_joint": round(acc_j, 4),
            "per_class_recall_inigroup": rec_i,
            "confusion_inigroup_rows_true": confusion_i.tolist(),
            "confusion_nucleus_rows_true": confusion_f.tolist(),
            "classes": {"nucleus": list(p1.FINALS6),
                        "ini_group": list(p1.GROUPS)},
        },
        "readings": {
            "subsets": subsets,
            "covered_minus_fallback": delta,
            "decision_matrix_branch": branch,
            "per_initial": per_initial,
            "predicted_class_marginals": marginals,
            "never_predicted_groups": never_predicted,
            "labial_anomaly": labial_anomaly,
        },
        "taxonomy_counts": taxonomy,
        "perchar": perchar,
        "gates": {k: v["pass"] for k, v in checks.items()},
        "details": checks,
        "verdict": {
            "pass": bool(ok),
            "phase": "X1",
            "state": "PASS" if ok else "FAIL",
            "next": (f"branch = {branch} — X2 decision is owner's per "
                     "consonant plan s8 (X2/X3/X4 stay LOCKED)"
                     if ok else "X1 void — diagnose V/X gate failure "
                                "before any interpretation (R8)"),
        },
        "elapsed_s": round(time.time() - t0, 1),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out["verdict"], ensure_ascii=False))
    print(f"[x1] subsets covered {subsets['covered']} fallback "
          f"{subsets['fallback']} zero {subsets['zero']} delta {delta}")
    print(f"[x1] marginals {marginals}; never-predicted {never_predicted}")
    print(f"[x1] evidence -> {OUT} ({out['elapsed_s']} s)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
