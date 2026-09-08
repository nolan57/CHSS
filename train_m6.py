"""M6.0-A initial residual-renderer training — regression-only (CPU plan).

Per the user-approved M6.0 staging: stage A trains the DSS-ResNet v2 +
FiLM structure with L_time + L_STFT + band-target losses ONLY (no GAN —
decision ④: GAN waits for GPU, stage B).

Data: DATA-02 v0 parallel corpus (3240 real/DSS pairs, Opencpop segments).
Per pair we (re)derive at load time:
    y_real 16 kHz (resampled, RMS-normalized), y_dss 16 kHz (normalized),
    6D controls via the v0 extractor (same code path that generated the
    corpus), Zbio from the FROZEN M5 encoder (uniform style posterior +
    speaker 0 — deterministic placeholder conditioning for Track B),
    band-limited residual targets r_i (offline scipy, per m6_resnet.BANDS).

Known hook limitations (documented, not blockers):
    - M5 was trained on AVID speech trajectories; Track B singing controls
      are extrapolation for the encoder (M5.5-09 #5 — the omega coverage
      gap is exactly this; full Track B ingestion is the eventual fix).
    - conditioning style/speaker for Track B singers is a placeholder.

Usage:
  python train_m6.py --smoke                 # 20-step pipeline check
  python train_m6.py --pairs 64 --steps 800  # hook-budget initial training
"""
import argparse
import glob
import json
import os
import sys
import time

import numpy as np
import torch
from scipy.io import wavfile
from scipy.signal import resample_poly

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "data_pipeline"))

from m6_resnet import (ResidualRenderer, stft_loss, band_targets,
                       band_separation_loss, BANDS, BRANCH_NAMES, SR)
from data02_singing import score_f0_track, extract_controls_v0
from bio_latent import BioLatentVAE

SEG_FRAMES = 100                            # 1 s segments @ 100 fps


def load_m5():
    ck = torch.load(os.path.join(BASE, "checkpoints", "bio_latent_final.pth"),
                    map_location="cpu", weights_only=False)
    model = BioLatentVAE(hidden_dim=ck["args"].get("hidden", 64),
                         n_styles=ck["model"]["style_bank.weight"].shape[0],
                         n_speakers=ck["model"]["speaker_bank.weight"].shape[0])
    try:
        model.load_state_dict(ck["model"])
    except RuntimeError:
        model.load_state_dict(ck["model"], strict=False)
    model.eval()
    for p in model.parameters():
        p.requires_grad_(False)
    return model


def m5_zbio(m5, ctl_np):
    """Frozen-M5 Zbio for one utterance. Deterministic conditioning:
    uniform pseudo-style posterior + speaker 0 (Track B placeholder)."""
    K = m5.n_styles
    c = torch.from_numpy(ctl_np[None, ...].astype(np.float32))
    post = torch.full((1, K), 1.0 / K)
    spk = torch.zeros(1, dtype=torch.long)
    with torch.no_grad():
        mu = m5(c, style_probs=post, speaker=spk)["mu"][0]   # [T,32]
    return mu.numpy().astype(np.float32)


def load_pairs(n_pairs, m5):
    ann_files = sorted(glob.glob(os.path.join(
        BASE, "data_pipeline", "data02_out", "ann", "*.json")))[:n_pairs]
    items = []
    for af in ann_files:
        uid = os.path.splitext(os.path.basename(af))[0]
        real_p = os.path.join(BASE, "data_pipeline", "data02_out",
                              "real", uid + ".wav")
        dss_p = os.path.join(BASE, "data_pipeline", "data02_out",
                             "dss", uid + "_dss.wav")
        if not (os.path.exists(real_p) and os.path.exists(dss_p)):
            continue
        ann = json.load(open(af, encoding="utf-8"))
        sr_r, y_r = wavfile.read(real_p)
        y_r = y_r.astype(np.float64)
        if y_r.ndim > 1:
            y_r = y_r.mean(axis=1)
        # resample real -> 16 kHz
        from math import gcd
        g = gcd(SR, sr_r)
        y16 = resample_poly(y_r, SR // g, sr_r // g)
        sr_d, y_d = wavfile.read(dss_p)
        y_d = y_d.astype(np.float64)
        if y_d.ndim > 1:
            y_d = y_d.mean(axis=1)
        # per-utterance RMS normalization (both channels — the humanity gap
        # is texture, not level; documented)
        y16 = y16 / (np.sqrt((y16 ** 2).mean()) + 1e-9)
        y_d = y_d / (np.sqrt((y_d ** 2).mean()) + 1e-9)
        # controls via the v0 extractor (same path that built the corpus)
        dur = len(y_r) / sr_r
        f0t = score_f0_track(ann, dur)
        ctl = extract_controls_v0(real_p, f0t)               # [T,6]
        T = min(len(ctl), len(y_d) * 100 // SR, len(y16) * 100 // SR)
        N = T * 160
        y_d, y16, ctl = y_d[:N], y16[:N], ctl[:T]
        zbio = m5_zbio(m5, ctl)                              # [T,32]
        band_t = band_targets(y16 - y_d)                     # [4,N]
        items.append({"y_dss": y_d.astype(np.float32),
                      "y_real": y16.astype(np.float32),
                      "ctl": ctl.astype(np.float32),
                      "zbio": zbio, "band": band_t, "T": T})
    return items


def batch_sample(items, B, rng):
    ys_d, ys_r, zs, cs, bs = [], [], [], [], []
    for _ in range(B):
        it = items[rng.randint(len(items))]
        f0 = rng.randint(0, it["T"] - SEG_FRAMES + 1)
        s, e = f0 * 160, (f0 + SEG_FRAMES) * 160
        ys_d.append(it["y_dss"][s:e])
        ys_r.append(it["y_real"][s:e])
        zs.append(it["zbio"][f0:f0 + SEG_FRAMES])
        cs.append(it["ctl"][f0:f0 + SEG_FRAMES])
        bs.append(it["band"][:, s:e])
    to = lambda a: torch.from_numpy(np.stack(a))
    # time-resolve to the audio sample rate (piecewise-constant per frame)
    up = lambda x: x.repeat_interleave(160, dim=1)
    return (to(ys_d).unsqueeze(1), to(ys_r).unsqueeze(1),
            up(to(zs)), up(to(cs)), to(bs))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pairs", type=int, default=64)
    ap.add_argument("--steps", type=int, default=800)
    ap.add_argument("--batch", type=int, default=6)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--channels", type=int, default=48)
    ap.add_argument("--bandsep-w", type=float, default=0.5,
                    help="band-concentration weight (M6.0-02)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--out-prefix", type=str, default="m6")
    args = ap.parse_args()
    if args.smoke:
        args.pairs, args.steps = 8, 20

    torch.manual_seed(args.seed)
    rng = np.random.RandomState(args.seed)
    t0 = time.time()
    m5 = load_m5()
    items = load_pairs(args.pairs, m5)
    print(f"[M6] loaded {len(items)} pairs in {time.time()-t0:.1f}s | "
          f"steps={args.steps} batch={args.batch} "
          f"channels={args.channels}", flush=True)

    model = ResidualRenderer(channels=args.channels)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    log = []
    for step in range(args.steps):
        y_d, y_r, z, c, b = batch_sample(items, args.batch, rng)
        out = model(y_d, z, c)
        l_time = (out["y_final"] - y_r).abs().mean()
        l_stft = stft_loss(out["y_final"], y_r)
        l_branch = sum((br - b[:, i:i + 1]).abs().mean()
                       for i, br in enumerate(out["branches"])) / 4.0
        l_band = band_separation_loss(out["branches"])
        loss = (l_time + 0.5 * l_stft + 0.5 * l_branch
                + args.bandsep_w * l_band)
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        if step % 50 == 0 or step == args.steps - 1:
            res_rms = float((y_r - y_d).pow(2).mean().sqrt())
            dy_rms = float(out["dy"].detach().pow(2).mean().sqrt())
            print(f"[M6 {step:5d}] time={float(l_time.detach()):.5f} "
                  f"stft={float(l_stft.detach()):.4f} "
                  f"branch={float(l_branch.detach()):.5f} "
                  f"band={float(l_band.detach()):.3f} "
                  f"alpha={float(out['alpha'].detach()):.3f} "
                  f"|dy|/|res|={dy_rms / (res_rms + 1e-9):.3f}", flush=True)
            log.append({"step": step, "time": float(l_time.detach()),
                        "stft": float(l_stft.detach()),
                        "branch": float(l_branch.detach()),
                        "band": float(l_band.detach()),
                        "alpha": float(out["alpha"].detach()),
                        "dy_over_res": dy_rms / (res_rms + 1e-9)})

    ckpt = os.path.join(BASE, "checkpoints", f"{args.out_prefix}_final.pth")
    torch.save({"model": model.state_dict(), "args": vars(args),
                "bands": BANDS, "branch_names": BRANCH_NAMES,
                "m5_ckpt": "checkpoints/bio_latent_final.pth"}, ckpt)
    with open(os.path.join(BASE, f"{args.out_prefix}_train_log.json"),
              "w", encoding="utf-8") as f:
        json.dump(log, f, indent=1)
    print(f"[M6] saved {ckpt}", flush=True)


if __name__ == "__main__":
    main()
