# -*- coding: utf-8 -*-
"""dA9_r2v6_train: C1 Phase-2 = REC-K1 target-space split bound to C1(b).

Decision authority: docs/reports/DSS_C1_Recipe_Decision_Record.md §7 Phase 2
  * Geometry head  — strong a44+f0+Zbio conditioning; target = freq-
    smoothed spectral envelope (what a44 uniquely determines).
    Supervised by C1(b) group-separation (mutex: C1(b) is THE contrast
    vehicle; REC-K2 stays out) + envelope L1.
  * Texture head   — WEAK conditioning (Zbio+f0 only, a44 zeroed) so it
    cannot carry or smooth vowel identity; target = residual detail.
  * y = geo + tex. Fidelity L1 on the sum (A1 co-equal / arm-1 lesson).
  * Holdout-L1 abort window vs C0 2.5081 + 0.15.

Single factor vs r2v5 (C1b-only): architecture = target-space split.
C1(b) loss definition is unchanged.

Run:  python -X utf8 dA9_r2v6_train.py [--smoke]
Writes r2v6_renderer.pt + r2v6_renderer_out.json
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

REN = "/root/l4v6/renders_v1" if BOX else \
    os.path.join(BASE, "data_pipeline", "dA9_multisinger", "renders_v1")
ZC = "/root/l4v6/zcache_v1" if BOX else \
    os.path.join(BASE, "data_pipeline", "dA9_multisinger", "zcache_v1")
CLIPS = "/root/l4v6/clips_v1" if BOX else \
    os.path.join(BASE, "data_pipeline", "dA9_multisinger", "clips_v1")
VT = "/root/l4v6/data_pipeline/dA9_multisinger/voweltrack_v1" if BOX else \
    os.path.join(BASE, "data_pipeline", "dA9_multisinger", "voweltrack_v1")
OUT = os.path.join("/root/l4v6" if BOX else BASE,
                   "r2v6_smoke_renderer.pt" if SMOKE else "r2v6_renderer.pt")
OUTJ = os.path.join("/root/l4v6" if BOX else BASE,
                    "r2v6_smoke_out.json" if SMOKE else "r2v6_renderer_out.json")

C0_HOLDOUT_L1 = 2.5081
ABORT_DELTA = 0.15
LAMBDA_MEL = 1.0
LAMBDA_GEO = 1.0
LAMBDA_C1B = 2.0
SEP_MARGIN = 1.0
SMOOTH_K = 9              # freq-axis smoothing for the geometry target
MIN_NUCLEUS = 4
DOMINANT_FRAC = 0.5


class A44ToMelSplit(nn.Module):
    """Geometry head (a44+f0+z) + texture head (z+f0 only).

    Texture is structurally unable to see a44, so it cannot carry or
    re-smooth vowel identity (REC-K1 causal contract).
    """

    def __init__(self, ch=(64, 128, 256), z_dim=32):
        super().__init__()
        self.inp = nn.Conv1d(45, ch[0], 5, padding=2)
        self.b1 = nn.Sequential(nn.GELU(), nn.Conv1d(ch[0], ch[0], 5,
                                                     padding=2))
        self.d1 = nn.Conv1d(ch[0], ch[1], 4, stride=2, padding=1)
        self.b2 = nn.Sequential(nn.GELU(), nn.Conv1d(ch[1], ch[1], 5,
                                                     padding=2))
        self.d2 = nn.Conv1d(ch[1], ch[2], 4, stride=2, padding=1)
        self.b3 = nn.Sequential(nn.GELU(), nn.Conv1d(ch[2], ch[2], 5,
                                                     padding=2))
        self.mid = nn.Sequential(nn.GELU(),
                                 nn.Conv1d(ch[2], ch[2] * 2, 3, padding=1),
                                 nn.GELU(),
                                 nn.Conv1d(ch[2] * 2, ch[2], 3, padding=1))
        self.film = nn.Linear(z_dim, 2 * ch[2])
        self.u2 = nn.ConvTranspose1d(ch[2], ch[1], 4, stride=2, padding=1)
        self.c2 = nn.Sequential(nn.GELU(), nn.Conv1d(ch[1] * 2, ch[1], 5,
                                                     padding=2))
        self.u1 = nn.ConvTranspose1d(ch[1], ch[0], 4, stride=2, padding=1)
        self.c1 = nn.Sequential(nn.GELU(), nn.Conv1d(ch[0] * 2, ch[0], 5,
                                                     padding=2))
        self.out_geo = nn.Conv1d(ch[0], 128, 3, padding=1)
        self.out_tex = nn.Conv1d(ch[0], 128, 3, padding=1)
        nn.init.zeros_(self.out_geo.weight)
        nn.init.zeros_(self.out_geo.bias)
        nn.init.zeros_(self.out_tex.weight)
        nn.init.zeros_(self.out_tex.bias)

    def encode(self, x, z):
        h1 = self.b1(self.inp(x))
        h2 = self.b2(self.d1(h1))
        h3 = self.b3(self.d2(h2))
        m = self.mid(h3)
        gb = self.film(z)
        half = gb.shape[-1] // 2
        gamma = gb[:, :, :half].transpose(1, 2)
        beta = gb[:, :, half:].transpose(1, 2)
        gamma = UF.interpolate(gamma, size=m.shape[2], mode="nearest")
        beta = UF.interpolate(beta, size=m.shape[2], mode="nearest")
        m = m * (1.0 + gamma) + beta
        g2 = UF.interpolate(self.u2(m), size=h2.shape[2], mode="nearest")
        g2 = self.c2(torch.cat([g2, h2], 1))
        g1 = UF.interpolate(self.u1(g2), size=h1.shape[2], mode="nearest")
        g1 = self.c1(torch.cat([g1, h1], 1))
        return g1

    def forward(self, x, z):
        # geometry: full conditioning
        g1 = self.encode(x, z)
        geo = self.out_geo(g1)
        # texture: a44 channels zeroed (only f0 remains in x[44])
        xw = x.clone()
        xw[:, :44, :] = 0.0
        g1w = self.encode(xw, z)
        tex = self.out_tex(g1w)
        return geo + tex, geo, tex


def smooth_freq(mel, k=SMOOTH_K):
    """Frequency-axis moving average. mel: [B, 128, T] -> [B, 128, T]."""
    pad = k // 2
    m = UF.pad(mel, (0, 0, pad, pad), mode="replicate")
    return UF.avg_pool1d(m.transpose(1, 2), k, stride=1).transpose(1, 2)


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
    print(f"[r2v6] exemplar substitution applied to {n_sub} clips",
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


def c1b_batch_loss(preds, vids, targets):
    """C1(b) on the GEOMETRY head only (contrast vehicle)."""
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
        p_means.append((preds[b] * w).sum(dim=1))
        t_means.append((targets[b] * w).sum(dim=1))
        bins.append(vi)
    if len(bins) < 2:
        return preds.new_zeros(()), 0
    P = torch.stack(p_means)
    T = torch.stack(t_means)
    ub = sorted(set(bins))
    sep = preds.new_zeros(())
    n_pairs = 0
    for i, vi in enumerate(ub):
        idx_i = torch.tensor([k for k, b in enumerate(bins) if b == vi],
                             device=preds.device)
        pi = P[idx_i].mean(0)
        for vj in ub:
            if vj <= vi:
                continue
            idx_j = torch.tensor([k for k, b in enumerate(bins) if b == vj],
                                 device=preds.device)
            pj = P[idx_j].mean(0)
            sep = sep + torch.relu(SEP_MARGIN - torch.norm(pi - pj, p=2))
            n_pairs += 1
    if n_pairs:
        sep = sep / n_pairs

    def between_std(M, bins_t):
        cols = []
        for vi in sorted(set(bins_t)):
            idx = [k for k, b in enumerate(bins_t) if b == vi]
            cols.append(M[torch.tensor(idx, device=M.device)].mean(0))
        if len(cols) < 2:
            return M.new_zeros(())
        return torch.stack(cols).std(dim=0).mean()
    var_loss = torch.abs(between_std(P, bins) - between_std(T, bins))
    return sep + var_loss, n_pairs


def main():
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = torch.device("cuda" if (BOX and torch.cuda.is_available())
                       else "cpu")
    print(f"[r2v6] device {dev} smoke={SMOKE} REC-K1+C1(b) "
          f"smooth_k={SMOOTH_K}", flush=True)
    geo = load_geo_cm2()
    pairs = load_pairs(geo)
    if len(pairs) == 0:
        raise RuntimeError("train_clips == 0")
    print(f"[r2v6] {len(pairs)} paired clips", flush=True)
    rbuf, bbuf = {}, {}
    for i, (clip, y16, f0, a44, zz, vid) in enumerate(pairs):
        rbuf[clip] = render_mel128(y16)
        bbuf[clip] = real_mel128(clip)
        if (i + 1) % 20 == 0:
            print(f"[r2v6] mels {i+1}/{len(pairs)}", flush=True)
    n_ho = 12
    train, ho = pairs[:-n_ho], pairs[-n_ho:]
    model = A44ToMelSplit().to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    print(f"[r2v6] {n_par/1e6:.2f}M params train={len(train)} "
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
        tot_mel = tot_geo = tot_c1b = 0.0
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
            y_hat, geo_h, tex_h = model(X, Z)
            y_geo_tgt = smooth_freq(Yd)
            w = band_w[:, None]
            loss_mel = (torch.abs(y_hat - Yd) * w).mean()
            loss_geo = (torch.abs(geo_h - y_geo_tgt) * w).mean()
            vid_list = [v[:Lm] for v in Vids]
            loss_c1b, n_pairs = c1b_batch_loss(geo_h, vid_list, y_geo_tgt)
            loss = (LAMBDA_MEL * loss_mel + LAMBDA_GEO * loss_geo +
                    LAMBDA_C1B * loss_c1b)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot_mel += float(loss_mel.detach()) * len(X)
            tot_geo += float(loss_geo.detach()) * len(X)
            tot_c1b += float(loss_c1b.detach()) * len(X)
            n_pairs_tot += n_pairs
            n += len(X)
            n_batch += 1
        rec = {"epoch": ep + 1,
               "mel_l1": tot_mel / max(n, 1),
               "geo_l1": tot_geo / max(n, 1),
               "c1b": tot_c1b / max(n, 1),
               "n_pairs": n_pairs_tot}
        hist.append(rec)
        print(f"[r2v6] ep {ep+1}/{epochs} mel {rec['mel_l1']:.4f} "
              f"geo {rec['geo_l1']:.4f} c1b {rec['c1b']:.4f} "
              f"(pairs {n_pairs_tot})", flush=True)

    model.eval()
    errs, errs_in, geo_only_err = [], [], []
    with torch.no_grad():
        for clip, y16, f0, a44, zz, vid in ho:
            mr, mb = rbuf[clip], bbuf[clip]
            T = min(mr.shape[1], mb.shape[1], zz.shape[0], len(vid))
            X = np.concatenate([a44[:T].T, f0_chan(f0, T)[:1, :T]])[None]
            Z = zz[None, :T, :].astype(np.float32)
            y_hat, geo_h, tex_h = model(
                torch.from_numpy(X).to(dev),
                torch.from_numpy(Z).to(dev))
            y_hat = y_hat.cpu().numpy()[0]
            geo_h = geo_h.cpu().numpy()[0]
            errs.append(float(np.abs(y_hat[:, :T] - mb[:, :T]).mean()))
            errs_in.append(float(np.abs(mr[:, :T] - mb[:, :T]).mean()))
            geo_only_err.append(float(np.abs(
                geo_h[:, :T] - smooth_freq(
                    torch.from_numpy(mb[:, :T])[None]).numpy()[0]).mean()))
    med = float(np.median(errs))
    med_in = float(np.median(errs_in))
    med_geo = float(np.median(geo_only_err))
    abort = med > (C0_HOLDOUT_L1 + ABORT_DELTA)
    torch.save({"state": model.state_dict(), "space": "mel128@44.1k",
                "film": True, "params": n_par,
                "arch": "A44ToMelSplit", "arm": "r2v6_REC-K1+C1b"}, OUT)
    out = {
        "component": "R2-v6 = C1 Phase-2 REC-K1 target-space split "
                     "+ C1(b) on geometry head",
        "decision_record": "docs/reports/DSS_C1_Recipe_Decision_Record.md",
        "contrast_vehicle": "C1(b) on GEOMETRY head only (mutex held)",
        "arch": {
            "class": "A44ToMelSplit",
            "geometry_head": "a44+f0+Zbio → freq-smoothed envelope",
            "texture_head": "Zbio+f0 only (a44 zeroed) → residual "
                            "(structurally cannot carry vowel identity)",
            "params": n_par,
        },
        "loss": {
            "mel": "band-weighted L1 on geo+tex, lambda=%s" % LAMBDA_MEL,
            "geo": "band-weighted L1 vs smoothed target, lambda=%s"
                   % LAMBDA_GEO,
            "c1b": "group-separation + var-match on geo head, lambda=%s"
                   % LAMBDA_C1B,
        },
        "holdout": "SPEAKER-DISJOINT (2 unseen speakers x 6 utts)",
        "train_clips": len(train), "holdout_clips": len(ho),
        "epochs": epochs, "device": str(dev), "smoke": SMOKE,
        "holdout_mel_l1_vs_real": round(med, 4),
        "holdout_mel_l1_kl_render_vs_real": round(med_in, 4),
        "holdout_geo_envelope_l1": round(med_geo, 4),
        "c0_baseline_holdout_mel_l1": C0_HOLDOUT_L1,
        "abort_window": ABORT_DELTA,
        "holdout_l1_abort": bool(abort),
        "history": hist[-10:],
    }
    json.dump(out, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[r2v6] holdout mel L1 {med:.4f} (KL {med_in:.4f}, "
          f"geo-env {med_geo:.4f}) abort={abort} -> {OUT}")
    if abort:
        print(f"[r2v6] HOLDOUT-L1 ABORT WINDOW HIT: {med:.4f} > "
              f"{C0_HOLDOUT_L1}+{ABORT_DELTA}", flush=True)


if __name__ == "__main__":
    main()
