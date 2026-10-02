# -*- coding: utf-8 -*-
"""dA9_r2v5_train: C1 Phase-1b = C1(b) variance-preservation /
group-separation on geo-lib vowel bins.

Decision authority: docs/reports/DSS_C1_Recipe_Decision_Record.md
  * Contrast vehicle mutex: this arm uses C1(b) ONLY (no REC-K2 / C1a).
  * C1(b) = group-separation on geo-lib bins, conditioning-driven
    (vowel id from the exemplar-substituted track), NO unconditional
    prior, NO adversarial.
  * Co-equal fidelity (A1): band-weighted L1 kept at λ_mel=1.0 so
    Stage-2 arm-1 "physiology lost" cannot repeat.
  * Holdout-L1 abort window (A1): flag if holdout L1 > C0 2.5081 + 0.15.

Single factor vs C0 (`dA9_r2v3_train.py`): loss only (add C1b term).
Single factor vs R2-v4 (`dA9_r2v4_train.py`): contrast vehicle swapped
(REC-K2 formant pull OUT, C1b group-separation IN) — mutex honored.

C1(b) loss (per batch):
  1. dominant-vowel bin per sample (from voweltrack vid);
  2. group-separation hinge: ||mean_pred(vi) - mean_pred(vj)|| >= margin
     for every vowel pair present;
  3. variance-preservation: between-bin std of pred means must track
     the target's between-bin std (prevents mean-collapse without an
     unconditional prior).

Run:  python -X utf8 dA9_r2v5_train.py            (full, 60 epochs)
      python -X utf8 dA9_r2v5_train.py --smoke    (1 ep / 2 batches)
Box:  L4V3_BOX=1
Writes r2v5_renderer.pt + r2v5_renderer_out.json
(smoke: r2v5_smoke_renderer.pt + r2v5_smoke_out.json).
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
                   "r2v5_smoke_renderer.pt" if SMOKE else "r2v5_renderer.pt")
OUTJ = os.path.join("/root/l4v6" if BOX else BASE,
                    "r2v5_smoke_out.json" if SMOKE
                    else "r2v5_renderer_out.json")

C0_HOLDOUT_L1 = 2.5081
ABORT_DELTA = 0.15
LAMBDA_MEL = 1.0
LAMBDA_C1B = 2.0
SEP_MARGIN = 1.0          # ln-mel L2 between vowel-bin means
MIN_NUCLEUS = 4
DOMINANT_FRAC = 0.5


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
    print(f"[r2v5] exemplar substitution applied to {n_sub} clips",
          flush=True)
    return pr


def dominant_vowel(vid_seg):
    m = (vid_seg >= 0) & (vid_seg < 5)
    if m.sum() < MIN_NUCLEUS:
        return None
    vals, cnts = np.unique(vid_seg[m], return_counts=True)
    vi = int(vals[np.argmax(cnts)])
    if cnts.max() < DOMINANT_FRAC * int(m.sum()):
        return None
    return vi


def c1b_group_separation_loss(pred, vid_seg):
    """Group-separation hinge on dominant-vowel bins (conditioning-only).

    pred: [128, L] log-mel; vid_seg: [L]
    Pushes this sample's mean mel away from other samples' bins is done
    at BATCH level (see c1b_batch_loss). Per-sample hook kept for
    logging. Returns 0 here — real term is batch-level.
    """
    return pred.new_zeros(())


def c1b_batch_loss(preds, vids, targets):
    """C1(b) batch loss = group-separation + variance-preservation.

    preds:   [B, 128, L]   log-mel predictions
    targets: [B, 128, L]   real-mel targets
    vids:    list of [L]   vowel tracks
    """
    B = preds.shape[0]
    bins, p_means, t_means = [], [], []
    for b in range(B):
        vi = dominant_vowel(vids[b])
        if vi is None:
            continue
        m = torch.from_numpy((vids[b] == vi).astype(np.float32)).to(
            preds.device)
        if float(m.sum()) < MIN_NUCLEUS:
            continue
        w = m / m.sum()
        # [128, L] @ [L] -> [128]
        p_means.append((preds[b] * w).sum(dim=1))
        t_means.append((targets[b] * w).sum(dim=1))
        bins.append(vi)
    if len(bins) < 2:
        return preds.new_zeros(()), 0
    P = torch.stack(p_means)          # [N, 128]
    T = torch.stack(t_means)
    # unique bins present
    ub = sorted(set(bins))
    # 1) group-separation hinge between bin centroids
    sep = preds.new_zeros(())
    n_pairs = 0
    for i, vi in enumerate(ub):
        pi = P[torch.tensor([k for k, b in enumerate(bins) if b == vi],
                            device=preds.device)].mean(0)
        for vj in ub:
            if vj <= vi:
                continue
            pj = P[torch.tensor([k for k, b in enumerate(bins) if b == vj],
                                device=preds.device)].mean(0)
            d = torch.norm(pi - pj, p=2)
            sep = sep + torch.relu(SEP_MARGIN - d)
            n_pairs += 1
    if n_pairs:
        sep = sep / n_pairs
    # 2) variance-preservation: between-bin std of pred means vs targets
    def between_std(M, bins_t):
        cols = []
        for vi in sorted(set(bins_t)):
            idx = [k for k, b in enumerate(bins_t) if b == vi]
            cols.append(M[torch.tensor(idx, device=M.device)].mean(0))
        if len(cols) < 2:
            return M.new_zeros(())
        C = torch.stack(cols)                     # [n_bins, 128]
        return C.std(dim=0).mean()                # mean over mel bins
    var_p = between_std(P, bins)
    var_t = between_std(T, bins)
    var_loss = torch.abs(var_p - var_t)
    return sep + var_loss, n_pairs


def main():
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = torch.device("cuda" if (BOX and torch.cuda.is_available())
                       else "cpu")
    print(f"[r2v5] device {dev} smoke={SMOKE} "
          f"lambda_mel={LAMBDA_MEL} lambda_c1b={LAMBDA_C1B} "
          f"margin={SEP_MARGIN}", flush=True)
    geo = load_geo_cm2()
    pairs = load_pairs(geo)
    if len(pairs) == 0:
        raise RuntimeError("train_clips == 0 — set L4V3_BOX=1 on the box")
    print(f"[r2v5] {len(pairs)} paired clips", flush=True)
    rbuf, bbuf = {}, {}
    for i, (clip, y16, f0, a44, zz, vid) in enumerate(pairs):
        rbuf[clip] = render_mel128(y16)
        bbuf[clip] = real_mel128(clip)
        if (i + 1) % 20 == 0:
            print(f"[r2v5] mels {i+1}/{len(pairs)}", flush=True)
    n_ho = 12
    train, ho = pairs[:-n_ho], pairs[-n_ho:]
    model = A44ToMelFiLM().to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    print(f"[r2v5] {n_par/1e6:.2f}M params train={len(train)} "
          f"holdout={len(ho)}", flush=True)
    opt = torch.optim.Adam(model.parameters(), lr=2e-4)
    mels_hz = torch.as_tensor(
        librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0))
    band_w = torch.where((mels_hz >= 250.0) & (mels_hz <= 3200.0),
                         torch.tensor(3.0), torch.tensor(1.0)).to(dev)
    epochs = 1 if SMOKE else 60
    max_batches = 2 if SMOKE else 10 ** 9
    hist = []
    for ep in range(epochs):
        perm = np.random.permutation(len(train))
        tot_mel = tot_c1b = 0.0
        n = n_batch = n_pairs_tot = 0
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
            vid_list = [v[:Lm] for v in Vids]
            loss_c1b, n_pairs = c1b_batch_loss(pred, vid_list, Yd)
            loss = LAMBDA_MEL * loss_mel + LAMBDA_C1B * loss_c1b
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot_mel += float(loss_mel.detach()) * len(X)
            tot_c1b += float(loss_c1b.detach()) * len(X)
            n_pairs_tot += n_pairs
            n += len(X)
            n_batch += 1
        rec = {"epoch": ep + 1,
               "mel_l1": tot_mel / max(n, 1),
               "c1b": tot_c1b / max(n, 1),
               "n_pairs": n_pairs_tot}
        hist.append(rec)
        print(f"[r2v5] ep {ep+1}/{epochs} mel-L1 {rec['mel_l1']:.4f} "
              f"c1b {rec['c1b']:.4f} (pairs {n_pairs_tot})", flush=True)

    model.eval()
    errs, errs_in, c1b_ho = [], [], []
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
            # holdout c1b on a single sample cannot separate; log 0
            c1b_ho.append(0.0)
    med = float(np.median(errs))
    med_in = float(np.median(errs_in))
    abort = med > (C0_HOLDOUT_L1 + ABORT_DELTA)
    torch.save({"state": model.state_dict(), "space": "mel128@44.1k",
                "film": True, "params": n_par, "arm": "r2v5_C1b"},
               OUT)
    out = {
        "component": "R2-v5 = C1 Phase-1b C1(b) group-separation",
        "decision_record": "docs/reports/DSS_C1_Recipe_Decision_Record.md",
        "contrast_vehicle": "C1(b) ONLY (mutex: no REC-K2/C1a in this arm)",
        "c1b_definition": ("variance-preservation + group-separation on "
                           "geo-lib vowel bins; conditioning-driven "
                           "(dominant-vowel from voweltrack); NO "
                           "unconditional prior; NO adversarial"),
        "corpus": "renders_v1 + exemplar-substituted clean-nucleus a44 "
                  "(voweltrack_v1 x geo-lib), planner a44 on -1 frames",
        "loss": {
            "mel": "band-weighted L1 3x 250-3200 Hz, lambda=%s"
                   % LAMBDA_MEL,
            "c1b": ("batch group-separation hinge (margin=%s ln-mel L2) "
                    "+ between-bin std match (pred vs target), lambda=%s"
                    % (SEP_MARGIN, LAMBDA_C1B)),
            "fidelity_note": "co-equal fidelity kept (amendment A1)",
        },
        "arch": "r2v1 A44ToMelFiLM (imported), %.2fM params" % (n_par / 1e6),
        "holdout": "SPEAKER-DISJOINT (2 unseen speakers x 6 utts)",
        "train_clips": len(train), "holdout_clips": len(ho),
        "epochs": epochs, "device": str(dev), "smoke": SMOKE,
        "holdout_mel_l1_vs_real": round(med, 4),
        "holdout_mel_l1_kl_render_vs_real": round(med_in, 4),
        "c0_baseline_holdout_mel_l1": C0_HOLDOUT_L1,
        "abort_window": ABORT_DELTA,
        "holdout_l1_abort": bool(abort),
        "history": hist[-10:],
    }
    json.dump(out, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[r2v5] holdout mel L1 vs real {med:.4f} "
          f"(KL {med_in:.4f}) abort={abort} -> {OUT}")
    if abort:
        print(f"[r2v5] HOLDOUT-L1 ABORT WINDOW HIT: {med:.4f} > "
              f"{C0_HOLDOUT_L1}+{ABORT_DELTA}", flush=True)


if __name__ == "__main__":
    main()
