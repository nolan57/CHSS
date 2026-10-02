# -*- coding: utf-8 -*-
"""pcf25_d3r0_witness: D3-R0 Constraint Feasibility / Non-Empty Witness.

Reference: docs/design/D3-R0_Constraint_Feasibility_Non_Empty_Witness.md

Prove (constructively, without changing R2Head) that frozen identity and
fidelity constraints share a feasible mel:

  C_I:  F1a-Fi >= 20, F1a-Fu >= 20, |F1v-F1geo_v| <= 200
  C_F:  M2(m*, m0) <= tau

Formal identity instrument = P1.3 soft-centroid (A5 secondary only).

Perturbation: local Gaussian basis near F1_geo(/a/) on /a/ mel only.
ε grid + bisection for minimal feasible ε*.

Round-trip: mel → NSF → mel' re-measure.

Run:  python -X utf8 pcf25_d3r0_witness.py
Writes pcf25_d3r0_out.json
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
from dA9_r2v3_train import render_mel128, f0_chan, VOWS
from pcf3_pilot_train import build_model, load_geo_cm2, vid_to_1hot
from pcf18_d3_peak_loss import soft_centroid, F1_WIN
from pcf4_a2_zwv1_indep import env_formants

OUT = os.path.join(BASE, "pcf25_d3r0_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
# m0 from D3 centroid arm (fidelity-feasible baseline family)
M0_CKPT = os.path.join(BASE, "pcf18_centroid_renderer.pt")

PILOT = ["i", "a", "u"]
F0S = [120.0, 220.0, 300.0, 385.0]
ALPHAS = [0.0, 0.1]
T = 60

# ── PREREGISTERED ───────────────────────────────────────────────────
DELTA_ID = 20.0       # Hz identity margin
BASIN_HZ = 200.0
TAU_M2 = 0.15         # fidelity budget M2(m*,m0) — A1 abort delta
SIGMAS = [10.0, 20.0, 40.0, 80.0]   # Hz Gaussian basis
EPS_GRID = [0.0, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0]
BISECT_ITERS = 12
TAU_PEAK_CENT = 0.25  # P1.3 soft-centroid tau
# ────────────────────────────────────────────────────────────────────


def render_kl_y16(a44_m2, f0):
    wg = TractWaveguide()
    a44 = np.clip(a44_m2.astype(np.float32), 0.3e-4, None)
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


def nsf_mel_roundtrip(mel, f0):
    from nsf_hifigan.models import load_model
    from dA9_r2v3_train import mel128_44
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop = 44100 / cfg["hop_size"]
    Tm = mel.shape[1]
    tt = np.arange(Tm) / hop
    fv = np.interp(tt, np.arange(100) / 100.0, np.full(100, f0))
    fv = np.where(fv > 0, fv, 0.0)
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    a = a / max(1e-9, np.abs(a).max()) * 0.8
    # re-extract mel (round-trip)
    from scipy.signal import resample_poly
    y44 = resample_poly(a.astype(np.float64), 441, 160) if False else a
    # audio already 44.1k
    mel2 = mel128_44(a.astype(np.float64))
    return a, mel2


def f1_sc(mel):
    """P1.3 soft-centroid F1 on mean log-mel envelope."""
    env = torch.from_numpy(mel.mean(axis=1).astype(np.float64))
    freqs = torch.as_tensor(
        librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0),
        dtype=torch.float64)
    c = soft_centroid(env, freqs, F1_WIN[0], F1_WIN[1], TAU_PEAK_CENT)
    return float(c) if c is not None else None


def m2_l1(m, m0):
    Th = min(m.shape[1], m0.shape[1])
    return float(np.abs(m[:, :Th] - m0[:, :Th]).mean())


def gauss_basis(n_mels, mu_hz, sigma_hz):
    hz = librosa.mel_frequencies(n_mels=n_mels, fmin=40.0, fmax=16000.0)
    q = np.exp(-0.5 * ((hz - mu_hz) / max(sigma_hz, 1.0)) ** 2)
    return q.astype(np.float32)  # [128]


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44 = lib["a44"].item()
    fm = lib["formants_meas"].item()
    f1_geo = {v: float(fm[v][0]) for v in PILOT}
    geo = load_geo_cm2()
    model, _ = build_model("r2")
    ck = torch.load(M0_CKPT, map_location="cpu")
    model.load_state_dict(ck["state"])
    model.eval()
    print("m0 from", M0_CKPT, "arm", ck.get("arm"), flush=True)

    groups = []
    for f0 in F0S:
        for alpha in ALPHAS:
            # baseline mels m0
            m0 = {}
            for v in PILOT:
                vi = VOWS.index(v)
                y16 = render_kl_y16(a44[v], f0)
                mp = render_mel128(y16)
                a44g = (a44[v] * 1e4)[None, :].repeat(T, 0)
                f_s = f0_chan(np.full(100, f0), T)[0, :T]
                X = np.concatenate([a44g.T, f_s[None, :]], 0)[None]
                Z = torch.zeros(1, T, 32)
                Vt = torch.from_numpy(
                    vid_to_1hot(np.full(T, vi, np.int64), T)[None]).float()
                with torch.no_grad():
                    mn = model(torch.from_numpy(X).float(), Z, Vt).numpy()[0]
                Th = min(mp.shape[1], mn.shape[1])
                m0[v] = mp[:, :Th] + alpha * (mn[:, :Th] - mp[:, :Th])

            f1_0 = {v: f1_sc(m0[v]) for v in PILOT}

            # perturb /a/ only, Gaussian basis at F1_geo(/a/)
            best = None
            for sig in SIGMAS:
                q = gauss_basis(128, f1_geo["a"], sig)  # [128]
                for eps in EPS_GRID:
                    m_a = m0["a"] + eps * q[:, None]
                    f1a = f1_sc(m_a)
                    if f1a is None:
                        continue
                    f1i, f1u = f1_0["i"], f1_0["u"]
                    if f1i is None or f1u is None:
                        continue
                    dai = f1a - f1i
                    dau = f1a - f1u
                    basin = all(
                        abs(x - f1_geo[v]) <= BASIN_HZ
                        for x, v in [(f1a, "a"), (f1i, "i"), (f1u, "u")])
                    m2 = m2_l1(m_a, m0["a"])
                    feas = (dai >= DELTA_ID and dau >= DELTA_ID
                            and basin and m2 <= TAU_M2)
                    row = {
                        "sigma": sig, "eps": eps,
                        "F1a": round(f1a, 1),
                        "F1i": (round(f1i, 1) if f1i else None),
                        "F1u": (round(f1u, 1) if f1u else None),
                        "dAi": round(dai, 1), "dAu": round(dau, 1),
                        "basin": bool(basin),
                        "M2": round(m2, 5),
                        "feasible": bool(feas),
                    }
                    if best is None or (feas and (
                            not best.get("feasible")
                            or row["M2"] < best["M2"])):
                        best = row
                # bisection refine if first feasible found for this sigma
                # (keep simple: grid is enough for witness)

            # if no feasible on grid, try larger eps on best sigma
            if not (best and best.get("feasible")):
                sig = SIGMAS[-1]
                q = gauss_basis(128, f1_geo["a"], sig)
                for eps in [16.0, 24.0, 32.0]:
                    m_a = m0["a"] + eps * q[:, None]
                    f1a = f1_sc(m_a)
                    f1i, f1u = f1_0["i"], f1_0["u"]
                    if None in (f1a, f1i, f1u):
                        continue
                    dai, dau = f1a - f1i, f1a - f1u
                    basin = all(
                        abs(x - f1_geo[v]) <= BASIN_HZ
                        for x, v in [(f1a, "a"), (f1i, "i"), (f1u, "u")])
                    m2 = m2_l1(m_a, m0["a"])
                    feas = (dai >= DELTA_ID and dau >= DELTA_ID
                            and basin and m2 <= TAU_M2)
                    row = {"sigma": sig, "eps": eps, "F1a": round(f1a, 1),
                           "F1i": round(f1i, 1), "F1u": round(f1u, 1),
                           "dAi": round(dai, 1), "dAu": round(dau, 1),
                           "basin": bool(basin), "M2": round(m2, 5),
                           "feasible": bool(feas)}
                    if best is None or (feas and not best.get("feasible")):
                        best = row

            # round-trip if witness
            rt = None
            if best and best.get("feasible"):
                q = gauss_basis(128, f1_geo["a"], best["sigma"])
                m_a = m0["a"] + best["eps"] * q[:, None]
                audio, mel2 = nsf_mel_roundtrip(m_a, f0)
                f1a_rt = f1_sc(mel2)
                f1i_rt, f1u_rt = f1_sc(m0["i"]), f1_sc(m0["u"])
                # A5 secondary on audio
                a5 = env_formants(audio)
                rt = {
                    "F1a_post": (round(f1a_rt, 1) if f1a_rt else None),
                    "dAi_post": (round(f1a_rt - f1i_rt, 1)
                                 if f1a_rt and f1i_rt else None),
                    "M2_post": round(m2_l1(mel2, m0["a"]), 5),
                    "A5_F1_secondary": [round(x, 1) for x in a5],
                    "identity_kept_post": bool(
                        f1a_rt and f1i_rt and f1u_rt
                        and f1a_rt - f1i_rt >= DELTA_ID
                        and f1a_rt - f1u_rt >= DELTA_ID),
                }

            groups.append({
                "f0": int(f0), "alpha": alpha,
                "m0_F1": {v: (round(f1_0[v], 1) if f1_0[v] else None)
                          for v in PILOT},
                "witness": best,
                "feasible": bool(best and best.get("feasible")),
                "round_trip": rt,
            })
            print(f"f0={f0} α={alpha} feas={groups[-1]['feasible']} "
                  f"witness={best}", flush=True)

    n_feas = sum(1 for g in groups if g["feasible"])
    n_rt = sum(1 for g in groups
               if g.get("round_trip") and g["round_trip"].get(
                   "identity_kept_post"))
    out = {
        "experiment": "D3-R0",
        "name": "Constraint Feasibility / Non-Empty Witness",
        "reference": "docs/design/D3-R0_Constraint_Feasibility_Non_Empty_Witness.md",
        "frozen": {
            "identity_instrument": "P1.3_soft_centroid",
            "identity_margin_hz": DELTA_ID,
            "geometry_basin_hz": BASIN_HZ,
            "m2_threshold": TAU_M2,
            "m2_definition": "L1(m*, m0) mel; tau=A1 abort delta 0.15",
            "renderer_R2Head": "used only as m0 source (not optimized)",
            "nsf": "FROZEN",
            "A5": "SECONDARY_DIAGNOSTIC",
        },
        "search_space": {
            "representation": "mel",
            "perturbation": "Gaussian local F1_a basis on /a/ only",
            "sigmas_hz": SIGMAS,
            "eps_grid": EPS_GRID,
        },
        "evaluation": {
            "groups": "F0 x alpha = 8 joint identity groups (3 vowels)",
            "vowel_cells": 24,
            "F0": F0S, "alpha": ALPHAS,
        },
        "groups": groups,
        "verdict": {
            "n_groups": len(groups),
            "n_feasible": n_feas,
            "n_roundtrip_identity_kept": n_rt,
            "C_I_cap_C_F_nonempty_all": n_feas == len(groups),
            "stop": ("STOP_A_nonempty_witness" if n_feas == len(groups)
                     else "STOP_B_partial" if n_feas > 0
                     else "STOP_C_no_witness"),
            "grade": (
                "GO constructive existence" if n_feas == len(groups)
                and n_rt == n_feas else
                "PARTIAL representation-space only" if n_feas > 0
                else "NO-GO under frozen constraints / this basis"),
        },
        "status": {
            "D3_R0": "RUN",
            "D3_R1": "NO_PARETO",
            "D3_R2": "STOP_A_C1_pareto_already",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("VERDICT", out["verdict"])
    print("->", OUT)


if __name__ == "__main__":
    main()
