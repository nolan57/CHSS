# -*- coding: utf-8 -*-
"""dA9_l4v3_train: L4 completion v3 — the capacity push (menu option a).

Deltas vs v2:
  - works in the VOCODER's native space: 128-mel @44.1 kHz (no 64->128
    band-nearest mapping loss, full-band delta possible)
  - U-Net over frequency (128 -> 16 bins, 4 scales, channels 48/96/192/384,
    ~8M params vs v2's ~0.4M 3+3 conv)
  - extra input channel: normalized log-f0 contour (voicing aid)
  - predicts the DELTA (zero-init final conv = identity start),
    corrected = render_mel + delta

Pairs: 106 physics-render/real clips (deterministic re-render, y16 cached).
Holdout: last 10 clips (same split as v2/B-b-05).
Writes l4_completion_v3.pt + l4_completion_v3_out.json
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
sys.path.insert(0, BASE)

BOX = os.environ.get("L4V3_BOX") == "1"
REN = ("/root/l4v3/renders" if BOX
       else os.path.join(BASE, "data_pipeline", "dA9_l4v2", "renders"))
CLIPS = ("/root/autodl-tmp/dss_clips" if BOX
         else r"D:\Docs\dataset-tools\datasets\clips")
OUT = os.path.join("/root/l4v3" if BOX else BASE, "l4_completion_v3.pt")
OUTJ = os.path.join("/root/l4v3" if BOX else BASE,
                    "l4_completion_v3_out.json")
SR = 16000
SRV = 44100
SEED = 20260930
SEG = 256                      # vocoder-mel frames (~3 s @86 fps)


def mel128_44(y44):
    stft_kw = dict(n_fft=2048, hop_length=512, win_length=2048, window="hann",
                   center=True, pad_mode="reflect", power=2.0)
    S = librosa.feature.melspectrogram(y=y44, sr=SRV, n_mels=128,
                                       fmin=40.0, fmax=16000.0, **stft_kw)
    return np.log(S + 1e-5).astype(np.float32)          # ln domain [128,T]


def f0_chan(f0, T, fps=86.133):
    t = np.arange(T) / fps
    fv = np.interp(t, np.arange(len(f0)) / 100.0, f0)
    lg = np.log(np.maximum(fv, 1e-6)) * (fv > 0)
    hi = np.log(1000.0)
    return (lg / hi).astype(np.float32)[None, :]        # [1,T] in [-?,1]


class UNetFreq(nn.Module):
    """U-Net over the mel-frequency axis; time axis preserved (k_t=3)."""

    def __init__(self, ch=(48, 96, 192, 384)):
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

    def forward(self, x):                     # x: [B,2,128,T]
        h1 = self.d1(self.inp(x))             # [B,c0,128,T]
        h2 = self.d2(self.p1(h1))             # [B,c1,64,T]
        h3 = self.d3(self.p2(h2))             # [B,c2,32,T]
        m = self.mid(self.p3(h3))             # [B,c2,16,T]
        g3 = self.u3(m)                       # [B,c2,32,T]
        g2 = self.c3(torch.cat([g3, h3], 1))  # [B,c1,32,T]
        g2 = self.u2(g2)                      # [B,c1,64,T]
        g1 = self.c2(torch.cat([g2, h2], 1))  # [B,c0,64,T]
        g1 = self.u1(g1)                      # [B,c0,128,T]
        g1 = self.c1(torch.cat([g1, h1], 1))  # [B,c0,128,T]
        # pad/crop freq to 128 (stride-2 chain: 128->64->32->16 exact)
        return self.out(g1)


def load_pairs():
    pr = []
    for fp in sorted(glob.glob(os.path.join(REN, "*.npz"))):
        clip = os.path.splitext(os.path.basename(fp))[0]
        z = np.load(fp)
        pr.append((clip, z["y16"].astype(np.float32), z["f0"]))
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
    print(f"[l4v3] device {dev}", flush=True)
    pairs = load_pairs()
    print(f"[l4v3] {len(pairs)} paired clips", flush=True)
    rbuf, bbuf = {}, {}
    for clip, y16, f0 in pairs:
        rbuf[clip] = render_mel128(y16)
        bbuf[clip] = real_mel128(clip)
        assert abs(rbuf[clip].shape[1] - bbuf[clip].shape[1]) < 4, clip
    n_ho = 10
    train, ho = pairs[:-n_ho], pairs[-n_ho:]

    model = UNetFreq().to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    print(f"[l4v3] UNetFreq params {n_par/1e6:.2f}M", flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-4)
    loss_f = nn.L1Loss()

    epochs = 40
    for ep in range(epochs):
        tot, n = 0.0, 0
        perm = np.random.permutation(len(train))
        for k in range(0, len(perm), 8):
            X, Yd = [], []
            for j in perm[k:k + 8]:
                clip, y16, f0 = train[j]
                mr, mb = rbuf[clip], bbuf[clip]
                T = min(mr.shape[1], mb.shape[1])
                if T <= SEG:
                    s0 = 0
                else:
                    s0 = np.random.randint(0, T - SEG)
                L = min(SEG, T - s0)
                mr_s = mr[:, s0:s0 + L]
                mb_s = mb[:, s0:s0 + L]
                f_s = f0_chan(f0, T)[0, s0:s0 + L]
                X.append(np.stack([mr_s, np.broadcast_to(f_s, mr_s.shape)]))
                Yd.append(mb_s - mr_s)
            Lm = min(x.shape[2] for x in X)
            X = torch.from_numpy(np.stack(
                [x[:, :, :Lm] for x in X])).to(dev)
            Yd = torch.from_numpy(np.stack(
                [y[:, :Lm] for y in Yd])).to(dev)
            pred = model(X)
            loss = loss_f(pred, Yd)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss) * len(X)
            n += len(X)
        if (ep + 1) % 5 == 0 or ep == 0:
            print(f"[l4v3] ep {ep+1}/{epochs} delta-L1 {tot/max(n,1):.4f}",
                  flush=True)

    model.eval()
    errs, errs_in = [], []
    with torch.no_grad():
        for clip, y16, f0 in ho:
            mr, mb = rbuf[clip], bbuf[clip]
            T = min(mr.shape[1], mb.shape[1])
            X = np.stack([mr[:, :T],
                          np.broadcast_to(f0_chan(f0, T), (128, T))])[None]
            pred = model(torch.from_numpy(X).to(dev)).cpu().numpy()[0, 0]
            errs.append(float(np.abs(mr[:, :T] + pred - mb[:, :T]).mean()))
            errs_in.append(float(np.abs(mr[:, :T] - mb[:, :T]).mean()))
    med = float(np.median(errs))
    med_in = float(np.median(errs_in))
    torch.save({"state": model.state_dict(), "space": "mel128@44.1k",
                "params": n_par}, OUT)
    out = {"component": "L4 completion v3 (capacity push, mel128@44.1k)",
           "arch": "freq U-Net 48/96/192/384, ~%.1fM params, delta "
                   "prediction, f0 channel" % (n_par / 1e6),
           "train_clips": len(train), "holdout_clips": len(ho),
           "epochs": epochs, "device": str(dev),
           "holdout_mel_l1": round(med, 4),
           "holdout_mel_l1_uncorrected_render": round(med_in, 4),
           "improvement_pct": round((1 - med / med_in) * 100, 1)}
    json.dump(out, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[l4v3] holdout L1 {med_in:.4f} (raw) -> {med:.4f} "
          f"(corrected, {(1 - med/med_in)*100:.1f}% better) -> {OUT}")


if __name__ == "__main__":
    main()
