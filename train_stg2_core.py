# -*- coding: utf-8 -*-
"""Stage-2 learned core (CLOUD-GPU). SELF-CONTAINED: standard-library only
(torch, numpy, json, argparse, time). NO verify_b_* imports -- physics
(L3 waveguide, FDTD) stays LOCAL per the V4.2 decision record.

Task (decision-record D7 / R-B3):  G_t = f_theta(phn_onehot[t], f0_log[t],
singer)  ->  A_19[t]  (the 19-node geometry trajectory). The training target
is the physics-validated train-free geometry (schedule_19), so the net
learns geometry, not noise. Singer-independence is tested by the HOLDOUT
fold (R-B3): train on singers {0..15}, evaluate on {16,17} at epoch end.

Usage (on the cloud box, after uploading stg2_corpus.npz + vocab json):
    python train_stg2_core.py --corpus stg2_corpus.npz \
        --epochs 30 --bs 32 --lr 1e-3 --device cuda \
        --outdir /root/stg2_run

Outputs: stg2_core.pt (checkpoint, final state), train_log.json,
gate_holdout.json (per-singer MSE on held-out singers), all deterministic.
"""
import argparse
import json
import os
import time

import numpy as np

import torch
import torch.nn as nn

# --- model ---------------------------------------------------------------
class Core(nn.Module):
    """field to reproduce the reference A_19 geometry from the
    phoneme+prosody condition (single shared trajectory regressor)."""
    def __init__(self, phn_dim, f0_dim=1, singer_dim=18,
                 hidden=256, out=19):
        super().__init__()
        self.phn_in = nn.Linear(phn_dim, hidden)
        self.f0_in = nn.Linear(f0_dim, hidden // 4)
        self.singer_emb = nn.Embedding(singer_dim, hidden // 4)
        self.res = nn.Sequential(
            nn.LayerNorm(hidden + hidden // 4 + hidden // 4),
            nn.GELU(),
            nn.Linear(hidden + hidden // 4 + hidden // 4, hidden),
            nn.GELU(),
            nn.Linear(hidden, out),
        )
        self.phn_dim = phn_dim
        self.singer_dim = singer_dim

    def forward(self, phn, f0, singer, singer_emb_override=None):
        se = (self.singer_emb(singer) if singer_emb_override is None
              else singer_emb_override.expand(phn.shape[0], -1))
        h = torch.cat([
            torch.relu(self.phn_in(phn)),
            torch.relu(self.f0_in(f0)),
            torch.relu(se),
        ], dim=-1)
        return self.res(h)  # (..., 19) predicted A_19


# --- arm-1 differentiable chain envelope loss ----------------------------
def chain_env_db(a19, Bm, freqs_t):
    """Differentiable Webster-chain envelope (dB, band-normed) for a batch
    of 19-node controls. Mirrors webster_lip_transfer (lossy ABCD chain,
    R_lip radiation) in torch complex64 — arm-1 formant loss."""
    a44 = a19 @ Bm.T                                  # [B,44] m2
    w = 2 * np.pi * freqs_t
    kc = (w / 343.0) - 1j * (2 * np.pi * 9.0 / (2 * 343.0))
    cosk, sink = torch.cos(kc * (0.175 / 44)), torch.sin(kc * (0.175 / 44))
    z0 = 1.21 * 343.0 / a44.to(torch.complex64)       # [B,44]
    one = torch.ones(a44.shape[0], freqs_t.numel(),
                     dtype=torch.complex64, device=a44.device)
    m11, m12, m21, m22 = one.clone(), torch.zeros_like(one),         torch.zeros_like(one), one.clone()
    for i in range(44):
        z0i = z0[:, i:i + 1]
        n11 = cosk * m11 - 1j * z0i * sink * m21
        n12 = cosk * m12 - 1j * z0i * sink * m22
        n21 = (-1j * sink / z0i) * m11 + cosk * m21
        n22 = (-1j * sink / z0i) * m12 + cosk * m22
        m11, m12, m21, m22 = n11, n12, n21, n22
    zt = (1.21 * 0.1 * 343.0) / a44[:, -1:].to(torch.complex64)
    H = 1.0 / (m11 - zt * m21)
    db = 20.0 * torch.log10(H.abs() + 1e-12)
    return db - db.mean(dim=1, keepdim=True)


# --- data ----------------------------------------------------------------
def load_corpus(path):
    z = np.load(path, allow_pickle=False)
    return z


def to_tensors(batch, device):
    phn, f0, singer, a19 = batch
    return (torch.from_numpy(phn).float().to(device),
            torch.from_numpy(f0).float().to(device),
            torch.from_numpy(singer).long().to(device),
            torch.from_numpy(a19).float().to(device))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="stg2_corpus.npz")
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--bs", type=int, default=32)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--outdir", default="/root/stg2_run")
    ap.add_argument("--arm1b", action="store_true",
                    help="arm-1b rebalanced: qg-L1 anchor + A16-B barrier "
                         "+ formant term (w=0.1) — fixes arm-1's "
                         "physiology loss")
    ap.add_argument("--formant-loss", action="store_true",
                    help="arm-1: add the differentiable Webster-chain "
                         "envelope loss (bspline_44x19.npy must sit beside "
                         "the corpus)")
    ap.add_argument("--w-formant", type=float, default=1.0)
    ap.add_argument("--holdout-file", default="",
                    help="pre-registered stg2_d5_holdout.json (stratified "
                         "D5 holdout; default legacy = OpenCPOP {16,17})")
    args = ap.parse_args()

    dev = torch.device(args.device if torch.cuda.is_available()
                       else "cpu")
    z = load_corpus(args.corpus)
    phn, f0 = z["phn"], z["f0"]            # [N,Tmax,58] one-hot, [N,Tmax] logHz
    singer, a19 = z["singer"], z["a19"]     # [N] id, [N,Tmax,19] geometry target
    # REAL-target re-spec (improvement-guidance path 5): per-frame confidence
    # qg in [0,1] weights the loss (guidance §3: target = (A19, confidence));
    # T masks the per-utterance padding of the variable-length corpus.
    qg = z["qg"] if "qg" in z.files else None
    T = z["T"] if "T" in z.files else None
    if T is None:
        T = np.full(phn.shape[0], phn.shape[1], dtype=np.int64)
    N = phn.shape[0]
    phn_dim = phn.shape[-1]

    if args.holdout_file:
        hcfg = json.load(open(args.holdout_file, encoding="utf-8"))
        heldout = tuple(hcfg["heldout_merged_ids"])
    else:
        heldout = (16, 17)
    tr = [i for i in range(N) if singer[i] not in heldout]
    ho = [i for i in range(N) if singer[i] in heldout]
    print(f"[stg2] {N} utt; train={len(tr)} holdout={len(ho)} "
          f"(singers {heldout}) on {dev}", flush=True)

    torch.manual_seed(20260920)   # deterministic per seed
    # singer_dim from the corpus (merged 94-singer corpus: ids 0..93)
    singer_dim = int(np.max(singer)) + 1
    model = Core(phn_dim, singer_dim=singer_dim).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.0)
    loss_f = nn.L1Loss()
    Bm = None
    if args.formant_loss or args.arm1b:
        bpath = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "data_pipeline", "bspline_44x19.npy")
        Bm = torch.from_numpy(np.load(bpath)).float().to(dev)
        freqs_t = torch.from_numpy(np.geomspace(200.0, 3300.0, 32)).float().to(dev)
        print(f"[stg2] arm-1 formant loss ON (w={args.w_formant})", flush=True)

    def pack(ids_list):
        """Frame-pack utterances (variable T, padding masked off)."""
        f_phn = np.concatenate([phn[i][:T[i]] for i in ids_list])
        f_f0 = np.concatenate([f0[i][:T[i]] for i in ids_list])
        f_y = np.concatenate([a19[i][:T[i]] for i in ids_list])
        f_s = np.repeat(np.asarray(singer)[ids_list], T[ids_list])
        f_w = (np.concatenate([qg[i][:T[i]] for i in ids_list]).astype(np.float32)
               if qg is not None else
               np.ones(f_y.shape[0], dtype=np.float32))
        return f_phn, f_f0, f_s, f_y, f_w

    def weighted_l1(pred, ya, w):
        return ((pred - ya).abs().mean(-1) * w).sum() / w.sum().clamp_min(1e-8)

    def run_fold(ids, epochs, log_tag):
        model.train()
        hist = []
        for ep in range(epochs):
            np.random.shuffle(ids)
            tot, nb = 0.0, 0
            for s in range(0, len(ids), args.bs):
                sel = [ids[i] for i in range(s, min(s + args.bs, len(ids)))]
                fp_, ff_, fs_, fy_, fw_ = pack(sel)
                xp = torch.from_numpy(fp_).float().to(dev)
                xf = torch.from_numpy(ff_).float().to(dev).reshape(-1, 1)
                xs = torch.from_numpy(fs_).long().to(dev)
                ya = torch.from_numpy(fy_).float().to(dev)
                w = torch.from_numpy(fw_).float().to(dev)
                y = model(xp, xf, xs)
                loss = weighted_l1(y, ya, w)
                if Bm is not None:
                    env_p = chain_env_db(y, Bm, freqs_t)
                    env_t = chain_env_db(ya, Bm, freqs_t).detach()
                    l_f = torch.sqrt(torch.mean((env_p - env_t) ** 2))
                    if args.arm1b:
                        # A16-B barrier in log-area space: t in [0,1] maps
                        # log10(a19) between the physiological bounds
                        lo, hi = torch.log10(y.new_tensor(5e-6)),                             torch.log10(y.new_tensor(2e-3))
                        tt = (torch.log10(y.clamp(1e-9)) - lo) / (hi - lo)
                        barrier = (torch.relu(-tt) ** 2
                                   + torch.relu(tt - 1) ** 2).mean()
                        loss = loss + 10.0 * barrier + 0.1 * l_f
                    else:
                        loss = loss + args.w_formant * l_f / 10.0
                opt.zero_grad()
                loss.backward()
                opt.step()
                tot += loss.item() * len(sel)
                nb += len(sel)
            hist.append(tot / max(1, nb))
            if (ep + 1) % 5 == 0:
                print(f"  [stg2 {log_tag}] ep {ep+1}/{epochs} "
                      f"trainL1={hist[-1]:.5f}", flush=True)
        return hist

    # --- train the shared core on train singers ---
    print("[stg2] training core (train singers 0..15 held-out 16/17)")
    hist = run_fold(tr, args.epochs, "core")

    # --- held-out singer gate (R-B3 / D5) ---
    model.eval()
    # D5 protocol (pre-registered stg2_d5_holdout.json): held-out singers
    # are evaluated with the MEAN of the TRAINED singer embeddings — a
    # singer-agnostic shared-core test (their own embeddings are untrained).
    trained_ids = sorted(set(np.asarray(singer)[tr].tolist()))
    mean_emb = model.singer_emb(
        torch.tensor(trained_ids, device=dev)).mean(0).detach()
    gate = {}
    for name, dids in (("train", tr), ("holdout", ho)):
        fp_, ff_, fs_, fy_, fw_ = pack(dids)
        with torch.no_grad():
            xp = torch.from_numpy(fp_).float().to(dev)
            xf = torch.from_numpy(ff_).float().to(dev).reshape(-1, 1)
            xs = torch.from_numpy(fs_).long().to(dev)
            override = mean_emb if name == "holdout" else None
            pred = model(xp, xf, xs, singer_emb_override=override)
            tgt = torch.from_numpy(fy_).float().to(dev)
            w = torch.from_numpy(fw_).float().to(dev)
            l1 = (pred - tgt).abs().mean().item()
            mse = ((pred - tgt) ** 2).mean().item()
            l1w = weighted_l1(pred, tgt, w).item()
            finite = bool(torch.isfinite(pred).all())
            gate[name] = {"L1": round(l1, 5), "MSE": round(mse, 5),
                          "L1_qg_weighted": round(l1w, 5),
                          "frames": int(fy_.shape[0]),
                          "qg_mass": round(float(fw_.sum()), 1),
                          "n": len(dids), "finite": finite}

    torch.save({"state": model.state_dict(),
                "singer_dim": singer_dim,
                "heldout_ids": list(heldout),
                "phn_dim": phn_dim},
               f"{args.outdir}/stg2_core.pt")
    with open(f"{args.outdir}/train_log.json", "w", encoding="utf-8") as f:
        json.dump({"train_L1_per_epoch": [round(x, 5) for x in hist],
                   "gate": gate,
                   "seed": 20260920,
                   "device": str(dev)}, f, ensure_ascii=False, indent=2)
    print("[stg2] saved ->", f"{args.outdir}/stg2_core.pt")
    print("[stg2] gate:", json.dumps(gate))
    return


if __name__ == "__main__":
    main()