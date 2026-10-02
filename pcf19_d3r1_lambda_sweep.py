# -*- coding: utf-8 -*-
"""pcf19_d3r1_lambda_sweep: D3-R1 — pre-registered λ sweep (peak-aware).

NOT “fixing D3.” Independent research branch.

FROZEN: peak-aware loss (tau=0.05), R2Head, data, speaker split,
A5 env_formants, acceptance thresholds, seed, epochs.

ONLY λ_form changes.

PRE-REGISTERED candidates (fixed before any A5 result):
  λ ∈ {2.5, 5.0, 10.0, 15.0, 20.0}

Report BOTH axes every arm:
  Identity: A5 F1_a_max + F1 basin vs geo-lib
  Fidelity: M2 holdout (abort bar 2.6581)

Goal: Pareto region (A5 PASS AND M2 PASS). If none → irreducible
trade-off under current R2Head/data/capacity.

Run:  python -X utf8 pcf19_d3r1_lambda_sweep.py
Writes pcf19_d3r1_out.json
"""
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
    VOWS, PILOT, C0_HOLDOUT_L1, ABORT_DELTA, N_V, BATCH)
from dA9_r2v3_train import SEED
from pcf18_d3_peak_loss import (
    load_formants, dominant_vowel, soft_centroid, independent_identity,
    TAU_PEAK, F1_WIN, F2_WIN, LAMBDA_MEL)

OUT = os.path.join(BASE, "pcf19_d3r1_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")

# ── PRE-REGISTERED (do not change after seeing results) ─────────────
LAMBDA_GRID = [2.5, 5.0, 10.0, 15.0, 20.0]
EPOCHS = 30
F1_BASIN = 200.0
# ────────────────────────────────────────────────────────────────────


def train_peak(lam_form, pairs, rbuf, bbuf, dev, formants, freqs):
    model = R2Head().to(dev)
    opt = torch.optim.Adam(model.parameters(), lr=2e-4)
    mels_hz = torch.as_tensor(
        librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0))
    band_w = torch.where((mels_hz >= 250.0) & (mels_hz <= 3200.0),
                         torch.tensor(3.0), torch.tensor(1.0)).to(dev)
    n_ho = 12
    train = pairs[:-n_ho]
    for ep in range(EPOCHS):
        perm = np.random.permutation(len(train))
        tot = n = n_batch = 0
        for k in range(0, len(perm), BATCH):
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
                env = pred[bi].mean(dim=1)
                t1, t2 = float(formants[vi][0]), float(formants[vi][1])
                c1 = soft_centroid(env, freqs, F1_WIN[0], F1_WIN[1], TAU_PEAK)
                c2 = soft_centroid(env, freqs, F2_WIN[0], F2_WIN[1], TAU_PEAK)
                if c1 is None or c2 is None:
                    continue
                lf = lf + (torch.abs(torch.log(c1 + 1e-6) - np.log(t1)) +
                           torch.abs(torch.log(c2 + 1e-6) - np.log(t2)))
                n_f += 1
            loss = LAMBDA_MEL * loss_mel + lam_form * (lf / max(n_f, 1))
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss_mel.detach()) * len(X)
            n += len(X)
            n_batch += 1
        if (ep + 1) % 10 == 0 or ep == EPOCHS - 1:
            print(f"  λ={lam_form} ep {ep+1} mel {tot/max(n,1):.4f}",
                  flush=True)
    model.eval()
    return model


def main():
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

    print("PRE-REGISTERED LAMBDA_GRID", LAMBDA_GRID, flush=True)
    arms = []
    for lam in LAMBDA_GRID:
        print(f"=== D3-R1 λ={lam} ===", flush=True)
        torch.manual_seed(SEED)
        np.random.seed(SEED)
        model = train_peak(lam, pairs, rbuf, bbuf, dev, formants, freqs)
        med, _ = holdout_l1(model, True, pairs[-12:], rbuf, bbuf, dev)
        abort = bool(med > C0_HOLDOUT_L1 + ABORT_DELTA)
        indep = independent_identity(model, geo, fm_lib, f0=120.0)
        forms = indep["formants"]
        f1 = {v: forms[v][0] for v in PILOT}
        basin = all(abs(f1[v] - float(fm_lib[v][0])) <= F1_BASIN
                    for v in PILOT)
        id_ok = bool(indep["F1_a_max"])
        fid_ok = (not abort)
        arms.append({
            "lambda_form": lam,
            "M2_holdout": round(med, 4),
            "M2_PASS": fid_ok,
            "A5_F1": forms,
            "A5_F1_a_max": id_ok,
            "A5_F1_basin": bool(basin),
            "pareto": bool(id_ok and fid_ok),
        })
        print(f"  λ={lam} M2={med:.4f} PASS={fid_ok} "
              f"A5 F1_a_max={id_ok} basin={basin} "
              f"PARETO={id_ok and fid_ok}", flush=True)
        torch.save({"state": model.state_dict(), "lambda": lam},
                   os.path.join(BASE, f"pcf19_peak_lam{lam}.pt"))

    pareto = [a for a in arms if a["pareto"]]
    out = {
        "gate": "D3-R1 pre-registered λ sweep (peak-aware)",
        "not_fixing_D3": True,
        "frozen": ["peak loss tau=0.05", "R2Head", "data/split/seed",
                   "A5 env_formants", "thresholds", f"epochs={EPOCHS}"],
        "lambda_grid_pre_registered": LAMBDA_GRID,
        "arms": arms,
        "pareto_region": {
            "exists": bool(pareto),
            "lambdas": [a["lambda_form"] for a in pareto],
        },
        "interpretation": {
            "pareto": (
                f"Pareto-feasible λ: {[a['lambda_form'] for a in pareto]}"
                if pareto else
                "NO Pareto region — irreducible identity/fidelity trade-off "
                "under current R2Head/data/capacity"),
        },
        "status": {
            "D3_mechanism": "CONFIRMED",
            "D3_R1": "RUN",
            "P1_3": "UNCHANGED",
            "P3_B": "DEFERRED",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("PARETO", out["pareto_region"], out["interpretation"])
    print("->", OUT)


if __name__ == "__main__":
    main()
