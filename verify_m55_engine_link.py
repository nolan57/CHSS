"""M5.5-02/03/04 verification — engine integration + linkage test.

Run: python verify_m55_engine_link.py
"""
import os
import sys
import time

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bio_latent import BioLatentVAE
from bio_latent.engine_adapter import (FPS, SR, bio_to_engine,
                                       measure_mapping_latency, render_bio)

BASE = os.path.dirname(os.path.abspath(__file__))
PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


def load_model():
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
    return model


def main():
    # ---------------- M5.5-02: mapping layer + latency ----------------
    lat = measure_mapping_latency(t=6000)          # 60 s @ 100 fps
    check("M5.5-02 mapping latency < 5 ms (60 s window)", lat < 5.0,
          f"{lat:.3f} ms")

    T = 300
    ctl = np.zeros((T, 6))
    ctl[:, 0] = 220.0
    ctl[:, 1] = 0.5
    ctl[:, 2] = 0.5
    ctl[:, 5] = 0.4
    bio = np.zeros((T, 4))
    bio[:, 0] = 0.6                                # closure quotient
    bio[:, 1] = 0.5                                # collision
    bio[:, 2] = 0.2                                # turbulence
    bio[:, 3] = 0.5                                # posture
    eng = bio_to_engine(ctl, bio)
    check("M5.5-03 Ra map: CQ 0.6 → Ra ≈ 0.41 (open quotient inverse)",
          abs(float(eng["Ra"][0]) - (0.05 + 0.9 * 0.4)) < 1e-9,
          f"Ra={float(eng['Ra'][0]):.3f}")
    check("M5.5-03 A6 guard: A0 = airflow only (bio states excluded)",
          bool(np.allclose(eng["A0"], 0.5 + 0.5 * ctl[:, 2])),
          "A0 independent of closure/collision/turbulence/posture")
    check("M5.5-03 f0 untouched by bio states",
          bool(np.allclose(eng["f0"], ctl[:, 0])))

    # ---------------- M5.5-04: tension–closure–tilt linkage ---------------
    model = load_model()
    sweep = np.linspace(0.0, 1.0, 11)
    cqs, tilts, ras = [], [], []
    for v in sweep:
        c = torch.zeros(1, T, 6)
        c[0, :, 0] = 220.0
        c[0, :, 1] = v                             # tension sweep
        with torch.no_grad():
            o = model(c, style=torch.zeros(1, dtype=torch.long),
                      speaker=torch.ones(1, dtype=torch.long))
        cqs.append(float(o["bio_aux"][0, -1, 0]))
        tilts.append(float(o["acoustic_pred"][0, -1, 0]))
        eng = bio_to_engine(o["refined_dsp"][0].numpy(),
                            o["bio_aux"][0].numpy())
        ras.append(float(np.mean(eng["Ra"])))
    from scipy.stats import spearmanr
    r_cq = float(spearmanr(sweep, cqs).statistic)
    r_ra = float(spearmanr(sweep, ras).statistic)
    r_tilt = float(spearmanr(sweep, tilts).statistic)
    check("M5.5-04 tension ↑ ⇒ closure ↑ (Spearman ≥ 0.95)", r_cq >= 0.95,
          f"r={r_cq:.3f}")
    check("M5.5-04 tension ↑ ⇒ Ra ↓ (open quotient inverse, ≥ 0.95)",
          r_ra <= -0.95, f"r={r_ra:.3f}")
    # tension→tilt is the SECONDARY linkage (primary tilt owner is larynx;
    # surrogate tension coefficient 0.2 vs larynx 0.4) — gate 0.75
    check("M5.5-04 tension ↑ ⇒ spectral tilt responds (secondary, |r| ≥ 0.75)",
          abs(r_tilt) >= 0.75, f"r={r_tilt:.3f}")

    # rendered-audio check through the bio-conditioned chain
    c = torch.zeros(1, T, 6)
    c[0, :, 0] = 220.0
    c[0, :, 1] = 0.2
    with torch.no_grad():
        o_lo = model(c, style=torch.zeros(1, dtype=torch.long),
                     speaker=torch.ones(1, dtype=torch.long))
    c[0, :, 1] = 0.9
    with torch.no_grad():
        o_hi = model(c, style=torch.zeros(1, dtype=torch.long),
                     speaker=torch.ones(1, dtype=torch.long))
    e_lo = bio_to_engine(o_lo["refined_dsp"][0].numpy(),
                         o_lo["bio_aux"][0].numpy())
    e_hi = bio_to_engine(o_hi["refined_dsp"][0].numpy(),
                         o_hi["bio_aux"][0].numpy())
    y_lo = render_bio(np.full(T * SR // FPS, 220.0), e_lo)
    y_hi = render_bio(np.full(T * SR // FPS, 220.0), e_hi)
    # higher closure (hi) → brighter rendered spectrum (centroid ↑)
    def centroid(y):
        sp = np.abs(np.fft.rfft(y)) ** 2
        fr = np.fft.rfftfreq(len(y), 1.0 / 16000)
        return float((fr * sp).sum() / sp.sum())
    c_lo, c_hi = centroid(y_lo), centroid(y_hi)
    check("M5.5-04 rendered audio: tension↑ → centroid↑ (brighter)",
          c_hi > c_lo, f"{c_lo:.0f} → {c_hi:.0f} Hz")

    print("=" * 60)
    n_pass = len(PASS)
    print(f"RESULT: {n_pass}/{n_pass + len(FAIL)} passed")
    if FAIL:
        print("FAILED:", FAIL)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
