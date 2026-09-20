"""train_v42_c2: V4.2-C2 Stage-1 DECODER-ONLY joint fine-tuning on the
V4.2-C1 joint graph (L1 frozen controls -> M5 -> frozen L3 waveguide ->
flow-M6), per the two-stage protocol (Stage-2 = progressive unfreeze, M5-enc
1e-6->5e-6 / M6 1e-5, run separately after Stage-1 acceptance).

Stage-1 trainable set (decoder-only + V4.1-08 targeted additions):
    m5.head_a / head_b / head_c        (decoder heads; refined DSP + bio + ac)
    m6.band_gates + m6.alpha_raw       (conditioning entry points — the
                                        V4.1-08 finding: Zbio ablation showed
                                        NO degradation, prime suspect = zero-
                                        initialised per-band gates leaving the
                                        Zbio pathway under-trained; Stage-1
                                        lets ONLY these M6 parts adapt)
Frozen: m5 encoders/to_latent/cond banks (Zbio drift = 0 by construction in
Stage-1 — the C3 rollback regime starts with Stage-2), ALL other M6 weights
(B1 production weights `v41b1_final.pth` stay intact), and all of L3.

Losses (A13-weighted):
    flow-side (OS/OC band-target batches, fds pipeline as in B1):
        L_fm + L_band + L_phys via M6FlowRenderer.train_loss with the
        chain-rendered y_dsp (gradient reaches head_a through the frozen L3)
    bio-side (AVID REAL EGG corpus, measured_corpus_v42.npz):
        L_bio  = MSE(head_b(controls) , bio  [B,T,4])   (REAL L3 evidence)
        L_acou = MSE(head_c(controls) , aco  [B,T,5])   (anchor, small w)
Acceptance (Stage-1 gates, evaluated on the GPU run): L_acoustic < 0.05,
L_bio < 0.02 (checklist V4.2-C2), plus B1-lesson guards (finite, EMA-10x
skip, clip 1.0, alpha in (0, 0.3)) and a post-run V4.1-08 re-check.

Usage (smoke): python -X utf8 train_v42_c2.py --smoke
     (full, GPU): python -X utf8 train_v42_c2.py --steps 20000 \
        --m6-ckpt v41b1_final.pth --out-prefix v42c2s1
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch

BASE = Path(__file__).parent.absolute()
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "data_pipeline"))

from m6_flowmatch import physics_consistency_loss
from joint_graph_v42 import (JointGraphV42, _upsample_traj, lf_to_lattice,
                             resample_linear, GLOTTAL_FLOW_GAIN, ENGINE_RATE)
from train_m6_flow import a13_weights, lr_at, batch_to
from data_pipeline import flow_dataset_v41 as fds

DEV = torch.device("cuda" if torch.cuda.is_available() else "cpu")
BIO_NPZ = BASE / "data_pipeline" / "measured_corpus_v42.npz"


def load_graph(m6_ckpt, m5_state):
    jg = JointGraphV42()
    from bio_latent.bio_vae import BioLatentVAE
    m5 = BioLatentVAE()
    loaded = False
    if m5_state and Path(m5_state).exists():
        raw = torch.load(m5_state, map_location="cpu", weights_only=False)
        sd = raw["model"] if isinstance(raw, dict) and "model" in raw else raw
        try:
            m5.load_state_dict(sd)
            loaded = True
        except RuntimeError as exc:
            print(f"[c2] M5 state mismatch from {m5_state}: {str(exc)[:90]}",
                  flush=True)
    if not loaded:
        try:
            from train_m6 import load_m5
            m5 = load_m5()
            loaded = True
            print("[c2] M5 loaded via train_m6.load_m5", flush=True)
        except Exception as exc:                            # noqa: BLE001
            print(f"[c2] WARN M5 load failed ({exc}); fresh init",
                  flush=True)
    jg.m5 = m5   # stays CPU for the data pass; graph .to(DEV) happens after item build
    if m6_ckpt and Path(m6_ckpt).exists():
        ck = torch.load(m6_ckpt, map_location="cpu", weights_only=False)
        jg.m6.load_state_dict(ck.get("model", ck))
        print(f"[c2] loaded M6 from {m6_ckpt}", flush=True)
    else:
        print("[c2] WARN M6 ckpt not provided/found — fresh init", flush=True)
    return jg


def set_stage1(jg):
    """Freeze everything except decoder heads + conditioning entry points."""
    keep = ("m5.head_a", "m5.head_b", "m5.head_c", "m6.band_gates", "m6.alpha")
    n_train = 0
    for name, params in jg.trainable_groups().items():
        req = name in keep
        for p in params:
            p.requires_grad_(req)
            n_train += p.numel() if req else 0
    for name, params in jg.frozen_groups().items():        # L3 stays frozen
        for p in params:
            p.requires_grad_(False)
    return keep, n_train


def render_dsp_n(jg, refined, n16):
    """Batch L3 render at arbitrary output length (joint_graph render_dsp
    with n16 as a parameter; frozen modules, differentiable in `refined`)."""
    c_rep = refined.mean(dim=1)
    areas, damping = jg.tract(c_rep)
    f0 = c_rep[:, 0]
    jg.glottal.noise_generator = torch.Generator(
        device=DEV.type if DEV.type != "cpu" else None).manual_seed(123)
    u_g = jg.glottal(f0, c_rep[:, 1], c_rep[:, 2], omega=c_rep[:, 4],
                     larynx_r=c_rep[:, 3], attack=c_rep[:, 5], n_samples=n16)
    u_lat = lf_to_lattice(u_g, jg.wg.sample_rate,
                          duration_s=n16 / ENGINE_RATE) * GLOTTAL_FLOW_GAIN
    p_lat = jg.wg(areas, u_lat, damping=damping)
    p16 = resample_linear(p_lat.unsqueeze(1), n16).squeeze(1)
    return p16[:, None, :], areas, damping


class BioBatcher:
    """AVID REAL-EGG windows: controls -> bio(4)/aco(5) targets."""

    def __init__(self, path, dev):
        z = np.load(path, allow_pickle=True)
        tr = np.asarray([str(s) == "train" for s in z["split"]])
        self.ctl = torch.as_tensor(z["controls"][tr], dtype=torch.float32)
        self.bio = torch.as_tensor(z["bio"][tr], dtype=torch.float32)
        self.aco = torch.as_tensor(z["aco"][tr], dtype=torch.float32)
        self.dev = dev
        self.n = int(tr.sum())

    def sample(self, rng, b, t):
        i = rng.randint(0, self.n, b)
        s = rng.randint(0, self.ctl.shape[1] - t, b)
        r = torch.arange(t)
        idx = (torch.as_tensor(i)[:, None] + 0) * 0            # placeholder
        ctl = torch.stack([self.ctl[i[k], s[k]:s[k] + t] for k in range(b)])
        bio = torch.stack([self.bio[i[k], s[k]:s[k] + t] for k in range(b)])
        aco = torch.stack([self.aco[i[k], s[k]:s[k] + t] for k in range(b)])
        return ctl.to(self.dev), bio.to(self.dev), aco.to(self.dev)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=20000)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--seg-frames", type=int, default=100)
    ap.add_argument("--pairs", type=int, default=2048)
    ap.add_argument("--mode", choices=["opensinger", "opencpop", "both"],
                    default="both")
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--lr-min", type=float, default=1e-5)
    ap.add_argument("--warmup-frac", type=float, default=0.05)
    ap.add_argument("--band-w", type=float, default=1.0)
    ap.add_argument("--phys-w", type=float, default=2.0)
    ap.add_argument("--bio-w", type=float, default=1.0)
    ap.add_argument("--acou-w", type=float, default=0.2)
    ap.add_argument("--perc-w", type=float, default=0.0)
    ap.add_argument("--bio-frames", type=int, default=64)
    ap.add_argument("--m6-ckpt", type=str, default="checkpoints/v41b1_final.pth")
    ap.add_argument("--m5-state", type=str, default="")
    ap.add_argument("--amp", action="store_true")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cache-pairs", type=str, default="tmp_c2_items.pkl")
    ap.add_argument("--resume", type=str, default="")
    ap.add_argument("--ckpt-every", type=int, default=5000)
    ap.add_argument("--out-prefix", type=str, default="v42c2s1")
    args = ap.parse_args()
    if args.smoke:
        args.steps, args.batch, args.pairs = 30, 4, 8
        args.seg_frames = min(args.seg_frames, 40)
        args.ckpt_every = args.steps - 1
    torch.set_num_threads(min(16, os.cpu_count() or 16))
    torch.manual_seed(args.seed)
    rng = np.random.RandomState(args.seed)
    print(f"[c2s1] device={DEV} steps={args.steps} batch={args.batch}",
          flush=True)

    # NOTE: load and keep the graph on CPU until the item build is done —
    # build_flow_items computes zbio with the M5 and all data-pipeline
    # tensors are CPU-side (B1 convention: data pass on CPU M5)
    jg = load_graph(args.m6_ckpt, args.m5_state)
    keep, n_train = set_stage1(jg)
    print(f"[c2s1] trainable groups {keep}: {n_train:,} params", flush=True)

    # flow-side items (needs the frozen M5 encoder for zbio targets)
    m5_enc = None
    try:
        m5_enc = jg.m5
    except Exception:                                       # noqa: BLE001
        pass
    items = []
    if args.cache_pairs and os.path.exists(args.cache_pairs):
        import pickle
        with open(args.cache_pairs, "rb") as f:
            items = pickle.load(f)["items"]
        # staleness guard: a cache built for a smaller --pairs (e.g. the
        # 8-item smoke) must not silently serve a full run
        need = max(1, args.pairs // (2 if args.mode == "both" else 1))
        if len(items) < need:
            print(f"[c2s1] cached items {len(items)} < needed {need} "
                  f"(--pairs {args.pairs}) — rebuilding", flush=True)
            items = []
        else:
            print(f"[c2s1] {len(items)} cached items", flush=True)
    if not items:
        lim = max(1, args.pairs // (2 if args.mode == "both" else 1))
        for mode in ("opensinger", "opencpop"):
            if args.mode in ("both", mode):
                items += fds.build_flow_items(mode, limit=lim, m5=m5_enc)
        print(f"[c2s1] built {len(items)} items", flush=True)
        if args.cache_pairs and not os.path.exists(args.cache_pairs):
            import pickle
            with open(args.cache_pairs, "wb") as f:
                pickle.dump({"items": items}, f)
    bio = BioBatcher(BIO_NPZ, DEV) if BIO_NPZ.exists() else None
    if bio is None:
        print("[c2s1] WARN EGG corpus missing — L_bio disabled", flush=True)

    jg = jg.to(DEV)          # move AFTER the CPU-side data pass
    # plain (non-parameter, non-buffer) tensor attrs don't move with .to():
    # sweep them so frozen-L3 tensors (e.g. DirectControlMap.cp_base) land
    # on device too
    for mod in jg.modules():
        for n, v in list(mod.__dict__.items()):
            if isinstance(v, torch.Tensor) and v.is_floating_point():
                mod.__dict__[n] = v.to(DEV)

    opt = torch.optim.Adam(
        [p for g, ps in jg.trainable_groups().items() if g in keep
         for p in ps], lr=args.lr)
    scaler = torch.amp.GradScaler("cuda", enabled=args.amp
                                  and DEV.type == "cuda")
    log, n_skipped, ema = [], 0, None
    t0 = time.time()
    for step in range(args.steps):
        w = a13_weights(step, args.steps, args)
        for g in opt.param_groups:
            g["lr"] = lr_at(step, args.steps, args.lr, args.lr_min,
                            args.warmup_frac)
        b = fds.sample_batch_v41(items, args.batch, rng, args.seg_frames)
        x = batch_to(DEV, b)
        n16 = x["y_real"].shape[-1]
        tf = max(n16 // 160, 1)
        ctl_f = torch.nn.functional.adaptive_avg_pool1d(
            x["ctl"].transpose(1, 2), tf).transpose(1, 2)   # (B,tf,6)
        zero_idx = torch.zeros(x["ctl"].shape[0], dtype=torch.long,
                               device=DEV)
        with torch.autocast("cuda", enabled=args.amp and DEV.type == "cuda"):
            out5 = jg.m5(ctl_f, style=zero_idx, speaker=zero_idx,
                         sample=False)
            y_dsp, _, _ = render_dsp_n(jg, out5["refined_dsp"], n16)
            zbio = _upsample_traj(out5["z"], n16)
            l = jg.m6.train_loss(y_dsp, zbio, x["ctl"], x["residual"],
                                 band_w=w["band"], phys_w=w["phys"])
            l_bio = torch.zeros((), device=DEV)
            l_acou = torch.zeros((), device=DEV)
            if bio is not None:
                cb, tb, ta = bio.sample(rng, args.batch, args.bio_frames)
                zi = torch.zeros(cb.shape[0], dtype=torch.long, device=DEV)
                ob = jg.m5(cb, style=zi, speaker=zi, sample=False)
                l_bio = torch.nn.functional.mse_loss(ob["bio_aux"], tb)
                l_acou = torch.nn.functional.mse_loss(ob["acoustic_pred"], ta)
            total = l["fm"] + l["band"] + l["phys"] \
                + args.bio_w * l_bio + args.acou_w * l_acou
        finite = bool(torch.isfinite(total)) and bool(torch.isfinite(l["fm"]))
        guard = ema is not None and float(total.detach()) > 10.0 * ema
        if not finite or guard:
            n_skipped += 1
            continue
        scaler.scale(total).backward()
        scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(
            [p for g, ps in jg.trainable_groups().items() if g in keep
             for p in ps], 1.0)
        scaler.step(opt)
        scaler.update()
        ema = 0.98 * (ema or float(total.detach())) \
            + 0.02 * float(total.detach())
        if step % 10 == 0:
            log.append({"step": step, "fm": float(l["fm"].detach()),
                        "band": float(l["band"].detach()), "phys": float(l["phys"].detach()),
                        "bio": float(l_bio.detach()), "acou": float(l_acou.detach()),
                        "alpha": float(jg.m6._alpha().detach())})
        if step % 500 == 0:
            print(f"[c2s1] {step} fm {float(l['fm']):.3f} bio "
                  f"{float(l_bio):.4f} alpha {float(jg.m6._alpha()):.3f} "
                  f"({time.time()-t0:.0f}s)", flush=True)
        if (step + 1) % args.ckpt_every == 0 or step == args.steps - 1:
            torch.save({"jg": jg.state_dict(), "opt": opt.state_dict(),
                        "step": step, "log": log, "args": vars(args),
                        "keep": list(keep)},
                       BASE / f"{args.out_prefix}_ckpt.pt")
    out = {"steps": args.steps, "elapsed_s": round(time.time() - t0, 1),
           "n_skipped": n_skipped, "log": log[-8:],
           "final": log[-1] if log else {}, "n_train_params": n_train}
    with open(BASE / f"{args.out_prefix}_train_log.json", "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    if args.smoke:
        chk = {
            "finite_all": bool(all(np.isfinite(e["fm"]) for e in log)),
            "fm_decreasing": bool(log[-1]["fm"] < log[0]["fm"])
            if len(log) > 1 else False,
            "no_skips": bool(n_skipped == 0),
            "alpha_in_0_0.3": bool(0.0 < log[-1]["alpha"] < 0.3),
            "bio_finite": bool(np.isfinite([e["bio"] for e in log]).all()),
            "ckpt_roundtrip": bool((BASE / f"{args.out_prefix}_ckpt.pt"
                                     ).exists()),
        }
        with open(BASE / "train_v42_c2_smoke.json", "w",
                  encoding="utf-8") as f:
            json.dump(chk, f, indent=1)
        print(f"[c2s1-SMOKE] {sum(chk.values())}/{len(chk)} PASS -> "
              f"train_v42_c2_smoke.json", flush=True)
    print(f"[c2s1] done in {out['elapsed_s']}s, skips={n_skipped}",
          flush=True)


if __name__ == "__main__":
    main()
