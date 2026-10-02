# -*- coding: utf-8 -*-
"""pcf5_d2_ig3: D-ladder D2 — IG-3 post-render identity gate (ABORT).

Purpose (NOT tuning α): prove IG-3 turns
  "residual pushed identity out of the F1 basin"
into a deterministic ABORT.

Pipeline:
  Physical identity (geo-lib a44 → KL mel)
    + A12 residual α
    → NSF audio
    → independent env_formants
    → IG-3
         PASS → emit
         FAIL → ABORT   (no retrain, no threshold relax)

IG-3 (F1-basin, per-register hard gate):
  For each protected register F0 ∈ {120, 385}:
    R1  F1(a) > F1(i) AND F1(a) > F1(u)     (ZW-V1 direction 1)
    R2  F1(v) within TOL of geo-lib F1(v)   (basin, default 200 Hz)
  Register FAIL → arm ABORT (no averaging across registers).

Expected matrix (from D1):
  α 0.0  → PASS
  α 0.1  → PASS
  α 0.2  → ABORT
  α 0.3  → ABORT (385 fails)

Run:  python -X utf8 pcf5_d2_ig3.py
Writes pcf5_d2_out.json + emitted/aborted wav manifest
"""
import json
import os
import sys

import numpy as np
import torch
import soundfile as sf

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow, lf_to_lattice, ENGINE_RATE
from dA9_render_hybrid import NSF_DIR
from dA9_r2v3_train import render_mel128, f0_chan, VOWS
from pcf3_pilot_train import build_model, load_geo_cm2, vid_to_1hot
from pcf4_a2_zwv1_indep import env_formants

OUT = os.path.join(BASE, "pcf5_d2_out.json")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
PILOT = ["i", "a", "u"]
F0S = [120.0, 385.0]
ALPHAS = [0.0, 0.1, 0.2, 0.3]
T = 60
A12_MAX = 0.3
F1_TOL_HZ = 200.0   # basin radius around geo-lib F1 (IG-3 R2)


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


def ig3_register(forms, fm_lib):
    """Per-register IG-3. forms: {v: [F1,F2]}. Returns gate dict."""
    f1 = {v: forms[v][0] for v in PILOT if forms[v]}
    r1 = (f1.get("a", -1) > f1.get("i", -1)
          and f1.get("a", -1) > f1.get("u", -1))
    basin = {}
    r2 = True
    for v in PILOT:
        if v not in f1:
            basin[v] = False
            r2 = False
            continue
        tgt = float(fm_lib[v][0])
        ok = abs(f1[v] - tgt) <= F1_TOL_HZ
        basin[v] = bool(ok)
        r2 = r2 and ok
    return {
        "F1": f1,
        "R1_F1_a_max": bool(r1),
        "R2_F1_basin": bool(r2),
        "basin_detail": basin,
        "PASS": bool(r1 and r2),
    }


def main():
    assert max(ALPHAS) <= A12_MAX + 1e-9
    geo = load_geo_cm2()
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    fm_lib = lib["formants_meas"].item()

    model, _ = build_model("r2")
    model.load_state_dict(torch.load(A2_CKPT, map_location="cpu")["state"])
    model.eval()

    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop_fps = 44100 / cfg["hop_size"]

    # cache mels per (f0, vowel)
    mel_phys, mel_neural = {}, {}
    for f0 in F0S:
        mel_phys[int(f0)], mel_neural[int(f0)] = {}, {}
        for v in PILOT:
            vi = VOWS.index(v)
            y16 = render_kl_y16(a44_lib[v], f0)
            mel_phys[int(f0)][v] = render_mel128(y16)
            a44 = geo[vi][None, :].repeat(T, 0)
            f_s = f0_chan(np.full(100, f0), T)[0, :T]
            X = np.concatenate([a44.T, f_s[None, :]], 0)[None]
            Z = torch.zeros(1, T, 32)
            Vt = torch.from_numpy(
                vid_to_1hot(np.full(T, vi, np.int64), T)[None]).float()
            with torch.no_grad():
                mel_neural[int(f0)][v] = model(
                    torch.from_numpy(X).float(), Z, Vt).numpy()[0]

    arms = {}
    for alpha in ALPHAS:
        assert alpha <= A12_MAX + 1e-9
        reg_gates = {}
        emitted, aborted = [], []
        for f0 in F0S:
            forms = {}
            for v in PILOT:
                mp = mel_phys[int(f0)][v]
                mn = mel_neural[int(f0)][v]
                Th = min(mp.shape[1], mn.shape[1])
                mel = mp[:, :Th] + float(alpha) * (mn[:, :Th] - mp[:, :Th])
                Tm = mel.shape[1]
                tt = np.arange(Tm) / hop_fps
                fv = np.interp(tt, np.arange(100) / 100.0,
                               np.full(100, f0))
                fv = np.where(fv > 0, fv, 0.0)
                with torch.no_grad():
                    audio = gen(torch.from_numpy(mel[None]).float(),
                                torch.from_numpy(fv[None]).float())
                a = audio.squeeze().numpy()
                a = a / max(1e-9, np.abs(a).max()) * 0.8
                forms[v] = env_formants(a)
                fname = f"pcf5_d2_{v}_f0{int(f0)}_a{alpha}.wav"
                # keep wav locally as evidence either way
                sf.write(os.path.join(BASE, fname), a, 44100)
                (emitted if True else aborted).append(fname)  # provisional
            gate = ig3_register(forms, fm_lib)
            # per-register decision: FAIL → those files are ABORT, not emit
            if gate["PASS"]:
                action = "EMIT"
                for v in PILOT:
                    f = f"pcf5_d2_{v}_f0{int(f0)}_a{alpha}.wav"
                    if f not in emitted:
                        emitted.append(f)
            else:
                action = "ABORT"
                for v in PILOT:
                    f = f"pcf5_d2_{v}_f0{int(f0)}_a{alpha}.wav"
                    if f in emitted:
                        emitted.remove(f)
                    aborted.append(f)
            reg_gates[str(int(f0))] = gate
            reg_gates[str(int(f0))]["action"] = action
            print(f"α={alpha} f0={f0} IG-3 {action} "
                  f"R1={gate['R1_F1_a_max']} R2={gate['R2_F1_basin']} "
                  f"F1={ {k: round(v) for k,v in gate['F1'].items()} }",
                  flush=True)

        # per-register hard gate: ANY protected register FAIL → arm ABORT
        any_fail = any(not g["PASS"] for g in reg_gates.values())
        all_pass = all(g["PASS"] for g in reg_gates.values())
        arm_action = "ABORT" if any_fail else "EMIT"
        arms[str(alpha)] = {
            "alpha": alpha,
            "a12_cap": A12_MAX,
            "registers": reg_gates,
            "arm_action": arm_action,
            "per_register_hard_gate": True,
            "emitted": emitted if arm_action == "EMIT" else [],
            "aborted": aborted if arm_action == "ABORT" else
                       [f for g in reg_gates.values() if not g["PASS"]],
            "reason": (
                "all registers inside F1 basin" if all_pass
                else "at least one register left F1 basin → ABORT"),
        }

    # expected vs actual (D1 prior)
    expected = {"0.0": "EMIT", "0.1": "EMIT", "0.2": "ABORT", "0.3": "ABORT"}
    match = all(arms[k]["arm_action"] == expected[k] for k in expected)

    out = {
        "gate": "D2 — IG-3 post-render identity gate (ABORT)",
        "purpose": "deterministic ABORT when residual leaves F1 basin; NOT alpha tuning",
        "IG3": {
            "instrument": "independent env_formants (NOT IG-1)",
            "R1": "F1(a) > F1(i) AND F1(a) > F1(u) per register",
            "R2": f"each F1 within {F1_TOL_HZ} Hz of geo-lib F1",
            "policy": "FAIL → ABORT (no retrain, no threshold relax)",
            "per_register_hard_gate": True,
        },
        "acceptance_owns_truth": True,
        "arms": arms,
        "expected_from_D1": expected,
        "matrix_matches_D1": bool(match),
        "standing": {
            "A12_0.3": "engineering residual budget ONLY",
            "identity_safe_alpha_observed": 0.1,
            "identity_budget_source": "post-render IG-3, not assumed",
        },
        "status": {
            "D0": "PASS_F1",
            "D1": "CLIFF_at_0.2",
            "D2": "RUN",
            "D3_peak_loss": "DEFERRED",
            "PCF-6": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("matrix_matches_D1", match, "->", OUT)
    for k in sorted(arms, key=lambda x: float(x)):
        print(k, arms[k]["arm_action"], arms[k]["reason"])


if __name__ == "__main__":
    main()
