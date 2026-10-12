# -*- coding: utf-8 -*-
"""verify_p7_2_rendered: Path-7 phase P7-2 — rendered per-character
measurement, per the pre-registered plan
docs/design/DSS_Path7_Phoneme_Intelligibility_Plan_2026-10-10.md §6 P7-2
(R6 rendered-side protocol frozen; R7 acceptance revision).

Precondition: verify_p7_1_instrument_out.json state == PASS (hard abort).
Renders holdout chars only (p7_testset.json), one isolated syllable each,
CLI-equivalent in-process render_characters call (--citation, f0 200,
vow-dur 220, seed 20261010), DC-removed + peak 0.85, 140 ms silence prefix,
resampled 44100 -> 16000. Rendered boundary t0 = 0.140 s (zero-initial) or
0.140 + 0.115 s (with-initial; ONSET 55 + TRANSITION 40 + VOT 20 ms).

Instrument = P7-1 populations + R5 v2 features (R7 frame-RMS span
acceptance), kNN k=3, z-score fit on real only; predict (ini_group,
nucleus) per char. No refit on rendered data.

Gates (instrumentation only — accuracy is baseline measurement, no
acceptance threshold in v1):
  P7-2-S scorable rate >= 0.90 (both tier features extractable)
  P7-2-R render determinism: first 8 holdout rows re-render bit-identical
  P7-2-C coverage: every scored holdout row rendered + recorded

Writes verify_p7_2_rendered_out.json.
"""
import json
import os
import sys
import time
import warnings

import numpy as np

warnings.filterwarnings("ignore")
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import librosa                                           # noqa: E402
import render_characters as rc                           # noqa: E402
import verify_p7_1_instrument as p1                      # noqa: E402

TESTSET = os.path.join(BASE, "p7_testset.json")
P71_OUT = os.path.join(BASE, "verify_p7_1_instrument_out.json")
OUT = os.path.join(BASE, "verify_p7_2_rendered_out.json")

SEED = 20261010
PREFIX_S = 0.140
ONSET_S = 0.115
WIN_PRE, WIN_POST = 0.140, 0.060
DETERMINISM_N = 8
MIN_SCORABLE = 0.90
K = 3


class Args:
    text = ""
    f0 = 200.0
    citation = True
    no_tone = False
    syllable_gap = 0.04
    vow_dur = 220.0
    focus = None


def render_one(char):
    """CLI-equivalent single-char render -> prefixed waveform."""
    np.random.seed(SEED)
    phrases = rc.segment_phrases(char)
    syls = rc.build_syllables(char, phrases, Args())
    if not syls:
        return None
    y = rc.render_all(syls, Args())
    y = np.asarray(y, dtype=np.float64)
    if not np.isfinite(y).all() or y.size == 0:
        return None
    y = y - y.mean()
    peak = np.abs(y).max()
    if peak <= 1e-9:
        return None
    y = y / peak * 0.85
    return np.concatenate([np.zeros(int(PREFIX_S * rc.TARGET_SR)), y])


def to16k(y):
    return np.asarray(librosa.resample(y, orig_sr=rc.TARGET_SR,
                                       target_sr=16000), np.float64)


def rendered_feats(y441, ini):
    """resample -> tier features under the R6 window rule."""
    y16 = to16k(y441)
    if not np.isfinite(y16).all() or np.abs(y16).max() < 1e-6:
        return None, None
    ff = p1.tier_f_feat(y16)
    t0 = PREFIX_S + (0.0 if not ini else ONSET_S)
    n0 = max(0, int(round((t0 - WIN_PRE) * 16000)))
    n1 = len(y16)
    win = y16[n0:n1] if int(round((t0 + WIN_POST) * 16000)) > n1 \
        else y16[n0:int(round((t0 + WIN_POST) * 16000))]
    fi = p1.tier_i_feat(win) if len(win) >= 64 else None
    return ff, fi


def knn_predict(Xtr, ytr, Xq, n_cls, k=K):
    mu = Xtr.mean(0)
    sd = Xtr.std(0) + 1e-9
    A = (Xtr - mu) / sd
    B = (Xq - mu) / sd
    d = ((B[:, None, :] - A[None, :, :]) ** 2).sum(-1)
    nn = np.argsort(d, axis=1)[:, :k]
    preds = np.empty(len(B), dtype=int)
    for i in range(len(B)):
        preds[i] = np.bincount(ytr[nn[i]], minlength=n_cls).argmax()
    return preds


def main():
    t0 = time.time()

    # ---- precondition: P7-1 PASS ----
    if not os.path.exists(P71_OUT):
        print("[p7-2] ABORT: P7-1 evidence missing")
        return 1
    with open(P71_OUT, encoding="utf-8") as f:
        p71 = json.load(f)
    if not p71.get("verdict", {}).get("pass"):
        print("[p7-2] ABORT: P7-1 not PASS — P7-2 prohibited (plan §6)")
        return 1
    print(f"[p7-2] precondition OK: P7-1 PASS "
          f"(F {p71['tiers']['tier_f_nucleus']['cv_acc']} / "
          f"I {p71['tiers']['tier_i_inigroup']['cv_acc']})", flush=True)

    # ---- instrument: P7-1 populations + R5 v2 features ----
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
    exp_f = p71["tiers"]["tier_f_nucleus"]["n"]
    exp_i = p71["tiers"]["tier_i_inigroup"]["n"]
    if len(Xf) != exp_f or len(Xi) != exp_i:
        print(f"[p7-2] ABORT: train population mismatch vs P7-1 evidence "
              f"(F {len(Xf)} != {exp_f}, I {len(Xi)} != {exp_i})")
        return 1
    print(f"[p7-2] instrument: Tier-F {len(Xf)} / Tier-I {len(Xi)} "
          f"(ties P7-1 evidence)", flush=True)

    # ---- holdout ----
    with open(TESTSET, encoding="utf-8") as f:
        ts = json.load(f)
    holdout = ts["holdout"]
    rc.load_assets()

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

    def bump(code, k=1):
        taxonomy[code] = taxonomy.get(code, 0) + k

    for idx, r in enumerate(holdout):
        nuc = r["nucleus"]
        if nuc not in p1.FINALS6:
            n_oos += 1
            bump("OUT_OF_SCOPE_NUC")
            continue
        y441 = render_one(r["char"])
        if y441 is None:
            n_render_fail += 1
            n_unscored += 1
            bump("UNSCORED")
            continue
        ff, fi = rendered_feats(y441, r["ini"])
        if ff is None or fi is None:
            n_unscored += 1
            bump("UNSCORED")
            if idx < DETERMINISM_N:
                stored[r["char"]] = to16k(y441)
            continue
        pf = int(knn_predict(Xf, yf, ff[None, :], 6)[0])
        pi = int(knn_predict(Xi, yi, fi[None, :], 7)[0])
        pred_nuc = p1.FINALS6[pf]
        pred_grp = p1.GROUPS[pi]
        true_grp = r["ini_group"]
        n_scorable += 1
        rendered_chars.append(r["char"])
        if idx < DETERMINISM_N:
            stored[r["char"]] = to16k(y441)
        # confusion + per-class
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
        if (idx + 1) % 50 == 0:
            print(f"[p7-2] rendered {idx + 1}/{n_holdout} "
                  f"({time.time() - t0:.0f}s)", flush=True)

    n_scored = n_scorable + n_unscored + n_render_fail
    scorable_rate = n_scorable / n_scored if n_scored else 0.0
    acc_f = n_ok_f / n_scorable if n_scorable else 0.0
    acc_i = n_ok_i / n_scorable if n_scorable else 0.0
    acc_j = n_ok_joint / n_scorable if n_scorable else 0.0
    bump("TONE_NOT_MEASURED", n_scored)
    print(f"[p7-2] scored {n_scored} scorable {n_scorable} "
          f"({scorable_rate:.3f}) oos {n_oos}", flush=True)
    print(f"[p7-2] acc nucleus {acc_f:.3f} inigroup {acc_i:.3f} "
          f"joint {acc_j:.3f}", flush=True)

    # ---- determinism ----
    det_fail = []
    for r in holdout[:DETERMINISM_N]:
        if r["char"] not in stored:
            continue
        y_again = render_one(r["char"])
        if y_again is None or not np.array_equal(to16k(y_again),
                                                 stored[r["char"]]):
            det_fail.append(r["char"])
    n_det = len(stored)
    det_pass = (n_det > 0 and not det_fail)
    print(f"[p7-2] determinism: {n_det} checked, {len(det_fail)} mismatch "
          f"-> {'PASS' if det_pass else 'FAIL'}", flush=True)

    # ---- gates ----
    s_pass = scorable_rate >= MIN_SCORABLE
    c_pass = n_scored + n_oos == n_holdout \
        and len(rendered_chars) == n_scorable
    checks = {
        "P7-2-S_scorable": {
            "pass": bool(s_pass),
            "detail": f"{n_scorable}/{n_scored} = {scorable_rate:.3f} "
                      f"(>= {MIN_SCORABLE}); render_fail {n_render_fail}"},
        "P7-2-R_determinism": {
            "pass": bool(det_pass),
            "detail": f"{n_det} subset rows re-rendered, "
                      f"{len(det_fail)} bit-mismatch"},
        "P7-2-C_coverage": {
            "pass": bool(c_pass),
            "detail": f"holdout {n_holdout} = scored {n_scored} + "
                      f"OUT_OF_SCOPE_NUC {n_oos}; rendered+scorable "
                      f"{len(rendered_chars)} recorded"},
    }
    ok = True
    for k, v in checks.items():
        print(f"[p7-2] {'PASS' if v['pass'] else 'FAIL'} {k}: "
              f"{v['detail']}", flush=True)
        ok = ok and v["pass"]
    state = "PASS" if ok else "FAIL"
    verdict = {
        "pass": bool(ok),
        "phase": "P7-2",
        "state": state,
        "next": ("baseline recorded — acceptance thresholds are P7-3 "
                 "(owner-set); P7-H listening / P7-S CER / P7-T tone / "
                 "P7-F full-final remain registered-open" if ok
                 else "P7-2 instrumentation FAIL -> baseline void, "
                      "repair loop per plan §6"),
    }
    rec_f = {c: round(percls_f[c][0] / percls_f[c][1], 4)
             if percls_f[c][1] else None for c in p1.FINALS6}
    rec_i = {c: round(percls_i[c][0] / percls_i[c][1], 4)
             if percls_i[c][1] else None for c in p1.GROUPS}
    out = {
        "component": "P7-2 rendered per-character measurement (Path-7 "
                     "phoneme-intelligibility plan)",
        "plan": "docs/design/DSS_Path7_Phoneme_Intelligibility_Plan_"
                "2026-10-10.md",
        "protocol": {
            "plan_revision": "R7",
            "render": "CLI-equivalent render_characters in-process; "
                      "citation tones, f0 200 Hz, vow-dur 220 ms, "
                      "seed 20261010 per render; DC-removed, peak 0.85; "
                      "140 ms silence prefix; resample 44100->16000",
            "window_rule": "t0 = 0.140 s (zero) / 0.255 s (initial); "
                           "[t0-0.140, t0+0.060] clamped",
            "instrument": "P7-1 populations + R5 v2 features, kNN k=3, "
                          "z-score fit on real only, no refit on rendered",
            "acceptance": "R7: tier-f = frame-RMS mid-40% span >= 32 ms "
                          "+ finite; tier-i = finite (LPC filter retired)",
            "knn_k": K,
            "thresholds": {"P7-2-S": MIN_SCORABLE,
                           "P7-2-R": "bit-identical subset",
                           "P7-2-C": "coverage recorded"},
        },
        "precondition": {
            "p7_1_evidence": os.path.basename(P71_OUT),
            "p7_1_pass": True,
            "p7_1_cv": {"tier_f": exp_f and
                        p71["tiers"]["tier_f_nucleus"]["cv_acc"],
                        "tier_i": p71["tiers"]["tier_i_inigroup"]["cv_acc"],
                        "n_f": exp_f, "n_i": exp_i},
        },
        "data": {
            "n_holdout": n_holdout,
            "n_scored": n_scored,
            "n_out_of_scope_nuc": n_oos,
            "n_render_fail": n_render_fail,
            "n_unscored": n_unscored,
            "n_scorable": n_scorable,
            "scorable_rate": round(scorable_rate, 4),
            "rendered_chars": "".join(rendered_chars),
            "determinism_subset": "".join(
                r["char"] for r in holdout[:DETERMINISM_N]),
            "determinism_fail": det_fail,
        },
        "metrics": {
            "note": "baseline measurement — no acceptance threshold in v1",
            "acc_nucleus": round(acc_f, 4),
            "acc_ini_group": round(acc_i, 4),
            "acc_joint": round(acc_j, 4),
            "per_class_recall_nucleus": rec_f,
            "per_class_recall_inigroup": rec_i,
            "confusion_nucleus_rows_true": confusion_f.tolist(),
            "confusion_inigroup_rows_true": confusion_i.tolist(),
            "classes": {"nucleus": list(p1.FINALS6),
                        "ini_group": list(p1.GROUPS)},
        },
        "taxonomy_counts": taxonomy,
        "tone_slot": "not_measured",
        "gates": {k: v["pass"] for k, v in checks.items()},
        "details": checks,
        "verdict": verdict,
        "elapsed_s": round(time.time() - t0, 2),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(verdict, ensure_ascii=False))
    print(f"[p7-2] evidence -> {OUT} ({out['elapsed_s']} s)")
    return 0 if verdict["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
