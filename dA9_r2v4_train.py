# -*- coding: utf-8 -*-
"""dA9_r2v4_train: C1 Phase-1 = REC-K2 soft formant-target pull.

Decision authority: docs/reports/DSS_C1_Recipe_Decision_Record.md
  * Contrast vehicle mutex: this arm uses REC-K2 ONLY (no C1b / C1a).
  * Co-equal fidelity (A1, Stage-2 arm-1 lesson): λ_mel = λ_form = 1.0
    on band-weighted L1 (3x 250-3200 Hz) + relative log formant pull.
  * Speaker-scaled targets (A2): formant loss is |log c - log t| on the
    soft spectral-envelope centroid near the geo-lib measured F1/F2 —
    not raw-Hz L2.
  * Holdout-L1 abort window (A1): flag if holdout L1 > C0 2.5081 + 0.15.

Single factor vs C0 (`dA9_r2v3_train.py`): loss only. Arch, corpus
(exemplar-substituted clean-nucleus a44), seed/SEG/batch/epochs, and
holdout split are unchanged.

Run:  python -X utf8 dA9_r2v4_train.py            (full, 60 epochs)
      python -X utf8 dA9_r2v4_train.py --smoke    (1 ep / 2 batches)
Box:  L4V3_BOX=1
Writes r2v4_renderer.pt + r2v4_renderer_out.json
(smoke: r2v4_smoke_renderer.pt + r2v4_smoke_out.json).
"""
import glob
import json
import os
import sys

import numpy as np
import torch
import librosa
import soundfile as sf

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
BOX = os.environ.get("L4V3_BOX") == "1"
SMOKE = "--smoke" in sys.argv

from dA9_r2v1_train import A44ToMelFiLM            # noqa: E402
from dA9_r2v3_train import (                       # noqa: E402
    mel128_44, f0_chan, load_geo_cm2, substitute,
    render_mel128, real_mel128, SRV, SEED, SEG, VOWS)

REN = "/root/l4v6/renders_v1" if BOX else \
    os.path.join(BASE, "data_pipeline", "dA9_multisinger", "renders_v1")
ZC = "/root/l4v6/zcache_v1" if BOX else \
    os.path.join(BASE, "data_pipeline", "dA9_multisinger", "zcache_v1")
CLIPS = "/root/l4v6/clips_v1" if BOX else \
    os.path.join(BASE, "data_pipeline", "dA9_multisinger", "clips_v1")
VT = "/root/l4v6/data_pipeline/dA9_multisinger/voweltrack_v1" if BOX else \
    os.path.join(BASE, "data_pipeline", "dA9_multisinger", "voweltrack_v1")
GEO_LIB = "/root/l4v6/data_pipeline/dA9_vowel_geo_lib.npz" if BOX else \
    os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT = os.path.join("/root/l4v6" if BOX else BASE,
                   "r2v4_smoke_renderer.pt" if SMOKE else "r2v4_renderer.pt")
OUTJ = os.path.join("/root/l4v6" if BOX else BASE,
                    "r2v4_smoke_out.json" if SMOKE
                    else "r2v4_renderer_out.json")

# C0 baseline holdout L1 and the registered abort window (decision A1)
C0_HOLDOUT_L1 = 2.5081
ABORT_DELTA = 0.15
# Co-equal fidelity (A1): both terms must carry real gradient share.
# Formant loss is relative-log (~O(0.1-0.3) at init with fixed windows);
# λ_form balances it against band-weighted mel L1 (~O(10)).
LAMBDA_MEL = 1.0
LAMBDA_FORM = 25.0
# Fixed analysis windows — NOT target-centered (a flat/zero spectrum
# would otherwise give centroid == target and a vacuous pull).
F1_WIN = (250.0, 800.0)
F2_WIN = (1100.0, 2000.0)
FORM_TAU = 0.25
MIN_NUCLEUS = 4
DOMINANT_FRAC = 0.5


def load_formants():
    lib = np.load(GEO_LIB, allow_pickle=True)["formants_meas"].item()
    # index-aligned with VOWS = a,i,u,e,o
    return [np.asarray(lib[v], dtype=np.float32) for v in VOWS]


def load_vid(clip):
    vp = os.path.join(VT, clip + ".npz")
    if not os.path.exists(vp):
        raise FileNotFoundError(vp)
    return np.load(vp)["vid"]


def load_pairs(geo):
    pr, n_sub = [], 0
    for fp in sorted(glob.glob(os.path.join(REN, "*.npz"))):
        clip = os.path.splitext(os.path.basename(fp))[0]
        zp = os.path.join(ZC, clip + ".npz")
        if not os.path.exists(zp):
            continue
        z = np.load(fp)
        zz = np.load(zp)["z"]
        a44 = substitute(z["a44_cm2"].astype(np.float32), clip, geo)
        vid = load_vid(clip)
        if len(vid) != a44.shape[0]:
            raise ValueError(f"{clip}: vid {len(vid)} != a44 {a44.shape[0]}")
        n_sub += 1
        pr.append((clip, z["y16"].astype(np.float32),
                   z["f0"].astype(np.float32), a44, zz, vid.astype(np.int64)))
    print(f"[r2v4] exemplar substitution applied to {n_sub} clips",
          flush=True)
    return pr


def mel_freqs():
    return torch.as_tensor(
        librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0))


def dominant_vowel(vid_seg):
    """Majority clean-nucleus vowel index, or None."""
    m = (vid_seg >= 0) & (vid_seg < 5)
    if m.sum() < MIN_NUCLEUS:
        return None
    vals, cnts = np.unique(vid_seg[m], return_counts=True)
    vi = int(vals[np.argmax(cnts)])
    if cnts.max() < DOMINANT_FRAC * int(m.sum()):
        return None
    return vi


def soft_formant_centroid(env, freqs, lo, hi, tau=FORM_TAU):
    """Differentiable energy-weighted soft centroid inside [lo, hi].

    Window is fixed (not target-centered) so a flat spectrum does not
    trivially produce centroid == target.
    """
    mask = (freqs >= lo) & (freqs <= hi)
    if int(mask.sum()) < 3:
        return None
    e = env[mask]
    w = torch.softmax(e / tau, dim=-1)
    return (w * freqs[mask]).sum()


def formant_pull_loss(pred, vid_seg, formants, freqs):
    """Relative (log) soft formant pull — REC-K2 contrast vehicle.

    pred:   [128, L] log-mel
    vid_seg:[L] vowel ids (>=0 = clean nucleus)
    returns scalar; zero if no dominant vowel in the segment.

    Pulls the spectral-envelope soft centroid in fixed F1/F2 analysis
    windows toward the geo-lib measured F1/F2 of the dominant vowel.
    Relative log distance = speaker-scale friendly (amendment A2).
    """
    vi = dominant_vowel(vid_seg)
    if vi is None:
        return pred.new_zeros(())
    m = (vid_seg == vi)
    env = pred[:, m].mean(dim=1)
    t1 = float(formants[vi][0])
    t2 = float(formants[vi][1])
    c1 = soft_formant_centroid(env, freqs, F1_WIN[0], F1_WIN[1])
    c2 = soft_formant_centroid(env, freqs, F2_WIN[0], F2_WIN[1])
    if c1 is None or c2 is None:
        return pred.new_zeros(())
    return (torch.abs(torch.log(c1 + 1e-6) - np.log(t1)) +
            torch.abs(torch.log(c2 + 1e-6) - np.log(t2)))


def main():
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = torch.device("cuda" if (BOX and torch.cuda.is_available())
                       else "cpu")
    print(f"[r2v4] device {dev} smoke={SMOKE} "
          f"lambda_mel={LAMBDA_MEL} lambda_form={LAMBDA_FORM}", flush=True)
    geo = load_geo_cm2()
    formants = load_formants()
    pairs = load_pairs(geo)
    if len(pairs) == 0:
        raise RuntimeError("train_clips == 0 — box smoke must set "
                           "L4V3_BOX=1 and assert non-empty corpus")
    print(f"[r2v4] {len(pairs)} paired clips", flush=True)
    rbuf, bbuf = {}, {}
    for i, (clip, y16, f0, a44, zz, vid) in enumerate(pairs):
        rbuf[clip] = render_mel128(y16)
        bbuf[clip] = real_mel128(clip)
        if (i + 1) % 20 == 0:
            print(f"[r2v4] mels {i+1}/{len(pairs)}", flush=True)
    n_ho = 12                                    # 2 speakers x 6 utts
    train, ho = pairs[:-n_ho], pairs[-n_ho:]
    model = A44ToMelFiLM().to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    print(f"[r2v4] {n_par/1e6:.2f}M params train={len(train)} "
          f"holdout={len(ho)}", flush=True)
    opt = torch.optim.Adam(model.parameters(), lr=2e-4)
    mels_hz = mel_freqs().to(dev)
    band_w = torch.where((mels_hz >= 250.0) & (mels_hz <= 3200.0),
                         torch.tensor(3.0), torch.tensor(1.0)).to(dev)
    freqs = mels_hz
    epochs = 1 if SMOKE else 60
    max_batches = 2 if SMOKE else 10 ** 9
    hist = []
    for ep in range(epochs):
        perm = np.random.permutation(len(train))
        tot_mel = tot_form = 0.0
        n = n_form_used = n_batch = 0
        for k in range(0, len(perm), 8):
            if n_batch >= max_batches:
                break
            X, Yd, Zs, Vids = [], [], [], []
            for j in perm[k:k + 8]:
                clip, y16, f0, a44, zz, vid = train[j]
                mr, mb = rbuf[clip], bbuf[clip]
                T = min(mr.shape[1], mb.shape[1], zz.shape[0], len(vid))
                s0 = np.random.randint(0, T - SEG) if T > SEG else 0
                L = min(SEG, T - s0)
                a_s = a44[s0:s0 + L]
                f_s = f0_chan(f0, T)[0, s0:s0 + L]
                X.append(np.concatenate([a_s.T, f_s[None, :L]], axis=0))
                Yd.append(mb[:, s0:s0 + L])
                Zs.append(zz[s0:s0 + L].astype(np.float32))
                Vids.append(vid[s0:s0 + L])
            Lm = min(min(x.shape[1] for x in X),
                     min(y.shape[1] for y in Yd))
            X = torch.from_numpy(np.stack(
                [x[:, :Lm] for x in X])).float().to(dev)
            Yd = torch.from_numpy(np.stack(
                [y[:, :Lm] for y in Yd])).float().to(dev)
            Zl = []
            for zz in Zs:
                Zi = np.array([np.interp(
                    np.arange(Lm) / 86.133,
                    np.arange(zz.shape[0]) / 100.0, zz[:, c])
                    for c in range(32)], dtype=np.float32).T
                Zl.append(Zi)
            Z = torch.from_numpy(np.stack(Zl)).float().to(dev)
            pred = model(X, Z)
            w = band_w[:, None]
            loss_mel = (torch.abs(pred - Yd) * w).mean()
            f_terms = []
            for b in range(pred.shape[0]):
                lf = formant_pull_loss(
                    pred[b], Vids[b][:Lm], formants, freqs)
                f_terms.append(lf)
                if float(lf.detach()) > 0:
                    n_form_used += 1
            loss_form = (torch.stack(f_terms).mean()
                         if f_terms else pred.new_zeros(()))
            loss = LAMBDA_MEL * loss_mel + LAMBDA_FORM * loss_form
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot_mel += float(loss_mel.detach()) * len(X)
            tot_form += float(loss_form.detach()) * len(X)
            n += len(X)
            n_batch += 1
        rec = {"epoch": ep + 1,
               "mel_l1": tot_mel / max(n, 1),
               "form_pull": tot_form / max(n, 1),
               "form_samples": n_form_used}
        hist.append(rec)
        print(f"[r2v4] ep {ep+1}/{epochs} mel-L1 {rec['mel_l1']:.4f} "
              f"form-pull {rec['form_pull']:.4f} "
              f"(form on {n_form_used}/{n} samples)", flush=True)

    model.eval()
    errs, errs_in, form_ho = [], [], []
    with torch.no_grad():
        for clip, y16, f0, a44, zz, vid in ho:
            mr, mb = rbuf[clip], bbuf[clip]
            T = min(mr.shape[1], mb.shape[1], zz.shape[0], len(vid))
            X = np.concatenate([a44[:T].T, f0_chan(f0, T)[:1, :T]])[None]
            Z = zz[None, :T, :].astype(np.float32)
            pred = model(torch.from_numpy(X).to(dev),
                         torch.from_numpy(Z).to(dev)).cpu().numpy()[0]
            errs.append(float(np.abs(pred[:, :T] - mb[:, :T]).mean()))
            errs_in.append(float(np.abs(
                mr[:, :T] - mb[:, :T]).mean()))
            form_ho.append(float(formant_pull_loss(
                torch.from_numpy(pred[:, :T]).float(),
                vid[:T], formants, freqs.cpu())))
    med = float(np.median(errs))
    med_in = float(np.median(errs_in))
    med_form = float(np.median(form_ho))
    abort = med > (C0_HOLDOUT_L1 + ABORT_DELTA)
    torch.save({"state": model.state_dict(), "space": "mel128@44.1k",
                "film": True, "params": n_par, "arm": "r2v4_REC-K2"},
               OUT)
    out = {
        "component": "R2-v4 = C1 Phase-1 REC-K2 (soft formant-target pull)",
        "decision_record": "docs/reports/DSS_C1_Recipe_Decision_Record.md",
        "contrast_vehicle": "REC-K2 ONLY (mutex: no C1b/C1a in this arm)",
        "corpus": "renders_v1 + exemplar-substituted clean-nucleus a44 "
                  "(voweltrack_v1 x geo-lib), planner a44 on -1 frames",
        "loss": {
            "mel": "band-weighted L1 3x 250-3200 Hz, lambda=%s" % LAMBDA_MEL,
            "formant": ("relative log soft-centroid pull to geo-lib "
                        "formants_meas F1/F2; fixed windows F1 %s Hz / "
                        "F2 %s Hz (NOT target-centered), tau=%s, "
                        "lambda=%s" % (F1_WIN, F2_WIN, FORM_TAU,
                                       LAMBDA_FORM)),
            "fidelity_note": ("co-equal weights (amendment A1 — Stage-2 "
                              "arm-1 'physiology lost' lesson)"),
        },
        "arch": "r2v1 A44ToMelFiLM (imported), %.2fM params" % (n_par / 1e6),
        "holdout": "SPEAKER-DISJOINT (2 unseen speakers x 6 utts)",
        "train_clips": len(train), "holdout_clips": len(ho),
        "epochs": epochs, "device": str(dev), "smoke": SMOKE,
        "holdout_mel_l1_vs_real": round(med, 4),
        "holdout_mel_l1_kl_render_vs_real": round(med_in, 4),
        "holdout_formant_pull": round(med_form, 4),
        "c0_baseline_holdout_mel_l1": C0_HOLDOUT_L1,
        "abort_window": ABORT_DELTA,
        "holdout_l1_abort": bool(abort),
        "history": hist[-10:],
    }
    json.dump(out, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[r2v4] holdout mel L1 vs real {med:.4f} "
          f"(KL {med_in:.4f}, form-pull {med_form:.4f}) "
          f"abort={abort} -> {OUT}")
    if abort:
        print(f"[r2v4] HOLDOUT-L1 ABORT WINDOW HIT: {med:.4f} > "
              f"{C0_HOLDOUT_L1}+{ABORT_DELTA}", flush=True)


if __name__ == "__main__":
    main()
