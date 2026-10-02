# -*- coding: utf-8 -*-
"""dA9_r2v3_train: R2-v3 = C0 arm — TARGET-SOURCE FIX ONLY (exemplar
conditioning), one factor vs the B arm.

Evidence chain (P1 Case-1 / P2 E2 / collapse probe 40abab3):
  * A (formant-band weighting) and B (labelled "exemplar corpus", but
    scripts/data identical to A — holdout 2.5193 vs 2.519) exhausted the
    OBJECTIVE-side levers without ever changing the conditioning source;
  * the training pairs' a44 was the planner/CoreArtic stream throughout
    (renders_v1 a44: median 0.828 cm2 from any geo-lib exemplar, 0%
    near-matches), so the target-source lever has never been run;
  * C0 runs it: every CLEAN NUCLEUS frame's a44 is replaced by the
    P2-proven geo-lib exemplar of its nucleus vowel (sidecar
    voweltrack_v1 built by dA9_vowel_track.py; -1 frames — glides, coda
    segments, constricted/velum/unvoiced frames — keep the planner a44
    so consonantal configurations are never wiped).

Unchanged vs B (single factor): arch = r2v1 A44ToMelFiLM (imported —
one source of truth), band-weighted L1 (3x in 250-3200 Hz), Zbio-FiLM,
seed/SEG/batch/epochs/holdout, real-mel targets.
NOT in this arm: the variance/anti-collapse loss — that is C1, run only
if C0 still collapses.

Run:  python -X utf8 dA9_r2v3_train.py            (full, 60 epochs)
      python -X utf8 dA9_r2v3_train.py --smoke    (1 ep / 2 batches)
Box:  L4V3_BOX=1 (renders_v1 / zcache_v1 / clips_v1, writes under
      /root/l4v6).
Writes r2v3_renderer.pt + r2v3_renderer_out.json
(smoke: r2v3_smoke_renderer.pt + r2v3_smoke_out.json).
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
SMOKE = "--smoke" in sys.argv

from dA9_r2v1_train import A44ToMelFiLM            # noqa: E402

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
                   "r2v3_smoke_renderer.pt" if SMOKE
                   else "r2v3_renderer.pt")
OUTJ = os.path.join("/root/l4v6" if BOX else BASE,
                    "r2v3_smoke_out.json" if SMOKE
                    else "r2v3_renderer_out.json")
SRV = 44100
SEED = 20261001
SEG = 256
VOWS = ["a", "i", "u", "e", "o"]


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


def load_geo_cm2():
    lib = np.load(GEO_LIB, allow_pickle=True)["a44"].item()
    return [np.asarray(lib[v], dtype=np.float32) * 1e4 for v in VOWS]


def substitute(a44, clip, geo):
    """Replace clean-nucleus frames' a44 with the geo-lib exemplar."""
    vp = os.path.join(VT, clip + ".npz")
    if not os.path.exists(vp):
        raise FileNotFoundError(vp)
    vid = np.load(vp)["vid"]
    if len(vid) != a44.shape[0]:
        raise ValueError(f"{clip}: vid {len(vid)} != a44 {a44.shape[0]}")
    out = a44.copy()
    for idx in range(5):
        m = vid == idx
        if m.any():
            out[m] = geo[idx]
    return out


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
        n_sub += 1
        pr.append((clip, z["y16"].astype(np.float32),
                   z["f0"].astype(np.float32), a44, zz))
    print(f"[r2v3] exemplar substitution applied to {n_sub} clips", flush=True)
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
    print(f"[r2v3] device {dev} smoke={SMOKE}", flush=True)
    geo = load_geo_cm2()
    pairs = load_pairs(geo)
    print(f"[r2v3] {len(pairs)} paired clips", flush=True)
    rbuf, bbuf = {}, {}
    for i, (clip, y16, f0, a44, zz) in enumerate(pairs):
        rbuf[clip] = render_mel128(y16)
        bbuf[clip] = real_mel128(clip)
        if (i + 1) % 20 == 0:
            print(f"[r2v3] mels {i+1}/{len(pairs)}", flush=True)
    n_ho = 12                                    # 2 speakers x 6 utts
    train, ho = pairs[:-n_ho], pairs[-n_ho:]
    model = A44ToMelFiLM().to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    print(f"[r2v3] {n_par/1e6:.2f}M params train={len(train)} "
          f"holdout={len(ho)}", flush=True)
    opt = torch.optim.Adam(model.parameters(), lr=2e-4)
    # band-weighted L1 — unchanged from the A/B arms (single-factor C0)
    mels_hz = torch.as_tensor(
        librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0))
    band_w = torch.where((mels_hz >= 250.0) & (mels_hz <= 3200.0),
                         torch.tensor(3.0), torch.tensor(1.0))
    epochs = 1 if SMOKE else 60
    max_batches = 2 if SMOKE else 10 ** 9
    for ep in range(epochs):
        perm = np.random.permutation(len(train))
        tot, n = 0.0, 0
        n_batch = 0
        for k in range(0, len(perm), 8):
            if n_batch >= max_batches:
                break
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
            Z = torch.from_numpy(np.stack(Zl)).float().to(dev)
            pred = model(X, Z)
            w = band_w.to(dev)[:, None]              # [128,1]
            loss = (torch.abs(pred - Yd) * w).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss.detach()) * len(X)
            n += len(X)
            n_batch += 1
        print(f"[r2v3] ep {ep+1}/{epochs} mel-L1 {tot/max(n,1):.4f}",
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
    out = {"component": "R2-v3 = C0 arm (target-source fix ONLY)",
           "corpus": "renders_v1 + exemplar-substituted clean-nucleus "
                     "a44 (voweltrack_v1 x geo-lib), planner a44 kept "
                     "on -1 frames",
           "loss": "band-weighted L1 3x 250-3200 Hz (unchanged from "
                   "A/B — single factor vs B)",
           "arch": "r2v1 A44ToMelFiLM (imported), %.2fM params"
                   % (n_par / 1e6),
           "holdout": "SPEAKER-DISJOINT (2 unseen speakers x 6 utts)",
           "train_clips": len(train), "holdout_clips": len(ho),
           "epochs": epochs, "device": str(dev), "smoke": SMOKE,
           "holdout_mel_l1_vs_real": round(med, 4),
           "holdout_mel_l1_kl_render_vs_real": round(med_in, 4)}
    json.dump(out, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[r2v3] holdout mel L1 vs real {med:.4f} "
          f"(KL {med_in:.4f}) -> {OUT}")


if __name__ == "__main__":
    main()
