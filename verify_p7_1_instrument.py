# -*- coding: utf-8 -*-
"""verify_p7_1_instrument: Path-7 phase P7-1 — instrument validity on
REAL audio, per the pre-registered plan
docs/design/DSS_Path7_Phoneme_Intelligibility_Plan_2026-10-10.md §6 P7-1.

Tier-F  nucleus 6-class (a i u e o v) — R5 v2 features: mfcc13 + 48-bin log-mel
        mean+std over the mid-40% voiced span (n_fft 512, hop 160, sr 16000).
        R7 span rule: frame-RMS (20 ms / 10 ms hop, > 10% of max frame-RMS);
        acceptance: seg >= 32 ms + finite features (LPC filter retired).
        Spans >= 0.12 s, cap 600/class.
Tier-I  ini_group 7-class (labial/alveolar/retroflex/palatal/velar/
        glide/zero) — R5 v2 features: mel40 mean+std + mfcc13 mean+std +
        log-mel delta mean over the 200 ms window [t0-140 ms, t0+60 ms] at the
        initial->final boundary, cap 500/class.

CV     group 5-fold by segment_id (utterance-disjoint), group shuffle
       seed 20261010, round-robin; k-NN k=3, z-scored, squared Euclidean.
Gates  P7-1-F acc >= 0.70 (purpose-set, R5; run 1 falsified the 0.714 anchor)
       P7-1-I acc >= 0.55 (declared v1 floor, plan §6)
       P7-1-D >= 3000 samples/tier, >= 300/class (else `insufficient`)
History: run 1 FAIL 0.249/0.297 (_r0_fail); run 2 PASS 0.739/0.639 under R5
LPC-acceptance (_r1_pass); run 3 = R7 span/acceptance revision (plan §10 R7),
thresholds unchanged.
Supersedes unsourced p7_recogniser_upgrade.json (kept as history).
Writes verify_p7_1_instrument_out.json.
"""
import glob
import json
import os
import sys
import time

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import librosa                                           # noqa: E402
import soundfile as sf                                   # noqa: E402

ANN_DIR = os.path.join(BASE, "data_pipeline", "data02_out", "ann")
REAL_DIR = os.path.join(BASE, "data_pipeline", "data02_out", "real")
OUT = os.path.join(BASE, "verify_p7_1_instrument_out.json")

SEED = 20261010
FOLDS = 5
K = 3
SR = 16000
FINALS6 = ("a", "i", "u", "e", "o", "v")
INIT23 = {"b", "p", "m", "f", "d", "t", "n", "l", "g", "k", "h",
          "j", "q", "x", "zh", "ch", "sh", "r", "z", "c", "s", "y", "w"}
PHN_FINALS = {"a", "ai", "an", "ang", "ao", "e", "ei", "en", "eng", "er",
              "i", "ia", "ian", "iang", "iao", "ie", "in", "ing", "iong",
              "iu", "o", "ong", "ou", "u", "ua", "uai", "uan", "uang",
              "ue", "ui", "un", "uo", "v", "van", "ve", "vn",
              "ng", "m", "hm", "hng"}
GROUPS = ("labial", "alveolar", "retroflex", "palatal", "velar", "glide",
          "zero")
INI_GROUP = {}
for _g, _inis in {
    "labial": ["b", "p", "m", "f"],
    "alveolar": ["d", "t", "n", "l", "z", "c", "s"],
    "retroflex": ["zh", "ch", "sh", "r"],
    "palatal": ["j", "q", "x"],
    "velar": ["g", "k", "h"],
    "glide": ["y", "w"],
}.items():
    for _i in _inis:
        INI_GROUP[_i] = _g
CAP_F = 600
CAP_I = 500
MIN_TOT = 3000
MIN_CLS = 300
THRESH_F = 0.70
THRESH_I = 0.55


def rms_span(x, frame=320, hop=160, thr=0.10):
    """R7 frame-RMS voiced span: frames with RMS > thr * max frame-RMS
    (convention of can_coda.nucleus_metrics); returns sample bounds of the
    kept region. Replaces the raw-sample 5%-of-peak-energy rule, which
    truncates rendered spans at consonant event transients."""
    if x is None or len(x) < 32:
        return 0, 0
    if len(x) < frame:
        return (0, len(x)) if np.abs(x).max() > 0 else (0, 0)
    n = 1 + (len(x) - frame) // hop
    rms = np.array([np.sqrt(np.mean(x[i * hop: i * hop + frame] ** 2))
                    for i in range(n)])
    mx = rms.max()
    if not np.isfinite(mx) or mx <= 0:
        return 0, 0
    keep = np.where(rms > thr * mx)[0]
    if len(keep) == 0:
        return 0, 0
    i0 = int(keep[0] * hop)
    i1 = min(int(keep[-1] * hop + frame), len(x))
    return i0, i1


def voiced_mid40(x):
    """R7: mid-40% of the frame-RMS span."""
    i0, i1 = rms_span(x)
    if i1 - i0 < 32:
        return np.zeros(0, dtype=np.float64)
    span = i1 - i0
    return x[i0 + int(0.30 * span): i0 + int(0.70 * span)]


def mfcc_ms(y, n_mfcc=13):
    """mean+std over frames of MFCC (librosa defaults: n_fft 2048, hop 512)."""
    if len(y) < 512:
        return None
    m = librosa.feature.mfcc(y=y, sr=SR, n_mfcc=n_mfcc)
    if m.shape[1] < 2:
        m = np.concatenate([m, m], axis=1)
    v = np.concatenate([m.mean(axis=1), m.std(axis=1)])
    return v if np.isfinite(v).all() else None


def mel_ms(y, n_mels):
    """mean+std over frames of log-mel (n_fft 512, hop 160)."""
    if len(y) < 512:
        return None
    m = librosa.feature.melspectrogram(y=y, sr=SR, n_fft=512,
                                       hop_length=160, n_mels=n_mels)
    lg = np.log(np.maximum(m, 1e-10))
    if lg.shape[1] < 2:
        lg = np.concatenate([lg, lg], axis=1)
    v = np.concatenate([lg.mean(axis=1), lg.std(axis=1)])
    return v if np.isfinite(v).all() else None


def tier_f_feat(x):
    """R7: concat(mfcc13 ms, mel48 ms) on mid-40 % frame-RMS span;
    acceptance = seg >= 32 ms + finite (LPC filter retired)."""
    if x is None:
        return None
    seg = voiced_mid40(x)
    if len(seg) < 512:
        return None
    fm, f48 = mfcc_ms(seg), mel_ms(seg, 48)
    if fm is None or f48 is None:
        return None
    return np.concatenate([fm, f48])


def delta_mean(mat):
    """frame-mean of first-order delta; zero vector when < 9 frames
    (fixed width, matches the R5 development dry-run)."""
    if mat.shape[1] < 9:
        return np.zeros(mat.shape[0])
    return librosa.feature.delta(mat).mean(axis=1)


def tier_i_feat(x):
    """R5: concat(mel40 ms, mfcc13 ms, mel40 delta mean) on the 200 ms
    onset window [t0-140 ms, t0+60 ms]."""
    if x is None or len(x) < 64:
        return None
    m40 = librosa.feature.melspectrogram(y=x, sr=SR, n_fft=512,
                                         hop_length=160, n_mels=40)
    lg = np.log(np.maximum(m40, 1e-10))
    mc = librosa.feature.mfcc(y=x, sr=SR, n_mfcc=13)
    base_mel = np.concatenate([lg.mean(axis=1), lg.std(axis=1)])
    base_mf = np.concatenate([mc.mean(axis=1), mc.std(axis=1)])
    v = np.concatenate([base_mel, base_mf, delta_mean(lg)])
    return v if np.isfinite(v).all() else None


def read_span(path, s, e):
    try:
        info = sf.info(path)
        n0 = max(0, int(round(s * info.samplerate)))
        n1 = min(info.frames, int(round(e * info.samplerate)))
        if n1 - n0 < 16:
            return None
        y, sr = sf.read(path, start=n0, stop=n1, dtype="float32")
    except Exception:
        return None
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != SR:
        y = librosa.resample(np.asarray(y, np.float32), orig_sr=sr,
                             target_sr=SR)
    y = np.asarray(y, dtype=np.float64)
    if not np.isfinite(y).all() or np.abs(y).max() < 1e-6:
        return None
    return y


def collect_candidates():
    anns = sorted(glob.glob(os.path.join(ANN_DIR, "*.json")))
    tf, ti = [], []
    for ap in anns:
        with open(ap, encoding="utf-8") as f:
            ann = json.load(f)
        seg = ann.get("segment_id", os.path.basename(ap)[:-5])
        wav = os.path.join(REAL_DIR, os.path.basename(ap)[:-5] + ".wav")
        if not os.path.exists(wav):
            continue
        phn, st, en = ann["phn"], ann["phn_start_time"], ann["phn_end_time"]
        pend = None
        for tok, s, e in zip(phn, st, en):
            if tok in ("SP", "AP"):
                pend = None
                continue
            if tok in INIT23:
                pend = tok
                continue
            if tok in PHN_FINALS:
                if tok in FINALS6 and (e - s) >= 0.12:
                    tf.append({"seg": seg, "s": s, "e": e, "wav": wav,
                               "cls": tok})
                if s >= 0.05:
                    g = INI_GROUP.get(pend, "zero" if pend is None
                                      else None)
                    if g is not None:
                        ti.append({"seg": seg, "t0": s, "wav": wav,
                                   "cls": g})
                pend = None
    return anns, tf, ti


def select(cands, cap):
    rng = np.random.RandomState(SEED)
    by_cls = {}
    for c in cands:
        by_cls.setdefault(c["cls"], []).append(c)
    out = []
    for cls in sorted(by_cls):
        idx = rng.permutation(len(by_cls[cls]))[:cap]
        out.extend(by_cls[cls][i] for i in idx)
    return out, by_cls


def knn_cv(X, y, groups, classes, k=K):
    """group k-fold CV; returns acc, per-class recall, confusion."""
    groups = np.asarray(groups)
    uniq = sorted(set(groups.tolist()))
    rng = np.random.RandomState(SEED)
    rng.shuffle(uniq)
    fold_of = {g: i % FOLDS for i, g in enumerate(uniq)}
    folds = np.array([fold_of[g] for g in groups])
    n_cls = len(classes)
    confusion = np.zeros((n_cls, n_cls), dtype=int)
    for f in range(FOLDS):
        tr = folds != f
        te = folds == f
        if tr.sum() == 0 or te.sum() == 0:
            continue
        mu = X[tr].mean(0)
        sd = X[tr].std(0) + 1e-9
        A = (X[tr] - mu) / sd
        B = (X[te] - mu) / sd
        d = ((B[:, None, :] - A[None, :, :]) ** 2).sum(-1)
        nn = np.argsort(d, axis=1)[:, :k]
        yt = y[tr]
        preds = np.empty(te.sum(), dtype=int)
        for i in range(te.sum()):
            preds[i] = np.bincount(yt[nn[i]], minlength=n_cls).argmax()
        for t, p in zip(y[te], preds):
            confusion[t, p] += 1
    total = confusion.sum()
    correct = int(np.trace(confusion))
    acc = correct / total if total else 0.0
    recall = {}
    for i, cls in enumerate(classes):
        n = confusion[i].sum()
        recall[cls] = round(float(confusion[i, i] / n), 4) if n else None
    return acc, recall, confusion.tolist(), int(total)


def main():
    t0 = time.time()
    anns, tf_all, ti_all = collect_candidates()
    print(f"[p7-1] candidates: Tier-F {len(tf_all)} Tier-I {len(ti_all)} "
          f"from {len(anns)} anns", flush=True)
    tf_sel, tf_by = select(tf_all, CAP_F)
    ti_sel, ti_by = select(ti_all, CAP_I)
    print(f"[p7-1] selected: Tier-F {len(tf_sel)} Tier-I {len(ti_sel)}",
          flush=True)

    # ---- features ----
    Xf, yf, gf, drop_f = [], [], [], 0
    cls_f = {c: i for i, c in enumerate(FINALS6)}
    for c in tf_sel:
        ysig = read_span(c["wav"], c["s"], c["e"])
        f = tier_f_feat(ysig) if ysig is not None else None
        if f is None:
            drop_f += 1
            continue
        Xf.append(f)
        yf.append(cls_f[c["cls"]])
        gf.append(c["seg"])
    Xi, yi, gi, drop_i = [], [], [], 0
    cls_i = {c: i for i, c in enumerate(GROUPS)}
    for c in ti_sel:
        ysig = read_span(c["wav"], c["t0"] - 0.140, c["t0"] + 0.100)
        if ysig is not None and len(ysig) > int(0.200 * SR):
            ysig = ysig[: int(0.200 * SR)]
        f = tier_i_feat(ysig)
        if f is None:
            drop_i += 1
            continue
        Xi.append(f)
        yi.append(cls_i[c["cls"]])
        gi.append(c["seg"])
    Xf, yf = np.array(Xf), np.array(yf)
    Xi, yi = np.array(Xi), np.array(yi)
    print(f"[p7-1] features: Tier-F {len(Xf)} (drop {drop_f}) "
          f"Tier-I {len(Xi)} (drop {drop_i})", flush=True)

    # ---- CV ----
    acc_f, rec_f, conf_f, n_f = knn_cv(Xf, yf, gf, list(FINALS6))
    acc_i, rec_i, conf_i, n_i = knn_cv(Xi, yi, gi, list(GROUPS))
    chance_f = 1.0 / 6
    chance_i = 1.0 / 7
    print(f"[p7-1] CV: Tier-F acc {acc_f:.3f} (chance {chance_f:.3f}) "
          f"n {n_f}", flush=True)
    print(f"[p7-1] CV: Tier-I acc {acc_i:.3f} (chance {chance_i:.3f}) "
          f"n {n_i}", flush=True)
    print(f"[p7-1] Tier-F recall {rec_f}", flush=True)
    print(f"[p7-1] Tier-I recall {rec_i}", flush=True)

    # ---- gates ----
    ncls_f = {c: int(sum(1 for v in yf if v == cls_f[c]))
              for c in FINALS6}
    ncls_i = {c: int(sum(1 for v in yi if v == cls_i[c]))
              for c in GROUPS}
    d_pass = (n_f >= MIN_TOT and n_i >= MIN_TOT
              and all(v >= MIN_CLS for v in ncls_f.values())
              and all(v >= MIN_CLS for v in ncls_i.values()))
    f_pass = acc_f >= THRESH_F
    i_pass = acc_i >= THRESH_I
    checks = {
        "P7-1-D_data_sufficiency": {
            "pass": bool(d_pass),
            "detail": f"n_F {n_f} n_I {n_i} (>= {MIN_TOT} each), "
                      f"per-class min F {min(ncls_f.values())} "
                      f"I {min(ncls_i.values())} (>= {MIN_CLS})"},
        "P7-1-F_nucleus_cv": {
            "pass": bool(f_pass),
            "detail": f"acc {acc_f:.3f} >= {THRESH_F} (chance "
                      f"{chance_f:.3f}, R5 purpose-set bar)"},
        "P7-1-I_inigroup_cv": {
            "pass": bool(i_pass),
            "detail": f"acc {acc_i:.3f} >= {THRESH_I} (chance "
                      f"{chance_i:.3f})"},
    }
    ok = True
    for k, v in checks.items():
        print(f"[p7-1] {'PASS' if v['pass'] else 'FAIL'} {k}: "
              f"{v['detail']}", flush=True)
        ok = ok and v["pass"]
    if not d_pass:
        state = "insufficient"
    elif ok:
        state = "PASS"
    else:
        state = "FAIL"
    verdict = {
        "pass": bool(state == "PASS"),
        "phase": "P7-1",
        "state": state,
        "next": ("P7-1 PASS unlocks P7-2 rendered per-character "
                 "measurement (verify_p7_2_rendered.py)" if state == "PASS"
                 else "P7-1 FAIL -> instrument invalid, P7-2 prohibited; "
                      "repair loop per plan §6 (feature/CV revision, "
                      "re-pin, single re-run)" if state == "FAIL"
                 else "insufficient data -> no score claim either way"),
    }
    out = {
        "component": "P7-1 instrument validity (real-vs-real group-CV) "
                     "(Path-7 phoneme-intelligibility plan)",
        "plan": "docs/design/DSS_Path7_Phoneme_Intelligibility_Plan_"
                "2026-10-10.md",
        "protocol": {
            "plan_revision": "R7",
            "seed": SEED, "folds": FOLDS, "knn_k": K,
            "scaling": "per-dim z-score on train fold",
            "dist": "squared Euclidean",
            "cv_groups": "segment_id (utterance-disjoint)",
            "caps": {"tier_f": CAP_F, "tier_i": CAP_I},
            "thresholds": {"P7-1-F": THRESH_F, "P7-1-I": THRESH_I,
                           "P7-1-D": {"min_total": MIN_TOT,
                                      "min_per_class": MIN_CLS}},
            "features": {
                "tier_f": "R5 feature + R7 span/acceptance: concat(mfcc13 "
                          "mean+std, mel48 mean+std) over mid-40% of the "
                          "frame-RMS span (20 ms/10 ms, >10% max frame-RMS); "
                          "accept seg >= 32 ms + finite; mel n_fft 512, hop "
                          "160; mfcc librosa defaults",
                "tier_i": "R5: 200 ms window [t0-140,+60 ms]; concat(mel40 "
                          "mean+std, mfcc13 mean+std, mel40 delta mean "
                          "[zero-pad <9 frames])"},
        },
        "data": {
            "n_ann": len(anns),
            "candidates": {"tier_f": len(tf_all), "tier_i": len(ti_all)},
            "candidates_per_class": {
                "tier_f": {c: len(tf_by.get(c, [])) for c in FINALS6},
                "tier_i": {c: len(ti_by.get(c, [])) for c in GROUPS}},
            "selected": {"tier_f": len(tf_sel), "tier_i": len(ti_sel)},
            "dropped_feature_fail": {"tier_f": drop_f, "tier_i": drop_i},
            "n_per_class": {"tier_f": ncls_f, "tier_i": ncls_i},
            "n_unique_groups": {"tier_f": len(set(gf)),
                                "tier_i": len(set(gi))},
        },
        "tiers": {
            "tier_f_nucleus": {
                "classes": list(FINALS6), "chance": round(chance_f, 4),
                "cv_acc": round(acc_f, 4), "n": n_f,
                "per_class_recall": rec_f,
                "confusion_rows_true": conf_f},
            "tier_i_inigroup": {
                "classes": list(GROUPS), "chance": round(chance_i, 4),
                "cv_acc": round(acc_i, 4), "n": n_i,
                "per_class_recall": rec_i,
                "confusion_rows_true": conf_i},
        },
        "gates": {k: v["pass"] for k, v in checks.items()},
        "details": checks,
        "supersedes": "p7_recogniser_upgrade.json (CV 0.714, no producing "
                      "script — history, not evidence)",
        "verdict": verdict,
        "elapsed_s": round(time.time() - t0, 2),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(verdict, ensure_ascii=False))
    print(f"[p7-1] evidence -> {OUT} ({out['elapsed_s']} s)")
    return 0 if verdict["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
