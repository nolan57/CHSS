# -*- coding: utf-8 -*-
"""pcf5_d0_phys_nsf: D-ladder D0 — Physical identity → NSF baseline.

Question: does canonical geo-lib identity survive the physical chain
(KL waveguide) + shared NSF vocoder and get detected by the independent
ZW-V1 env_formants estimator?

Path: geo-lib a44 → TractWaveguide (R0-KL) → NSF HiFiGAN → env_formants
Fixed: neutral speaker / F0 {120, 385} / T=60 / no neural mel residual
Acceptance: same independent instrument as A5 (env_formants + ZW-V1 dirs)

Run:  python -X utf8 pcf5_d0_phys_nsf.py
Writes pcf5_d0_out.json + pcf5_d0_{v}_f0{f0}.wav
"""
import json
import os
import sys

import numpy as np
import torch
import soundfile as sf
from scipy.signal import resample_poly

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow, lf_to_lattice, ENGINE_RATE
from dA9_render_hybrid import NSF_DIR
from pcf4_a2_zwv1_indep import env_formants

OUT = os.path.join(BASE, "pcf5_d0_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
PILOT = ["i", "a", "u"]
F0S = [120.0, 385.0]
T = 60


def render_kl(a44_cm2, f0):
    """geo-lib a44 (cm2, 44-seg) → 16 kHz KL waveform."""
    wg = TractWaveguide()
    a44 = np.clip(a44_cm2.astype(np.float32), 0.3e-4, None)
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
    y = np.concatenate(p16)[:T * n16f]
    return (y / max(1e-9, np.abs(y).max()) * 0.8).astype(np.float32)


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44s = lib["a44"].item()
    fm = lib["formants_meas"].item()

    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"), encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop_fps = 44100 / cfg["hop_size"]

    results = {}
    for f0 in F0S:
        forms = {}
        for v in PILOT:
            y16 = render_kl(a44s[v], f0)
            # NSF expects mel + f0 @ 44.1k hop; use KL-derived mel via L4 path
            # D0 = physical mel through shared vocoder: mel from y16 spectrum
            # (no A2 neural mel). Use existing mel128 helper.
            from dA9_r2v3_train import render_mel128
            mel = render_mel128(y16)  # [128, Tm] from 16k KL upsampled
            Tm = mel.shape[1]
            tt = np.arange(Tm) / hop_fps
            fv = np.interp(tt, np.arange(100) / 100.0, np.full(100, f0))
            fv = np.where(fv > 0, fv, 0.0)
            with torch.no_grad():
                audio = gen(torch.from_numpy(mel[None]).float(),
                            torch.from_numpy(fv[None]).float())
            a = audio.squeeze().numpy()
            a = a / max(1e-9, np.abs(a).max()) * 0.8
            fname = f"pcf5_d0_{v}_f0{int(f0)}.wav"
            sf.write(os.path.join(BASE, fname), a, 44100)
            forms[v] = env_formants(a)
            print(f0, v, [round(x) for x in forms[v]],
                  "lib", [round(float(x)) for x in fm[v][:2]], flush=True)
        f1 = {v: forms[v][0] for v in PILOT if forms[v]}
        f2 = {v: forms[v][1] for v in PILOT if len(forms[v]) > 1}
        d1 = f1.get("a", 0) > f1.get("i", 0) and f1.get("a", 0) > f1.get("u", 0)
        d2 = f2.get("i", 0) > f2.get("a", 0) > f2.get("u", 0)
        results[str(int(f0))] = {
            "formants": {v: [round(x) for x in forms[v]] for v in PILOT},
            "F1_a_max": bool(d1),
            "F2_order": bool(d2),
        }

    any_pass = any(r["F1_a_max"] and r["F2_order"] for r in results.values())
    all_d1 = all(r["F1_a_max"] for r in results.values())
    out = {
        "gate": "D0 — Physical (geo-lib a44 → KL) → NSF → env_formants",
        "ladder": "D0 of D0–D3; independent acceptance identical to A5",
        "identity_source": "geo-lib (PCF-2 lock)",
        "path": "geo-lib a44 → TractWaveguide → NSF HiFiGAN → env_formants",
        "neural_residual": False,
        "registers": results,
        "library_measured_F1F2": {
            v: [round(float(fm[v][0])), round(float(fm[v][1]))] for v in PILOT
        },
        "verdict": {
            "both_directions_any_register": bool(any_pass),
            "F1_a_max_all_registers": bool(all_d1),
            "D0_baseline": (
                "IDENTITY_THROUGH_PHYS_NSF" if any_pass
                else "IDENTITY_NOT_THROUGH_PHYS_NSF"),
        },
        "status": {
            "D0": "RUN",
            "D1_phys_plus_residual": "NOT_RUN",
            "D2_plus_IG3": "NOT_RUN",
            "D3_peak_loss": "DEFERRED",
            "PCF-6": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("verdict", out["verdict"], "->", OUT)


if __name__ == "__main__":
    main()
