# -*- coding: utf-8 -*-
"""pcf7_component_replace: P1 F0-matrix + P2 Component Replacement Gate.

P1 — Component identity stability across realization conditions:
     /a i u/ × F0 {120,220,300,385} × α {0, 0.1} → IG-3.

P2 — Component Replacement Gate (headline):
     Replace ONLY Component-/a/ (geo-lib a → e geometry as A-v2).
     Require: /a/ moves  ·  /i/ /u/ UNCHANGED (isolation).
     This is the G4 engineering promise: replace one component without
     damaging the others.

Frozen baseline (D0–D2): geo-lib identity source, A12 residual cap 0.3,
identity = IG-3 survival, per-register hard gate, F2 not claimed.

Run:  python -X utf8 pcf7_component_replace.py
Writes pcf7_out.json + pcf7_{tag}_{v}_f0{f0}.wav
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

OUT = os.path.join(BASE, "pcf7_out.json")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
PILOT = ["i", "a", "u"]
F0S = [120.0, 220.0, 300.0, 385.0]
ALPHAS = [0.0, 0.1]          # observed safe band; D0–D2 frozen
T = 60
A12_MAX = 0.3
F1_TOL = 200.0               # IG-3 basin
ISO_F1_TOL = 50.0            # replacement isolation: /i/ /u/ |ΔF1|
ISO_MEL_TOL = 0.08           # replacement isolation: mel L1
MOVE_F1_MIN = 40.0           # /a/ must actually move when replaced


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


def nsf_mel(mel, f0):
    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop_fps = 44100 / cfg["hop_size"]
    Tm = mel.shape[1]
    tt = np.arange(Tm) / hop_fps
    fv = np.interp(tt, np.arange(100) / 100.0, np.full(100, f0))
    fv = np.where(fv > 0, fv, 0.0)
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(a).max()) * 0.8


def ig3_f1(forms, fm_lib):
    f1 = {v: forms[v][0] for v in PILOT if forms[v]}
    r1 = (f1.get("a", -1) > f1.get("i", -1)
          and f1.get("a", -1) > f1.get("u", -1))
    r2 = all(abs(f1[v] - float(fm_lib[v][0])) <= F1_TOL for v in PILOT
             if v in f1)
    return {"F1": f1, "R1": bool(r1), "R2": bool(r2), "PASS": bool(r1 and r2)}


def main():
    assert max(ALPHAS) <= A12_MAX + 1e-9
    geo = load_geo_cm2()          # cm2 * 1e4, index-aligned VOWS
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()   # m2-scale 44-seg
    fm_lib = lib["formants_meas"].item()

    model, _ = build_model("r2")
    model.load_state_dict(torch.load(A2_CKPT, map_location="cpu")["state"])
    model.eval()

    # Component table: vowel -> a44 vector (geometry authority)
    comp_base = {v: np.asarray(a44_lib[v], dtype=np.float32) for v in PILOT}
    # Replacement: Component-A(v2) uses /e/ geometry (clear positive control)
    comp_rep = dict(comp_base)
    comp_rep["a"] = np.asarray(a44_lib["e"], dtype=np.float32)

    def mel_phys_for(comp, v, f0):
        return render_mel128(render_kl_y16(comp[v], f0))

    def mel_neural_for(comp, v, f0):
        vi = VOWS.index(v)
        # residual sees the *component* a44 (geo scale *1e4)
        a44 = (comp[v] * 1e4)[None, :].repeat(T, 0)
        f_s = f0_chan(np.full(100, f0), T)[0, :T]
        X = np.concatenate([a44.T, f_s[None, :]], 0)[None]
        Z = torch.zeros(1, T, 32)
        Vt = torch.from_numpy(
            vid_to_1hot(np.full(T, vi, np.int64), T)[None]).float()
        with torch.no_grad():
            return model(torch.from_numpy(X).float(), Z, Vt).numpy()[0]

    def render_all(comp, tag, alphas, f0s):
        """Returns results[alpha][f0][v] = {formants, mel, audio}."""
        out = {}
        for alpha in alphas:
            out[alpha] = {}
            for f0 in f0s:
                out[alpha][f0] = {}
                for v in PILOT:
                    mp = mel_phys_for(comp, v, f0)
                    mn = mel_neural_for(comp, v, f0)
                    Th = min(mp.shape[1], mn.shape[1])
                    mel = mp[:, :Th] + alpha * (mn[:, :Th] - mp[:, :Th])
                    a = nsf_mel(mel, f0)
                    forms = env_formants(a)
                    fname = f"pcf7_{tag}_{v}_f0{int(f0)}_a{alpha}.wav"
                    sf.write(os.path.join(BASE, fname), a, 44100)
                    out[alpha][f0][v] = {
                        "formants": [round(x) for x in forms],
                        "mel": mel[:, :Th],
                        "wav": fname,
                    }
                    print(f"{tag} α={alpha} f0={f0} {v} {out[alpha][f0][v]['formants']}",
                          flush=True)
        return out

    # ── P1 Component Identity Contract (F0 matrix) ──
    base = render_all(comp_base, "base", ALPHAS, F0S)
    p1 = {}
    for alpha in ALPHAS:
        p1[str(alpha)] = {}
        for f0 in F0S:
            forms = {v: base[alpha][f0][v]["formants"] for v in PILOT}
            g = ig3_f1(forms, fm_lib)
            p1[str(alpha)][str(int(f0))] = g
            print(f"P1 IG-3 α={alpha} f0={f0} {g['PASS']}", flush=True)
    p1_all = all(p1[str(a)][str(int(f))]["PASS"]
                 for a in ALPHAS for f in F0S)

    # ── P2 Component Replacement Gate ──
    rep = render_all(comp_rep, "repA", ALPHAS, F0S)
    p2_rows = []
    for alpha in ALPHAS:
        for f0 in F0S:
            for v in PILOT:
                fb = base[alpha][f0][v]["formants"]
                fr = rep[alpha][f0][v]["formants"]
                dF1 = abs(fb[0] - fr[0]) if fb and fr else 999.0
                mb = base[alpha][f0][v]["mel"]
                mr = rep[alpha][f0][v]["mel"]
                Th = min(mb.shape[1], mr.shape[1])
                mel_d = float(np.abs(mb[:, :Th] - mr[:, :Th]).mean())
                if v == "a":
                    ok = dF1 >= MOVE_F1_MIN
                    rule = f"REPLACED: |ΔF1|≥{MOVE_F1_MIN}"
                else:
                    ok = (dF1 <= ISO_F1_TOL) and (mel_d <= ISO_MEL_TOL)
                    rule = f"ISOLATED: |ΔF1|≤{ISO_F1_TOL} and melΔ≤{ISO_MEL_TOL}"
                p2_rows.append({
                    "alpha": alpha, "f0": int(f0), "vowel": v,
                    "F1_base": round(fb[0], 1) if fb else None,
                    "F1_rep": round(fr[0], 1) if fr else None,
                    "abs_dF1": round(dF1, 1),
                    "mel_L1": round(mel_d, 5),
                    "pass": bool(ok), "rule": rule,
                })
                print(f"P2 {v} α={alpha} f0={f0} dF1={dF1:.1f} "
                      f"mel={mel_d:.4f} {'OK' if ok else 'FAIL'}", flush=True)
    p2_pass = all(r["pass"] for r in p2_rows)
    a_ok = all(r["pass"] for r in p2_rows if r["vowel"] == "a")
    iu_ok = all(r["pass"] for r in p2_rows if r["vowel"] != "a")

    out = {
        "gate": "PCF-7 Component Identity Contract + Replacement Gate",
        "frozen_baseline": "D0-D2 (geo-lib, A12 eng budget, IG-3 identity, per-register ABORT)",
        "P1_identity_contract": {
            "grid": {"vowels": PILOT, "F0": F0S, "alpha": ALPHAS},
            "IG3": "R1 F1(a)max + R2 F1 basin 200Hz",
            "matrix": p1,
            "all_pass": bool(p1_all),
        },
        "P2_replacement": {
            "operation": "Component-A(v2) := geo-lib /e/ geometry; /i/ /u/ untouched",
            "G4_promise": "replace one component without damaging the others",
            "rules": {
                "a": f"|ΔF1| ≥ {MOVE_F1_MIN} Hz (must move)",
                "i_u": f"|ΔF1| ≤ {ISO_F1_TOL} Hz AND mel L1 ≤ {ISO_MEL_TOL}",
            },
            "rows": p2_rows,
            "a_moved": bool(a_ok),
            "i_u_isolated": bool(iu_ok),
            "G4_PASS": bool(p2_pass),
        },
        "verdict": {
            "P1_F0_matrix": "PASS" if p1_all else "FAIL",
            "P2_replacement_G4": "PASS" if p2_pass else "FAIL",
            "componentization": (
                "HOLD — identity is independently replaceable"
                if p2_pass else "FAIL — replacement not isolated"),
        },
        "status": {
            "P0_D0_D2": "CLOSED",
            "P1_contract": "RUN",
            "P2_replacement": "RUN",
            "P3_personalization": "LOCKED_until_P2",
            "P4_continuous": "NOT_RUN",
            "P5_D3": "DEFERRED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("VERDICT", out["verdict"], "->", OUT)


if __name__ == "__main__":
    main()
