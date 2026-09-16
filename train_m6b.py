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
  python train_m6b.py --gan                   # M6.0-B adversarial (B-stage) training
  python train_m6b.py --gan --warm-start checkpoints/m6b_final.pth  # B-stage from regression ckpt
  python train_m6b.py --gan --tensorboard-dir runs/m6b_gan --ckpt-every 5000 --sample-every 1000
"""
import argparse
import glob
import json
import os
import pickle
import shutil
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
from bio_latent import BioLatentVAE, Z_DIM
from m6_discriminator import M6Discriminator, discriminator_loss

SEG_FRAMES = 100  # 1 s segments @ 100 fps

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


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


def load_opensinger_pairs(limit=None, blacklist=None, m5=None,
                          rms_floor=None):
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
    rms_vals = []
    rms_floored = 0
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
            
            # RMS normalization (with poison-batch floor filter)
            r16 = np.sqrt((y16 ** 2).mean())
            rd = np.sqrt((y_d ** 2).mean())
            rms_vals.append((r16, rd))
            if rms_floor is not None and min(r16, rd) < rms_floor:
                rms_floored += 1
                continue
            y16 = y16 / (r16 + 1e-9)
            y_d = y_d / (rd + 1e-9)
            
            # Use pre-extracted controls from annotation
            ctl = extract_controls_from_annotation(ann)
            if len(ctl) == 0:
                continue
            
            T = min(len(ctl), len(y_d) * 100 // SR, len(y16) * 100 // SR)
            N = T * 160
            y_d, y16, ctl = y_d[:N], y16[:N], ctl[:T]
            assert len(y16) == len(y_d) == N, \
                (len(y16), len(y_d), N)
            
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
    if rms_vals:
        ar = np.array([v[0] for v in rms_vals])
        ad = np.array([v[1] for v in rms_vals])
        print(f"[M6B] OpenSinger RMS audit: real p1={np.percentile(ar,1):.2e} "
              f"p50={np.median(ar):.2e} p99={np.percentile(ar,99):.2e} | "
              f"dss p1={np.percentile(ad,1):.2e} p50={np.median(ad):.2e} | "
              f"floor-filtered={rms_floored}", flush=True)
    return items


def load_opencpop_pairs(limit=None, blacklist=None, m5=None,
                         rms_floor=None):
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
    rms_vals = []
    rms_floored = 0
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
            y_r = y_r.astype(np.float64) / 32768.0
            if y_r.ndim > 1:
                y_r = y_r.mean(axis=1)
            g = gcd(SR, sr_r)
            y16 = resample_poly(y_r, SR // g, sr_r // g)
            
            sr_d, y_d = wavfile.read(dss_p)
            y_d = y_d.astype(np.float64) / 32768.0
            if y_d.ndim > 1:
                y_d = y_d.mean(axis=1)
            
            r16 = np.sqrt((y16 ** 2).mean())
            rd = np.sqrt((y_d ** 2).mean())
            rms_vals.append((r16, rd))
            if rms_floor is not None and min(r16, rd) < rms_floor:
                rms_floored += 1
                continue
            y16 = y16 / (r16 + 1e-9)
            y_d = y_d / (rd + 1e-9)
            
            # Re-extract controls for OpenCPOP (no pre-extracted controls)
            dur = len(y_r) / sr_r
            f0t = score_f0_track(ann, dur)
            ctl = extract_controls_v0(real_p, f0t)
            
            T = min(len(ctl), len(y_d) * 100 // SR, len(y16) * 100 // SR)
            N = T * 160
            y_d, y16, ctl = y_d[:N], y16[:N], ctl[:T]
            assert len(y16) == len(y_d) == N, \
                (len(y16), len(y_d), N)
            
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
    if rms_vals:
        ar = np.array([v[0] for v in rms_vals])
        ad = np.array([v[1] for v in rms_vals])
        print(f"[M6B] OpenCPOP RMS audit: real p1={np.percentile(ar,1):.2e} "
              f"p50={np.median(ar):.2e} p99={np.percentile(ar,99):.2e} | "
              f"dss p1={np.percentile(ad,1):.2e} p50={np.median(ad):.2e} | "
              f"floor-filtered={rms_floored}", flush=True)
    return items


def load_all_pairs(opencpop_limit=None, opensinger_limit=None,
                   opensinger_only=False, opencpop_only=False,
                   m5=None, blacklist=None, rms_floor=None):
    """Load from both sources, with optional limits."""
    items = []
    if opensinger_only or not opencpop_only:
        t0 = time.time()
        os_items = load_opensinger_pairs(limit=opensinger_limit,
                                         blacklist=blacklist, m5=m5,
                                         rms_floor=rms_floor)
        print(f"[M6B] OpenSinger: {len(os_items)} pairs in {time.time()-t0:.1f}s")
        items.extend(os_items)
    if opencpop_only or not opensinger_only:
        t0 = time.time()
        oc_items = load_opencpop_pairs(limit=opencpop_limit,
                                       blacklist=blacklist, m5=m5,
                                       rms_floor=rms_floor)
        print(f"[M6B] OpenCPOP: {len(oc_items)} pairs in {time.time()-t0:.1f}s")
        items.extend(oc_items)
    return items


def batch_sample(items, B, rng):
    """Sample B random segments from the items pool.
    Returns (y_d, y_r, z, c, b, uids, sources)."""
    ys_d, ys_r, zs, cs, bs, us, ss = [], [], [], [], [], [], []
    while len(ys_d) < B:
        it = items[rng.randint(len(items))]
        T = it["T"]
        if T < SEG_FRAMES:
            # Too short to form a full SEG_FRAMES window; skip.
            continue
        f0 = rng.randint(0, T - SEG_FRAMES + 1)
        s, e = f0 * 160, (f0 + SEG_FRAMES) * 160
        ys_d.append(it["y_dss"][s:e])
        ys_r.append(it["y_real"][s:e])
        zs.append(it["zbio"][f0:f0 + SEG_FRAMES])
        cs.append(it["ctl"][f0:f0 + SEG_FRAMES])
        bs.append(it["band"][:, s:e])
        us.append(it["uid"])
        ss.append(it["source"])
    to = lambda a: torch.from_numpy(np.stack(a))
    up = lambda x: x.repeat_interleave(160, dim=1)  # time-resolve to audio rate
    return (to(ys_d).unsqueeze(1), to(ys_r).unsqueeze(1),
            up(to(zs)), up(to(cs)), to(bs), us, ss)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pairs", type=int, default=256,
                    help="Total pairs to load (split across sources)")
    ap.add_argument("--steps", type=int, default=1200)
    ap.add_argument("--batch", type=int, default=32,
                    help="Batch size (AutoDL RTX 4090 24G: 32 fits fp32)")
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
    ap.add_argument("--gan", action="store_true",
                    help="M6.0-B adversarial training (Generator + M6Discriminator)")
    ap.add_argument("--warm-start", type=str, default=None,
                    help="Path to a generator .pth to initialize from (e.g. the "
                         "Stage-A/regression ckpt checkpoints/m6b_final.pth)")
    ap.add_argument("--d-lr", type=float, default=1e-4,
                    help="Discriminator Adam learning rate")
    ap.add_argument("--adv-w", type=float, default=1.0,
                    help="Weight of the generator adversarial loss")
    ap.add_argument("--wgan-gp", action="store_true",
                    help="Enable WGAN-GP gradient penalty (second-order autograd; "
                         "CUDA recommended). Default uses spectral-norm-only path.")
    ap.add_argument("--lambda-gp", type=float, default=10.0)
    ap.add_argument("--d-steps", type=int, default=1,
                    help="Discriminator outer updates per generator step")
    ap.add_argument("--cache-pairs", type=str, default=None,
                    help="Path to a dumped pairs cache. If it exists it is "
                         "loaded in minutes, skipping the ~3 h wav/Zbio rebuild; "
                         "otherwise the freshly loaded pairs are dumped there "
                         "(one-time cost, ~17 GiB — data disk must have room). "
                         "Keep args consistent between runs.")
    ap.add_argument("--tensorboard-dir", type=str, default=None,
                    help="TensorBoard log directory (e.g. runs/m6b_gan). "
                         "Loss/accuracy scalars are written each report step.")
    ap.add_argument("--ckpt-every", type=int, default=5000,
                    help="Save an intermediate {prefix}_stepNNNNNN.pth every N steps")
    ap.add_argument("--sample-every", type=int, default=1000,
                    help="Write sample wavs (real/dsp/gan) to {prefix}_samples/ "
                         "every N steps")
    ap.add_argument("--rms-floor", type=float, default=1e-3,
                    help="Skip items whose real/dss RMS (pre-normalization, "
                         "float scale ~1 for speech) falls below this floor — "
                         "poison-batch guard (near-silent amplification)")
    ap.add_argument("--eval-only", action="store_true",
                    help="No training: load --warm-start generator and report "
                         "regression metrics over --eval-batches random batches")
    ap.add_argument("--eval-batches", type=int, default=5,
                    help="Number of random batches to evaluate in --eval-only")
    ap.add_argument("--freeze-generator", action="store_true",
                    help="GAN diagnostic: freeze G, train only D "
                         "(d-capacity test)")
    ap.add_argument("--fz-eval-every", type=int, default=0,
                    help="Periodically freeze G for --fz-eval-steps D-only "
                         "steps to probe D capacity on the current G "
                         "trajectory (0 = disabled)")
    ap.add_argument("--fz-eval-steps", type=int, default=50,
                    help="D-only probe steps per frozen-G window")
    args = ap.parse_args()
    if args.smoke:
        args.pairs, args.steps = 8, 20
    if args.freeze_generator and not args.gan:
        print("[WARN] --freeze-generator ignored without --gan")
        args.freeze_generator = False
    if args.opensinger_only and args.opencpop_only:
        print("[ERROR] Cannot specify both --opensinger-only and --opencpop-only")
        sys.exit(1)

    torch.set_num_threads(min(16, os.cpu_count() or 16))
    if torch.cuda.is_available():
        torch.backends.cudnn.benchmark = True
    print(f"[M6B] CPU threads: {torch.get_num_threads()} "
          f"(AutoDL 16-core)", flush=True)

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
    items = None
    if args.cache_pairs and os.path.exists(args.cache_pairs):
        t1 = time.time()
        with open(args.cache_pairs, "rb") as f:
            items = pickle.load(f)
        print(f"[M6B] Loaded {len(items)} pairs from cache in "
              f"{time.time()-t1:.1f}s", flush=True)
    if items is None:
        items = load_all_pairs(
            opencpop_limit=oc_lim,
            opensinger_limit=os_lim,
            opensinger_only=args.opensinger_only,
            opencpop_only=args.opencpop_only,
            m5=m5,
            blacklist=blacklist,
            rms_floor=args.rms_floor,
        )
        print(f"[M6B] Total: {len(items)} pairs loaded in {time.time()-t0:.1f}s")
        if args.cache_pairs:
            need = sum((a.nbytes if hasattr(a, "nbytes") else
                        (len(a) * 8 if hasattr(a, "__len__") else 8))
                       for it in items for a in it.values()) + (2 << 30)
            cdir = os.path.dirname(os.path.abspath(args.cache_pairs))
            free = shutil.disk_usage(cdir)[2] if os.path.exists(cdir) else 0
            if free > need:
                t1 = time.time()
                with open(args.cache_pairs, "wb") as f:
                    pickle.dump(items, f)
                sz = os.path.getsize(args.cache_pairs) / (1 << 30)
                print(f"[M6B] Dumped pairs cache -> {args.cache_pairs} "
                      f"({sz:.1f} GiB, {time.time()-t1:.1f}s)", flush=True)
            else:
                print(f"[WARN] skip cache dump: needs ~{need/(1<<30):.1f} GiB, "
                      f"only {free/(1<<30):.1f} GiB free on data disk", flush=True)
    if not items:
        print("[ERROR] No pairs loaded. Check data paths.")
        sys.exit(1)
    
    # Count sources
    src_counts = {}
    for it in items:
        src_counts[it["source"]] = src_counts.get(it["source"], 0) + 1
    print(f"[M6B] Source breakdown: {src_counts}")

    model = ResidualRenderer(channels=args.channels).to(DEVICE)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr)

    if args.warm_start:
        ws = torch.load(args.warm_start, map_location=DEVICE, weights_only=False)
        ws_keys = set(ws["model"].keys())
        m_keys = set(model.state_dict().keys())
        missing = m_keys - ws_keys
        extra = ws_keys - m_keys
        if missing:
            print(f"[M6B] WARM-START: {len(missing)} missing keys ignored: "
                  f"{sorted(missing)[:5]}...")
        if extra:
            print(f"[M6B] WARM-START: {len(extra)} extra ckpt keys ignored: "
                  f"{sorted(extra)[:5]}...")
        model.load_state_dict(ws["model"], strict=False)
        print(f"[M6B] Warm-started generator from {args.warm_start}")
        if args.gan:
            with torch.no_grad():
                model.alpha_raw.fill_(-2.3)
            print(f"[M6B] A12 alpha reset: alpha_raw -> -2.3 "
                  f"(softplus = {float(torch.nn.functional.softplus(model.alpha_raw)):.3f})")

    D = None
    opt_d = None
    if args.gan:
        D = M6Discriminator(z_dim=Z_DIM).to(DEVICE)
        opt_d = torch.optim.Adam(D.parameters(), lr=args.d_lr)
        print(f"[M6B] GAN enabled: D params={sum(p.numel() for p in D.parameters()):,} "
              f"wgan_gp={args.wgan_gp} lambda_gp={args.lambda_gp} adv_w={args.adv_w}",
              flush=True)

    if args.freeze_generator:
        for p in model.parameters():
            p.requires_grad_(False)
        print("[M6B] Freeze-generator: G frozen (D-only diagnostic)")

    if args.eval_only:
        model.eval()
        if not items:
            print("[ERROR] EVAL-ONLY requires items; check data paths.")
            sys.exit(1)
        agg = {}
        with torch.no_grad():
            for i in range(args.eval_batches):
                y_d, y_r, z, c, b, uid_b, src_b = batch_sample(
                    items, args.batch, rng)
                y_d, y_r = y_d.to(DEVICE), y_r.to(DEVICE)
                z, c, b = z.to(DEVICE), c.to(DEVICE), b.to(DEVICE)
                out = model(y_d, z, c)
                for k, v in [("time", float((out["y_final"] - y_r).abs().mean())),
                             ("stft", float(stft_loss(out["y_final"], y_r))),
                             ("branch", float(sum((br - b[:, i:i + 1]).abs().mean()
                                                  for i, br in enumerate(out["branches"])) / 4.0)),
                             ("band", float(band_separation_loss(out["branches"]))),
                             ("alpha", float(out["alpha"]))]:
                    agg.setdefault(k, []).append(v)
        means = {k: sum(v) / len(v) for k, v in agg.items()}
        print(f"[M6B] EVAL-ONLY {args.warm_start or '(random-init)'} "
              f"batches={args.eval_batches} " + " ".join(
                  f"{k}={v:.4f}" for k, v in means.items()), flush=True)
        sys.exit(0)

    log = []
    log_fz = []

    ema_d = None
    ema_g = None
    ema_acc = None
    n_skipped = 0

    tb = None
    if args.tensorboard_dir:
        try:
            from torch.utils.tensorboard import SummaryWriter
            tb = SummaryWriter(log_dir=args.tensorboard_dir)
            print(f"[M6B] TensorBoard logdir: {args.tensorboard_dir}",
                  flush=True)
        except Exception as e:
            print(f"[WARN] TensorBoard unavailable: {e}", flush=True)
    sample_dir = os.path.join(BASE, f"{args.out_prefix}_samples")

    print(f"[M6B] Device: {DEVICE}", flush=True)
    print(f"[M6B] Training: steps={args.steps} batch={args.batch} "
          f"channels={args.channels}", flush=True)
    
    for step in range(args.steps):
        y_d, y_r, z, c, b, uid_b, src_b = batch_sample(items, args.batch, rng)
        y_d, y_r = y_d.to(DEVICE), y_r.to(DEVICE)
        z, c, b = z.to(DEVICE), c.to(DEVICE), b.to(DEVICE)
        zc = z.mean(dim=1)

        # ---- Discriminator update ----
        d_loss = None
        if D is not None:
            with torch.no_grad():
                fk_det = model(y_d, z, c)["y_final"]
            d_ok = True
            for _ in range(args.d_steps):
                opt_d.zero_grad()
                d_loss, _ = discriminator_loss(
                    D, y_r, fk_det, zc, use_hinge=True,
                    gradient_penalty=args.wgan_gp, lambda_gp=args.lambda_gp)
                if not torch.isfinite(d_loss):
                    d_ok = False
                    break
                if ema_d is not None and float(d_loss.detach()) > 10 * ema_d:
                    print(f"[M6B] GUARD step={step} d_loss={float(d_loss.detach()):.3e} "
                          f"> 10x ema={ema_d:.3e} — skip step "
                          f"(uids={uid_b[:4]} srcs={src_b[:4]})", flush=True)
                    d_ok = False
                    break
                d_loss.backward()
                torch.nn.utils.clip_grad_norm_(D.parameters(), 1.0)
                opt_d.step()
            for p in D.parameters():
                p.requires_grad_(False)
            if not d_ok:
                n_skipped += 1
                for p in D.parameters():
                    p.requires_grad_(True)
                continue
            if ema_d is None:
                ema_d = float(d_loss.detach())
            else:
                ema_d = 0.98 * ema_d + 0.02 * float(d_loss.detach())

        # ---- Generator forward + losses ----
        if args.freeze_generator:
            with torch.no_grad():
                out = model(y_d, z, c)
        else:
            out = model(y_d, z, c)

        l_time = (out["y_final"] - y_r).abs().mean()
        l_stft = stft_loss(out["y_final"], y_r)
        l_branch = sum((br - b[:, i:i + 1]).abs().mean()
                       for i, br in enumerate(out["branches"])) / 4.0
        l_band = band_separation_loss(out["branches"])
        loss = (l_time + 0.5 * l_stft + 0.5 * l_branch
                + args.bandsep_w * l_band)

        g_adv = None
        if D is not None and not args.freeze_generator:
            g_adv = -D(out["y_final"], zc).mean()

        # ---- Generator update (unless frozen) ----
        if not args.freeze_generator:
            total = loss if g_adv is None else loss + args.adv_w * g_adv
            g_ok = True
            if not torch.isfinite(total):
                g_ok = False
                print(f"[M6B] GUARD step={step} total non-finite — skip")
            elif ema_g is not None and float(total.detach()) > 10 * ema_g:
                print(f"[M6B] GUARD step={step} total={float(total.detach()):.3e} "
                      f"> 10x ema={ema_g:.3e} — skip G update "
                      f"(uids={uid_b[:4]} srcs={src_b[:4]})", flush=True)
                g_ok = False

            if g_ok:
                opt.zero_grad()
                total.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
                if ema_g is None:
                    ema_g = float(total.detach())
                else:
                    ema_g = 0.98 * ema_g + 0.02 * float(total.detach())
            else:
                n_skipped += 1

        if D is not None:
            for p in D.parameters():
                p.requires_grad_(True)

        # ---- FZ-EVAL window: freeze G, train D alone for K steps ----
        if args.fz_eval_every and D is not None and not args.freeze_generator \
                and step % args.fz_eval_every == 0:
            fz_t0 = time.time()
            fz_traj = []
            for fz_step in range(args.fz_eval_steps):
                y_d2, y_r2, z2, c2, _, _, _ = batch_sample(
                    items, args.batch, rng)
                y_d2, y_r2 = y_d2.to(DEVICE), y_r2.to(DEVICE)
                z2, c2 = z2.to(DEVICE), c2.to(DEVICE)
                zc2 = z2.mean(dim=1)
                with torch.no_grad():
                    fk2 = model(y_d2, z2, c2)["y_final"]
                opt_d.zero_grad()
                d_fz, _ = discriminator_loss(
                    D, y_r2, fk2, zc2, use_hinge=True,
                    gradient_penalty=args.wgan_gp, lambda_gp=args.lambda_gp)
                if not torch.isfinite(d_fz):
                    continue
                d_fz.backward()
                torch.nn.utils.clip_grad_norm_(D.parameters(), 1.0)
                opt_d.step()
                with torch.no_grad():
                    dlr2 = D(y_r2, zc2)
                    dlf2 = D(fk2, zc2)
                acc_r2 = float((dlr2 > 0).float().mean())
                acc_f2 = float((dlf2 < 0).float().mean())
                fz_traj.append({
                    "real": acc_r2, "fake": acc_f2,
                    "acc": (acc_r2 + acc_f2) / 2.0,
                    "d_loss": float(d_fz.detach())})
            if fz_traj:
                last = fz_traj[-1]
                first = fz_traj[0]
                entry_fz = {
                    "step": step,
                    "fz_steps": len(fz_traj),
                    "d_acc_fz": last["acc"],
                    "d_acc_fz_real": last["real"],
                    "d_acc_fz_fake": last["fake"],
                    "d_acc_fz_t0": first["acc"],
                    "trajectory": fz_traj,
                }
                log_fz.append(entry_fz)
                if tb is not None:
                    tb.add_scalar("fz_eval/d_acc_fz",
                                  last["acc"], step)
                    tb.add_scalar("fz_eval/d_acc_fz_real",
                                  last["real"], step)
                    tb.add_scalar("fz_eval/d_acc_fz_fake",
                                  last["fake"], step)
                print(
                    f"[M6B] fz-eval step={step}: "
                    f"d_acc_fz={last['acc']:.3f} "
                    f"(real={last['real']:.3f} fake={last['fake']:.3f}) "
                    f"rise {first['acc']:.3f}->{last['acc']:.3f} "
                    f"in {len(fz_traj)} steps "
                    f"({time.time()-fz_t0:.1f}s)", flush=True)

        # ---- Reporting ----
        if step % 50 == 0 or step == args.steps - 1:
            res_rms = float((y_r - y_d).pow(2).mean().sqrt())
            dy_rms = float(out["dy"].detach().pow(2).mean().sqrt())
            gan_str = ""
            acc = None
            acc_real = None
            acc_fake = None
            if D is not None:
                with torch.no_grad():
                    dlr = D(y_r, zc)
                    dlf = D(out["y_final"].detach(), zc)
                acc_real = float((dlr > 0).float().mean())
                acc_fake = float((dlf < 0).float().mean())
                acc = (acc_real + acc_fake) / 2.0
                if ema_acc is None:
                    ema_acc = acc
                else:
                    ema_acc = 0.98 * ema_acc + 0.02 * acc
                g_adv_s = (f"{float(g_adv.detach()):.4f}"
                           if g_adv is not None else "frozen")
                gan_str = (f" dloss={float(d_loss.detach()):.4f} "
                           f"g_adv={g_adv_s} "
                           f"d_acc={acc:.3f} "
                           f"(r={acc_real:.3f} f={acc_fake:.3f}) "
                           f"d_acc_ema={ema_acc:.3f}")
            print(f"[M6B {step:5d}] time={float(l_time.detach()):.5f} "
                  f"stft={float(l_stft.detach()):.4f} "
                  f"branch={float(l_branch.detach()):.5f} "
                  f"band={float(l_band.detach()):.3f} "
                  f"alpha={float(out['alpha'].detach()):.3f} "
                  f"|dy|/|res|={dy_rms / (res_rms + 1e-9):.3f}"
                  f"{gan_str}", flush=True)
            entry = {
                "step": step,
                "time": float(l_time.detach()),
                "stft": float(l_stft.detach()),
                "branch": float(l_branch.detach()),
                "band": float(l_band.detach()),
                "alpha": float(out["alpha"].detach()),
                "dy_over_res": dy_rms / (res_rms + 1e-9),
                "source_counts": dict(src_counts),
            }
            if D is not None:
                entry.update({
                    "d_loss": float(d_loss.detach()),
                    "g_adv": (None if g_adv is None
                              else float(g_adv.detach())),
                    "d_acc": acc,
                    "d_acc_real": acc_real,
                    "d_acc_fake": acc_fake,
                    "d_acc_ema": ema_acc,
                })
            log.append(entry)

            if tb is not None:
                for k, v in entry.items():
                    if isinstance(v, (int, float)):
                        tb.add_scalar(f"train/{k}", v, step)
                tb.flush()

            if D is not None and ema_acc is not None and ema_acc < 0.60 \
                    and (step % 500 < 50 or step == args.steps - 1):
                print(f"[M6B] WARN: d_acc_ema={ema_acc:.3f} < 0.60 "
                      f"at step {step} — gate M6.0-08.5 requires d_acc > 0.60",
                      flush=True)

        if args.sample_every and step > 0 and (
                step % args.sample_every == 0 and step != args.steps - 1):
            os.makedirs(sample_dir, exist_ok=True)
            for i in range(min(3, y_r.shape[0])):
                for tag, arr in (("real", y_r[i, 0]),
                                 ("dsp", y_d[i, 0]),
                                 ("gan", out["y_final"][i, 0])):
                    x = arr.detach().float().cpu().numpy()
                    x = x / (np.abs(x).max() + 1e-9) * 0.9
                    wavfile.write(
                        os.path.join(sample_dir, f"step{step:06d}_s{i}_{tag}.wav"),
                        SR, (x * 32767).astype(np.int16))
            print(f"[M6B] samples -> {sample_dir}/step{step:06d}_s0..2_*.wav",
                  flush=True)

        if args.ckpt_every and step > 0 and (
                step % args.ckpt_every == 0 and step != args.steps - 1):
            ici = os.path.join(BASE, "checkpoints",
                               f"{args.out_prefix}_step{step:06d}.pth")
            torch.save({
                "model": {k: v.cpu() for k, v in model.state_dict().items()},
                "step": step,
                "args": vars(args),
                "bands": BANDS,
                "branch_names": BRANCH_NAMES,
                "m5_ckpt": "checkpoints/bio_latent_final.pth",
                "sources": list(src_counts.keys()),
                "n_pairs": len(items),
            }, ici)
            print(f"[M6B] saved intermediate {ici}", flush=True)

    print(f"[M6B] Guard-skips: {n_skipped} / {args.steps} steps", flush=True)

    ckpt = os.path.join(BASE, "checkpoints", f"{args.out_prefix}_final.pth")
    torch.save({
        "model": {k: v.cpu() for k, v in model.state_dict().items()},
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
    if log_fz:
        with open(os.path.join(BASE, f"{args.out_prefix}_fz_log.json"),
                  "w", encoding="utf-8") as f:
            json.dump(log_fz, f, indent=1)
        print(f"[M6B] saved {len(log_fz)} fz-eval windows "
              f"-> {args.out_prefix}_fz_log.json")
    if tb is not None:
        tb.close()
    print(f"[M6B] saved {ckpt}")
    print(f"[M6B] Total time: {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
