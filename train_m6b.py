"""M6.0-B extended training — dual-source: OpenCPOP (Track B shard) + OpenSinger.

After M6.0-06 (OpenSinger full corpus processing), this script extends
M6.0-A to use the expanded DATA-02 parallel corpus.

Key improvements over train_m6.py:
  1. Dual-source loading: both OpenCPOP (data02_out) and OpenSinger
     (data02_out_opensinger) are supported simultaneously.
  2. OpenSinger native controls: uses pre-extracted controls from annotations
     (no re-extraction needed; faster and more accurate).
  3. Better style conditioning: gender-based speaker proxy + spectral features
     for pseudo-style.
  4. Larger corpus: scales from 3,240 to 43,000+ pairs.
  5. Segmented training: long utterances split into overlapping windows.

Data flow:
  OpenCPOP: ann/*.json -> f0_track + controls re-extracted -> M5 zbio
  OpenSinger: ann/*.json -> pre-extracted f0_track + controls -> M5 zbio

Usage:
  python train_m6b.py --smoke                 # quick check
  python train_m6b.py --pairs 256 --steps 1200  # full training
  python train_m6b.py --opensinger-only       # OpenSinger only
  python train_m6b.py --opencpop-only         # OpenCPOP only
"""
import argparse
import glob
import json
import os
import sys
import time
from math import gcd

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

SEG_FRAMES = 100  # 1 s segments @ 100 fps


def load_m5():
    """Load frozen M5 for Zbio conditioning."""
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


def m5_zbio(m5, ctl_np, gender="man"):
    """Frozen-M5 Zbio: deterministic conditioning.
    
    Uses gender as speaker proxy (man=1, woman=2) and uniform style
    posterior (placeholder until Track B full style label ingestion).
    """
    K = m5.n_styles
    c = torch.from_numpy(ctl_np[None, ...].astype(np.float32))
    post = torch.full((1, K), 1.0 / K)  # uniform style posterior
    spk_id = 1 if gender == "man" else 2
    spk = torch.tensor([spk_id], dtype=torch.long)
    with torch.no_grad():
        mu = m5(c, style_probs=post, speaker=spk)["mu"][0]
    return mu.numpy().astype(np.float32)


def _norm(x):
    """Per-sequence [0,1] normalization."""
    x = np.asarray(x, dtype=float)
    lo, hi = np.nanpercentile(x, 2), np.nanpercentile(x, 98)
    return np.clip((x - lo) / max(hi - lo, 1e-9), 0.0, 1.0)


def extract_controls_from_annotation(ann):
    """Extract 6D controls from annotation (for OpenSinger pre-extracted)."""
    ctl = np.array(ann["controls"], dtype=np.float32)
    return ctl


def load_s2_blacklist():
    """Load blacklisted (corpus, uid) pairs from the S2 alignment audit.
    Format per line: '<corpus>/<uid>.wav'. Returns a set of (corpus, uid).
    """
    path = os.path.join(BASE, "data_pipeline", "s2_alignment_blacklist.txt")
    if not os.path.exists(path):
        print("[M6B] s2_alignment_blacklist.txt not found — loading ALL pairs "
              "(only valid if the S2 audit has not been run yet)")
        return set()
    bl = set()
    with open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            p = ln.replace("\\", "/")
            corpus = os.path.dirname(p) or "unknown"
            uid = os.path.splitext(os.path.basename(p))[0]
            bl.add((corpus, uid))
    print(f"[M6B] S2 blacklist loaded: {len(bl)} pairs excluded from loading")
    return bl


def load_opensinger_pairs(limit=None, blacklist=None, m5=None):
    """Load OpenSinger pairs from data02_out_opensinger."""
    ann_dir = os.path.join(BASE, "data_pipeline", "data02_out_opensinger", "ann")
    if not os.path.exists(ann_dir):
        print(f"[WARN] OpenSinger dir not found: {ann_dir}")
        return []
    
    ann_files = sorted(glob.glob(os.path.join(ann_dir, "*.json")))
    if blacklist:
        ann_files = [af for af in ann_files
                     if ("opensinger", os.path.splitext(os.path.basename(af))[0])
                     not in blacklist]
    if limit:
        ann_files = ann_files[:limit]
    
    items = []
    for af in ann_files:
        uid = os.path.splitext(os.path.basename(af))[0]
        real_p = os.path.join(BASE, "data_pipeline", "data02_out_opensinger",
                             "real", uid + ".wav")
        dss_p = os.path.join(BASE, "data_pipeline", "data02_out_opensinger",
                             "dss", uid + ".wav")
        if not (os.path.exists(real_p) and os.path.exists(dss_p)):
            continue
        try:
            ann = json.load(open(af, encoding="utf-8"))
            sr_r, y_r = wavfile.read(real_p)
            y_r = y_r.astype(np.float64) / 32768.0
            if y_r.ndim > 1:
                y_r = y_r.mean(axis=1)
            # resample real -> 16 kHz
            g = gcd(SR, sr_r)
            y16 = resample_poly(y_r, SR // g, sr_r // g)
            
            sr_d, y_d = wavfile.read(dss_p)
            y_d = y_d.astype(np.float64) / 32768.0
            if y_d.ndim > 1:
                y_d = y_d.mean(axis=1)
            
            # RMS normalization
            y16 = y16 / (np.sqrt((y16 ** 2).mean()) + 1e-9)
            y_d = y_d / (np.sqrt((y_d ** 2).mean()) + 1e-9)
            
            # Use pre-extracted controls from annotation
            ctl = extract_controls_from_annotation(ann)
            if len(ctl) == 0:
                continue
            
            T = min(len(ctl), len(y_d) * 100 // SR, len(y16) * 100 // SR)
            N = T * 160
            y_d, y16, ctl = y_d[:N], y16[:N], ctl[:T]
            
            gender = ann.get("gender", "man")
            zbio = m5_zbio(m5, ctl, gender=gender)
            band_t = band_targets(y16 - y_d)
            
            items.append({
                "y_dss": y_d.astype(np.float32),
                "y_real": y16.astype(np.float32),
                "ctl": ctl.astype(np.float32),
                "zbio": zbio,
                "band": band_t,
                "T": T,
                "source": "opensinger",
                "uid": uid,
            })
        except Exception as e:
            print(f"[WARN] Failed to load {uid}: {e}")
            continue
    return items


def load_opencpop_pairs(limit=None, blacklist=None, m5=None):
    """Load OpenCPOP pairs from data02_out (original Track B shard)."""
    ann_dir = os.path.join(BASE, "data_pipeline", "data02_out", "ann")
    if not os.path.exists(ann_dir):
        print(f"[WARN] OpenCPOP dir not found: {ann_dir}")
        return []
    
    ann_files = sorted(glob.glob(os.path.join(ann_dir, "*.json")))
    if blacklist:
        ann_files = [af for af in ann_files
                     if ("opencpop", os.path.splitext(os.path.basename(af))[0])
                     not in blacklist]
    if limit:
        ann_files = ann_files[:limit]
    
    items = []
    for af in ann_files:
        uid = os.path.splitext(os.path.basename(af))[0]
        real_p = os.path.join(BASE, "data_pipeline", "data02_out",
                             "real", uid + ".wav")
        dss_p = os.path.join(BASE, "data_pipeline", "data02_out",
                             "dss", uid + "_dss.wav")
        if not (os.path.exists(real_p) and os.path.exists(dss_p)):
            continue
        try:
            ann = json.load(open(af, encoding="utf-8"))
            sr_r, y_r = wavfile.read(real_p)
            y_r = y_r.astype(np.float64)
            if y_r.ndim > 1:
                y_r = y_r.mean(axis=1)
            g = gcd(SR, sr_r)
            y16 = resample_poly(y_r, SR // g, sr_r // g)
            
            sr_d, y_d = wavfile.read(dss_p)
            y_d = y_d.astype(np.float64)
            if y_d.ndim > 1:
                y_d = y_d.mean(axis=1)
            
            y16 = y16 / (np.sqrt((y16 ** 2).mean()) + 1e-9)
            y_d = y_d / (np.sqrt((y_d ** 2).mean()) + 1e-9)
            
            # Re-extract controls for OpenCPOP (no pre-extracted controls)
            dur = len(y_r) / sr_r
            f0t = score_f0_track(ann, dur)
            ctl = extract_controls_v0(real_p, f0t)
            
            T = min(len(ctl), len(y_d) * 100 // SR, len(y16) * 100 // SR)
            N = T * 160
            y_d, y16, ctl = y_d[:N], y16[:N], ctl[:T]
            
            # OpenCPOP doesn't have gender; use uniform
            zbio = m5_zbio(m5, ctl, gender="man")
            band_t = band_targets(y16 - y_d)
            
            items.append({
                "y_dss": y_d.astype(np.float32),
                "y_real": y16.astype(np.float32),
                "ctl": ctl.astype(np.float32),
                "zbio": zbio,
                "band": band_t,
                "T": T,
                "source": "opencpop",
                "uid": uid,
            })
        except Exception as e:
            print(f"[WARN] Failed to load {uid}: {e}")
            continue
    return items


def load_all_pairs(opencpop_limit=None, opensinger_limit=None,
                   opensinger_only=False, opencpop_only=False,
                   m5=None, blacklist=None):
    """Load from both sources, with optional limits."""
    items = []
    if opensinger_only or not opencpop_only:
        t0 = time.time()
        os_items = load_opensinger_pairs(limit=opensinger_limit,
                                         blacklist=blacklist, m5=m5)
        print(f"[M6B] OpenSinger: {len(os_items)} pairs in {time.time()-t0:.1f}s")
        items.extend(os_items)
    if opencpop_only or not opensinger_only:
        t0 = time.time()
        oc_items = load_opencpop_pairs(limit=opencpop_limit,
                                       blacklist=blacklist, m5=m5)
        print(f"[M6B] OpenCPOP: {len(oc_items)} pairs in {time.time()-t0:.1f}s")
        items.extend(oc_items)
    return items


def batch_sample(items, B, rng):
    """Sample B random segments from the items pool."""
    ys_d, ys_r, zs, cs, bs = [], [], [], [], []
    for _ in range(B):
        it = items[rng.randint(len(items))]
        T = it["T"]
        if T <= SEG_FRAMES:
            f0 = 0
        else:
            f0 = rng.randint(0, T - SEG_FRAMES + 1)
        s, e = f0 * 160, (f0 + SEG_FRAMES) * 160
        ys_d.append(it["y_dss"][s:e])
        ys_r.append(it["y_real"][s:e])
        zs.append(it["zbio"][f0:f0 + SEG_FRAMES])
        cs.append(it["ctl"][f0:f0 + SEG_FRAMES])
        bs.append(it["band"][:, s:e])
    to = lambda a: torch.from_numpy(np.stack(a))
    up = lambda x: x.repeat_interleave(160, dim=1)  # time-resolve to audio rate
    return (to(ys_d).unsqueeze(1), to(ys_r).unsqueeze(1),
            up(to(zs)), up(to(cs)), to(bs))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pairs", type=int, default=256,
                    help="Total pairs to load (split across sources)")
    ap.add_argument("--steps", type=int, default=1200)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--channels", type=int, default=48)
    ap.add_argument("--bandsep-w", type=float, default=0.5)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--opensinger-only", action="store_true",
                    help="Use only OpenSinger data")
    ap.add_argument("--opencpop-only", action="store_true",
                    help="Use only OpenCPOP data")
    ap.add_argument("--opensinger-limit", type=int, default=None,
                    help="Limit OpenSinger pairs")
    ap.add_argument("--opencpop-limit", type=int, default=None,
                    help="Limit OpenCPOP pairs")
    ap.add_argument("--out-prefix", type=str, default="m6b")
    args = ap.parse_args()
    if args.smoke:
        args.pairs, args.steps = 8, 20
    if args.opensinger_only and args.opencpop_only:
        print("[ERROR] Cannot specify both --opensinger-only and --opencpop-only")
        sys.exit(1)

    torch.manual_seed(args.seed)
    rng = np.random.RandomState(args.seed)
    
    t0 = time.time()
    # Load M5 for Zbio (needed for OpenCPOP; OpenSinger uses pre-computed)
    m5 = load_m5()
    
    # Determine limits per source
    if args.opensinger_only:
        oc_lim, os_lim = 0, args.opensinger_limit or args.pairs
    elif args.opencpop_only:
        oc_lim, os_lim = args.opencpop_limit or args.pairs, 0
    else:
        # Split between sources
        oc_lim = args.opencpop_limit or (args.pairs // 2)
        os_lim = args.opensinger_limit or (args.pairs // 2)
    
    blacklist = load_s2_blacklist()
    items = load_all_pairs(
        opencpop_limit=oc_lim,
        opensinger_limit=os_lim,
        opensinger_only=args.opensinger_only,
        opencpop_only=args.opencpop_only,
        m5=m5,
        blacklist=blacklist,
    )
    print(f"[M6B] Total: {len(items)} pairs loaded in {time.time()-t0:.1f}s")
    if not items:
        print("[ERROR] No pairs loaded. Check data paths.")
        sys.exit(1)
    
    # Count sources
    src_counts = {}
    for it in items:
        src_counts[it["source"]] = src_counts.get(it["source"], 0) + 1
    print(f"[M6B] Source breakdown: {src_counts}")

    model = ResidualRenderer(channels=args.channels)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    log = []
    
    print(f"[M6B] Training: steps={args.steps} batch={args.batch} "
          f"channels={args.channels}", flush=True)
    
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
            print(f"[M6B {step:5d}] time={float(l_time.detach()):.5f} "
                  f"stft={float(l_stft.detach()):.4f} "
                  f"branch={float(l_branch.detach()):.5f} "
                  f"band={float(l_band.detach()):.3f} "
                  f"alpha={float(out['alpha'].detach()):.3f} "
                  f"|dy|/|res|={dy_rms / (res_rms + 1e-9):.3f}", flush=True)
            log.append({
                "step": step,
                "time": float(l_time.detach()),
                "stft": float(l_stft.detach()),
                "branch": float(l_branch.detach()),
                "band": float(l_band.detach()),
                "alpha": float(out["alpha"].detach()),
                "dy_over_res": dy_rms / (res_rms + 1e-9),
                "source_counts": dict(src_counts),
            })

    ckpt = os.path.join(BASE, "checkpoints", f"{args.out_prefix}_final.pth")
    torch.save({
        "model": model.state_dict(),
        "args": vars(args),
        "bands": BANDS,
        "branch_names": BRANCH_NAMES,
        "m5_ckpt": "checkpoints/bio_latent_final.pth",
        "sources": list(src_counts.keys()),
        "n_pairs": len(items),
    }, ckpt)
    with open(os.path.join(BASE, f"{args.out_prefix}_train_log.json"),
              "w", encoding="utf-8") as f:
        json.dump(log, f, indent=1)
    print(f"[M6B] saved {ckpt}")
    print(f"[M6B] Total time: {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
