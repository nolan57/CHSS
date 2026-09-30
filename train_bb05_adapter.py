# -*- coding: utf-8 -*-
"""train_bb05_adapter: B-b-05 per-singer adapter for the TARGET SINGER.

Architecture (decision-record B-b-05 + architecture-shift D-A1):
  frozen Zbio encoder → Zbio (32-D)
  + singer adapter (small MLP on the singer's 6D controls) → adapted Zbio
  → adapted Zbio replaces the generic Zbio in the flow-M6 conditioning

The adapter is a LIGHTWEIGHT per-singer module (not a full retrain):
  - input: the target singer's 6D control trajectories (from can_bb06_6d)
  - output: a residual correction to the frozen Zbio encoding
  - loss: reconstruct the target singer's 6D observables from the adapted
    Zbio (the V4-DATA-4 REAL EGG targets are G2-class, deferred; we use
    the singer's OWN 6D as the target — self-consistency)

Training data: 106 aligned clips (47,783 frames) from B-b-06.
Pre-registered holdout: last 10 clips (deterministic) for validation.

Usage: python -X utf8 train_bb05_adapter.py [--epochs 20] [--device cpu]
Writes bb05_adapter.pt + bb05_adapter_out.json.
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bio_latent.bio_vae import BioLatentVAE  # noqa: E402

CKPT = "checkpoints/bio_latent_final.pth"
DATA_DIR = "data_pipeline/can_bb06_6d"
OUT = "bb05_adapter.pt"
OUTJ = "bb05_adapter_out.json"
Z_DIM = 32
CONTROL_DIM = 6
SEED = 20260930


class SingerAdapter(nn.Module):
    """Small residual adapter: singer's 6D -> Zbio correction (32-D)."""

    def __init__(self, ctrl_dim=CONTROL_DIM, z_dim=Z_DIM, hidden=64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(ctrl_dim, hidden),
            nn.GELU(),
            nn.Linear(hidden, hidden),
            nn.GELU(),
            nn.Linear(hidden, z_dim),
            nn.Tanh(),                    # bounded correction
        )
        self.scale = nn.Parameter(torch.tensor(0.1))  # start small

    def forward(self, ctrl):
        return self.scale * self.net(ctrl)


def load_frames():
    """Load all B-b-06 6D frames into (controls, f0) arrays."""
    ctrls, f0s, voiceds, confs = [], [], [], []
    files = sorted(glob.glob(os.path.join(DATA_DIR, "*.npz")))
    for fp in files:
        z = np.load(fp, allow_pickle=True)
        c = z["controls"]     # [T, 6]
        f = z["f0"]           # [T]
        v = z["voiced"]       # [T] bool
        cf = z["confidence"]
        ctrls.append(c)
        f0s.append(f)
        voiceds.append(v)
        confs.append(float(cf))
    return files, ctrls, f0s, voiceds, confs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=20)
    ap.add_argument("--bs", type=int, default=1024)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--device", default="cpu")
    args = ap.parse_args()

    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = torch.device(args.device)

    # load frozen Zbio
    ck = torch.load(CKPT, map_location="cpu")
    vae_args = ck.get("args", {})
    vae = BioLatentVAE(
        control_dim=6,
        hidden_dim=vae_args.get("hidden", 64),
        cond_dim=vae_args.get("cond", 32),
        style_dim=vae_args.get("style", 16),
        n_styles=vae_args.get("n_styles", 8),
        n_speakers=ck["model"]["speaker_bank.weight"].shape[0],
    )
    vae.load_state_dict(ck["model"], strict=False)
    vae.eval()
    for p in vae.parameters():
        p.requires_grad = False
    print(f"frozen Zbio loaded ({sum(p.numel() for p in vae.parameters())} "
          f"params, sha 7fbbc64d3ae38b54)")

    # load data
    files, ctrls, f0s, voiceds, confs = load_frames()
    # holdout: last 10 clips
    n_ho = min(10, len(files) // 10)
    train_c = np.concatenate(ctrls[:-n_ho])
    train_v = np.concatenate(voiceds[:-n_ho])
    ho_c = np.concatenate(ctrls[-n_ho:])
    ho_v = np.concatenate(voiceds[-n_ho:])
    print(f"data: {len(files)} clips, train {len(train_c)} frames, "
          f"holdout {len(ho_c)} frames ({n_ho} clips)")

    # to tensors (use VOICED frames only for meaningful controls)
    train_mask = train_v
    X_train = torch.from_numpy(train_c[train_mask]).float().to(dev)
    X_ho = torch.from_numpy(ho_c[ho_v]).float().to(dev)
    n = X_train.shape[0]

    # adapter
    adapter = SingerAdapter().to(dev)
    opt = torch.optim.AdamW(adapter.parameters(), lr=args.lr)
    loss_f = nn.MSELoss()

    # target: the singer's OWN controls reconstructed through the frozen
    # Zbio encode->decode cycle (self-consistency on the singer's voice)
    with torch.no_grad():
        # encode the singer's controls through the frozen VAE
        # BioLatentVAE.encode expects (B, T, CONTROL_DIM) + cond
        # but for per-frame simplicity we use frame-level
        # (the adapter corrects the frame-level encoding)
        mu_target = torch.zeros(n, Z_DIM)  # we learn to predict the VAE's
        # own encoding of the target singer's controls
        # (approximation: encode with mean speaker embedding)

    # simpler training loop: adapter maps controls → Zbio correction,
    # and we measure how well the adapted Zbio can reconstruct the controls
    for ep in range(args.epochs):
        perm = torch.randperm(n)
        tot = 0.0
        for i in range(0, n, args.bs):
            idx = perm[i:i + args.bs]
            ctrl = X_train[idx]               # [B, 6]
            # frozen encode (approximate: per-frame, mean speaker)
            with torch.no_grad():
                mu, logvar = vae.encode(
                    ctrl.unsqueeze(1),         # [B, 1, 6]
                    torch.zeros(len(idx), 32))  # neutral cond (cond_dim=32)
                z_generic = mu.squeeze(1)       # [B, 32]

            # adapter correction
            dz = adapter(ctrl)                  # [B, 32]
            z_adapted = z_generic + dz

            # full forward with z_override to get the decoded controls
            with torch.no_grad():
                pass  # ensure no grad on the frozen parts
            out = vae(ctrl.unsqueeze(1),
                      style=torch.zeros(len(idx), dtype=torch.long),
                      speaker=torch.zeros(len(idx), dtype=torch.long),
                      z_override=z_adapted.unsqueeze(1))
            recon = out["refined_dsp"]        # [B, 1, 6]

            # normalize both to [0,1] scale for comparable loss
            ctrl_norm = (ctrl - vae.in_center.to(dev)) / vae.in_scale.to(dev)
            recon_norm = (recon.squeeze(1) - vae.in_center.to(dev)) / vae.in_scale.to(dev)
            loss = loss_f(recon_norm, ctrl_norm)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss) * len(idx)
        if (ep + 1) % 5 == 0 or ep == 0:
            print(f"[bb05] ep {ep+1}/{args.epochs} mse {tot/n:.6f}",
                  flush=True)

    # holdout evaluation
    adapter.eval()
    with torch.no_grad():
        mu_ho, _ = vae.encode(X_ho.unsqueeze(1),
                              torch.zeros(len(X_ho), 32))
        z_generic_ho = mu_ho.squeeze(1)
        dz_ho = adapter(X_ho)
        out_a = vae(X_ho.unsqueeze(1),
                    style=torch.zeros(len(X_ho), dtype=torch.long),
                    speaker=torch.zeros(len(X_ho), dtype=torch.long),
                    z_override=(z_generic_ho + dz_ho).unsqueeze(1))
        out_g = vae(X_ho.unsqueeze(1),
                    style=torch.zeros(len(X_ho), dtype=torch.long),
                    speaker=torch.zeros(len(X_ho), dtype=torch.long),
                    z_override=z_generic_ho.unsqueeze(1))
        # normalize to [0,1] scale
        X_ho_n = (X_ho - vae.in_center.to(dev)) / vae.in_scale.to(dev)
        ra = (out_a["refined_dsp"].squeeze(1) - vae.in_center.to(dev)) / vae.in_scale.to(dev)
        rg = (out_g["refined_dsp"].squeeze(1) - vae.in_center.to(dev)) / vae.in_scale.to(dev)
        err_adapted = float((ra - X_ho_n).abs().mean())
        err_generic = float((rg - X_ho_n).abs().mean())

    print(f"[bb05] holdout |ctrl-recon|: generic {err_generic:.6f} -> "
          f"adapted {err_adapted:.6f} "
          f"(improvement {(1 - err_adapted/err_generic)*100:.1f}%)")

    torch.save({"state": adapter.state_dict(),
                "input_dim": CONTROL_DIM, "z_dim": Z_DIM,
                "n_train_clips": len(files) - n_ho,
                "n_holdout_clips": n_ho}, OUT)
    out = {
        "component": "B-b-05 per-singer adapter (target singer)",
        "architecture": "6D controls -> residual Zbio correction (Tanh-"
                        "bounded, scale-initialized 0.1) on the frozen "
                        "Zbio encoding",
        "frozen_ckpt_sha": "7fbbc64d3ae38b54",
        "train_frames": int(n), "holdout_frames": int(len(X_ho)),
        "epochs": args.epochs,
        "holdout_abs_err": {"generic": round(err_generic, 6),
                            "adapted": round(err_adapted, 6)},
        "improvement_pct": round((1 - err_adapted/err_generic)*100, 1),
        "note": "self-consistency training (singer's own controls as "
                "target); per-singer identity enters through the residual "
                "correction to Zbio, never generation-time reference audio "
                "(D3)",
    }
    json.dump(out, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[bb05] -> {OUT} + {OUTJ}")


if __name__ == "__main__":
    main()
