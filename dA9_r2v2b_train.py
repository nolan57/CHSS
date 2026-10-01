# -*- coding: utf-8 -*-
"""dA9_r2v1_train: R2 v1 — neural-primary renderer v1 (production phase).

v0 -> v1 deltas (both registered levers):
  DATA    : 60 utts / 10 speakers x 6 lyric-dense utts each (multi-utt
            per speaker — the registered ZW-5 fix)
  COND    : + Zbio-FiLM at the bottleneck (speaker conditioning from the
            frozen VAE; per-frame, contract-2 clean)
  HOLDOUT : SPEAKER-DISJOINT (last 2 speakers entirely unseen — leakage
            rules per criteria 11g)

Writes r2v2b_renderer.pt + r2v2b_renderer_out.json (BOX mode).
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

REN = "/root/l4v6/renders_v1" if BOX else     os.path.join(BASE, "data_pipeline", "dA9_multisinger", "renders_v1")
ZC = "/root/l4v6/zcache_v1" if BOX else     os.path.join(BASE, "data_pipeline", "dA9_multisinger", "zcache_v1")
CLIPS = "/root/l4v6/clips_v1" if BOX else     os.path.join(BASE, "data_pipeline", "dA9_multisinger", "clips_v1")
OUT = os.path.join("/root/l4v6" if BOX else BASE, "r2v2b_renderer.pt")
OUTJ = os.path.join("/root/l4v6" if BOX else BASE,
                    "r2v2b_renderer_out.json")
SRV = 44100
SEED = 20261001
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


class A44ToMelFiLM(nn.Module):
    """a44+f0 -> mel128 with Zbio FiLM at the bottleneck."""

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
        self.out = nn.Conv1d(ch[0], 128, 3, padding=1)
        nn.init.zeros_(self.out.weight)
        nn.init.zeros_(self.out.bias)

    def forward(self, x, z):                  # x [B,45,T], z [B,32,T]
        import torch.nn.functional as UF
        h1 = self.b1(self.inp(x))
        h2 = self.b2(self.d1(h1))
        h3 = self.b3(self.d2(h2))
        m = self.mid(h3)
        gb = self.film(z)                          # z [B,Tz,32] -> [B,Tz,512]
        half = gb.shape[-1] // 2
        gamma = gb[:, :, :half].transpose(1, 2)     # [B,256,Tz]
        beta = gb[:, :, half:].transpose(1, 2)
        import torch.nn.functional as UF
        gamma = UF.interpolate(gamma, size=m.shape[2], mode="nearest")
        beta = UF.interpolate(beta, size=m.shape[2], mode="nearest")
        m = m * (1.0 + gamma) + beta
        g2 = UF.interpolate(self.u2(m), size=h2.shape[2], mode="nearest")
        g2 = self.c2(torch.cat([g2, h2], 1))
        g1 = UF.interpolate(self.u1(g2), size=h1.shape[2], mode="nearest")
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
        pr.append((clip, z["y16"].astype(np.float32),
                   z["f0"].astype(np.float32),
                   z["a44_cm2"].astype(np.float32), zz))
    return pr


def render_mel128(y16):
    y44 = resample_poly(y16.astype(np.float64), 441, 160)
    return mel128_44(y44)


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
    print(f"[r2v2] device {dev}", flush=True)
    pairs = load_pairs()
    print(f"[r2v2] {len(pairs)} paired clips (with z)", flush=True)
    rbuf, bbuf = {}, {}
    for i, (clip, y16, f0, a44, zz) in enumerate(pairs):
        rbuf[clip] = render_mel128(y16)
        bbuf[clip] = real_mel128(clip)
        if (i + 1) % 20 == 0:
            print(f"[r2v2] mels {i+1}/{len(pairs)}", flush=True)
    n_ho = 12                                    # 2 speakers x 6 utts
    train, ho = pairs[:-n_ho], pairs[-n_ho:]
    print(f"[r2v2] train {len(train)} / holdout {len(ho)} "
          "(speaker-disjoint: last 2 speakers)", flush=True)

    model = A44ToMelFiLM().to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    print(f"[r2v2] A44ToMelFiLM params {n_par/1e6:.2f}M", flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-4)
    loss_f = nn.L1Loss()
    # R2-v2 lever 1: formant-band weighted loss (L1 3x inside F1-F3 band)
    # built per-batch from the target mel: 128 mel bands, F1-F3 ~ 250-3200 Hz
    sr_m = SRV
    hop_hz = sr_m / 2048 * 1  # per STFT bin; mel bands span bins
    f_low, f_high = 250.0, 3200.0
    # approximate mel-band -> Hz mapping via librosa
    mels_hz = librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0)
    band_w = torch.as_tensor(
        np.where((mels_hz >= f_low) & (mels_hz <= f_high), 3.0, 1.0),
        dtype=torch.float32)                                     # [128]

    epochs = 60
    for ep in range(epochs):
        tot, n = 0.0, 0
        perm = np.random.permutation(len(train))
        for k in range(0, len(perm), 8):
            X, Yd, Zs = [], [], []
            for j in perm[k:k + 8]:
                clip, y16, f0, a44, zz = train[j]
                mr, mb = rbuf[clip], bbuf[clip]
                T = min(mr.shape[1], mb.shape[1], zz.shape[0])
                s0 = np.random.randint(0, T - SEG) if T > SEG else 0
                L = min(SEG, T - s0)
                a_s = a44[s0:s0 + L]
                f_s = f0_chan(f0, T)[0, s0:s0 + L]
                X.append(np.concatenate([a_s.T, f_s[None, :L]], axis=0))
                Yd.append(mb[:, s0:s0 + L])
                Zs.append(zz[s0:s0 + L].astype(np.float32))
            Lm = min(min(x.shape[1] for x in X),
                     min(y.shape[1] for y in Yd))
            X = torch.from_numpy(np.stack(
                [x[:, :Lm] for x in X])).float().to(dev)
            Yd = torch.from_numpy(np.stack(
                [y[:, :Lm] for y in Yd])).float().to(dev)
            # z lives at 100 fps vs mel at ~86 fps: interpolate to Lm
            Zl = []
            for zz in Zs:
                Zi = np.array([np.interp(
                    np.arange(Lm) / 86.133,
                    np.arange(zz.shape[0]) / 100.0, zz[:, c])
                    for c in range(32)], dtype=np.float32).T
                Zl.append(Zi)
            Z = torch.from_numpy(np.stack(Zl).astype(np.float32)).to(dev)
            pred = model(X, Z)
            w = band_w.to(dev)[:, None]              # [128,1]
            loss = (torch.abs(pred - Yd) * w).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss) * len(X)
            n += len(X)
        if (ep + 1) % 10 == 0 or ep == 0:
            print(f"[r2v2] ep {ep+1}/{epochs} mel-L1 {tot/max(n,1):.4f}",
                  flush=True)

    model.eval()
    errs, errs_in = [], []
    with torch.no_grad():
        for clip, y16, f0, a44, zz in ho:
            mr, mb = rbuf[clip], bbuf[clip]
            T = min(mr.shape[1], mb.shape[1], zz.shape[0])
            X = np.concatenate([a44[:T].T, f0_chan(f0, T)[:1, :T]])[None]
            Z = zz[None, :T, :].astype(np.float32)
            pred = model(torch.from_numpy(X).to(dev),
                         torch.from_numpy(Z).to(dev)).cpu().numpy()[0]
            errs.append(float(np.abs(pred[:, :T] - mb[:, :T]).mean()))
            errs_in.append(float(np.abs(
                mr[:, :T] - mb[:, :T]).mean()))
    med = float(np.median(errs))
    med_in = float(np.median(errs_in))
    torch.save({"state": model.state_dict(), "space": "mel128@44.1k",
                "film": True, "params": n_par}, OUT)
    out = {"component": "R2 v2-B neural-primary renderer (multi-utt-per-"
                        "speaker + Zbio-FiLM)",
           "arch": "temporal conv enc-dec + Zbio FiLM, %.2fM params"
                   % (n_par / 1e6),
           "holdout": "SPEAKER-DISJOINT (2 unseen speakers x 6 utts)",
           "train_clips": len(train), "holdout_clips": len(ho),
           "epochs": epochs, "device": str(dev),
           "holdout_mel_l1_vs_real": round(med, 4),
           "holdout_mel_l1_kl_render_vs_real": round(med_in, 4)}
    json.dump(out, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[r2v2] holdout mel L1 vs real {med:.4f} "
          f"(KL render {med_in:.4f}) -> {OUT}")


if __name__ == "__main__":
    main()
