# -*- coding: utf-8 -*-
"""dA9_r2v7_train: C1(a) — adversarial / distribution matching per
vowel bin (a44-bin), on the REC-K1 scaffold.

Decision authority: docs/reports/DSS_C1_Recipe_Decision_Record.md §6
  * C1(a) is THE contrast vehicle (mutex: no REC-K2 / C1(b) in this arm).
  * Small prior weight + anneal (registered): λ_adv 0.05 → 0.30 linear.
  * Scaffold = A44ToMelSplit (Phase-2): geometry head (a44+f0+z) +
    a44-blind texture head — keeps the fidelity that single-head
    contrast arms lost (r2v6 holdout 2.599, abort=False).
  * Discriminator D(mel_patch, vowel_onehot) — conditional, per-bin
    distribution matching. Non-saturating GAN loss.
  * Fidelity guards unchanged (A1): band-weighted L1 on sum + geo.
  * Acceptance still requires ABX + Intervention Gate (§5.5) — those
    are NOT closed by this script.

Run:  python -X utf8 dA9_r2v7_train.py [--smoke]
Box:  L4V3_BOX=1
Writes r2v7_renderer.pt + r2v7_renderer_out.json
"""
import glob
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as UF
import librosa

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
BOX = os.environ.get("L4V3_BOX") == "1"
SMOKE = "--smoke" in sys.argv

from dA9_r2v3_train import (                       # noqa: E402
    f0_chan, load_geo_cm2, substitute,
    render_mel128, real_mel128, SEED, SEG)
from dA9_r2v6_train import A44ToMelSplit, smooth_freq, load_vid  # noqa: E402

REN = "/root/l4v6/renders_v1" if BOX else \
    os.path.join(BASE, "data_pipeline", "dA9_multisinger", "renders_v1")
ZC = "/root/l4v6/zcache_v1" if BOX else \
    os.path.join(BASE, "data_pipeline", "dA9_multisinger", "zcache_v1")
CLIPS = "/root/l4v6/clips_v1" if BOX else \
    os.path.join(BASE, "data_pipeline", "dA9_multisinger", "clips_v1")
OUT = os.path.join("/root/l4v6" if BOX else BASE,
                   "r2v7_smoke_renderer.pt" if SMOKE else "r2v7_renderer.pt")
OUTJ = os.path.join("/root/l4v6" if BOX else BASE,
                    "r2v7_smoke_out.json" if SMOKE else "r2v7_renderer_out.json")

C0_HOLDOUT_L1 = 2.5081
ABORT_DELTA = 0.15
LAMBDA_MEL = 1.0
LAMBDA_GEO = 1.0
ADV_START = 0.05
ADV_END = 0.30
MIN_NUCLEUS = 4
DOMINANT_FRAC = 0.5
N_VOW = 5


class CondPatchDisc(nn.Module):
    """Conditional discriminator D(mel_patch, vowel_onehot).

    Vowel enters as N_VOW constant spatial channels (one-hot broadcast),
    concatenated with the mel channel — per-bin conditioning without a
    fragile embedding expand.
    """

    def __init__(self, n_vow=N_VOW, ch=(32, 64, 128)):
        super().__init__()
        self.n_vow = n_vow
        self.c1 = nn.Conv2d(1 + n_vow, ch[0], 3, padding=1)
        self.c2 = nn.Conv2d(ch[0], ch[1], 3, stride=2, padding=1)
        self.c3 = nn.Conv2d(ch[1], ch[2], 3, stride=2, padding=1)
        self.out = nn.Conv2d(ch[2], 1, 3, padding=1)
        self.act = nn.LeakyReLU(0.2)

    def forward(self, mel, vow):           # mel [B,128,T] vow [B]
        v = UF.one_hot(vow, self.n_vow).float()      # [B,5]
        vmap = v[:, :, None, None].expand(
            -1, -1, mel.shape[1], mel.shape[2])      # [B,5,128,T]
        x = torch.cat([mel[:, None], vmap], dim=1)  # [B,6,128,T]
        h = self.act(self.c1(x))
        h = self.act(self.c2(h))
        h = self.act(self.c3(h))
        return self.out(h)                 # [B,1,h,w] patch logits


def dominant_vowel(vid_seg):
    m = (vid_seg >= 0) & (vid_seg < 5)
    if m.sum() < MIN_NUCLEUS:
        return None
    vals, cnts = np.unique(vid_seg[m], return_counts=True)
    vi = int(vals[np.argmax(cnts)])
    if cnts.max() < DOMINANT_FRAC * int(m.sum()):
        return None
    return int(vi)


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
            raise ValueError(f"{clip}: vid mismatch")
        n_sub += 1
        pr.append((clip, z["y16"].astype(np.float32),
                   z["f0"].astype(np.float32), a44, zz, vid.astype(np.int64)))
    print(f"[r2v7] exemplar substitution on {n_sub} clips", flush=True)
    return pr


def main():
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = torch.device("cuda" if (BOX and torch.cuda.is_available())
                       else "cpu")
    print(f"[r2v7] device {dev} smoke={SMOKE} C1(a) adv "
          f"{ADV_START}->{ADV_END} on REC-K1 scaffold", flush=True)
    geo = load_geo_cm2()
    pairs = load_pairs(geo)
    if not pairs:
        raise RuntimeError("train_clips == 0")
    rbuf, bbuf = {}, {}
    for i, (clip, y16, f0, a44, zz, vid) in enumerate(pairs):
        rbuf[clip] = render_mel128(y16)
        bbuf[clip] = real_mel128(clip)
        if (i + 1) % 20 == 0:
            print(f"[r2v7] mels {i+1}/{len(pairs)}", flush=True)
    n_ho = 12
    train, ho = pairs[:-n_ho], pairs[-n_ho:]
    G = A44ToMelSplit().to(dev)
    D = CondPatchDisc().to(dev)
    n_par = sum(p.numel() for p in G.parameters())
    print(f"[r2v7] G {n_par/1e6:.2f}M + D "
          f"{sum(p.numel() for p in D.parameters())/1e6:.2f}M "
          f"train={len(train)} holdout={len(ho)}", flush=True)
    opt_g = torch.optim.Adam(G.parameters(), lr=2e-4)
    opt_d = torch.optim.Adam(D.parameters(), lr=1e-4)
    bce = nn.BCEWithLogitsLoss()
    mels_hz = torch.as_tensor(
        librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0))
    band_w = torch.where((mels_hz >= 250.0) & (mels_hz <= 3200.0),
                         torch.tensor(3.0), torch.tensor(1.0)).to(dev)
    epochs = 1 if SMOKE else 60
    max_batches = 2 if SMOKE else 10 ** 9
    steps_per_ep = max(1, len(train) // 8)
    total_steps = epochs * steps_per_ep
    hist = []
    for ep in range(epochs):
        perm = np.random.permutation(len(train))
        tot_mel = tot_geo = tot_adv = tot_d = 0.0
        n = n_batch = 0
        for k in range(0, len(perm), 8):
            if n_batch >= max_batches:
                break
            step = ep * steps_per_ep + n_batch
            lam_adv = ADV_START + (ADV_END - ADV_START) * min(
                1.0, step / max(1, total_steps))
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
            # vowel labels for D (dominant per sample; 0 if none)
            vlab = []
            for v in Vids:
                vi = dominant_vowel(v[:Lm])
                vlab.append(0 if vi is None else vi)
            vlab = torch.tensor(vlab, dtype=torch.long, device=dev)

            # --- D step ---
            y_hat, geo_h, tex_h = G(X, Z)
            d_real = D(Yd, vlab)
            d_fake = D(y_hat.detach(), vlab)
            loss_d = bce(d_real, torch.ones_like(d_real)) + \
                bce(d_fake, torch.zeros_like(d_fake))
            opt_d.zero_grad()
            loss_d.backward()
            opt_d.step()

            # --- G step ---
            y_hat, geo_h, tex_h = G(X, Z)
            y_geo_tgt = smooth_freq(Yd)
            w = band_w[:, None]
            loss_mel = (torch.abs(y_hat - Yd) * w).mean()
            loss_geo = (torch.abs(geo_h - y_geo_tgt) * w).mean()
            # adversarial on the SUM (distribution of final mel per bin)
            d_gen = D(y_hat, vlab)
            loss_adv = bce(d_gen, torch.ones_like(d_gen))
            loss_g = (LAMBDA_MEL * loss_mel + LAMBDA_GEO * loss_geo +
                      lam_adv * loss_adv)
            opt_g.zero_grad()
            loss_g.backward()
            opt_g.step()

            tot_mel += float(loss_mel.detach()) * len(X)
            tot_geo += float(loss_geo.detach()) * len(X)
            tot_adv += float(loss_adv.detach()) * len(X)
            tot_d += float(loss_d.detach()) * len(X)
            n += len(X)
            n_batch += 1
        rec = {"epoch": ep + 1,
               "mel_l1": tot_mel / max(n, 1),
               "geo_l1": tot_geo / max(n, 1),
               "adv_g": tot_adv / max(n, 1),
               "adv_d": tot_d / max(n, 1),
               "lam_adv": lam_adv}
        hist.append(rec)
        print(f"[r2v7] ep {ep+1}/{epochs} mel {rec['mel_l1']:.4f} "
              f"geo {rec['geo_l1']:.4f} advG {rec['adv_g']:.4f} "
              f"advD {rec['adv_d']:.4f} λ={lam_adv:.3f}", flush=True)

    G.eval()
    errs, errs_in = [], []
    with torch.no_grad():
        for clip, y16, f0, a44, zz, vid in ho:
            mr, mb = rbuf[clip], bbuf[clip]
            T = min(mr.shape[1], mb.shape[1], zz.shape[0], len(vid))
            X = np.concatenate([a44[:T].T, f0_chan(f0, T)[:1, :T]])[None]
            Z = zz[None, :T, :].astype(np.float32)
            y_hat, geo_h, tex_h = G(torch.from_numpy(X).to(dev),
                                    torch.from_numpy(Z).to(dev))
            y_hat = y_hat.cpu().numpy()[0]
            errs.append(float(np.abs(y_hat[:, :T] - mb[:, :T]).mean()))
            errs_in.append(float(np.abs(mr[:, :T] - mb[:, :T]).mean()))
    med = float(np.median(errs))
    med_in = float(np.median(errs_in))
    abort = med > (C0_HOLDOUT_L1 + ABORT_DELTA)
    torch.save({"state": G.state_dict(), "space": "mel128@44.1k",
                "film": True, "params": n_par,
                "arch": "A44ToMelSplit", "arm": "r2v7_C1a"}, OUT)
    out = {
        "component": "R2-v7 = C1(a) adversarial per-bin on REC-K1 scaffold",
        "decision_record": "docs/reports/DSS_C1_Recipe_Decision_Record.md",
        "contrast_vehicle": "C1(a) ONLY (mutex: no REC-K2/C1(b))",
        "prior_note": ("adversarial prior can invent contrast — ABX + "
                       "Intervention Gate still REQUIRED for acceptance"),
        "arch": "A44ToMelSplit + CondPatchDisc",
        "adv_schedule": {"start": ADV_START, "end": ADV_END,
                         "anneal": "linear over all steps"},
        "loss": {
            "mel": "band-weighted L1 on geo+tex, lambda=%s" % LAMBDA_MEL,
            "geo": "band-weighted L1 vs smoothed target, lambda=%s"
                   % LAMBDA_GEO,
            "adv": "non-saturating GAN, D(mel, vowel_onehot), λ_annealed",
        },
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
    print(f"[r2v7] holdout mel L1 {med:.4f} (KL {med_in:.4f}) "
          f"abort={abort} -> {OUT}")
    if abort:
        print(f"[r2v7] HOLDOUT-L1 ABORT WINDOW HIT", flush=True)


if __name__ == "__main__":
    main()
