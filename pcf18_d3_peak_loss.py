# -*- coding: utf-8 -*-
"""pcf18_d3_peak_loss: D3 research — peak-aware vs soft-centroid formant loss.

Single-factor vs A2 / Branch-A family (R2Head + geo-lib targets + band-L1):
  ONLY the formant-loss geometry changes:
    arm centroid = relative-log soft centroid (FORM_TAU=0.25)  [A2 family]
    arm peak     = sharp soft-peak (low tau) toward geo-lib F1/F2

Acceptance = independent env_formants on NSF audio (NOT training estimator).
If BOTH arms fail independent identity → problem is beyond loss definition.

Frozen: geo-lib, renderer arch (R2Head), data, seed, budget, α=0 render,
P1.3 / A5 instruments. Geometry / identity targets unchanged.

Run:  python -X utf8 pcf18_d3_peak_loss.py [--smoke] [--epochs 30]
Writes pcf18_d3_out.json + pcf18_{arm}_renderer.pt
"""
import argparse
import json
import os
import sys

import numpy as np
import torch
import librosa

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf3_pilot_train import (
    R2Head, load_pairs, load_geo_cm2, batch_from, holdout_l1,
    canonical_probe, VOWS, PILOT, C0_HOLDOUT_L1, ABORT_DELTA,
    f0_chan, vid_to_1hot, N_V, BATCH)
from dA9_r2v3_train import SEED, SEG
from dA9_render_hybrid import NSF_DIR
from pcf4_a2_zwv1_indep import env_formants
from pcf7d_p13_ig3_instrument import F1_WIN

OUT = os.path.join(BASE, "pcf18_d3_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
F2_WIN = (1100.0, 2000.0)
LAMBDA_MEL = 1.0
LAMBDA_FORM = 10.0   # A2 λ=10 (fidelity-safe)
TAU_CENTROID = 0.25  # A2 soft-centroid
TAU_PEAK = 0.05      # sharp peak (D3)
MIN_NUCLEUS = 4
DOMINANT_FRAC = 0.5


def load_formants():
    lib = np.load(GEO_LIB, allow_pickle=True)["formants_meas"].item()
    return [np.asarray(lib[v], dtype=np.float32) for v in VOWS]


def dominant_vowel(vid_seg):
    m = (vid_seg >= 0) & (vid_seg < 5)
    if m.sum() < MIN_NUCLEUS:
        return None
    vals, cnts = np.unique(vid_seg[m], return_counts=True)
    vi = int(vals[np.argmax(cnts)])
    if cnts.max() < DOMINANT_FRAC * int(m.sum()):
        return None
    return vi


def soft_centroid(env, freqs, lo, hi, tau):
    mask = (freqs >= lo) & (freqs <= hi)
    if int(mask.sum()) < 3:
        return None
    e = env[mask]
    w = torch.softmax(e / tau, dim=-1)
    return (w * freqs[mask]).sum()


def formant_loss(pred, vid_seg, formants, freqs, mode, tau):
    """Relative-log pull of F1/F2 estimates to geo-lib targets.

    mode='centroid' → soft centroid (A2)
    mode='peak'     → sharp soft-argmax (D3 peak-aware)
    """
    vi = dominant_vowel(vid_seg)
    if vi is None:
        return pred.new_zeros(())
    m = (vid_seg == vi)
    env = pred[:, m].mean(dim=1)
    t1, t2 = float(formants[vi][0]), float(formants[vi][1])
    c1 = soft_centroid(env, freqs, F1_WIN[0], F1_WIN[1], tau)
    c2 = soft_centroid(env, freqs, F2_WIN[0], F2_WIN[1], tau)
    if c1 is None or c2 is None:
        return pred.new_zeros(())
    return (torch.abs(torch.log(c1 + 1e-6) - np.log(t1)) +
            torch.abs(torch.log(c2 + 1e-6) - np.log(t2)))


def train_arm(mode, pairs, rbuf, bbuf, dev, epochs, max_batches, formants,
              freqs):
    model = R2Head().to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    opt = torch.optim.Adam(model.parameters(), lr=2e-4)
    mels_hz = torch.as_tensor(
        librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0))
    band_w = torch.where((mels_hz >= 250.0) & (mels_hz <= 3200.0),
                         torch.tensor(3.0), torch.tensor(1.0)).to(dev)
    n_ho = 12
    train = pairs[:-n_ho]
    tau = TAU_CENTROID if mode == "centroid" else TAU_PEAK
    hist = []
    for ep in range(epochs):
        perm = np.random.permutation(len(train))
        tot_mel = tot_form = 0.0
        n = n_batch = 0
        for k in range(0, len(perm), BATCH):
            if n_batch >= max_batches:
                break
            idxs = perm[k:k + BATCH]
            X, Yd, Z, Vt = batch_from(train, idxs, rbuf, bbuf, dev, True)
            pred = model(X, Z, Vt)
            w = band_w.to(dev)[:, None]
            loss_mel = (torch.abs(pred - Yd) * w).mean()
            lf = pred.new_zeros(())
            n_f = 0
            for bi, j in enumerate(idxs):
                vi = dominant_vowel(train[j][5])
                if vi is None:
                    continue
                # per-sample formant loss on batch slice (dominant of full clip)
                # approximate with batch item mean env
                env = pred[bi].mean(dim=1)
                t1, t2 = float(formants[vi][0]), float(formants[vi][1])
                c1 = soft_centroid(env, freqs, F1_WIN[0], F1_WIN[1], tau)
                c2 = soft_centroid(env, freqs, F2_WIN[0], F2_WIN[1], tau)
                if c1 is None or c2 is None:
                    continue
                lf = lf + (torch.abs(torch.log(c1 + 1e-6) - np.log(t1)) +
                           torch.abs(torch.log(c2 + 1e-6) - np.log(t2)))
                n_f += 1
            loss_form = lf / max(n_f, 1)
            loss = LAMBDA_MEL * loss_mel + LAMBDA_FORM * loss_form
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot_mel += float(loss_mel.detach()) * len(X)
            tot_form += float(loss_form.detach()) * max(n_f, 1)
            n += len(X)
            n_batch += 1
        hist.append({"mel": round(tot_mel / max(n, 1), 4),
                     "form": round(tot_form / max(n, 1), 4)})
        if (ep + 1) % 5 == 0 or ep == 0 or ep == epochs - 1:
            print(f"[d3:{mode}] ep {ep+1}/{epochs} {hist[-1]}", flush=True)
    model.eval()
    return model, n_par, hist


@torch.no_grad()
def independent_identity(model, geo, fm_lib, f0=120.0, T=60):
    """NSF + env_formants on canonical a/i/u (A5 production instrument)."""
    from dA9_r2v3_train import render_mel128, f0_chan as fc
    from tract.waveguide import TractWaveguide
    from tract.source_interface import lf_flow, lf_to_lattice, ENGINE_RATE
    a44_lib = np.load(GEO_LIB, allow_pickle=True)["a44"].item()
    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop = 44100 / cfg["hop_size"]
    forms = {}
    for v in PILOT:
        vi = VOWS.index(v)
        # physical mel
        wg = TractWaveguide()
        a44 = np.clip(a44_lib[v].astype(np.float32), 0.3e-4, None)
        a44t = np.tile(a44[None, :], (T, 1))
        n16f = int(round(0.01 * ENGINE_RATE))
        u_g, _ = lf_flow(float(f0), 0.5, 0.4, 0.5, 0.5, 0.3, T * 160,
                         noise_bias=-6.0)
        u = u_g.detach().numpy().ravel()
        rows = np.stack([u[t * n16f:(t + 1) * n16f] for t in range(T)])
        u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
        p = wg(torch.from_numpy(a44t).float(), u_lat)
        p16 = torch.nn.functional.interpolate(
            p.unsqueeze(1), size=n16f, mode="linear",
            align_corners=False).squeeze(1).detach().numpy()
        y16 = np.concatenate(p16)[:T * n16f]
        y16 = (y16 / max(1e-9, np.abs(y16).max()) * 0.8).astype(np.float32)
        mp = render_mel128(y16)
        # neural mel
        a44g = (a44_lib[v] * 1e4)[None, :].repeat(T, 0)
        f_s = fc(np.full(100, f0), T)[0, :T]
        X = np.concatenate([a44g.T, f_s[None, :]], 0)[None]
        Z = torch.zeros(1, T, 32)
        Vt = torch.from_numpy(
            vid_to_1hot(np.full(T, vi, np.int64), T)[None]).float()
        mn = model(torch.from_numpy(X).float(), Z, Vt).numpy()[0]
        Th = min(mp.shape[1], mn.shape[1])
        mel = mp[:, :Th]  # α=0: physical identity path + model unused?
        # Use α=0 physical for identity carrier; also record model-out
        # For D3 we train the model — evaluate MODEL realization at α=1
        # (neural-primary) to test whether peak loss puts formants in output.
        mel_n = mn[:, :Th]
        Tm = mel_n.shape[1]
        tt = np.arange(Tm) / hop
        fv = np.interp(tt, np.arange(100) / 100.0, np.full(100, f0))
        fv = np.where(fv > 0, fv, 0.0)
        audio = gen(torch.from_numpy(mel_n[None]).float(),
                    torch.from_numpy(fv[None]).float())
        a = audio.squeeze().numpy()
        a = a / max(1e-9, np.abs(a).max()) * 0.8
        forms[v] = env_formants(a)
        print(f"  indep {v} { [round(x) for x in forms[v]] } "
              f"lib {fm_lib[v][:2]}", flush=True)
    f1 = {v: forms[v][0] for v in PILOT if forms[v]}
    d1 = f1.get("a", 0) > f1.get("i", 0) and f1.get("a", 0) > f1.get("u", 0)
    return {"formants": {v: [round(x) for x in forms[v]] for v in PILOT},
            "F1_a_max": bool(d1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--epochs", type=int, default=30)
    args = ap.parse_args()
    smoke = args.smoke

    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = torch.device("cpu")
    geo = load_geo_cm2()
    formants = load_formants()
    fm_lib = {v: formants[VOWS.index(v)] for v in PILOT}
    pairs = load_pairs(geo)
    from pcf3_pilot_train import render_mel128, real_mel128
    rbuf, bbuf = {}, {}
    for clip, y16, f0, a44, zz, vid in pairs:
        rbuf[clip] = render_mel128(y16)
        bbuf[clip] = real_mel128(clip)
    freqs = torch.as_tensor(
        librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0))

    epochs = 1 if smoke else args.epochs
    max_batches = 2 if smoke else 10 ** 9
    results = {}
    for mode in ["centroid", "peak"]:
        print(f"=== arm {mode} ===", flush=True)
        torch.manual_seed(SEED)
        np.random.seed(SEED)
        model, n_par, hist = train_arm(
            mode, pairs, rbuf, bbuf, dev, epochs, max_batches,
            formants, freqs)
        med, med_in = holdout_l1(model, True, pairs[-12:], rbuf, bbuf, dev)
        abort = bool(med > C0_HOLDOUT_L1 + ABORT_DELTA)
        # IG-1 training-instrument probe
        from pcf3_pilot_train import canonical_probe as cp
        m1 = cp(model, True, geo, f0=120.0, dev=dev)
        # independent A5
        indep = independent_identity(model, geo, fm_lib, f0=120.0)
        results[mode] = {
            "params_M": round(n_par / 1e6, 3),
            "train_hist_tail": hist[-3:],
            "M2_holdout": round(med, 4),
            "M2_abort": abort,
            "M1_peak_picker": m1,
            "A5_independent": indep,
            "verdict": {
                "fidelity": "PASS" if not abort else "ABORT",
                "independent_F1": ("PASS" if indep["F1_a_max"] else "FAIL"),
            },
        }
        torch.save({"state": model.state_dict(), "arm": mode},
                   os.path.join(BASE, f"pcf18_{mode}_renderer.pt"))
        print(f"[d3:{mode}] holdout {med:.4f} abort={abort} "
              f"indep F1_a_max={indep['F1_a_max']}", flush=True)

    both_fail = (not results["centroid"]["A5_independent"]["F1_a_max"]
                 and not results["peak"]["A5_independent"]["F1_a_max"])
    out = {
        "gate": "D3 research — peak-aware vs soft-centroid formant loss",
        "single_factor": "loss geometry only (tau 0.25 vs 0.05)",
        "frozen": ["geo-lib", "R2Head", "data/seed/budget", "LAMBDA_FORM=10",
                   "acceptance = independent env_formants"],
        "arms": results,
        "interpretation": {
            "both_fail": bool(both_fail),
            "reading": (
                "BOTH arms fail independent identity → problem is beyond "
                "loss definition (parameterization / conditioning / output)"
                if both_fail else
                "see per-arm A5_independent; peak vs centroid differs"),
        },
        "status": {
            "P4_tracker": "STOPPED",
            "P3_B": "DEFERRED",
            "D3": "RUN",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("INTERP", out["interpretation"], "->", OUT)


if __name__ == "__main__":
    main()
