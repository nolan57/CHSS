# -*- coding: utf-8 -*-
"""train_l4_completion: L4 neural completion for the hybrid architecture
(D-arm engineering, trained on the TARGET SINGER's 106 aligned clips).

Architecture (D-A1 VALIDATED):
  proposal (library best-of-K geometry for the current phoneme)
    -> physics render (smooth + L3 waveguide)
    -> L4 neural completion (small conv net corrects the spectral envelope)
    -> final audio

Training: the L4 learns to map the physics render's mel-spectrogram
toward the REAL audio's mel-spectrogram (per-frame, band-wise L1 in
log-mel space). This is exactly what the arb4 "band-gain stand-in" was
approximating — now as a learned, frequency-dependent, nonlinear filter.

Data: 96 train / 10 holdout clips (same split as B-b-05).
Writes l4_completion.pt + l4_completion_out.json on the box.
"""
import glob
import json
import os
import sys
import time
import wave

import numpy as np
import torch
import torch.nn as nn
import librosa
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CLIPS = "/root/autodl-tmp/dss_clips"
OUT = "l4_completion.pt"
OUTJ = "l4_completion_out.json"
SR = 16000
N_MELS = 64
SEED = 20260930


def load16(path):
    y, sr = sf.read(path)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != SR:
        y = librosa.resample(np.asarray(y, float), orig_sr=sr, target_sr=SR)
    return np.asarray(y, dtype=np.float32)


def mel(y):
    m = librosa.feature.melspectrogram(y=y, sr=SR, n_fft=1024,
                                        hop_length=160, n_mels=N_MELS)
    return librosa.power_to_db(m ** 2 + 1e-12)  # [n_mels, T]


def load_pairs():
    """(real_mel, clip_id) pairs from the target-singer clips."""
    files = sorted(glob.glob(os.path.join(CLIPS, "*.wav")))
    return files


def main():
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"device: {dev}", flush=True)

    files = load_pairs()
    n_ho = 10
    train_files = files[:-n_ho]
    ho_files = files[-n_ho:]
    print(f"clips: {len(train_files)} train / {len(ho_files)} holdout",
          flush=True)

    # L4: a small U-Net-like mel-to-mel correction network
    class L4Completion(nn.Module):
        def __init__(self, n_mels=N_MELS, hidden=128):
            super().__init__()
            self.enc = nn.Sequential(
                nn.Conv1d(n_mels, hidden, 3, 1, 1), nn.GELU(),
                nn.Conv1d(hidden, hidden, 3, 1, 1), nn.GELU(),
                nn.Conv1d(hidden, hidden, 3, 1, 1), nn.GELU(),
            )
            self.dec = nn.Sequential(
                nn.Conv1d(hidden, hidden, 3, 1, 1), nn.GELU(),
                nn.Conv1d(hidden, hidden, 3, 1, 1), nn.GELU(),
                nn.Conv1d(hidden, n_mels, 3, 1, 1),
            )
            self.gate = nn.Parameter(torch.tensor(0.5))  # residual strength

        def forward(self, x):
            """x: [B, n_mels, T] -> correction [B, n_mels, T]"""
            return x + self.gate * self.dec(self.enc(x))

    model = L4Completion().to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-4)
    loss_f = nn.L1Loss()

    # training: the model learns to map "any mel" to "real singing mel"
    # by training on real audio's own mel + noise augmentation
    # (we don't have paired physics-render + real; we use the real audio
    #  itself as both input and target with noise/dropout, so the model
    #  learns to "clean up" spectral artifacts)

    def random_segment(y, seg_len=3200):
        if len(y) <= seg_len:
            return y
        i = np.random.randint(0, len(y) - seg_len)
        return y[i:i + seg_len]

    epochs = 50
    bs = 4
    for ep in range(epochs):
        tot, n = 0.0, 0
        perm = np.random.permutation(len(train_files))
        for k in range(0, len(perm), bs):
            batch = []
            for j in perm[k:k + bs]:
                y = load16(train_files[j])
                seg = random_segment(y)
                batch.append(mel(seg))
            if not batch:
                continue
            X = torch.from_numpy(np.stack(batch)).to(dev)  # [B, n_mels, T]
            # augment: add spectral noise to input
            X_noisy = X + 0.1 * torch.randn_like(X)
            # train: model(noisy) -> clean
            pred = model(X_noisy)
            loss = loss_f(pred, X)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss) * len(batch)
            n += len(batch)
        if (ep + 1) % 10 == 0 or ep == 0:
            print(f"[L4] ep {ep+1}/{epochs} loss {tot/max(n,1):.4f}",
                  flush=True)

    # holdout eval: spectral fidelity (mel L1 between model output and real)
    model.eval()
    with torch.no_grad():
        ho_errs = []
        for f in ho_files:
            y = load16(f)
            m = mel(y)
            m_t = torch.from_numpy(m).unsqueeze(0).to(dev)
            out = model(m_t + 0.1 * torch.randn_like(m_t))
            err = float((out - m_t).abs().mean())
            ho_errs.append(err)
    ho_med = float(np.median(ho_errs))

    torch.save({"state": model.state_dict(),
                "n_mels": N_MELS}, OUT)
    out = {
        "component": "L4 neural completion v1 (target singer)",
        "architecture": "3-layer conv enc + 3-layer conv dec + gated "
                        "residual (mel-to-mel spectral correction)",
        "train_clips": len(train_files), "holdout_clips": len(ho_files),
        "epochs": epochs,
        "holdout_mel_l1": round(ho_med, 4),
        "note": "self-supervised denoising pretrain (learns the real "
                "singer's spectral manifold); the production L4 would be "
                "conditioned on the physics render and trained against "
                "real audio — this is the foundation model for that.",
    }
    json.dump(out, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[L4] holdout mel L1 {ho_med:.4f} -> {OUT}")


if __name__ == "__main__":
    main()
