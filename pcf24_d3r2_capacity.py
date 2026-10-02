# -*- coding: utf-8 -*-
"""pcf24_d3r2_capacity: D3-R2 — capacity-only (R2Head width/depth).

Fixed (do not change): peak-aware loss tau=0.05, λ_form=10, data, seed,
speaker split, NSF, A5 env_formants, M2 metric, acceptance bars.

Only variable: R2Head capacity.

Preregistered levels (from current R2Head ch=(64,128,256)):
  C0 baseline = (64, 128, 256)     ~1.9M
  C1 2×       = (128, 256, 512)
  C2 4×       = (256, 512, 1024)

STOP-A: any C with M2 PASS ∧ A5 identity PASS → freeze candidate
STOP-B: no Pareto → reject capacity-only; go data then architecture
STOP-C: both metrics worsen with capacity → capacity not bottleneck

Run:  python -X utf8 pcf24_d3r2_capacity.py
Writes pcf24_d3r2_out.json
"""
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as UF
import librosa

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf3_pilot_train import (
    SharedBackbone, load_pairs, load_geo_cm2, batch_from, holdout_l1,
    VOWS, PILOT, C0_HOLDOUT_L1, ABORT_DELTA, N_V, BATCH, vid_to_1hot)
from dA9_r2v3_train import SEED
from pcf18_d3_peak_loss import (
    load_formants, dominant_vowel, soft_centroid, independent_identity,
    TAU_PEAK, F1_WIN, F2_WIN, LAMBDA_MEL)

OUT = os.path.join(BASE, "pcf24_d3r2_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
LAMBDA_FORM = 10.0
EPOCHS = 30
F1_BASIN = 200.0

# ── PREREGISTERED capacity grid ─────────────────────────────────────
CAPACITY = {
    "C0": (64, 128, 256),
    "C1": (128, 256, 512),
    "C2": (256, 512, 1024),
}
# ────────────────────────────────────────────────────────────────────


class CapR2Head(nn.Module):
    """R2Head with configurable trunk width (same topology)."""

    def __init__(self, ch=(64, 128, 256), z_dim=32):
        super().__init__()
        self.back = SharedBackbone(ch, z_dim)
        self.heads = nn.ModuleList(
            [nn.Conv1d(ch[0], 128, 3, padding=1) for _ in range(N_V + 1)])
        for h in self.heads:
            nn.init.zeros_(h.weight)
            nn.init.zeros_(h.bias)

    def forward(self, x, z, vid_1hot):
        g1 = self.back.features(x, z, None)
        hs = torch.stack([h(g1) for h in self.heads], dim=1)
        w = UF.interpolate(vid_1hot, size=g1.shape[2], mode="nearest")
        return (hs * w.unsqueeze(2)).sum(dim=1)


def train_cap(ch, pairs, rbuf, bbuf, dev, formants, freqs):
    model = CapR2Head(ch).to(dev)
    n_par = sum(p.numel() for p in model.parameters())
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
            loss = LAMBDA_MEL * loss_mel + LAMBDA_FORM * (lf / max(n_f, 1))
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss_mel.detach()) * len(X)
            n += len(X)
            n_batch += 1
        if (ep + 1) % 10 == 0 or ep == EPOCHS - 1:
            print(f"  ep {ep+1} mel {tot/max(n,1):.4f}", flush=True)
    model.eval()
    return model, n_par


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

    print("PREREGISTERED", CAPACITY, "lambda", LAMBDA_FORM, flush=True)
    arms = []
    for name, ch in CAPACITY.items():
        print(f"=== D3-R2 {name} ch={ch} ===", flush=True)
        torch.manual_seed(SEED)
        np.random.seed(SEED)
        model, n_par = train_cap(ch, pairs, rbuf, bbuf, dev,
                                 formants, freqs)
        med, _ = holdout_l1(model, True, pairs[-12:], rbuf, bbuf, dev)
        abort = bool(med > C0_HOLDOUT_L1 + ABORT_DELTA)
        indep = independent_identity(model, geo, fm_lib, f0=120.0)
        forms = indep["formants"]
        f1 = {v: forms[v][0] for v in PILOT}
        basin = all(abs(f1[v] - float(fm_lib[v][0])) <= F1_BASIN
                    for v in PILOT)
        id_ok = bool(indep["F1_a_max"])
        fid_ok = (not abort)
        rec = {
            "capacity": name, "ch": list(ch), "params_M": round(n_par / 1e6, 3),
            "M2_holdout": round(med, 4), "M2_PASS": fid_ok,
            "A5_F1": forms, "A5_F1_a_max": id_ok,
            "A5_F1_basin": bool(basin),
            "pareto": bool(id_ok and fid_ok),
        }
        arms.append(rec)
        print(f"  {name} M2={med:.4f} PASS={fid_ok} "
              f"A5={id_ok} basin={basin} PARETO={rec['pareto']}",
              flush=True)
        torch.save({"state": model.state_dict(), "cap": name, "ch": ch},
                   os.path.join(BASE, f"pcf24_{name}.pt"))

    pareto = [a for a in arms if a["pareto"]]
    # STOP classification
    if pareto:
        stop = "STOP_A_capacity_supported"
    else:
        # STOP-C if both worse as capacity grows
        def rank_ok(a):
            return (1 if a["M2_PASS"] else 0) + (1 if a["A5_F1_a_max"] else 0)
        ranks = [rank_ok(a) for a in arms]
        if ranks[-1] < ranks[0]:
            stop = "STOP_C_capacity_not_bottleneck"
        else:
            stop = "STOP_B_no_pareto_capacity_rejected"

    out = {
        "gate": "D3-R2 capacity-only (R2Head width/depth)",
        "fixed": ["peak-aware loss", f"lambda={LAMBDA_FORM}", "data/seed",
                  "NSF", "A5 env_formants", "M2", "bars"],
        "capacity_grid_preregistered": CAPACITY,
        "arms": arms,
        "pareto": {
            "exists": bool(pareto),
            "levels": [a["capacity"] for a in pareto],
        },
        "stop_rule": stop,
        "interpretation": {
            "stop": stop,
            "reading": (
                "capacity hypothesis SUPPORTED — freeze candidate"
                if stop.startswith("STOP_A") else
                "capacity-only REJECTED — next data then architecture"
                if stop.startswith("STOP_B") else
                "capacity is NOT the bottleneck"),
        },
        "status": {
            "P3_B_production": "CLOSED",
            "D3_mechanism": "CONFIRMED",
            "D3_R1": "NO_PARETO",
            "D3_R2": "RUN",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("STOP", stop, "PARETO", out["pareto"])
    print("->", OUT)


if __name__ == "__main__":
    main()
