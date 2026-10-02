# -*- coding: utf-8 -*-
"""pcf7b_p11_register_localize: P1.1 — 220 Hz identity-hole localization.

Question (P2 G4 verdict review): does /a i u/ identity separation disappear first at
geometry, physics/waveguide, physical mel, NSF waveform, or env_formants?

Frozen: same geo-lib geometry · same α=0 · no retrain · no threshold relax.
Control F0=120 vs problem F0=220 (also 300/385 for completeness).

Layer observables:
  L0 geometry     — pairwise |Δa44| (input-side fact)
  L1 physics      — KL y16 envelope peak F1-like (env on 16 kHz waveguide)
  L2 phys mel     — soft F1/F2 windows on physical mel
  L3 NSF wave     — env_formants on NSF audio (production instrument)
  L4 env F1       — same as L3 (acceptance)

Run:  python -X utf8 pcf7b_p11_register_localize.py
Writes pcf7b_p11_out.json
"""
import json
import os
import sys

import numpy as np
import torch
import librosa

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow, lf_to_lattice, ENGINE_RATE
from dA9_render_hybrid import NSF_DIR
from dA9_r2v3_train import render_mel128
from pcf4_a2_zwv1_indep import env_formants

OUT = os.path.join(BASE, "pcf7b_p11_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
PILOT = ["i", "a", "u"]
F0S = [120.0, 220.0, 300.0, 385.0]
T = 60
F1_WIN = (250.0, 800.0)
F2_WIN = (1100.0, 2000.0)
FORM_TAU = 0.25
MEL_HZ = torch.as_tensor(
    librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0))


def render_kl_y16(a44_cm2, f0):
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


def soft_centroid(env, freqs, lo, hi, tau=FORM_TAU):
    mask = (freqs >= lo) & (freqs <= hi)
    if int(mask.sum()) < 3:
        return None
    e = env[mask]
    w = torch.softmax(e / tau, dim=-1)
    return float((w * freqs[mask]).sum())


def f1_peaks_from_wave(y, sr, t_center=0.30):
    """env_formants F1 only — same acceptance instrument family."""
    f = env_formants(y, sr=sr, t_center=t_center)
    return f


def separation(f1_map):
    """F1(a) max among a,i,u? + spread."""
    if len(f1_map) < 3:
        return {"F1_a_max": None, "spread": None}
    a, i, u = f1_map["a"], f1_map["i"], f1_map["u"]
    return {
        "F1_a_max": bool(a > i and a > u),
        "spread_hz": round(max(a, i, u) - min(a, i, u), 1),
    }


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44 = lib["a44"].item()
    fm = lib["formants_meas"].item()

    # L0 geometry pairwise
    geo_d = {}
    for x, y in [("a", "i"), ("a", "u"), ("i", "u")]:
        geo_d[f"{x}-{y}"] = float(np.mean(np.abs(a44[x] - a44[y])))

    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop_fps = 44100 / cfg["hop_size"]

    layers = {}
    for f0 in F0S:
        L1, L2, L3 = {}, {}, {}
        for v in PILOT:
            y16 = render_kl_y16(a44[v], f0)
            # L1 physics: env_formants on waveguide 16 kHz output
            f_w = env_formants(y16, sr=int(ENGINE_RATE))
            L1[v] = [round(x) for x in f_w]
            # L2 physical mel soft centroid
            mel = render_mel128(y16)
            env = torch.from_numpy(mel.mean(1))
            c1 = soft_centroid(env, MEL_HZ, *F1_WIN)
            c2 = soft_centroid(env, MEL_HZ, *F2_WIN)
            L2[v] = {"cF1": round(c1, 1) if c1 else None,
                     "cF2": round(c2, 1) if c2 else None}
            # L3 NSF → env_formants
            Tm = mel.shape[1]
            tt = np.arange(Tm) / hop_fps
            fv = np.interp(tt, np.arange(100) / 100.0, np.full(100, f0))
            fv = np.where(fv > 0, fv, 0.0)
            with torch.no_grad():
                audio = gen(torch.from_numpy(mel[None]).float(),
                            torch.from_numpy(fv[None]).float())
            a = audio.squeeze().numpy()
            a = a / max(1e-9, np.abs(a).max()) * 0.8
            L3[v] = [round(x) for x in env_formants(a)]

        f1_l1 = {v: L1[v][0] for v in PILOT if L1[v]}
        f1_l2 = {v: L2[v]["cF1"] for v in PILOT if L2[v]["cF1"]}
        f1_l3 = {v: L3[v][0] for v in PILOT if L3[v]}
        layers[str(int(f0))] = {
            "L1_physics_envF1": L1,
            "L2_phys_mel_centroid": L2,
            "L3_NSF_envF1": L3,
            "sep_L1": separation(f1_l1),
            "sep_L2": separation(f1_l2),
            "sep_L3": separation(f1_l3),
            "lib_F1": {v: round(float(fm[v][0])) for v in PILOT},
        }
        print(f0, "L1", layers[str(int(f0))]["sep_L1"],
              "L2", layers[str(int(f0))]["sep_L2"],
              "L3", layers[str(int(f0))]["sep_L3"], flush=True)

    # localization decision
    def first_fail(f0s_key):
        row = layers[f0s_key]
        s1, s2, s3 = row["sep_L1"], row["sep_L2"], row["sep_L3"]
        # identity = F1_a_max (same bar as IG-3 R1)
        if s1["F1_a_max"] is False:
            return "L1_physics"
        if s2["F1_a_max"] is False:
            return "L2_phys_mel"
        if s3["F1_a_max"] is False:
            return "L3_NSF_env_formants"
        return "none"

    loc220 = first_fail("220")
    loc120 = first_fail("120")

    out = {
        "gate": "P1.1 — 220 Hz identity-hole localization",
        "question": "Where does /a i u/ F1 separation first disappear?",
        "frozen": "geo-lib geometry, α=0, no retrain, no threshold relax",
        "L0_geometry_mean_abs_diff": geo_d,
        "layers": layers,
        "localization": {
            "F0_120_control_first_fail": loc120,
            "F0_220_first_fail": loc220,
            "reading": (
                "physics already collapsed at 220 → path ⑥ F0-dependent geometry"
                if loc220 == "L1_physics" else
                "physics holds; collapse at physical mel → mel/F0 interaction"
                if loc220 == "L2_phys_mel" else
                "physics+mel hold; collapse at NSF/env_formants → "
                "renderer or acceptance instrument (do NOT touch geometry)"
                if loc220 == "L3_NSF_env_formants" else
                "F1_a_max holds through L3 — hole may be basin R2 or other IG-3 clause"),
        },
        "P3_status": {
            "personalization": "GUARDED_PILOT_ELIGIBLE",
            "production_unlock": False,
            "exclude_F0": [220],
            "IG3": "mandatory",
        },
        "G4": {
            "G4_A_isolation": "PASS_PERFECT_CLOSED",
            "G4_B_positive_control": "geometry+mel (F1-peak diagnostic only)",
        },
        "status": {
            "P0_D0_D2": "CLOSED",
            "P1_identity": "CONDITIONAL_FAIL_220",
            "P2_G4A": "CLOSED",
            "P1_1_localization": "RUN",
            "P3": "GUARDED_PILOT_ELIGIBLE",
            "P4": "LOCKED",
            "P5_D3": "DEFERRED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("localization", out["localization"], "->", OUT)


if __name__ == "__main__":
    main()
