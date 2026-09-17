"""data03_b1_geometry_labels: V4.2-B1 FDTD-validated geometry proxy labels.

Turns the A2 proxy corpus into a curated, checksummed annotation set for
Z_resonance supervision/eval:

  * candidate frames  = held-out val sequences of the A2 proxy corpus
                        (``make_proxy_corpus`` seed 7, 400 train / 24 val);
  * per-frame label   = 19-node coarse CSA of the REFERENCE tract (the proxy
                        ground truth), in cm^2, plus its acoustic spectrum
                        (``feats96`` unit-L2) and respiration (u, p);
  * validation        = independent V4.0-C4 FDTD-Webster render of the label
                        geometry: finite envelope, positive in-window areas
                        (A16-B), and a detectable first formant in
                        [F1_MIN, F1_MAX] Hz (non-degenerate acoustic response);
  * metadata          = the A2 inverted geometry (A16-B flag + chain-domain
                        inversion LSD + geometry MAE) recorded alongside, so the
                        set doubles as an inversion-quality eval asset.

Evidence class PROXY (ladder L1, G1 only) -- NEVER ground truth. Real-anatomy
contracts (0.23 cm^2 / 1.5 dB) are deferred to real-data staging.

Usage:
  python data_pipeline/data03_b1_geometry_labels.py \
      --ccache tmp_a4_corpus.npz --enscache tmp_a4_ens.pt \
      --out data_pipeline/data03_b1_geo_labels/geo_proxy_labels_v1.npz \
      --manifest data_pipeline/data03_b1_geo_labels/manifest_v1.json
"""
import argparse
import hashlib
import json
import os
import sys
import time

import numpy as np
import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from dss_kan import GeometryAdapter                           # noqa: E402
from verify_kan_a4 import (                                   # noqa: E402
    A2_LSD_REF, C5_BAND, C5_LSD_LIMIT, CHAIN_FREQS, RENDER_FLOOR,
    _build_corpus, _chain_env, _fit_ensemble, a16b_screen, band_lsd_c5)
from train_kan_a2 import _zstats                              # noqa: E402
from verify_v40_c4_fdtd_webster import solve_vowel           # noqa: E402

F1_MIN, F1_MAX = 120.0, 1600.0        # non-degenerate first-formant window (Hz)
FDTD_CHAIN_LSD_LIMIT = 5.0            # solver-consistency bound (A4-0.1b)
GEO_WINDOW_M2 = (5e-6, 2e-3)          # A16-B physiological area window
EVIDENCE = ("PROXY geometry annotation (ladder L1, G1 supporting); consume "
            "with valid/A16-B flags; NEVER ground truth")


def sha256_16(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:16]


def render_frame(a44):
    """FDTD render one 44-seg area profile -> (env, freqs, finite, f1, clipped)."""
    raw = np.asarray(a44, dtype=np.float64)
    a = np.clip(raw, RENDER_FLOOR, None)
    pks, env, frq, _ = solve_vowel(a)
    finite = bool(np.all(np.isfinite(env)))
    f1 = float(pks[0][0]) if len(pks) else float("nan")
    return env, frq, finite, f1, bool(np.any(raw < RENDER_FLOOR))


def invert_geometry(ens, mz, sz, spec):
    """A2 operator: unit-L2 spectrum -> inverted 19-node CSA (m^2)."""
    X = ((torch.as_tensor(spec, dtype=torch.float32) - mz) / sz
         ).clip(-3, 3).reshape(1, -1)
    a19 = ens.area(X).detach().numpy().reshape(19)
    a44 = GeometryAdapter().up(
        torch.tensor(a19, dtype=torch.float32).reshape(1, -1)
    ).detach().numpy().reshape(44)
    return a19, a44


def build(args):
    t_start = time.time()
    corpus = _build_corpus(args.nseq, args.nval, args.ccache)
    T = int(corpus["T"])
    val_start = int(corpus["val"].start)
    n_utt = min(args.nutts, corpus["val"].stop - corpus["val"].start)

    mz_np, sz_np = _zstats(corpus)
    mz = torch.as_tensor(mz_np, dtype=torch.float32)
    sz = torch.as_tensor(sz_np, dtype=torch.float32)

    seeds = list(range(args.seed, args.seed + args.seeds))
    ens, _ = _fit_ensemble(corpus, seeds, args.ssteps, args.enscache)

    utts = list(range(val_start, val_start + n_utt))
    n_cand = n_utt * T
    print(f"[B1] candidates: {n_utt} utterances x {T} frames = {n_cand} "
          f"(val split, seed {corpus['seed']}); FDTD render each ...",
          flush=True)

    rec = {k: [] for k in (
        "feats96", "area19_cm2_ref", "area19_cm2_inv",
        "area44_cm2_ref", "area44_cm2_inv", "u", "p",
        "a16b_ref", "a16b_inv", "fdtd_finite", "fdtd_f1_hz",
        "fdtd_lsd_c5_db", "inv_geo_mae_cm2", "inv_chain_lsd_c5_db",
        "utt_id", "utt_name", "frame_idx", "split", "valid")}
    n_valid = 0
    for s in utts:
        u_arr = corpus["u"][s]
        p_arr = corpus["p"][s]
        for t in range(T):
            ref44 = corpus["area44"][s, t]
            ref19 = corpus["area19"][s, t]
            a16b_r = bool(a16b_screen(ref44.reshape(1, -1))[0])
            env, frq, finite, f1_hz, _ = render_frame(ref44)
            cenv = _chain_env(ref44)
            lsd = (band_lsd_c5(env, frq, cenv, CHAIN_FREQS)
                   if finite else float("inf"))
            ok_f1 = bool(np.isfinite(f1_hz) and F1_MIN <= f1_hz <= F1_MAX)
            valid = bool(a16b_r and finite and ok_f1
                         and lsd <= FDTD_CHAIN_LSD_LIMIT)

            spec = corpus["feats96"][s, t]
            inv19, inv44 = invert_geometry(ens, mz, sz, spec)
            a16b_i = bool(a16b_screen(inv44.reshape(1, -1))[0])
            inv_cenv = _chain_env(inv44)
            inv_lsd = band_lsd_c5(inv_cenv, CHAIN_FREQS, cenv, CHAIN_FREQS)
            inv_mae = float(np.abs(inv19 - ref19).mean() * 1e4)

            rec["feats96"].append(spec.astype(np.float64))
            rec["area19_cm2_ref"].append(ref19.astype(np.float64) * 1e4)
            rec["area19_cm2_inv"].append(inv19.astype(np.float64) * 1e4)
            rec["area44_cm2_ref"].append(ref44.astype(np.float64) * 1e4)
            rec["area44_cm2_inv"].append(inv44.astype(np.float64) * 1e4)
            rec["u"].append(float(u_arr[t]))
            rec["p"].append(float(p_arr[t]))
            rec["a16b_ref"].append(a16b_r)
            rec["a16b_inv"].append(a16b_i)
            rec["fdtd_finite"].append(finite)
            rec["fdtd_f1_hz"].append(f1_hz)
            rec["fdtd_lsd_c5_db"].append(lsd)
            rec["inv_geo_mae_cm2"].append(inv_mae)
            rec["inv_chain_lsd_c5_db"].append(inv_lsd)
            rec["utt_id"].append(int(s))
            rec["utt_name"].append(f"a2proxy_seed{corpus['seed']}_s{s:04d}")
            rec["frame_idx"].append(int(t))
            rec["split"].append("val")
            rec["valid"].append(valid)
            n_valid += int(valid)
        print(f"[B1]   {rec['utt_name'][-1]}: "
              f"{sum(rec['valid'][-T:])}/{T} valid "
              f"({time.time()-t_start:.0f}s elapsed)", flush=True)

    arrays = {
        "feats96": np.asarray(rec["feats96"], dtype=np.float64),
        "area19_cm2_ref": np.asarray(rec["area19_cm2_ref"], dtype=np.float64),
        "area19_cm2_inv": np.asarray(rec["area19_cm2_inv"], dtype=np.float64),
        "area44_cm2_ref": np.asarray(rec["area44_cm2_ref"], dtype=np.float64),
        "area44_cm2_inv": np.asarray(rec["area44_cm2_inv"], dtype=np.float64),
        "u": np.asarray(rec["u"], dtype=np.float64),
        "p": np.asarray(rec["p"], dtype=np.float64),
        "a16b_ref": np.asarray(rec["a16b_ref"], dtype=bool),
        "a16b_inv": np.asarray(rec["a16b_inv"], dtype=bool),
        "fdtd_finite": np.asarray(rec["fdtd_finite"], dtype=bool),
        "fdtd_f1_hz": np.asarray(rec["fdtd_f1_hz"], dtype=np.float64),
        "fdtd_lsd_c5_db": np.asarray(rec["fdtd_lsd_c5_db"], dtype=np.float64),
        "inv_geo_mae_cm2": np.asarray(rec["inv_geo_mae_cm2"], dtype=np.float64),
        "inv_chain_lsd_c5_db": np.asarray(rec["inv_chain_lsd_c5_db"],
                                          dtype=np.float64),
        "utt_id": np.asarray(rec["utt_id"], dtype=np.int64),
        "utt_name": np.asarray(rec["utt_name"], dtype=object),
        "frame_idx": np.asarray(rec["frame_idx"], dtype=np.int64),
        "split": np.asarray(rec["split"], dtype=object),
        "valid": np.asarray(rec["valid"], dtype=bool),
        "seed": np.asarray(corpus["seed"], dtype=np.int64),
        "T": np.asarray(T, dtype=np.int64),
        "n_utt": np.asarray(n_utt, dtype=np.int64),
        "n_candidates": np.asarray(n_cand, dtype=np.int64),
        "n_validated": np.asarray(n_valid, dtype=np.int64),
        "units_area": np.asarray("cm^2", dtype=object),
        "c5_band_hz": np.asarray(C5_BAND, dtype=np.float64),
        "evidence": np.asarray(EVIDENCE, dtype=object),
    }

    odir = os.path.dirname(os.path.abspath(args.out))
    if odir:
        os.makedirs(odir, exist_ok=True)
    np.savez_compressed(args.out, **arrays)
    sha = sha256_16(args.out)

    inv_geo = arrays["inv_geo_mae_cm2"]
    inv_lsd = arrays["inv_chain_lsd_c5_db"]
    vm = arrays["valid"]
    per_utt = []
    for s in utts:
        m = arrays["utt_id"] == s
        per_utt.append({
            "utt_id": int(s),
            "utt_name": f"a2proxy_seed{corpus['seed']}_s{s:04d}",
            "n_frames": int(m.sum()), "n_valid": int(vm[m].sum()),
        })
    manifest = {
        "id": "V4.2-B1", "date": time.strftime("%Y-%m-%d"),
        "artifact": os.path.basename(args.out), "sha256_16": sha,
        "source": ("A2 proxy corpus (make_proxy_corpus seed 7, 400 train / "
                   "24 val); label = REFERENCE 19-node CSA; held-out val split"),
        "n_candidates": int(n_cand), "n_validated": int(n_valid),
        "validated_fraction": round(float(vm.mean()), 4),
        "validity_rule": ("A16-B screen AND FDTD envelope finite AND first "
                          f"formant in [{F1_MIN:.0f},{F1_MAX:.0f}] Hz AND "
                          f"FDTD-vs-chain LSD <= {FDTD_CHAIN_LSD_LIMIT} dB"),
        "units": {"area": "cm^2", "u": "m/s", "p": "kPa"},
        "a16b_window_m2": list(GEO_WINDOW_M2),
        "c5_band_hz": list(C5_BAND),
        "c5_lsd_limit_db": C5_LSD_LIMIT,
        "a2_lsd_ref_db": A2_LSD_REF,
        "inversion_metadata": {
            "geo_mae_cm2_mean": round(float(inv_geo.mean()), 4),
            "geo_mae_cm2_median": round(float(np.median(inv_geo)), 4),
            "chain_lsd_c5_db_mean": round(float(inv_lsd.mean()), 4),
            "a16b_inv_fraction": round(float(arrays["a16b_inv"].mean()), 4),
        },
        "fdtd_render": {"finite_fraction":
                        round(float(arrays["fdtd_finite"].mean()), 4),
                        "f1_min_hz": round(float(np.nanmin(arrays["fdtd_f1_hz"])), 1),
                        "f1_max_hz": round(float(np.nanmax(arrays["fdtd_f1_hz"])), 1)},
        "per_utterance": per_utt,
        "seeds": seeds, "ssteps": args.ssteps,
        "evidence": EVIDENCE,
        "reproduce": ("python data_pipeline/data03_b1_geometry_labels.py "
                      f"--ccache {args.ccache or '<rebuild>'} "
                      f"--enscache {args.enscache or '<rebuild>'} "
                      f"--nutts {args.nutts} --seed {args.seed}"),
    }
    with open(args.manifest, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1, ensure_ascii=False)

    print(f"[B1] {n_valid}/{n_cand} validated ({vm.mean()*100:.1f}%) "
          f"in {time.time()-t_start:.0f}s", flush=True)
    print(f"[B1] artifact {args.out} sha256_16={sha}", flush=True)
    print(f"[B1] manifest {args.manifest}", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nseq", type=int, default=400)
    ap.add_argument("--nval", type=int, default=24)
    ap.add_argument("--nutts", type=int, default=20,
                    help="held-out val utterances to annotate (default 20)")
    ap.add_argument("--ssteps", type=int, default=2000)
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--ccache", type=str, default="tmp_a4_corpus.npz")
    ap.add_argument("--enscache", type=str, default="tmp_a4_ens.pt")
    ap.add_argument("--out", type=str,
                    default="data_pipeline/data03_b1_geo_labels/"
                            "geo_proxy_labels_v1.npz")
    ap.add_argument("--manifest", type=str,
                    default="data_pipeline/data03_b1_geo_labels/"
                            "manifest_v1.json")
    return build(ap.parse_args())


if __name__ == "__main__":
    sys.exit(main())
