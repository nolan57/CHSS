# -*- coding: utf-8 -*-
"""dA9_l4v4_train: L4 completion v4 — Zbio-FiLM conditioning (design
fold-back: the v4.0 L4 contract conditions the completion on Zbio+6D).

Architecture = v3 (freq U-Net 48/96/192/384, mel128@44.1k, delta
prediction, f0 channel) + FiLM at the bottleneck:
    z [B,32,T] -> Linear(32 -> 2*192) -> gamma,beta per (channel, frame)
    mid = mid * (1 + gamma) + beta
Zbio per frame = frozen VAE encode + B-b-05 adapter residual (zcache,
precomputed locally; D3-conformant: identity enters as conditioning).

Writes l4_completion_v5.pt + l4_completion_v5_out.json
"""
import glob
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn
import librosa
import soundfile as sf
from scipy.signal import resample_poly

BASE = os.path.dirname(os.path.abspath(__file__))
BOX = os.environ.get("L4V3_BOX") == "1"

REN = ("/root/l4v3/renders_v2" if BOX
       else os.path.join(BASE, "data_pipeline", "dA9_l4v2", "renders_v2"))
ZC = ("/root/l4v3/zcache" if BOX
      else os.path.join(BASE, "data_pipeline", "dA9_l4v2", "zcache"))
CLIPS = ("/root/autodl-tmp/dss_clips" if BOX
         else r"D:\Docs\dataset-tools\datasets\clips")
OUT = os.path.join("/root/l4v3" if BOX else BASE, "l4_completion_v5.pt")
OUTJ = os.path.join("/root/l4v3" if BOX else BASE,
                    "l4_completion_v5_out.json")
SRV = 44100
SEED = 20260930
SEG = 256


def mel128_44(y44):
    S = librosa.feature.melspectrogram(
        y=y44, sr=SRV, n_mels=128, fmin=40.0, fmax=16000.0,
        n_fft=2048, hop_length=512, win_length=2048, window="hann",
        center=True, pad_mode="reflect", power=2.0)
    return np.log(S + 1e-5).astype(np.float32)


def f0_chan(f0, T, fps=86.133):
    t = np.arange(T) / fps
    fv = np.interp(t, np.arange(len(f0)) / 100.0, f0)
    lg = np.log(np.maximum(fv, 1e-6)) * (fv > 0)
    return (lg / np.log(1000.0)).astype(np.float32)[None, :]


class UNetFiLM(nn.Module):
    """v3 U-Net + Zbio FiLM at the bottleneck (192 ch, 16 freq bins)."""

    def __init__(self, ch=(48, 96, 192, 384), z_dim=32):
        super().__init__()
        self.inp = nn.Conv2d(2, ch[0], 3, padding=(1, 1))
        self.d1 = nn.Sequential(nn.GELU(),
                                nn.Conv2d(ch[0], ch[0], (3, 3),
                                          padding=(1, 1)))
        self.p1 = nn.Conv2d(ch[0], ch[0], (4, 3), stride=(2, 1),
                            padding=(1, 1))
        self.d2 = nn.Sequential(nn.GELU(),
                                nn.Conv2d(ch[0], ch[1], (3, 3),
                                          padding=(1, 1)))
        self.p2 = nn.Conv2d(ch[1], ch[1], (4, 3), stride=(2, 1),
                            padding=(1, 1))
        self.d3 = nn.Sequential(nn.GELU(),
                                nn.Conv2d(ch[1], ch[2], (3, 3),
                                          padding=(1, 1)))
        self.p3 = nn.Conv2d(ch[2], ch[2], (4, 3), stride=(2, 1),
                            padding=(1, 1))
        self.mid = nn.Sequential(nn.GELU(),
                                 nn.Conv2d(ch[2], ch[3], (3, 3),
                                           padding=(1, 1)),
                                 nn.GELU(),
                                 nn.Conv2d(ch[3], ch[2], (3, 3),
                                           padding=(1, 1)))
        self.film = nn.Linear(z_dim, 2 * ch[2])
        self.u3 = nn.ConvTranspose2d(ch[2], ch[2], (4, 3), stride=(2, 1),
                                     padding=(1, 1))
        self.c3 = nn.Sequential(nn.GELU(),
                                nn.Conv2d(ch[2] * 2, ch[1], (3, 3),
                                          padding=(1, 1)))
        self.u2 = nn.ConvTranspose2d(ch[1], ch[1], (4, 3), stride=(2, 1),
                                     padding=(1, 1))
        self.c2 = nn.Sequential(nn.GELU(),
                                nn.Conv2d(ch[1] * 2, ch[0], (3, 3),
                                          padding=(1, 1)))
        self.u1 = nn.ConvTranspose2d(ch[0], ch[0], (4, 3), stride=(2, 1),
                                     padding=(1, 1))
        self.c1 = nn.Sequential(nn.GELU(),
                                nn.Conv2d(ch[0] * 2, ch[0], (3, 3),
                                          padding=(1, 1)))
        self.out = nn.Conv2d(ch[0], 1, (3, 3), padding=(1, 1))
        nn.init.zeros_(self.out.weight)
        nn.init.zeros_(self.out.bias)

    def forward(self, x, z):                  # x [B,2,128,T]; z [B,32,Tz] or [B,Tz,32]
        import torch.nn.functional as UF
        h1 = self.d1(self.inp(x))
        h2 = self.d2(self.p1(h1))
        h3 = self.d3(self.p2(h2))
        m = self.mid(self.p3(h3))             # [B,192,16,T]
        if z.dim() == 3 and z.shape[1] == 32:
            gb = self.film(z.transpose(1, 2))     # [B,Tz,32]
        else:
            gb = self.film(z)
        half = gb.shape[-1] // 2
        gamma = gb[..., :half]                    # [B,Tz,256]
        beta = gb[..., half:]
        gamma4 = gamma.transpose(1, 2)[:, :, None, :]    # [B,256,1,Tz]
        beta4 = beta.transpose(1, 2)[:, :, None, :]
        gamma = UF.interpolate(gamma4, size=(1, m.shape[3]),
                               mode='nearest')[:, :, 0, :]
        beta = UF.interpolate(beta4, size=(1, m.shape[3]),
                              mode='nearest')[:, :, 0, :]
        m = m * (1.0 + gamma[:, :, None, :]) + beta[:, :, None, :]
        g3 = self.u3(m)[:, :, :h3.shape[2], :h3.shape[3]]
        g2 = self.c3(torch.cat([g3, h3], 1))
        g2 = self.u2(g2)
        g1 = self.c2(torch.cat([g2, h2], 1))
        g1 = self.u1(g1)
        g1 = self.c1(torch.cat([g1, h1], 1))
        return self.out(g1)


def load_pairs():
    pr = []
    for fp in sorted(glob.glob(os.path.join(REN, "*.npz"))):
        clip = os.path.splitext(os.path.basename(fp))[0]
        zp = os.path.join(ZC, clip + ".npz")
        if not os.path.exists(zp):
            continue
        z = np.load(fp)
        zz = np.load(zp)["z"]
        pr.append((clip, z["y16"].astype(np.float32), z["f0"], zz))
    return pr


def render_mel128(y16):
    return mel128_44(resample_poly(y16.astype(np.float64), 441, 160))


def real_mel128(clip):
    y, sr = sf.read(os.path.join(CLIPS, clip + ".wav"))
    if y.ndim > 1:
        y = y.mean(1)
    if sr != SRV:
        y = librosa.resample(np.asarray(y, float), orig_sr=sr,
                             target_sr=SRV)
    return mel128_44(np.asarray(y, dtype=np.float32))


def main():
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = torch.device("cuda" if (BOX and torch.cuda.is_available())
                       else "cpu")
    print(f"[l4v5] device {dev}", flush=True)
    pairs = load_pairs()
    print(f"[l4v5] {len(pairs)} paired clips (with z)", flush=True)
    rbuf, bbuf = {}, {}
    for i, (clip, y16, f0, zz) in enumerate(pairs):
        rbuf[clip] = render_mel128(y16)
        bbuf[clip] = real_mel128(clip)
        if (i + 1) % 20 == 0:
            print(f"[l4v5] mels {i+1}/{len(pairs)}", flush=True)
    n_ho = 10
    train, ho = pairs[:-n_ho], pairs[-n_ho:]

    model = UNetFiLM().to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    print(f"[l4v5] UNetFiLM params {n_par/1e6:.2f}M", flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-4)
    loss_f = nn.L1Loss()

    epochs = 40
    for ep in range(epochs):
        tot, n = 0.0, 0
        perm = np.random.permutation(len(train))
        for k in range(0, len(perm), 8):
            X, Yd, Zs = [], [], []
            for j in perm[k:k + 8]:
                clip, y16, f0, zz = train[j]
                mr, mb = rbuf[clip], bbuf[clip]
                T = min(mr.shape[1], mb.shape[1], zz.shape[0])
                s0 = np.random.randint(0, T - SEG) if T > SEG else 0
                L = min(SEG, T - s0)
                mr_s = mr[:, s0:s0 + L]
                mb_s = mb[:, s0:s0 + L]
                f_s = f0_chan(f0, T)[0, s0:s0 + L]
                X.append(np.stack([mr_s, np.broadcast_to(f_s, mr_s.shape)]))
                Yd.append(mb_s - mr_s)
                Zs.append(zz[s0:s0 + L].astype(np.float32))
            Lm = min(min(x.shape[2] for x in X),
                     min(y.shape[1] for y in Yd))
            X = torch.from_numpy(np.stack(
                [x[:, :, :Lm] for x in X])).to(dev)
            Yd = torch.from_numpy(np.stack(
                [y[:, :Lm] for y in Yd])).to(dev)
            # z resampled to mel-frame rate (z@100fps -> Lm frames @86fps)
            Z = torch.from_numpy(np.stack([np.array([
                np.interp(np.arange(Lm) / 86.133,
                          np.arange(len(zz)) / 100.0, zz[:, c])
                for c in range(32)], dtype=np.float32)
                for zz in Zs])).to(dev)
            pred = model(X, Z)
            loss = loss_f(pred, Yd)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss) * len(X)
            n += len(X)
        if (ep + 1) % 2 == 0 or ep == 0:
            print(f"[l4v5] ep {ep+1}/{epochs} delta-L1 {tot/max(n,1):.4f}",
                  flush=True)

    model.eval()
    errs, errs_in = [], []
    with torch.no_grad():
        for clip, y16, f0, zz in ho:
            mr, mb = rbuf[clip], bbuf[clip]
            T = min(mr.shape[1], mb.shape[1], zz.shape[0])
            X = np.stack([mr[:, :T],
                          np.broadcast_to(f0_chan(f0, T), (128, T))])[None]
            Z = np.array([np.interp(np.arange(T) / 86.133,
                                    np.arange(len(zz)) / 100.0, zz[:, c])
                          for c in range(32)], dtype=np.float32)[None]
            pred = model(torch.from_numpy(X).to(dev),
                         torch.from_numpy(Z).to(dev)).cpu().numpy()[0, 0]
            errs.append(float(np.abs(mr[:, :T] + pred - mb[:, :T]).mean()))
            errs_in.append(float(np.abs(mr[:, :T] - mb[:, :T]).mean()))
    med = float(np.median(errs))
    med_in = float(np.median(errs_in))
    torch.save({"state": model.state_dict(), "space": "mel128@44.1k",
                "film": True, "params": n_par}, OUT)
    out = {"component": "L4 completion v5 (Zbio-FiLM, articulation-integrated renders)",
           "arch": "v3 freq U-Net + Zbio FiLM at bottleneck, %.2fM params"
                   % (n_par / 1e6),
           "z_source": "frozen VAE encode + B-b-05 adapter residual "
                       "(D3-conformant conditioning)",
           "train_clips": len(train), "holdout_clips": len(ho),
           "epochs": epochs, "device": str(dev),
           "holdout_mel_l1": round(med, 4),
           "holdout_mel_l1_uncorrected_render": round(med_in, 4),
           "improvement_pct": round((1 - med / med_in) * 100, 1)}
    json.dump(out, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[l4v5] holdout L1 {med_in:.4f} (raw) -> {med:.4f} "
          f"(corrected, {(1 - med/med_in)*100:.1f}% better) -> {OUT}")


if __name__ == "__main__":
    main()
