# -*- coding: utf-8 -*-
"""dA9_r2_train: R2 NEURAL-PRIMARY RENDERER v0 (renderer arbitration R2).

Architecture-level test: can a neural renderer conditioned ONLY on the
articulatory score (a44 trajectory + f0 — no y_dsp, no reference audio,
contract-2 clean) carry the vowel contrast that the chain-family physics
cannot express?

  input  : [B, 45, T]  = a44 (44, cm^2 scale) + log-f0 channel
  output : [B, 128, T] mel @44.1 kHz (ln domain, vocoder-native)
  target : the REAL clip's mel (same timeline)

Architecture: temporal conv encoder-decoder (a44 -> mel is a filtering
problem; receptive field ~100 ms). ~3M params.

Data: the 58 multi-singer paired clips (renders_v2 npz carry a44_cm2
already). Holdout = last 6 clips (unseen speakers).
Writes l4v6/r2_renderer.pt + r2_renderer_out.json (BOX mode).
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

REN = ("/root/l4v6/renders" if BOX
       else os.path.join(BASE, "data_pipeline", "dA9_multisinger",
                         "renders"))
CLIPS = ("/root/l4v6/clips" if BOX
         else os.path.join(BASE, "data_pipeline", "dA9_multisinger",
                           "clips"))
OUT = os.path.join("/root/l4v6" if BOX else BASE, "r2_renderer.pt")
OUTJ = os.path.join("/root/l4v6" if BOX else BASE,
                    "r2_renderer_out.json")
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


class A44ToMel(nn.Module):
    """Temporal conv a44+f0 -> mel128. Receptive field ~300 ms."""

    def __init__(self, ch=(64, 128, 256)):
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
        self.u2 = nn.ConvTranspose1d(ch[2], ch[1], 4, stride=2, padding=1)
        self.c2 = nn.Sequential(nn.GELU(), nn.Conv1d(ch[1] * 2, ch[1], 5,
                                                     padding=2))
        self.u1 = nn.ConvTranspose1d(ch[1], ch[0], 4, stride=2, padding=1)
        self.c1 = nn.Sequential(nn.GELU(), nn.Conv1d(ch[0] * 2, ch[0], 5,
                                                     padding=2))
        self.out = nn.Conv1d(ch[0], 128, 3, padding=1)
        nn.init.zeros_(self.out.weight)
        nn.init.zeros_(self.out.bias)

    def forward(self, x):                     # [B,45,T]
        h1 = self.b1(self.inp(x))
        h2 = self.b2(self.d1(h1))
        h3 = self.b3(self.d2(h2))
        import torch.nn.functional as UF
        g2 = UF.interpolate(self.u2(h3), size=h2.shape[2], mode="linear",
                            align_corners=False)
        g2 = self.c2(torch.cat([g2, h2], 1))
        g1 = UF.interpolate(self.u1(g2), size=h1.shape[2], mode="linear",
                            align_corners=False)
        g1 = self.c1(torch.cat([g1, h1], 1))
        return self.out(g1)


def load_pairs():
    pr = []
    for fp in sorted(glob.glob(os.path.join(REN, "*.npz"))):
        clip = os.path.splitext(os.path.basename(fp))[0]
        z = np.load(fp)
        if "y16" not in z.files:
            continue
        pr.append((clip, z["y16"].astype(np.float32),
                   z["f0"].astype(np.float32),
                   z["a44_cm2"].astype(np.float32)))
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
    print(f"[r2] device {dev}", flush=True)
    pairs = load_pairs()
    print(f"[r2] {len(pairs)} paired clips", flush=True)
    rbuf, bbuf = {}, {}
    for i, (clip, y16, f0, a44) in enumerate(pairs):
        rbuf[clip] = render_mel128(y16)         # kept only for shape ref
        bbuf[clip] = real_mel128(clip)
        if (i + 1) % 20 == 0:
            print(f"[r2] mels {i+1}/{len(pairs)}", flush=True)
    n_ho = 6
    train, ho = pairs[:-n_ho], pairs[-n_ho:]

    model = A44ToMel().to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    print(f"[r2] A44ToMel params {n_par/1e6:.2f}M", flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-4)
    loss_f = nn.L1Loss()

    epochs = 60
    for ep in range(epochs):
        tot, n = 0.0, 0
        perm = np.random.permutation(len(train))
        for k in range(0, len(perm), 8):
            X, Yd = [], []
            for j in perm[k:k + 8]:
                clip, y16, f0, a44 = train[j]
                mr, mb = rbuf[clip], bbuf[clip]
                T = min(mr.shape[1], mb.shape[1], a44.shape[0])
                s0 = np.random.randint(0, T - SEG) if T > SEG else 0
                L = min(SEG, T - s0)
                a_s = a44[s0:s0 + L]                     # cm^2 [L,44]
                f_s = f0_chan(f0, T)[0, s0:s0 + L]
                X.append(np.concatenate(
                    [a_s.T, f_s[None, :L]], axis=0))    # [45,L]
                Yd.append(mb[:, s0:s0 + L])
            Lm = min(min(x.shape[1] for x in X),
                     min(y.shape[1] for y in Yd))
            X = torch.from_numpy(np.stack(
                [x[:, :Lm] for x in X])).to(dev)
            Yd = torch.from_numpy(np.stack(
                [y[:, :Lm] for y in Yd])).to(dev)
            pred = model(X)
            loss = loss_f(pred, Yd)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss) * len(X)
            n += len(X)
        if (ep + 1) % 10 == 0 or ep == 0:
            print(f"[r2] ep {ep+1}/{epochs} mel-L1 {tot/max(n,1):.4f}",
                  flush=True)

    model.eval()
    errs, errs_in = [], []
    with torch.no_grad():
        for clip, y16, f0, a44 in ho:
            mr, mb = rbuf[clip], bbuf[clip]
            T = min(mr.shape[1], mb.shape[1], a44.shape[0])
            X = np.concatenate([a44[:T].T,
                                f0_chan(f0, T)[:1, :T]])[None]
            pred = model(torch.from_numpy(X).to(dev)).cpu().numpy()[0]
            errs.append(float(np.abs(pred[:, :T] - mb[:, :T]).mean()))
            errs_in.append(float(np.abs(
                mr[:, :T] - mb[:, :T]).mean()))
    med = float(np.median(errs))
    med_in = float(np.median(errs_in))
    torch.save({"state": model.state_dict(), "space": "mel128@44.1k",
                "cond": "a44+f0", "params": n_par}, OUT)
    out = {"component": "R2 neural-primary renderer v0 (a44+f0 -> mel, "
                        "no y_dsp, no reference audio — contract-2 clean)",
           "arch": "temporal conv enc-dec, %.2fM params" % (n_par / 1e6),
           "train_clips": len(train), "holdout_clips": len(ho),
           "holdout_is_unseen_speakers": True,
           "epochs": epochs, "device": str(dev),
           "holdout_mel_l1_vs_real": round(med, 4),
           "holdout_mel_l1_kl_render_vs_real": round(med_in, 4),
           "note": "R2 generates acoustics from geometry alone; the KL "
                   "render L1 is the physics-backend reference point"}
    json.dump(out, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[r2] holdout mel L1 vs real {med:.4f} "
          f"(KL render vs real {med_in:.4f}) -> {OUT}")


if __name__ == "__main__":
    main()
