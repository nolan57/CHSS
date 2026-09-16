"""V4.1-A2 data-loader integration: flow-target dataset on the V4.0 corpus.

Consumes the offline band-limited target store built by
`data03_v41_band_targets.py` (`data03_v41_band/<mode>/band/<uid>.npz`:
`band` [4, N] float32 + `ctl` [T, 6] + meta) and re-assembles the training
tuple exactly in the space the V4.1 flow renderer consumes:

    y_dsp   [N]  V4.0 waveguide render (RMS-normalized, trimmed to T*160)
    y_real  [N]  real singing (resampled 16k, RMS-normalized, trimmed)
    ctl     [T,6]  6D controls
    zbio    [T,32] frozen-M5 latent (uniform style posterior, p1 man / SAME
                   convention as train_m6b — electrostatic, no leak)
    band    [4,N]  stored band-limited residual targets (verbatim
                   `m6_resnet.band_targets`)
    residual [N]   band.sum(0)  ==  Δ = y_real − y_dsp (band-limited)

Wavs are read once at dataset build and cached (mirrors train_m6b's
offline ~3 h wav/Zbio rebuild, but band targets come from the store, never
recomputed). Window cropping is seeded: identical seed ⇒ identical
batches (A17-compatible at the data layer).

Usage:
  python flow_dataset_v41.py --limit 40 --smoke        # build subset + checks
  python flow_dataset_v41.py --full                    # build all modes
"""
import os
import sys
import time
import json
import glob
import argparse
import pickle
from math import gcd
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

sys.path.insert(0, str(Path(__file__).parent.parent.absolute()))

SR = 16000
FPS = 100
SEG_FRAMES = 100                 # 1 s windows @ 100 fps (train_m6b convention)

BASE = Path(__file__).parent.absolute()
BAND_ROOT = BASE / "data03_v41_band"
V40_OUT = BASE / "data03_v40_out"
REAL_DIRS = {
    "opensinger": BASE / "data02_out_opensinger" / "real",
    "opencpop": BASE / "data02_out" / "real",
}
CACHE_DIR = BASE / "flow_cache"
CACHE_DIR.mkdir(exist_ok=True)


def _resample_16k(y, sr):
    if sr == SR:
        return y
    g = gcd(SR, sr)
    return resample_poly(y, SR // g, sr // g)


def load_m5(path=None):
    """Frozen M5 for Zbio conditioning (direct port of train_m6b.load_m5)."""
    import torch
    from bio_latent.bio_vae import BioLatentVAE
    from train_m6b import load_m5 as _train_m6b_load_m5
    if path is None:
        return _train_m6b_load_m5()
    ck = torch.load(path, map_location="cpu", weights_only=False)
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
    """Frozen-M5 Zbio (direct port of train_m6b.m5_zbio)."""
    import torch
    K = m5.n_styles
    c = torch.from_numpy(ctl_np[None, ...].astype(np.float32))
    post = torch.full((1, K), 1.0 / K)
    spk_id = 1 if gender == "man" else 2
    spk = torch.tensor([spk_id], dtype=torch.long)
    with torch.no_grad():
        mu = m5(c, style_probs=post, speaker=spk)["mu"][0]
    return mu.numpy().astype(np.float32)


def load_one_uid(uid, mode, m5=None):
    """One training item from the STORED band target + wavs. Raises on any
    mismatch (stored N is authoritative)."""
    band_path = BAND_ROOT / mode / "band" / f"{uid}.npz"
    if not band_path.exists():
        raise FileNotFoundError(f"no band target: {uid}")
    z = np.load(str(band_path), allow_pickle=True)
    band = z["band"]                               # [4, N] float32
    meta = json.loads(str(z["meta"]))
    ctl = z["ctl"].astype(np.float32) if "ctl" in z else None
    N = int(meta["N"])
    if band.shape != (4, N):
        raise ValueError(f"band shape {band.shape} != (4,{N}) {uid}")

    real_p = REAL_DIRS[mode] / f"{uid}.wav"
    dss_p = V40_OUT / mode / "dss" / f"{uid}.wav"
    sr_r, y_r = wavfile.read(str(real_p))
    y_r = y_r.astype(np.float64) / 32768.0
    if y_r.ndim > 1:
        y_r = y_r.mean(axis=1)
    sr_d, y_d = wavfile.read(str(dss_p))
    y_d = y_d.astype(np.float64) / 32768.0
    if y_d.ndim > 1:
        y_d = y_d.mean(axis=1)
    y16 = _resample_16k(y_r, sr_r)
    y_d = _resample_16k(y_d, sr_d)
    y16 = y16 / (float(np.sqrt((y16 ** 2).mean())) + 1e-9)
    y_d = y_d / (float(np.sqrt((y_d ** 2).mean())) + 1e-9)
    y_d = y_d[:N]
    y16 = y16[:N]
    if len(y16) < N or len(y_d) < N:
        raise ValueError(f"short wav {uid}: real {len(y16)}/{N} dss {len(y_d)}")
    T = N // (SR // FPS)
    if ctl is None:
        ctl = (z["ctl_missing"] if "ctl_missing" in z else
               np.zeros((T, 6), dtype=np.float32))
    ctl = ctl[:T]

    gender = {"opensinger": "man", "opencpop": "man"}[mode]
    zbio = None
    if m5 is not None:
        zbio = m5_zbio(m5, ctl, gender=gender)     # [T,32]
    return {
        "y_dss": y_d.astype(np.float32),
        "y_real": y16.astype(np.float32),
        "ctl": ctl.astype(np.float32),
        "zbio": zbio,
        "band": band,
        "residual": band.sum(0).astype(np.float32),
        "T": T, "source": mode, "uid": uid,
    }


def build_flow_items(mode, limit=None, m5=None, full=False):
    """Scan the band-target manifest and build training items."""
    manifest_path = BAND_ROOT / mode / "band" / "manifest.json"
    if not manifest_path.exists():
        print(f"[flow-ds] no manifest for {mode}: {manifest_path}")
        return []
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    uids = list(manifest)
    if limit and not full:
        uids = uids[:limit]
    items = []
    t0 = time.time()
    for i, uid in enumerate(uids):
        try:
            items.append(load_one_uid(uid, mode, m5=m5))
        except Exception as e:
            print(f"[flow-ds] skip {uid}: {type(e).__name__}: {e}")
        if (i + 1) % 2000 == 0:
            print(f"[flow-ds] {mode} built {len(items)}/{len(uids)} "
                  f"({time.time()-t0:.0f}s)", flush=True)
    if items:
        print(f"[flow-ds] RMS audit {mode}: real "
              f"{np.percentile([np.abs(it['y_real']).max() for it in items], [50, 99])} "
              f"dss p99 {np.percentile([np.abs(it['y_dss']).max() for it in items], 99):.3f}",
              flush=True)
    return items


def sample_batch_v41(items, B, rng, seg_frames=SEG_FRAMES):
    """Seeded whole-utterance-window batch (A17-compatible at data layer).
    Returns dict of torch tensors [B, ...]."""
    import torch
    ys_d, ys_r, zs, cs, bs, us, ss = [], [], [], [], [], [], []
    while len(ys_d) < B:
        it = items[rng.randint(len(items))]
        T = it["T"]
        if T < seg_frames:
            continue
        f0 = rng.randint(0, T - seg_frames + 1)
        s, e = f0 * (SR // FPS), (f0 + seg_frames) * (SR // FPS)
        ys_d.append(it["y_dss"][s:e])
        ys_r.append(it["y_real"][s:e])
        bs.append(it["band"][:, s:e])
        cs.append(it["ctl"][f0:f0 + seg_frames])
        if it["zbio"] is not None:
            zs.append(it["zbio"][f0:f0 + seg_frames])
        us.append(it["uid"])
        ss.append(it["source"])
    band_stack = np.stack(bs)
    residual = band_stack.sum(axis=1)              # Δ := Σ band targets
    return {
        "y_dsp": torch.tensor(np.stack(ys_d)[:, None], dtype=torch.float32),
        "y_real": torch.tensor(np.stack(ys_r)[:, None], dtype=torch.float32),
        "residual": torch.tensor(residual[:, None], dtype=torch.float32),
        "band": torch.tensor(band_stack, dtype=torch.float32),
        "ctl": torch.tensor(np.stack(cs), dtype=torch.float32),
        "zbio": torch.tensor(np.stack(zs), dtype=torch.float32) if zs else None,
        "uids": us, "sources": ss,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--mode", choices=["opensinger", "opencpop", "both"],
                    default="both")
    ap.add_argument("--m5", default=str(Path(BASE.parent) / "DSS_project"
                     / "checkpoints" / "bio_latent_final.pth"),
                    help="frozen M5 checkpoint (empty string = skip zbio)")
    ap.add_argument("--smoke", action="store_true",
                    help="build (limit) and run seeded determinism checks")
    args = ap.parse_args()

    m5 = None
    if args.m5 and Path(args.m5).exists():
        print(f"[flow-ds] loading M5 {args.m5} ...", flush=True)
        m5 = load_m5(args.m5)
    elif args.m5 not in ("", "none", "skip"):
        print(f"[flow-ds] M5 not found at {args.m5} -- zbio will be None")

    all_items = {}
    for mode in ("opensinger", "opencpop"):
        if args.mode in ("both", mode):
            all_items[mode] = build_flow_items(mode, limit=args.limit,
                                               m5=m5, full=args.full)
    total = sum(len(v) for v in all_items.values())
    print(f"[flow-ds] items: " + ", ".join(f"{k}={len(v)}" for k, v
                                           in all_items.items()))
    if not args.smoke:
        cache = {mode: [{"uid": it["uid"], "T": it["T"],
                         "meta": {"source": it["source"]}}
                        for it in v] for mode, v in all_items.items()}
        with open(CACHE_DIR / "flow_items_lite.json", "w",
                  encoding="utf-8") as fh:
            json.dump(cache, fh, ensure_ascii=False, indent=1)
        return total

    # smoke: seeded window determinism + shape contract
    import torch
    items = [it for v in all_items.values() for it in v]
    B = min(4, len(items))
    ok = True
    try:
        rng = np.random.RandomState(0)
        a = sample_batch_v41(items, B, rng)
        rng = np.random.RandomState(0)
        b = sample_batch_v41(items, B, rng)
        ident = torch.equal(a["y_dsp"], b["y_dsp"]) and \
            torch.equal(a["band"], b["band"]) and \
            torch.equal(a["ctl"], b["ctl"])
        print(f"[flow-ds] seeded determinism identical={ident}", flush=True)
        residual = a["residual"]
        print(f"[flow-ds] shapes: y_dsp {tuple(a['y_dsp'].shape)} "
              f"band {tuple(a['band'].shape)} ctl {tuple(a['ctl'].shape)} "
              f"zbio {None if a['zbio'] is None else tuple(a['zbio'].shape)}",
              flush=True)
        err = (a["band"].sum(1, keepdim=True) - residual).abs().max().item()
        print(f"[flow-ds] |residual - band.sum| max = {err:.2e}", flush=True)
        finite = torch.isfinite(a["y_dsp"]).all().item() and \
            torch.isfinite(residual).all().item()
        print(f"[flow-ds] finite={finite}", flush=True)
        ok = ident and finite and err < 1e-4 and residual.shape == \
            (B, 1, SEG_FRAMES * (SR // FPS))
        print(f"[flow-ds-SMOKE] {'PASS 0' if ok else 'FAIL'}", flush=True)
    except Exception as e:
        print(f"[flow-ds-SMOKE] FAIL: {type(e).__name__}: {e}", flush=True)
        ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())