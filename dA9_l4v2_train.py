# -*- coding: utf-8 -*-
"""dA9_l4v2_train: RENDER-PAIRED L4 completion v2.

Pairs = (physics-render 64-mel, real-clip 64-mel) on the SAME clip's own
timeline — the render-paired training the L4 v1 pretrain was missing.
Same architecture as L4 v1 (3+3 conv, gated residual, 64-mel @16k).
Holdout = last 10 clips (same deterministic split as B-b-05/L4 v1).

Writes l4_completion_v2.pt + l4_completion_v2_out.json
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
from dA9_render_hybrid import mel64_16k          # noqa: E402

REN = os.path.join(BASE, "data_pipeline", "dA9_l4v2", "renders")
CLIPS = r"D:\Docs\dataset-tools\datasets\clips"
OUT = "l4_completion_v2.pt"
OUTJ = "l4_completion_v2_out.json"
SR = 16000
SEED = 20260930


class L4Completion(torch.nn.Module):
    def __init__(self, n_mels=64, hidden=128):
        super().__init__()
        self.enc = torch.nn.Sequential(
            torch.nn.Conv1d(n_mels, hidden, 3, 1, 1), torch.nn.GELU(),
            torch.nn.Conv1d(hidden, hidden, 3, 1, 1), torch.nn.GELU(),
            torch.nn.Conv1d(hidden, hidden, 3, 1, 1), torch.nn.GELU())
        self.dec = torch.nn.Sequential(
            torch.nn.Conv1d(hidden, hidden, 3, 1, 1), torch.nn.GELU(),
            torch.nn.Conv1d(hidden, hidden, 3, 1, 1), torch.nn.GELU(),
            torch.nn.Conv1d(hidden, n_mels, 3, 1, 1))
        self.gate = torch.nn.Parameter(torch.tensor(0.5))

    def forward(self, x):
        return x + self.gate * self.dec(self.enc(x))


def real_mel(clip):
    y, sr = sf.read(os.path.join(CLIPS, clip + ".wav"))
    if y.ndim > 1:
        y = y.mean(1)
    if sr != SR:
        import librosa
        y = librosa.resample(np.asarray(y, float), orig_sr=sr, target_sr=SR)
    return mel64_16k(np.asarray(y, dtype=np.float32))


def main():
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = torch.device("cpu")
    pairs = []
    files = sorted(glob.glob(os.path.join(REN, "*.npz")))
    for fp in files:
        clip = os.path.splitext(os.path.basename(fp))[0]
        z = np.load(fp)
        pairs.append((clip, z["mel64"]))
    n_ho = 10
    train, ho = pairs[:-n_ho], pairs[-n_ho:]
    print(f"[l4v2] {len(train)} train / {len(ho)} holdout paired clips")

    model = L4Completion()
    opt = torch.optim.AdamW(model.parameters(), lr=3e-4)
    loss_f = torch.nn.L1Loss()
    seg = 400                                        # 4 s mel segments
    epochs = 60
    for ep in range(epochs):
        tot, n = 0.0, 0
        perm = np.random.permutation(len(train))
        for k in range(0, len(perm), 8):
            idxs = perm[k:k + 8]
            batch, targets = [], []
            for j in idxs:
                clip, mel = train[j]
                Y = real_mel_buf[clip]
                T = min(mel.shape[1], Y.shape[1])
                if T <= seg:
                    batch.append(mel[:, :T])
                    targets.append(Y[:, :T])
                    continue
                s = np.random.randint(0, T - seg)
                batch.append(mel[:, s:s + seg])
                targets.append(Y[:, s:s + seg])
            if not batch:
                continue
            L = min(b.shape[1] for b in batch)
            X = torch.from_numpy(np.stack([b[:, :L] for b in batch]))
            Yb = torch.from_numpy(np.stack([t[:, :L] for t in targets]))
            pred = model(X)
            loss = loss_f(pred, Yb)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss) * len(batch)
            n += len(batch)
        if (ep + 1) % 10 == 0 or ep == 0:
            print(f"[l4v2] ep {ep+1}/{epochs} loss {tot/max(n,1):.4f}",
                  flush=True)

    model.eval()
    errs, errs_in = [], []
    with torch.no_grad():
        for clip, mel in ho:
            Y = real_mel_buf[clip]
            L = min(mel.shape[1], Y.shape[1])
            pred = model(torch.from_numpy(mel[None, :, :L]))
            errs.append(float((pred - torch.from_numpy(Y[None, :, :L]))
                              .abs().mean()))
            errs_in.append(float((torch.from_numpy(mel[None, :, :L])
                                  - torch.from_numpy(Y[None, :, :L]))
                                 .abs().mean()))
    med = float(np.median(errs))
    med_in = float(np.median(errs_in))
    torch.save({"state": model.state_dict(), "n_mels": 64,
                "paired": True}, OUT)
    out = {"component": "L4 completion v2 (render-paired)",
           "train_clips": len(train), "holdout_clips": len(ho),
           "epochs": epochs,
           "holdout_mel_l1": round(med, 4),
           "holdout_mel_l1_uncorrected_render": round(med_in, 4),
           "improvement_pct": round((1 - med / med_in) * 100, 1)
           if med_in else None}
    json.dump(out, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[l4v2] holdout L1 {med_in:.4f} (raw render) -> {med:.4f} "
          f"(corrected) -> {OUT}")


if __name__ == "__main__":
    # cache real mels once
    real_mel_buf = {}
    for fp in sorted(glob.glob(os.path.join(REN, "*.npz"))):
        clip = os.path.splitext(os.path.basename(fp))[0]
        real_mel_buf[clip] = real_mel(clip)
    print(f"[l4v2] real-mel cache: {len(real_mel_buf)}")
    main()
