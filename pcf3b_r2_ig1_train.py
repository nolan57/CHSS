# -*- coding: utf-8 -*-
"""pcf3b_r2_ig1_train: Branch A — R2 (shared+phoneme head) + IG-1 formant pull.

Single factor vs PCF-3 R2 (`pcf3_pilot_train.py --arm r2`):
  ADD relative-log soft-centroid formant pull to geo-lib formants_meas
  (REC-K2 / IG-1 recipe from dA9_r2v4_train.py). Everything else identical:
  R2Head scaffold, geo-lib-substituted a44, band-weighted mel L1, 30 ep,
  seed 20261001, speaker-disjoint last-12 holdout, M1–M4 instruments.

Question: can identity survive neural realization if we steer the a44
sensitivity that R2 heads already show (PCF-3 M4)?

Run:  python -X utf8 pcf3b_r2_ig1_train.py [--smoke] [--epochs 30]
Writes pcf3b_r2_ig1_renderer.pt + pcf3b_r2_ig1_out.json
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

from pcf3_pilot_train import (  # noqa: E402
    R2Head, load_pairs, load_geo_cm2, batch_from, holdout_l1,
    canonical_probe, train_arm, VOWS, PILOT, C0_HOLDOUT_L1, ABORT_DELTA,
    N_V, BATCH)
from dA9_r2v3_train import SEED, SEG  # noqa: E402

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
# IG-1 / REC-K2 recipe (r2v4) — single registered contrast vehicle
LAMBDA_MEL = 1.0
LAMBDA_FORM = 25.0
F1_WIN = (250.0, 800.0)
F2_WIN = (1100.0, 2000.0)
FORM_TAU = 0.25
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


def soft_formant_centroid(env, freqs, lo, hi, tau=FORM_TAU):
    mask = (freqs >= lo) & (freqs <= hi)
    if int(mask.sum()) < 3:
        return None
    e = env[mask]
    w = torch.softmax(e / tau, dim=-1)
    return (w * freqs[mask]).sum()


def formant_pull_loss(pred, vid_seg, formants, freqs):
    """Relative-log soft centroid pull — IG-1 (REC-K2). pred [128, L]."""
    vi = dominant_vowel(vid_seg)
    if vi is None:
        return pred.new_zeros(())
    m = (vid_seg == vi)
    env = pred[:, m].mean(dim=1)
    t1 = float(formants[vi][0])
    t2 = float(formants[vi][1])
    c1 = soft_formant_centroid(env, freqs, F1_WIN[0], F1_WIN[1])
    c2 = soft_formant_centroid(env, freqs, F2_WIN[0], F2_WIN[1])
    if c1 is None or c2 is None:
        return pred.new_zeros(())
    return (torch.abs(torch.log(c1 + 1e-6) - np.log(t1)) +
            torch.abs(torch.log(c2 + 1e-6) - np.log(t2)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--lambda_form", type=float, default=LAMBDA_FORM,
                    help="IG-1 formant-pull weight (A2 rebalance)")
    ap.add_argument("--tag", default="pcf3b_r2_ig1",
                    help="output prefix")
    args = ap.parse_args()
    smoke = args.smoke
    lam_form = float(args.lambda_form)
    tag = args.tag

    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = torch.device("cpu")
    print(f"[pcf3b:{tag}] R2 + IG-1 formant pull  λ_form={lam_form} "
          f"smoke={smoke}", flush=True)

    geo = load_geo_cm2()
    formants = load_formants()
    pairs = load_pairs(geo)
    rbuf, bbuf = {}, {}
    for i, (clip, y16, f0, a44, zz, vid) in enumerate(pairs):
        from pcf3_pilot_train import render_mel128, real_mel128
        rbuf[clip] = render_mel128(y16)
        bbuf[clip] = real_mel128(clip)
        if (i + 1) % 20 == 0:
            print(f"[pcf3b] mels {i+1}/{len(pairs)}", flush=True)

    epochs = 1 if smoke else args.epochs
    max_batches = 2 if smoke else 10 ** 9
    n_ho = 12
    train, ho = pairs[:-n_ho], pairs[-n_ho:]

    model = R2Head().to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    print(f"[pcf3b] {n_par/1e6:.2f}M params train={len(train)} ho={len(ho)}",
          flush=True)
    opt = torch.optim.Adam(model.parameters(), lr=2e-4)
    mels_hz = torch.as_tensor(
        librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0))
    band_w = torch.where((mels_hz >= 250.0) & (mels_hz <= 3200.0),
                         torch.tensor(3.0), torch.tensor(1.0)).to(dev)
    freqs = mels_hz.to(dev)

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
            # IG-1 formant pull per-sample on predicted envelope
            lf = pred.new_zeros(())
            n_f = 0
            for bi, j in enumerate(idxs):
                vi = dominant_vowel(train[j][5])
                if vi is None:
                    continue
                env = pred[bi].mean(dim=1)
                t1, t2 = float(formants[vi][0]), float(formants[vi][1])
                c1 = soft_formant_centroid(env, freqs, F1_WIN[0], F1_WIN[1])
                c2 = soft_formant_centroid(env, freqs, F2_WIN[0], F2_WIN[1])
                if c1 is None or c2 is None:
                    continue
                lf = lf + (torch.abs(torch.log(c1 + 1e-6) - np.log(t1)) +
                           torch.abs(torch.log(c2 + 1e-6) - np.log(t2)))
                n_f += 1
            loss_form = lf / max(n_f, 1)
            loss = LAMBDA_MEL * loss_mel + lam_form * loss_form
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot_mel += float(loss_mel.detach()) * len(X)
            tot_form += float(loss_form.detach()) * max(n_f, 1)
            n += len(X)
            n_batch += 1
        hist.append({
            "mel": round(tot_mel / max(n, 1), 4),
            "form": round(tot_form / max(n, 1), 4),
        })
        if (ep + 1) % 5 == 0 or ep == 0 or ep == epochs - 1:
            print(f"[pcf3b] ep {ep+1}/{epochs} mel {hist[-1]['mel']} "
                  f"form {hist[-1]['form']}", flush=True)

    model.eval()
    med, med_in = holdout_l1(model, True, ho, rbuf, bbuf, dev)
    abort = bool(med > C0_HOLDOUT_L1 + ABORT_DELTA)
    m1 = canonical_probe(model, True, geo, f0=120.0, dev=dev)
    m3 = canonical_probe(model, True, geo, f0=385.0, dev=dev)
    m4 = canonical_probe(model, True, geo, f0=120.0, dev=dev,
                         override_vowel="i")

    def order_check(probe):
        ps = {v: probe[v]["peaks"] for v in PILOT if v in probe}
        if len(ps) < 3 or any(len(p) < 2 for p in ps.values()):
            return {"peaks": ps, "F1_a_max": None, "F2_order": None}
        f1 = {v: ps[v][0] for v in PILOT}
        f2 = {v: ps[v][1] for v in PILOT if len(ps[v]) > 1}
        return {
            "peaks": ps,
            "F1_a_max": bool(f1["a"] > f1["i"] and f1["a"] > f1["u"]),
            "F2_order": bool(f2.get("i", 0) > f2.get("a", 0) > f2.get("u", 0)),
        }

    m1_chk = order_check(m1)
    m3_chk = order_check(m3)
    m4_peaks = m4.get("i", m4.get("a", {})).get("peaks", [])
    m1_a = m1.get("a", {}).get("peaks", [])
    m4_moved = bool(m1_a and m4_peaks and abs(m1_a[0] - m4_peaks[0]) > 20.0)

    # mel Δ between canonical vowels (collapse quantification)
    from pcf3_pilot_train import f0_chan, vid_to_1hot
    mels = {}
    T = 64
    with torch.no_grad():
        for vi, v in enumerate(VOWS):
            if v not in PILOT:
                continue
            a44 = geo[vi][None, :].repeat(T, 0)
            f_s = f0_chan(np.full(100, 120.0), T)[0, :T]
            X = np.concatenate([a44.T, f_s[None, :]], 0)[None]
            Z = np.zeros((1, T, 32), np.float32)
            Xt = torch.from_numpy(X).float().to(dev)
            Zt = torch.from_numpy(Z).float().to(dev)
            Vt = torch.from_numpy(
                vid_to_1hot(np.full(T, vi, np.int64), T)[None]).float().to(dev)
            mels[v] = model(Xt, Zt, Vt).cpu().numpy()[0]
    mel_delta = {
        f"{a}-{b}": round(float(np.abs(mels[a] - mels[b]).mean()), 5)
        for a, b in [("a", "i"), ("a", "u"), ("i", "u")]
    }

    # baselines
    pcf3_r2 = {
        "M2_holdout_mel_l1": 2.5133,
        "M1_F1_a_max": False,
        "M1_F2_order": False,
        "M4_moved": True,
        "mel_delta": {"a-i": 0.32832, "a-u": 0.47619, "i-u": 0.38415},
    }
    branch_a_l25 = {
        "lambda_form": 25.0,
        "M2_holdout_mel_l1": 2.7966,
        "M2_abort": True,
        "IG1_F1_a_max": True,
        "IG1_F2_order": False,
        "peak_M1": False,
    }

    out = {
        "gate": "Branch A — R2 + IG-1 formant pull (single factor vs PCF-3 R2)",
        "arm": "R2 + IG-1 (REC-K2 soft-centroid pull)",
        "scaffold": "R2Head shared+phoneme head (pcf3_pilot_train)",
        "loss": f"band-weighted mel L1 (λ=1) + relative-log formant pull "
                f"(λ={lam_form}, F1 {F1_WIN} / F2 {F2_WIN})",
        "lambda_form": lam_form,
        "single_factor_vs": "pcf3_pilot_train --arm r2 (pure L1)",
        "identity_source": "geo-lib formants_meas (PCF-2 lock)",
        "epochs": epochs,
        "smoke": smoke,
        "train_hist_tail": hist[-5:],
        "M2_holdout_mel_l1": round(med, 4),
        "M2_holdout_kl_vs_real": round(med_in, 4),
        "M2_abort_vs_C0": abort,
        "C0_bar": C0_HOLDOUT_L1 + ABORT_DELTA,
        "M1_canonical_f0_120": m1_chk,
        "M3_canonical_f0_385": m3_chk,
        "M4_intervention_a44_swap": {
            "peaks_when_a44_is_i": m4_peaks,
            "peaks_when_a44_is_a": m1_a,
            "moved": m4_moved,
        },
        "M1_mel_L1_between_vowels": mel_delta,
        "baseline_pcf3_r2": pcf3_r2,
        "baseline_branch_A_lambda25": branch_a_l25,
        "verdict": {
            "M1_identity": (
                "PASS" if (m1_chk.get("F1_a_max") and m1_chk.get("F2_order"))
                else "FAIL"),
            "M2_fidelity": "PASS" if not abort else "ABORT",
            "M4_sensitivity": "yes" if m4_moved else "no",
        },
        "status": {
            "branch_A_ig1": "SMOKE" if smoke else "RUN",
            "PCF-6_personalization": "LOCKED_until_M1_pass",
        },
    }
    out_name = (f"{tag}_smoke_out.json" if smoke else f"{tag}_out.json")
    ck_name = (f"{tag}_smoke.pt" if smoke else f"{tag}_renderer.pt")
    json.dump(out, open(os.path.join(BASE, out_name), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    torch.save({"state": model.state_dict(), "arm": "r2_ig1",
                "lambda_form": lam_form, "params": n_par},
               os.path.join(BASE, ck_name))
    print(f"[pcf3b] holdout {med:.4f} abort={abort}")
    print(f"[pcf3b] M1 {m1_chk['F1_a_max']}/{m1_chk['F2_order']} "
          f"peaks {m1_chk['peaks']}")
    print(f"[pcf3b] mel_delta {mel_delta} -> {out_name}")


if __name__ == "__main__":
    main()
