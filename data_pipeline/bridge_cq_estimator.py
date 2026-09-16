"""Bridge estimator (Track A -> Track B confluence): audio -> closure-quotient
proxy, CALIBRATED on AVID (EGG ground truth) and APPLIED to singing audio
(Track B / OpenSinger-Opencpop).

Design (DATA-02/03 scope, V4.2-B2 execution):
  1. Audio-only frame features @100 fps (SR 16 kHz) — every feature is
     derivable from the speech channel alone (NO EGG), so the same code path
     applies to Track B singing without ground truth:
       rms_db, spectral centroid, tilt log2(1600-3200 vs 200-400 Hz),
       H1H2 log2, CPP, spectral flatness, LF-band ratio (200-400 / total),
       zero-crossing rate, autocorr HNR proxy.
  2. Calibrator: ridge regression features -> EGG-measured CQ, per frame,
     trained on AVID train speakers, validated CROSS-SPEAKER on held-out
     speakers {9,14,19} (V4.2 corpus test split).
  3. Application: predict CQ proxy curves on Track B singing audio -> bio
     label with uncertainty (acoustic inversion of CQ is noisier than direct
     EGG — every derived label carries this caveat, per A5/A7 reporting).

Validation gates:
  a. within-AVID cross-speaker frame CQ prediction r >= 0.5 (held-out)
  b. calibrated-vs-EGG MAE reported per speaker (held-out)
  c. domain-shift check on Track B: per-feature standardized gap AVID vs
     OpenSinger (mean |z| < 1.0, variance-fold < 2.0)

Usage:
  python bridge_cq_estimator.py --fit                # fit + held-out + gates
  python bridge_cq_estimator.py --fit --smoke        # 2-speaker plumbing check
  python bridge_cq_estimator.py --domain-shift --trackb <dir> [--sample N]
  python bridge_cq_estimator.py --apply <wav> --sr <sr> --model <npz>
"""
import os
import json
import argparse
import sys

import numpy as np
from scipy.signal import resample_poly, stft

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from egg_features import hnr_proxy                    # audio-side HNR (no EGG)
from data02_avid_egg import (SR, WIN_S, START_S, FPS, AVID_SPEAKERS,
                             TEST_SPEAKERS, load_speaker)

DEFAULTS = {
    "corpus": os.path.join(BASE, "measured_corpus_v42.npz"),
    "model": os.path.join(BASE, "bridge_cq_model.npz"),
}
FEAT_NAMES = ["rms_db", "centroid", "tilt", "h1h2", "cpp", "flatness",
              "lf_ratio", "zcr", "hnr"]

_SPK_CACHE = {}


def _load(spk):
    """Cached load_speaker — 8 AVID windows per speaker must not re-read the
    ~120 MB wav each time."""
    if spk not in _SPK_CACHE:
        _SPK_CACHE[spk] = load_speaker(spk)
    return _SPK_CACHE[spk]


def _resamp(y, sr_in):
    if sr_in == SR:
        return y
    g = np.gcd(int(sr_in), SR)
    return resample_poly(y, SR // g, sr_in // g)


def audio_features(y, sr=SR, fps=FPS):
    """Frame features [n, 9] @fps on the speech channel ONLY (audio-derivable).
    Mirrors data02_avid_egg.frame_obs for the shared dims so the calibrator
    trains on exactly the acoustic information Track B can provide."""
    frame = int(sr / fps)
    n = len(y) // frame
    y = y[: n * frame].reshape(n, frame)
    rms = np.sqrt((y ** 2).mean(axis=1) + 1e-12)
    rms_db = 20 * np.log10(rms + 1e-12)
    f, t, Z = stft(y.reshape(-1), fs=sr, nperseg=1024,
                   noverlap=1024 - frame // 2)
    mag = np.abs(Z)
    cent_stft = (f[:, None] * mag).sum(0) / (mag.sum(0) + 1e-12)
    lo_m, hi_m = (f >= 200) & (f <= 400), (f >= 1600) & (f <= 3200)
    tilt_stft = np.log2((mag[hi_m].sum(0) + 1e-12) / (mag[lo_m].sum(0) + 1e-12))
    h1 = mag[(f >= 300) & (f <= 500)].sum(0)
    h2 = mag[(f >= 600) & (f <= 1000)].sum(0)
    h1h2_stft = np.log2((h1 + 1e-12) / (h2 + 1e-12))
    cep = np.abs(np.fft.rfft(np.log(mag + 1e-12), axis=0))   # (257, n_stft)
    q = np.arange(cep.shape[0])
    band = (q >= int(0.0025 * sr)) & (q <= int(0.01 * sr))
    cpp_stft = cep[band].max(axis=0) - np.median(cep[band], axis=0)
    spec = mag.sum(0) + 1e-12
    flat_stft = np.exp(2 * np.mean(np.log(mag + 1e-12), axis=0)) / spec
    lf_stft = (mag[lo_m].sum(0) + 1e-12) / spec
    # aggregate STFT-time features into 100fps frames (bin membership), so
    # features and EGG y are aligned over the SAME 10 s window
    fidx = np.clip((t * fps).astype(int), 0, n - 1)
    cent = _binned(cent_stft, fidx, n)
    tilt = _binned(tilt_stft, fidx, n)
    h1h2 = _binned(h1h2_stft, fidx, n)
    cpp = _binned(cpp_stft, fidx, n)
    flat = np.clip(_binned(flat_stft, fidx, n), 0, 1)
    lf = _binned(lf_stft, fidx, n)
    zcr = (np.diff(np.sign(y), axis=1) != 0).mean(axis=1).astype(float)
    return np.stack([rms_db, cent, tilt, h1h2, cpp, flat, lf, zcr,
                     _pad(hnr_proxy(y.reshape(-1), sr), n)], axis=1)


def _pad(a, n):
    return a[:n] if len(a) >= n else np.pad(a, (0, n - len(a)))


def _binned(vals, fidx, n):
    """Aggregate STFT-time values into 100fps frames (mean of finite bins)."""
    m = np.isfinite(vals)
    cnt = np.bincount(fidx[m], minlength=n)
    s = np.bincount(fidx[m], weights=vals[m], minlength=n)
    return np.where(cnt > 0, s / np.maximum(cnt, 1), np.nan)


def _seq_window(meta):
    """Recover audio window sample offset for a corpus sequence."""
    a = int(SR * START_S) + int(meta["win"]) * int(SR * WIN_S)
    return a, int(SR * WIN_S)


def build_dataset(corpus_path, seq_ids=None):
    """Per-frame (X [N,9], y [N]) with seq/speaker/split alignment rows.
    seq_ids: restrict extraction to these corpus indices (smoke check)."""
    mc = np.load(corpus_path, allow_pickle=True)
    Xs, ys, rows = [], [], []
    seqs = range(len(mc["meta"])) if seq_ids is None else seq_ids
    for i in seqs:
        m = mc["meta"][i]
        spk = m["spk"]
        speech, _ = _load(spk)
        if speech is None:
            continue
        a, win = _seq_window(m)
        if a + win > len(speech):
            continue
        F = audio_features(speech[a:a + win])
        n = min(F.shape[0], mc["bio"].shape[1])
        F, y = F[:n], mc["bio"][i, :n, 0]
        keep = np.isfinite(y) & np.all(np.isfinite(F), axis=1)
        Xs.append(F[keep]); ys.append(y[keep])
        rows.extend([(i, spk, mc["split"][i])] * int(keep.sum()))
    X = np.concatenate(Xs); y = np.concatenate(ys)
    rows = np.array(rows, dtype=object)
    return X, y, rows, mc


def fit(corpus_path, alpha=1.0, model_path=None, n_train=None, seq_ids=None):
    """Ridge calibration, cross-speaker held-out eval, gate report.
    n_train: cap the number of TRAIN sequences used (smoke plumbing check);
    seq_ids: restrict extraction to these corpus indices (smoke speed)."""
    X, y, rows, mc = build_dataset(corpus_path, seq_ids=seq_ids)
    sids = np.unique(rows[:, 0])
    if n_train is not None:
        tr_n = 0
        keep_seqs = set()
        for sid in sids:
            if rows[rows[:, 0] == sid][0, 2] != "train":
                continue
            if tr_n >= n_train:
                continue
            keep_seqs.add(int(sid)); tr_n += 1
        mask = np.array([rows[i, 0] in keep_seqs for i in range(len(rows))])
    else:
        mask = np.array([True] * len(rows))
    is_train = (rows[:, 2] == "train") & mask
    mu, sd = X[is_train].mean(0), X[is_train].std(0) + 1e-9
    Xz = (X - mu) / sd
    A = Xz[is_train].T @ Xz[is_train] + alpha * np.eye(X.shape[1])
    w = np.linalg.solve(A, Xz[is_train].T @ y[is_train])
    b = float((y[is_train] - Xz[is_train] @ w).mean())
    pred = np.clip(Xz @ w + b, 0.02, 0.98)
    tr_r = float(np.corrcoef(pred[is_train], y[is_train])[0, 1])
    te = ~is_train
    te_r = float(np.corrcoef(pred[te], y[te])[0, 1])
    te_mae = float(np.abs(pred[te] - y[te]).mean())
    per_spk = {}
    for s in np.unique(rows[te, 1]):
        m = te & (rows[:, 1] == s)
        per_spk[s] = (float(np.corrcoef(pred[m], y[m])[0, 1]),
                      float(np.abs(pred[m] - y[m]).mean()))
    model = {"w": w, "b": b, "mu": mu, "sd": sd, "feat_names": np.array(FEAT_NAMES),
             "train_speakers": sorted(set(rows[is_train, 1])),
             "test_speakers": sorted(set(rows[te, 1])),
             "r_train": tr_r, "r_heldout": te_r, "mae_heldout": te_mae,
             "per_speaker_mae": {str(k): v[1] for k, v in per_spk.items()},
             "per_speaker_r": {str(k): v[0] for k, v in per_spk.items()}}
    if model_path:
        np.savez(model_path, **model)
    print(f"[bridge] X {X.shape} | train {is_train.sum()} / "
          f"held-out {te.sum()} frames")
    print(f"[bridge] ridge alpha={alpha} | r_train={tr_r:.3f}")
    print(f"[bridge] HELD-OUT {rows[te, 2][0]}-speaker {sorted(set(rows[te,1]))}: "
          f"r={te_r:.3f} MAE={te_mae:.4f} ({'PASS' if te_r >= 0.5 else 'FAIL'}) "
          f"[gate a: r>=0.5]")
    for s, (r, mae) in per_spk.items():
        print(f"         Spk{s}: r={r:.3f} MAE={mae:.4f}")
    return model, mc


def fit_mean(corpus_path, alpha=1.0, model_path=None):
    """Window-level calibrator: per-10s-window feature STATISTICS -> mean CQ.
    CQ (EGG) is a glottal property only weakly recoverable per frame from
    speech audio; aggregating to window means restores a robust target for
    clip-level Track B supervision (styles/intensity, not frame wobble)."""
    X, y, rows, mc = build_dataset(corpus_path)
    n_seq = len(np.unique(rows[:, 0]))
    Fs, Cs, Ss = [], [], []
    for i in range(n_seq):
        m = rows[:, 0] == i
        if not m.any():
            continue
        Fs.append(X[m].mean(0)); Cs.append(y[m].mean())
        Ss.append(rows[np.where(m)[0][0]])
    F, C = np.array(Fs), np.array(Cs)
    spk = np.array([s[1] for s in Ss]); split = np.array([s[2] for s in Ss])
    tr = split == "train"
    mu, sd = F[tr].mean(0), F[tr].std(0) + 1e-9
    Fz = (F - mu) / sd
    A = Fz[tr].T @ Fz[tr] + alpha * np.eye(F.shape[1])
    w = np.linalg.solve(A, Fz[tr].T @ C[tr])
    b = float((C[tr] - Fz[tr] @ w).mean())
    pred = np.clip(Fz @ w + b, 0.02, 0.98)
    te = ~tr
    r = float(np.corrcoef(pred[te], C[te])[0, 1])
    mae = float(np.abs(pred[te] - C[te]).mean())
    per_spk = {}
    for s in sorted(set(spk[te])):
        m2 = te & (spk == s)
        per_spk[s] = (float(np.corrcoef(pred[m2], C[m2])[0, 1]),
                      float(np.abs(pred[m2] - C[m2]).mean()))
    model = {"w": w, "b": b, "mu": mu, "sd": sd,
             "feat_names": np.array(FEAT_NAMES), "level": "window-mean",
             "test_speakers": sorted(set(spk[te])),
             "r_train": float(np.corrcoef(pred[tr], C[tr])[0, 1]),
             "r_heldout": r, "mae_heldout": mae,
             "per_speaker_mae": {str(k): v[1] for k, v in per_spk.items()}}
    if model_path:
        np.savez(model_path + ".window.npz", **model)
    print(f"[bridge] WINDOW-MEAN X {F.shape[0]} seqs "
          f"(train {tr.sum()} / held-out {te.sum()})")
    print(f"[bridge] HELD-OUT {sorted(set(spk[te]))}: r={r:.3f} "
          f"MAE={mae:.4f} ({'PASS' if r >= 0.5 else 'FAIL'}) [gate a: r>=0.5]")
    for s, (r2, m2) in per_spk.items():
        print(f"         Spk{s}: r={r2:.3f} MAE={m2:.4f}")
    return model


def domain_shift(trackb, sample=24, seed=0, corpus_path=None):
    """Feature-distribution gap AVID vs Track B (gate c)."""
    from scipy.io import wavfile
    rng = np.random.RandomState(seed)
    wavs = []
    for r, _, fs in os.walk(trackb):
        for fn in fs:
            if fn.lower().endswith(".wav"):
                wavs.append(os.path.join(r, fn))
    if len(wavs) > sample:
        wavs = [wavs[i] for i in rng.choice(len(wavs), sample, replace=False)]
    Fa = []
    for w in wavs:
        try:
            sr, d = wavfile.read(w)
        except Exception:
            continue
        if d.ndim > 1:
            d = d[:, 0]
        d = d.astype(np.float64) / (np.abs(d).max() + 1e-9)
        d = _resamp(d, sr)
        Fb = audio_features(d)
        keep = np.isfinite(Fb).all(1)
        Fa.append(Fb[keep][:2000])
    if not Fa:
        print("[bridge] no readable Track B wavs found")
        return None
    Ft = np.concatenate(Fa)
    mc = np.load(corpus_path or DEFAULTS["corpus"], allow_pickle=True)
    av = []
    for m in mc["meta"]:
        s, _ = _load(m["spk"])
        if s is None:
            continue
        a, win = _seq_window(m)
        av.append(audio_features(s[a:a + win]))
    Fa2 = np.concatenate([a[np.isfinite(a).all(1)] for a in av])[:len(Ft) * 4]
    print(f"[bridge] domain shift: AVID frames {Fa2.shape[0]} vs "
          f"Track B {Ft.shape[0]} ({len(wavs)} wavs)")
    print(f"  {'feature':<10} {'mean_A':>8} {'mean_B':>8} {'|z|':>6} "
          f"{'varB/A':>7}  gate c")
    ok = True
    for i, name in enumerate(FEAT_NAMES):
        mA, mB = Fa2[:, i].mean(), Ft[:, i].mean()
        pod = (Fa2[:, i].std() ** 2 + Ft[:, i].std() ** 2) / 2
        z = abs(mA - mB) / (np.sqrt(pod) + 1e-9)
        vf = Ft[:, i].var() / (Fa2[:, i].var() + 1e-9)
        g = z < 1.0 and vf < 2.0
        ok &= g
        print(f"  {name:<10} {mA:8.3f} {mB:8.3f} {z:6.3f} {vf:7.2f}  "
              f"{'PASS' if g else 'warn'}")
    print(f"[bridge] domain-shift gate c: {'PASS' if ok else 'CHECK DISTRIBUTIONS'}")
    return ok


def apply_cq(wav_path, sr, model_path=None, out=None):
    """Predict CQ proxy curve on arbitrary audio -> bio label (with
    uncertainty flag; acoustic inversion caveat per A5/A7)."""
    from scipy.io import wavfile
    sr0, d = wavfile.read(wav_path)
    if d.ndim > 1:
        d = d[:, 0]
    d = d.astype(np.float64) / (np.abs(d).max() + 1e-9)
    d = _resamp(d, sr0)
    if sr != SR:
        g = np.gcd(int(sr), SR)
        d = resample_poly(d, SR // g, sr // g)
    F = audio_features(d)
    F = np.nan_to_num(F)
    m = np.load(model_path or DEFAULTS["model"], allow_pickle=True)
    z = (F - m["mu"]) / m["sd"]
    cq = np.clip(z @ m["w"] + m["b"], 0.02, 0.98)
    out_json = out or wav_path.rsplit(".", 1)[0] + "_bio_proxy.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"source": "wav", "audio": wav_path,
                   "fs": SR, "fps": FPS, "model": os.path.basename(model_path),
                   "caveat": "acoustic CQ proxy (inversion of EGG) - noisier "
                             "than direct EGG; per A5/A7",
                   "uncertain_mae": float(m["mae_heldout"]),
                   "frames": int(len(cq)),
                   "n_voiced_like": int(np.sum(F[:, -1] > 2.0)),
                   "cq_mean": float(cq.mean()), "cq_std": float(cq.std()),
                   "curve": cq.astype(float).tolist()}, f)
    print(f"[bridge] applied to {len(cq)} frames -> {out_json} "
          f"(mean CQ {cq.mean():.3f})")
    return out_json


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fit", action="store_true")
    ap.add_argument("--fit-mean", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--domain-shift", action="store_true")
    ap.add_argument("--apply", type=str)
    ap.add_argument("--allow", action="store_true",
                    help="override the gate-a/c FAIL lockout (labels produced "
                         "only on explicit opt-in; A5/A7)")
    ap.add_argument("--corpus", type=str, default=DEFAULTS["corpus"])
    ap.add_argument("--model", type=str, default=DEFAULTS["model"])
    ap.add_argument("--trackb", type=str,
                    default=os.path.join(BASE, "opensinger_extracted"))
    ap.add_argument("--sample", type=int, default=24)
    ap.add_argument("--alpha", type=float, default=1.0)
    args = ap.parse_args()

    n_train = 2 if args.smoke else None
    seq_ids = None
    if args.smoke:
        mc = np.load(args.corpus, allow_pickle=True)
        tr = [i for i, m in enumerate(mc["meta"]) if m["spk"] not in TEST_SPEAKERS]
        te = [i for i, m in enumerate(mc["meta"]) if m["spk"] in TEST_SPEAKERS]
        seq_ids = tr[:4] + te[:2]
        print(f"[bridge] SMOKE: {len(seq_ids)} sequences "
              f"({len(tr[:4])} train + {len(te[:2])} held-out)", flush=True)
    if args.fit:
        fit(args.corpus, alpha=args.alpha, model_path=args.model,
            n_train=n_train, seq_ids=seq_ids)
    if args.fit_mean:
        fit_mean(args.corpus, alpha=args.alpha, model_path=args.model)
    if args.domain_shift:
        domain_shift(args.trackb, sample=args.sample, corpus_path=args.corpus)
    if args.apply and not args.allow:
        print("[bridge] LOCKED: gates a (r>=0.5) and c (domain shift) failed; "
              "no Track B labels may be derived from the acoustic CQ proxy "
              "unless --allow is explicitly set (A5/A7).", file=sys.stderr)
        raise SystemExit(2)
    if args.apply:
        apply_cq(args.apply, SR, model_path=args.model)


if __name__ == "__main__":
    main()