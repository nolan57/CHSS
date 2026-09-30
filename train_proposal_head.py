# -*- coding: utf-8 -*-
"""train_proposal_head: D-arm engineering step 1 (D-A3, KAN repositioning).

Learns p(A19 | phoneme, f0, singer) as a per-dim Gaussian (mu, log sigma)
on the merged real-geometry corpus (qg-weighted NLL). The D-arm loop then
SAMPLES K candidates per frame and physics-selects against the reference
envelope — replacing the discrete library proposal with a learned, smooth
distribution (the V2-validated mechanism, now learned).

Evaluation (verify_proposal_head): same 108-frame protocol as V2/arb4 —
sampled-best chain-envelope LSD vs point 12.57 / library-best 6.13 dB.
Writes proposal_head.pt + proposal_head_out.json.
"""
import argparse
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CORPUS = os.path.join("data_pipeline", "data03_stg2_real_geo_merged",
                      "stg2_corpus_merged.npz")
HOLDOUT = "stg2_d5_holdout.json"
OUT = "proposal_head.pt"
OUTJ = "proposal_head_out.json"
SEED = 20260930


class ProposalHead(nn.Module):
    """(phn, f0, singer) -> per-dim Gaussian over A19 (mu, log_sigma)."""

    def __init__(self, phn_dim, singer_dim=94, hidden=256, out=19):
        super().__init__()
        self.phn_in = nn.Linear(phn_dim, hidden)
        self.f0_in = nn.Linear(1, hidden // 4)
        self.singer_emb = nn.Embedding(singer_dim, hidden // 4)
        self.res = nn.Sequential(
            nn.LayerNorm(hidden + hidden // 2),
            nn.GELU(),
            nn.Linear(hidden + hidden // 2, hidden),
            nn.GELU(),
            nn.Linear(hidden, 2 * out),          # mu, log_sigma
        )
        self.singer_dim = singer_dim

    def forward(self, phn, f0, singer, singer_emb_override=None):
        se = (self.singer_emb(singer) if singer_emb_override is None
              else singer_emb_override.expand(phn.shape[0], -1))
        h = torch.cat([torch.relu(self.phn_in(phn)),
                       torch.relu(self.f0_in(f0)),
                       torch.relu(se)], dim=-1)
        out = self.res(h)
        return out[:, :19], out[:, 19:]           # mu, log_sigma


def pack(z, ids, qg):
    T, phn, f0, a19, s = z["T"], z["phn"], z["f0"], z["a19"], z["singer"]
    fp = np.concatenate([phn[i][:T[i]] for i in ids])
    ff = np.concatenate([f0[i][:T[i]] for i in ids]).reshape(-1, 1)
    fy = np.concatenate([a19[i][:T[i]] for i in ids])
    fs = np.repeat(np.asarray(s)[ids], T[ids])
    fw = np.concatenate([qg[i][:T[i]] for i in ids]).astype(np.float32)
    return fp, ff, fy, fs, fw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["nll", "l1", "l1+nll"],
                    default="l1+nll",
                    help="v1: L1 pretrain (fixes the conditional mean) "
                         "then NLL calibration (learns sigma)")
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--l1-epochs", type=int, default=8)
    ap.add_argument("--bs", type=int, default=2048)
    ap.add_argument("--lr", type=float, default=1e-3)
    args = ap.parse_args()

    torch.manual_seed(SEED)
    np.random.seed(SEED)
    z = np.load(CORPUS)
    heldout = tuple(json.load(open(HOLDOUT, encoding="utf-8"))
                    ["heldout_merged_ids"])
    N = len(z["singer"])
    tr = [i for i in range(N) if z["singer"][i] not in heldout]
    ho = [i for i in range(N) if z["singer"][i] in heldout]
    fp_, ff_, fy_, fs_, fw_ = pack(z, tr, z["qg"])

    dev = torch.device("cpu")
    model = ProposalHead(z["phn"].shape[-1]).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr)
    X = torch.from_numpy(fp_).float()
    F = torch.from_numpy(ff_).float()
    Y = torch.from_numpy(fy_).float()
    S = torch.from_numpy(fs_).long()
    W = torch.from_numpy(fw_).float()

    n = X.shape[0]

    def run_epochs(epochs, mode, tag):
        for ep in range(epochs):
            perm = torch.randperm(n)
            tot = 0.0
            for i in range(0, n, args.bs):
                idx = perm[i:i + args.bs]
                mu, ls = model(X[idx], F[idx], S[idx])
                w = W[idx].unsqueeze(1)
                if mode == "l1":
                    loss = ((mu - Y[idx]).abs() * w).sum() /                         w.sum().clamp_min(1) / 19.0
                else:
                    var = torch.exp(2 * ls).clamp(1e-10, 1e2)
                    nll = 0.5 * (torch.log(var)
                                 + (Y[idx] - mu) ** 2 / var)
                    loss = (nll * w).sum() / w.sum().clamp_min(1) / 19.0
                opt.zero_grad(); loss.backward(); opt.step()
                tot += float(loss) * len(idx)
            print(f"[prop:{tag}] ep {ep+1}/{epochs} loss {tot/n:.5f}",
                  flush=True)

    if args.stage in ("l1", "l1+nll"):
        opt = torch.optim.AdamW(model.parameters(), lr=args.lr)
        run_epochs(args.l1_epochs, "l1", "l1")
    if args.stage in ("nll", "l1+nll"):
        opt = torch.optim.AdamW(model.parameters(),
                                lr=args.lr * 0.3)   # calibrate gently
        run_epochs(args.epochs, "nll", "nll")

    torch.save({"state": model.state_dict(),
                "phn_dim": z["phn"].shape[-1],
                "singer_dim": 94,
                "heldout_ids": list(heldout)}, OUT)

    # quick holdout sigma sanity: predictive spread on unseen singers
    trained = sorted(set(z["singer"].tolist()) - set(heldout))
    mean_emb = model.singer_emb(torch.tensor(trained)).mean(0).detach()
    hp, hf, hy, hs, hw = pack(z, ho, z["qg"])
    with torch.no_grad():
        mu, ls = model(torch.from_numpy(hp).float(),
                       torch.from_numpy(hf).float(),
                       torch.zeros(len(hp), dtype=torch.long),
                       singer_emb_override=mean_emb)
    sig = torch.exp(ls).mean().item()
    res_err = (mu - torch.from_numpy(hy).float()).abs().mean().item()
    out = {"component": "proposal head v0 (D-arm step 1, KAN repositioning)",
           "train_frames": int(n), "holdout_frames": int(len(hp)),
           "epochs": args.epochs,
           "holdout_mean_sigma": round(sig, 6),
           "holdout_mean_abs_resid": round(res_err, 6),
           "note": "sampling + physics selection evaluated by "
                   "verify_proposal_head.py against the V2 protocol"}
    json.dump(out, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[prop] holdout sigma {sig:.2e}, |resid| {res_err:.2e} -> {OUT}")


if __name__ == "__main__":
    main()
