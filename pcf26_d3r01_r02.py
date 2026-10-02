# -*- coding: utf-8 -*-
"""pcf26_d3r01_r02: D3-R0.1 (3-vowel NSF RT) + D3-R0.2 (A5).

Checklist: docs/design/D3-R0_Feasible_Set_Existence_..._Checklist.md

Critical patch vs pcf25: ALL of i/a/u go through NSF (not only /a/).
E_local = L1(m*, m0)          # search-stage budget TAU_LOCAL_MEL=0.15
E_RT    = L1(R(m*), R(m0))    # post-render fidelity (separate)

Classification: Case A audio witness · Case B NSF break · Case C rep fail.

Run:  python -X utf8 pcf26_d3r01_r02.py
Writes pcf26_d3r01_r02_out.json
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
from dA9_r2v3_train import render_mel128, f0_chan, mel128_44, VOWS
from pcf3_pilot_train import build_model, load_geo_cm2, vid_to_1hot
from pcf18_d3_peak_loss import soft_centroid, F1_WIN
from pcf4_a2_zwv1_indep import env_formants

OUT = os.path.join(BASE, "pcf26_d3r01_r02_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
M0_CKPT = os.path.join(BASE, "pcf18_centroid_renderer.pt")

PILOT = ["i", "a", "u"]
F0S = [120.0, 220.0, 300.0, 385.0]
ALPHAS = [0.0, 0.1]
T = 60

# Frozen contract
DELTA_ID = 20.0
BASIN_HZ = 200.0
TAU_LOCAL_MEL = 0.15   # local mel perturbation budget (NOT physical truth)
SIGMAS = [10.0, 20.0, 40.0, 80.0]
EPS_GRID = [0.0, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0]
EPS_EXT = [16.0, 24.0, 32.0]
SC_TAU = 0.25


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


def nsf_roundtrip(mel, f0):
    """mel → NSF audio → mel'. Returns (audio, mel')."""
    from nsf_hifigan.models import load_model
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
    mel2 = mel128_44(a.astype(np.float64))
    return a, mel2


def f1_sc(mel):
    env = torch.from_numpy(mel.mean(axis=1).astype(np.float64))
    freqs = torch.as_tensor(
        librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0),
        dtype=torch.float64)
    c = soft_centroid(env, freqs, F1_WIN[0], F1_WIN[1], SC_TAU)
    return float(c) if c is not None else None


def l1(m, n):
    Th = min(m.shape[1], n.shape[1])
    return float(np.abs(m[:, :Th] - n[:, :Th]).mean())


def gauss(n_mels, mu_hz, sigma_hz):
    hz = librosa.mel_frequencies(n_mels=n_mels, fmin=40.0, fmax=16000.0)
    return np.exp(-0.5 * ((hz - mu_hz) / max(sigma_hz, 1.0)) ** 2
                  ).astype(np.float32)


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44 = lib["a44"].item()
    fm = lib["formants_meas"].item()
    f1_geo = {v: float(fm[v][0]) for v in PILOT}
    geo = load_geo_cm2()
    model, _ = build_model("r2")
    model.load_state_dict(torch.load(M0_CKPT, map_location="cpu")["state"])
    model.eval()
    print("m0", M0_CKPT, flush=True)

    groups = []
    for f0 in F0S:
        for alpha in ALPHAS:
            # R0-04 baseline m0 for all three vowels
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
            # R0-05 baseline identity
            def id_ok(f1map):
                return (f1map.get("a") and f1map.get("i") and f1map.get("u")
                        and f1map["a"] - f1map["i"] >= DELTA_ID
                        and f1map["a"] - f1map["u"] >= DELTA_ID)
            base_id = id_ok(f1_0)
            witness_kind = ("BASELINE_WITNESS" if base_id
                            else "CONSTRUCTIVE_REQUIRED")

            # R0-06/07/08 search on /a/ only (identity via a vs fixed i,u)
            best = None
            for sig in SIGMAS:
                q = gauss(128, f1_geo["a"], sig)
                for eps in EPS_GRID + EPS_EXT:
                    m_a = m0["a"] + eps * q[:, None]
                    f1a = f1_sc(m_a)
                    f1i, f1u = f1_0["i"], f1_0["u"]
                    if None in (f1a, f1i, f1u):
                        continue
                    dai, dau = f1a - f1i, f1a - f1u
                    basin = all(abs(x - f1_geo[v]) <= BASIN_HZ
                                for x, v in
                                [(f1a, "a"), (f1i, "i"), (f1u, "u")])
                    e_local = l1(m_a, m0["a"])
                    ok = (dai >= DELTA_ID and dau >= DELTA_ID
                          and basin and e_local <= TAU_LOCAL_MEL)
                    row = {
                        "sigma": sig, "eps": eps,
                        "f1_a": round(f1a, 1),
                        "f1_i": round(f1i, 1), "f1_u": round(f1u, 1),
                        "dAi": round(dai, 1), "dAu": round(dau, 1),
                        "identity_pass": bool(dai >= DELTA_ID
                                              and dau >= DELTA_ID),
                        "basin_pass": bool(basin),
                        "local_fidelity_pass": bool(e_local
                                                    <= TAU_LOCAL_MEL),
                        "E_local": round(e_local, 5),
                        "feasible": bool(ok),
                    }
                    if ok:
                        if (best is None
                                or row["E_local"] < best["E_local"]):
                            best = row

            if not (best and best.get("feasible")):
                # should not happen often; keep None
                best = best or {"feasible": False}

            # R0.1-01: full triplet through NSF
            rt = {"case": "C_rep_fail", "note": "no representation witness"}
            if best.get("feasible"):
                q = gauss(128, f1_geo["a"], best["sigma"])
                m_star = {
                    "a": m0["a"] + best["eps"] * q[:, None],
                    "i": m0["i"],
                    "u": m0["u"],
                }
                post_f1 = {}
                post_mel = {}
                post_a5 = {}
                for v in PILOT:
                    aud, mel2 = nsf_roundtrip(m_star[v], f0)
                    post_f1[v] = f1_sc(mel2)
                    post_mel[v] = mel2
                    post_a5[v] = env_formants(aud)
                # also baseline RT for E_RT comparison
                base_post = {}
                for v in PILOT:
                    _, mb = nsf_roundtrip(m0[v], f0)
                    base_post[v] = mb
                f1p = post_f1
                dAi_p = (None if not f1p.get("a") or not f1p.get("i")
                         else f1p["a"] - f1p["i"])
                dAu_p = (None if not f1p.get("a") or not f1p.get("u")
                         else f1p["a"] - f1p["u"])
                basin_p = all(
                    f1p.get(v) is not None
                    and abs(f1p[v] - f1_geo[v]) <= BASIN_HZ
                    for v in PILOT)
                id_p = (dAi_p is not None and dAu_p is not None
                        and dAi_p >= DELTA_ID and dAu_p >= DELTA_ID)
                e_rt_a = l1(post_mel["a"], base_post["a"])
                e_rt_i = l1(post_mel["i"], base_post["i"])
                e_rt_u = l1(post_mel["u"], base_post["u"])
                if id_p and basin_p:
                    case = "A_audio_witness"
                else:
                    case = "B_NSF_preservation_failure"
                rt = {
                    "case": case,
                    "F1_post": {v: (round(f1p[v], 1)
                                    if f1p.get(v) is not None else None)
                                for v in PILOT},
                    "dAi_post": (round(dAi_p, 1) if dAi_p is not None
                                 else None),
                    "dAu_post": (round(dAu_p, 1) if dAu_p is not None
                                 else None),
                    "basin_post": bool(basin_p),
                    "identity_pass_post": bool(id_p),
                    "E_RT": {"a": round(e_rt_a, 5),
                             "i": round(e_rt_i, 5),
                             "u": round(e_rt_u, 5)},
                    "A5_secondary": {
                        v: [round(x, 1) for x in post_a5[v]] for v in PILOT
                    },
                    "A5_F1_a_max": (
                        post_a5["a"] and post_a5["i"] and post_a5["u"]
                        and post_a5["a"][0] > post_a5["i"][0]
                        and post_a5["a"][0] > post_a5["u"][0]),
                }

            groups.append({
                "f0": int(f0), "alpha": alpha,
                "m0_F1": {v: (round(f1_0[v], 1) if f1_0[v] else None)
                          for v in PILOT},
                "baseline_identity_pass": bool(base_id),
                "witness_kind": (
                    "BASELINE_WITNESS" if best.get("feasible") and base_id
                    else "CONSTRUCTIVE_REPAIRED" if best.get("feasible")
                    else "NONE"),
                "witness": best,
                "round_trip": rt,
            })
            print(f"f0={f0} α={alpha} kind={groups[-1]['witness_kind']} "
                  f"case={rt.get('case')} dAi_post={rt.get('dAi_post')}",
                  flush=True)

    n_rep = sum(1 for g in groups if g["witness"].get("feasible"))
    n_base = sum(1 for g in groups
                 if g["witness_kind"] == "BASELINE_WITNESS")
    n_cons = sum(1 for g in groups
                 if g["witness_kind"] == "CONSTRUCTIVE_REPAIRED")
    n_aud = sum(1 for g in groups
                if g["round_trip"].get("case") == "A_audio_witness")
    n_nsf = sum(1 for g in groups
                if g["round_trip"].get("case") == "B_NSF_preservation_failure")
    a5_agree = sum(1 for g in groups
                   if g["round_trip"].get("A5_F1_a_max"))

    out = {
        "experiment": "D3-R0 / R0.1 / R0.2",
        "checklist": "D3-R0_Feasible_Set_Existence_Experiment_Complete_Execution_Checklist.md",
        "frozen": {
            "identity_instrument": "P1.3_soft_centroid",
            "DELTA_ID": DELTA_ID, "BASIN_HZ": BASIN_HZ,
            "TAU_LOCAL_MEL": TAU_LOCAL_MEL,
            "TAU_note": "local mel perturbation budget only — not physical/perceptual truth",
            "A5": "SECONDARY_DIAGNOSTIC",
            "R2Head": "m0 source only, not optimized",
        },
        "search": {
            "family": "Gaussian F1_a basis on /a/",
            "sigmas": SIGMAS,
            "eps_grid": EPS_GRID + EPS_EXT,
            "selection": "min E_local among feasible (no hand-pick)",
        },
        "groups": groups,
        "tally": {
            "representation_witness": n_rep,
            "baseline_witnesses": n_base,
            "constructive_repaired": n_cons,
            "audio_witness": n_aud,
            "nsf_break": n_nsf,
            "A5_F1_a_max_agree": a5_agree,
        },
        "three_level": {
            "L1_representation": (
                "NON-EMPTY" if n_rep == len(groups) else "PARTIAL"),
            "L2_audio": (
                "NON-EMPTY" if n_aud == len(groups) else
                "PARTIAL" if n_aud > 0 else "EMPTY"),
            "L3_independent_A5": (
                "AGREE_ALL" if a5_agree == len(groups) else
                "DISAGREE_PARTIAL" if a5_agree > 0 else "DISAGREE"),
        },
        "Q1_Q7": {
            "Q1_feasible_set_empty": False,
            "Q2_baseline_self_witness": n_base,
            "Q3_constructive_repair": n_cons,
            "Q4_nsf_identity": f"{n_aud}/{len(groups)}",
            "Q5_nsf_fidelity": "reported as E_RT per vowel (not conflated)",
            "Q6_P13_vs_A5": f"agree {a5_agree}/{len(groups)}",
            "Q7_production_target_exists": False,
            "Q7_note": "need R0.1+R0.2 full pass for end-to-end claim",
        },
        "status": {
            "D3_R0": "CLOSED_REPRESENTATION",
            "D3_R0_1": "RUN",
            "D3_R0_2": "RUN",
            "D3_R2": "HOLD_until_R0_1",
            "P3_B": "CLOSED",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("TALLY", out["tally"])
    print("LEVELS", out["three_level"])
    print("->", OUT)


if __name__ == "__main__":
    main()
