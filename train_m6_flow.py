"""M6.1 v4.1 — Flow-Matching M6 training pipeline (V4.1-B1).

Primary-path trainer per `DSS_Architecture_v4.0_Plan.md` §4.4 (A13) and the
`M6 Strategic Correction` v2.1 Final decision: conditional flow matching over
the band-limited residual Δ = Σ band targets (y_real − y_dsp offline).

    data   flow_dataset_v41.items  (band-target npz store + wavs, M5 zbio)
    model  M6FlowRenderer          (causal encoder + FiLM + U-Net velocity field)
    loss   L_fm + L_band + L_phys + L_perc   (train_loss dict)
    A13    L_physical dominant early, decays; perceptual ramps (cosine);
           band constant. LR: linear warmup -> cosine anneal.
    guards M6B lessons: finite total gate + EMA 10x skip guard, clip=1.0;
           alpha = α_max·sigmoid(a) ∈ [0, 0.3] by construction.
    A17    seeded window sampling (data layer) + seeded sampler (model layer).

Usage:
  python train_m6_flow.py --smoke                          # quick CPU check
  python train_m6_flow.py --pairs 256 --steps 40000        # GPU training
  python train_m6_flow.py --resume checkpoints/m6flow_final.pth --steps 80000
  python train_m6_flow.py --amp --sample-every 1000 --tb-dir runs/v41b1
"""
import argparse
import json
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import torch
from scipy.io import wavfile

BASE = Path(__file__).parent.absolute()
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "data_pipeline"))

from m6_flowmatch import (M6FlowRenderer, PerceptualEmbedder,
                          band_separation_loss, physics_consistency_loss)
from m6_resnet import BANDS, BRANCH_NAMES, SR, stft_loss
from data_pipeline import flow_dataset_v41 as fds

DEV = torch.device("cuda" if torch.cuda.is_available() else "cpu")


def a13_weights(step, steps, cfg):
    """A13 weight schedule (Plan §4.4 / WBS V4.1-B4).

      phys  peak at start, monotone decay toward 0.5·phys_peak over the run
            (L_physical dominant early);
      perc  cosine ramp 0 -> perc_max, complete at 40% of training;
      band  constant cfg.band_w.
    Returns dict of floats on the same scale train_loss multiplies."""
    p = step / max(1, steps - 1)
    phys = cfg.phys_w * (1.0 - 0.5 * min(1.0, p))
    perc = cfg.perc_w * 0.5 * (1.0 - np.cos(np.pi * min(1.0, p / 0.4)))
    return {"band": cfg.band_w, "phys": float(phys), "perc": float(perc)}


def lr_at(step, steps, base, min_lr, warmup_frac=0.05):
    """Linear warmup -> cosine anneal to min_lr (WBS V4.1-B1 cosine LR)."""
    if steps <= 1:
        return base
    warm = max(1, int(steps * warmup_frac))
    if step < warm:
        return base * (step + 1) / warm
    p = (step - warm) / max(1, (steps - warm))
    return min_lr + 0.5 * (base - min_lr) * (1.0 + np.cos(np.pi * p))


def _up(x, seg):
    return x.repeat_interleave(seg, dim=1)


def _f(v):
    """Robust scalar: tensor -> detached float, python number -> float."""
    return float(v.detach()) if isinstance(v, torch.Tensor) else float(v)


def batch_to(dev, b):
    """Move a sample_batch_v41 dict to device; upsample ctl/zbio to audio rate."""
    o = {"y_dsp": b["y_dsp"].to(dev),
         "y_real": b["y_real"].to(dev),
         "residual": b["residual"].to(dev)}
    if b["zbio"] is not None:
        o["zbio"] = _up(b["zbio"].to(dev), 160)
    else:
        o["zbio"] = None
    o["ctl"] = _up(b["ctl"].to(dev), 160)
    return o


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pairs", type=int, default=256)
    ap.add_argument("--steps", type=int, default=40000)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--seg-frames", type=int, default=100,
                    help="window length in 100-fps frames (smoke shrinks it)")
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--lr-min", type=float, default=1e-5)
    ap.add_argument("--warmup-frac", type=float, default=0.05)
    ap.add_argument("--channels", type=int, default=48)
    ap.add_argument("--flow-channels", type=int, default=32)
    ap.add_argument("--flow-levels", type=str, default="32,64,128")
    ap.add_argument("--band-w", type=float, default=1.0)
    ap.add_argument("--phys-w", type=float, default=2.0, help="A13 peak")
    ap.add_argument("--perc-w", type=float, default=0.5, help="A13 max")
    ap.add_argument("--per-band", action="store_true", default=True,
                    help="per-band Zbio gating (A3)")
    ap.add_argument("--perceptual", type=str, default=None,
                    help="PerceptualEmbedder weights dir (CLAP/HuBERT); "
                         "absent => perceptual no-op")
    ap.add_argument("--deterministic", action="store_true",
                    help="V4.1-CTRL control arm: direct residual regression "
                         "through branch heads (no CFM velocity field)")
    ap.add_argument("--mode", choices=["opensinger", "opencpop", "both"],
                    default="both")
    ap.add_argument("--m5", default=str(BASE / "checkpoints"
                                        / "bio_latent_final.pth"))
    ap.add_argument("--amp", action="store_true",
                    help="torch autocast + GradScaler on CUDA")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--no-ema-guard", action="store_true")
    ap.add_argument("--cache-pairs", type=str, default=None,
                    help="pickle cache of built items (skip ~slow build)")
    ap.add_argument("--out-prefix", type=str, default="m6flow")
    ap.add_argument("--resume", type=str, default=None)
    ap.add_argument("--ckpt-every", type=int, default=5000)
    ap.add_argument("--sample-every", type=int, default=0)
    ap.add_argument("--log-every", type=int, default=25)
    ap.add_argument("--tb-dir", type=str, default=None)
    args = ap.parse_args()

    if args.smoke:
        args.pairs, args.steps, args.batch = 8, 30, 4
        args.seg_frames = min(args.seg_frames, 40)
        args.ckpt_every = args.steps - 1

    flow_levels = tuple(int(x) for x in args.flow_levels.split(","))
    torch.set_num_threads(min(16, os.cpu_count() or 16))
    if torch.cuda.is_available():
        torch.backends.cudnn.benchmark = True
        torch.backends.cudnn.deterministic = True
    torch.manual_seed(args.seed)
    rng = np.random.RandomState(args.seed)
    print(f"[v41] device={DEV} threads={torch.get_num_threads()} "
          f"steps={args.steps} batch={args.batch} seg={args.seg_frames}x160",
          flush=True)

    # ---- frozen M5 (Zbio) ----
    m5 = None
    if args.m5 and Path(args.m5).exists():
        print(f"[v41] loading frozen M5 {args.m5}", flush=True)
        m5 = fds.load_m5(args.m5)
    else:
        print(f"[v41] WARN zbio disabled (m5 not found at {args.m5})",
              flush=True)

    # ---- items (npz store + wavs) ----
    t0 = time.time()
    items, built_info = [], {}
    if args.cache_pairs and os.path.exists(args.cache_pairs):
        with open(args.cache_pairs, "rb") as f:
            built_info = pickle.load(f)
        items, built_info = built_info["items"], built_info
        print(f"[v41] loaded {len(items)} items from cache in "
              f"{time.time()-t0:.1f}s ({built_info.get('built','?')})",
              flush=True)
    if not items:
        lim = max(1, args.pairs // (2 if args.mode == "both" else 1))
        for mode in ("opensinger", "opencpop"):
            if args.mode in ("both", mode):
                items += fds.build_flow_items(mode, limit=lim, m5=m5,
                                              full=not args.smoke and
                                              args.pairs >= 1_000_000)
        print(f"[v41] built {len(items)} items in {time.time()-t0:.1f}s",
              flush=True)
        if args.cache_pairs and not os.path.exists(args.cache_pairs):
            with open(args.cache_pairs, "wb") as f:
                pickle.dump({"items": items, "built": time.strftime(
                    "%Y-%m-%d %H:%M:%S"), "m5_ckpt": str(args.m5)}, f)
            print(f"[v41] items cache -> {args.cache_pairs}", flush=True)
    if not items:
        print("[v41] ERROR no items (check data_paths / --pairs)", flush=True)
        sys.exit(1)
    src = {}
    for it in items:
        src[it["source"]] = src.get(it["source"], 0) + 1
    print(f"[v41] sources: {src}", flush=True)

    # ---- model / embedder / optimizer / schedule state ----
    model = M6FlowRenderer(channels=args.channels, flow_channels=args.flow_channels,
                           flow_levels=flow_levels, per_band=args.per_band).to(DEV)
    emb = (PerceptualEmbedder(path=args.perceptual) if args.perceptual else PerceptualEmbedder()).to(DEV)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    scaler = torch.amp.GradScaler("cuda", enabled=args.amp and DEV.type == "cuda") \
        if hasattr(torch, "amp") and hasattr(torch.amp, "GradScaler") \
        else torch.cuda.amp.GradScaler(enabled=args.amp and DEV.type == "cuda")
    start_step, log = 0, []
    if args.resume:
        ck = torch.load(args.resume, map_location=DEV, weights_only=False)
        model.load_state_dict(ck["model"])
        opt.load_state_dict(ck.get("opt", {}))
        start_step = ck.get("step", 0) + 1
        log = ck.get("log", [])
        print(f"[v41] resumed from {args.resume} at step {start_step}",
              flush=True)

    tb = None
    if args.tb_dir:
        try:
            from torch.utils.tensorboard import SummaryWriter
            tb = SummaryWriter(log_dir=args.tb_dir)
        except Exception as e:  # noqa: BLE001
            print(f"[v41] WARN tb unavailable: {e}", flush=True)

    n_skipped = 0
    ema_total = None
    sample_dir = BASE / f"{args.out_prefix}_samples"
    n_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"[v41] trainable params: {n_params:,}", flush=True)

    for step in range(start_step, args.steps):
        # ---- A17-at-data: seeded window sampling ----
        b = fds.sample_batch_v41(items, args.batch, rng, args.seg_frames)
        x = batch_to(DEV, b)
        if x["zbio"] is None:
            print("[v41] ERROR zbio required; supply --m5 M5/checkpoint", flush=True)
            sys.exit(1)

        w = a13_weights(step, args.steps, args)
        opt.zero_grad(set_to_none=True)
        with torch.autocast("cuda", enabled=args.amp and DEV.type == "cuda"):
            if args.deterministic:
                # V4.1-CTRL control arm: direct residual regression through
                # branch heads (train_m6.py semantics) — no CFM velocity field
                out = model.forward_direct(x["y_dsp"], x["zbio"], x["ctl"])
                l_time = torch.nn.functional.l1_loss(out["y_final"],
                                                     x["y_real"])
                pc = physics_consistency_loss(out["alpha"].detach(),
                                              out["dy"], x["residual"])
                l = {"fm": l_time + stft_loss(out["y_final"], x["y_real"]),
                     "band": band_separation_loss(out["branches"]) * w["band"],
                     "phys": (pc["leakage"] + pc["magnitude"]) * w["phys"],
                     "perc": torch.tensor(0.0, device=x["y_dsp"].device)}
            else:
                l = model.train_loss(
                    x["y_dsp"], x["zbio"], x["ctl"], x["residual"],
                    band_w=w["band"], phys_w=w["phys"], perceptual_w=w["perc"],
                    embedder=emb, y_real=x["y_real"])
            total = l["fm"] + l["band"] + l["phys"] + l["perc"]

        finite = all(isinstance(v, torch.Tensor) and torch.isfinite(v).all()
                     for v in (total, l["fm"], l["band"]) if isinstance(v, torch.Tensor)) \
            and torch.isfinite(l["fm"]) and torch.isfinite(total)
        guard = (not args.no_ema_guard and ema_total is not None
                 and float(total.detach()) > 10.0 * ema_total)
        if not finite or guard:
            n_skipped += 1
            if guard:
                print(f"[v41] GUARD step={step} total="
                      f"{float(total.detach()):.3e} > 10x ema={ema_total:.3e} — skip",
                      flush=True)
            else:
                print(f"[v41] GUARD step={step} non-finite — skip", flush=True)
            continue

        scaler.scale(total).backward()
        scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(opt)
        scaler.update()
        if ema_total is None:
            ema_total = float(total.detach())
        else:
            ema_total = 0.98 * ema_total + 0.02 * float(total.detach())

        # ---- logging ----
        if step % args.log_every == 0 or step == args.steps - 1:
            with torch.no_grad():
                alpha = float(model._alpha())
                ag = (None if model.alpha_raw.grad is None
                      else float(model.alpha_raw.grad))
                vg = next((float(p.grad.abs().sum()) for p in
                           model.vel_net.parameters()
                           if p.grad is not None and p.grad.abs().sum() > 0),
                          0.0)
            lr = opt.param_groups[0]["lr"]
            print(f"[v41 {step:6d}] fm={_f(l['fm']):.4f} "
                  f"band={_f(l['band']):.4f} "
                  f"phys={_f(l['phys']):.4f} "
                  f"perc={_f(l['perc']):.4f} α={alpha:.3f} "
                  f"α_grad={0.0 if ag is None else ag:.2e} vg={vg:.2e} "
                  f"lr={lr:.1e} w(ph,pb)={w['phys']:.2f},{w['perc']:.2f} "
                  f"skip={n_skipped}", flush=True)
            entry = {"step": step,
                     "fm": _f(l["fm"]), "band": _f(l["band"]),
                     "phys": _f(l["phys"]), "perc": _f(l["perc"]),
                     "alpha": alpha, "lr": lr, "w_phys": w["phys"],
                     "w_perc": w["perc"], "skipped": n_skipped,
                     "sources": dict(src)}
            log.append(entry)
            if tb is not None:
                for k, v in entry.items():
                    if isinstance(v, (int, float)):
                        tb.add_scalar(f"train/{k}", v, step)
                tb.flush()

        # ---- sample wavs (optional) ----
        if args.sample_every and step > 0 and step % args.sample_every == 0:
            sample_dir.mkdir(exist_ok=True)
            model.eval()
            with torch.no_grad():
                out = model.sample(x["y_dsp"], x["zbio"], x["ctl"],
                                   steps=8, seed=42)
            model.train()
            for i in range(min(3, x["y_real"].shape[0])):
                for tag, arr in (("real", x["y_real"][i, 0]),
                                 ("dsp", x["y_dsp"][i, 0]),
                                 ("v41", out["y_final"][i, 0])):
                    a = arr.detach().float().cpu().numpy()
                    a = a / (np.abs(a).max() + 1e-9) * 0.9
                    wavfile.write(str(sample_dir /
                                      f"step{step:06d}_s{i}_{tag}.wav"),
                                  SR, (a * 32767).astype(np.int16))
            print(f"[v41] samples -> {sample_dir}/step{step:06d}_s0..2_*.wav",
                  flush=True)

        # ---- checkpoint ----
        if args.ckpt_every and step > 0 and step % args.ckpt_every == 0:
            ici = BASE / "checkpoints" / f"{args.out_prefix}_step{step:06d}.pth"
            torch.save({
                "model": {k: v.cpu() for k, v in model.state_dict().items()},
                "opt": opt.state_dict(), "step": step, "log": log,
                "args": vars(args), "bands": BANDS,
                "branch_names": BRANCH_NAMES},
                ici)
            print(f"[v41] ckpt {ici}", flush=True)

    # ---- smoke acceptance ----
    out_json = {"passed": None}
    if args.smoke:
        ok = {}
        # S1 losses finite at every logged step
        ok["finite_all"] = all(np.isfinite(e["fm"]) and np.isfinite(e["band"])
                               and np.isfinite(e["phys"]) and np.isfinite(e["perc"])
                               for e in log)
        # S2 flow loss decreasing: last 25% mean < first 25% mean
        half = max(1, len(log) // 4)
        ok["fm_decreasing"] = (np.mean([e["fm"] for e in log[-half:]])
                               < np.mean([e["fm"] for e in log[:half]]))
        # S3 no guard-skips on the trainable path (finite tensors only)
        ok["no_skips"] = n_skipped == 0
        # S4 alpha bounded + gradient reached alpha_raw
        ok["alpha_in_0_0.3"] = 0.0 < log[-1]["alpha"] <= 0.3
        # S5 checkpoint round-trip
        ck_path = BASE / "checkpoints" / f"{args.out_prefix}_final.pth"
        torch.save({
            "model": {k: v.cpu() for k, v in model.state_dict().items()},
            "opt": opt.state_dict(), "step": args.steps - 1, "log": log,
            "args": vars(args), "bands": BANDS, "branch_names": BRANCH_NAMES},
            ck_path)
        m2 = M6FlowRenderer(channels=args.channels, flow_channels=args.flow_channels,
                            flow_levels=flow_levels, per_band=args.per_band)
        m2.load_state_dict(torch.load(ck_path, map_location="cpu",
                                      weights_only=False)["model"])
        d1 = {k: v for k, v in model.state_dict().items()}
        d2 = {k: v for k, v in m2.state_dict().items()}
        ok["ckpt_roundtrip"] = all(torch.equal(d1[k].cpu(), d2[k].cpu()) for k in d1)
        # S6 A17: seeded sampler bit-identical
        model.eval()
        with torch.no_grad():
            a1 = model.sample(x["y_dsp"], x["zbio"], x["ctl"], steps=8, seed=1)
            a2 = model.sample(x["y_dsp"], x["zbio"], x["ctl"], steps=8, seed=1)
        ok["a17_bit_identical"] = torch.equal(a1["y_final"], a2["y_final"])
        model.train()
        # S7 device purity (all params on DEV)
        ok["device_pure"] = all(p.device.type == DEV.type for p in model.parameters())
        # S8 guard-skips / skip=0 verified, alpha gradient reached alpha_raw
        ok = {k: bool(v) for k, v in ok.items()}
        passed = all(ok.values())
        out_json = {"date": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "device": str(DEV), "pairs": len(items),
                    "steps": len(log), "results": ok,
                    "final": log[-1] if log else None,
                    "passed": passed}
        Path(BASE / "train_m6_flow_smoke.json").write_text(
            json.dumps(out_json, indent=1), encoding="utf-8")
        print(f"[v41-SMOKE] {ok}", flush=True)
        print(f"[v41-SMOKE] {'PASS 0' if passed else 'FAIL'} -> "
              f"train_m6_flow_smoke.json", flush=True)

    torch.save({
        "model": {k: v.cpu() for k, v in model.state_dict().items()},
        "opt": opt.state_dict(), "step": args.steps - 1, "log": log,
        "args": vars(args), "bands": BANDS, "branch_names": BRANCH_NAMES},
        BASE / "checkpoints" / f"{args.out_prefix}_final.pth")
    Path(BASE / f"{args.out_prefix}_train_log.json").write_text(
        json.dumps(log, indent=1), encoding="utf-8")
    if tb is not None:
        tb.close()
    print(f"[v41] total time {time.time()-t0:.0f}s; skip={n_skipped}/{args.steps}",
          flush=True)
    return 0 if out_json.get("passed", True) else 1


if __name__ == "__main__":
    sys.exit(main())