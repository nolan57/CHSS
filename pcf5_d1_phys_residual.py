# -*- coding: utf-8 -*-
"""pcf5_d1_phys_residual: D-ladder D1 — Physical + A12-bounded neural residual.

Question (freeze §8.6): does an A12-bounded neural residual preserve the
F1 identity that D0 already proved on the physical→NSF path?

Not a quality experiment. Baseline = **D0**, not A2.

Path:
  mel_phys  = KL(geo-lib a44) mel          (same as D0)
  mel_neural= A2 R2Head(geo-lib a44)       (research residual source)
  mel_D1    = mel_phys + α * (mel_neural - mel_phys)   with α ≤ 0.3 (A12)
  → NSF → env_formants (independent; NOT IG-1)

Fixed: /a i u/, F0 {120, 385}, geo-lib a44, NSF, env_formants, T=60.
Sweep: α ∈ {0, 0.1, 0.2, 0.3}  (α=0 is exact D0).

Run:  python -X utf8 pcf5_d1_phys_residual.py
Writes pcf5_d1_out.json + pcf5_d1_{v}_f0{f0}_a{alpha}.wav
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

OUT = os.path.join(BASE, "pcf5_d1_out.json")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")
PILOT = ["i", "a", "u"]
F0S = [120.0, 385.0]
ALPHAS = [0.0, 0.1, 0.2, 0.3]   # A12 hard bound α ∈ [0, 0.3]
T = 60
A12_MAX = 0.3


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


def main():
    assert max(ALPHAS) <= A12_MAX + 1e-9
    geo = load_geo_cm2()
    a44_lib = np.load(os.path.join(BASE, "data_pipeline",
                                   "dA9_vowel_geo_lib.npz"),
                      allow_pickle=True)["a44"].item()

    model, _ = build_model("r2")
    model.load_state_dict(torch.load(A2_CKPT, map_location="cpu")["state"])
    model.eval()

    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop_fps = 44100 / cfg["hop_size"]

    # cache mels per (vowel, f0) so α=0 is exact D0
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

    results = {}
    for alpha in ALPHAS:
        results[str(alpha)] = {}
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
                if abs(alpha) < 1e-9 or abs(alpha - 0.3) < 1e-9:
                    sf.write(os.path.join(
                        BASE, f"pcf5_d1_{v}_f0{int(f0)}_a{alpha}.wav"),
                        a, 44100)
                forms[v] = env_formants(a)
            f1 = {v: forms[v][0] for v in PILOT if forms[v]}
            f2 = {v: forms[v][1] for v in PILOT if len(forms[v]) > 1}
            d1 = (f1.get("a", 0) > f1.get("i", 0)
                  and f1.get("a", 0) > f1.get("u", 0))
            d2 = (f2.get("i", 0) > f2.get("a", 0) > f2.get("u", 0))
            results[str(alpha)][str(int(f0))] = {
                "formants": {v: [round(x) for x in forms[v]] for v in PILOT},
                "F1_a_max": bool(d1),
                "F2_order": bool(d2),
            }
            print(f"α={alpha} f0={f0} d1={d1} d2={d2}",
                  {v: [round(x) for x in forms[v]] for v in PILOT},
                  flush=True)

    # D0 baseline (α=0)
    d0_f1_ok = all(
        results["0.0"][str(int(f0))]["F1_a_max"] for f0 in F0S)
    d1_f1_ok = all(
        results[str(A12_MAX)][str(int(f0))]["F1_a_max"] for f0 in F0S)

    out = {
        "gate": "D1 — Physical + A12-bounded neural residual → NSF → env_formants",
        "ladder": "D1 of D0–D3; baseline = D0 (not A2)",
        "question": "Does A12-bounded residual preserve D0 F1 identity?",
        "path": "mel = mel_phys + α*(mel_neural - mel_phys); α≤0.3 (A12)",
        "neural_source": "A2 R2Head (research residual only; not identity authority)",
        "acceptance": "independent env_formants only (NOT IG-1)",
        "alphas": ALPHAS,
        "results": results,
        "D0_baseline_F1_ok": bool(d0_f1_ok),
        "D1_alpha_0_3_F1_ok": bool(d1_f1_ok),
        "verdict": {
            "F1_identity_preserved_at_A12": bool(d1_f1_ok),
            "D1": (
                "PASS — physics identity + bounded residual coexist"
                if d1_f1_ok and d0_f1_ok
                else ("FAIL — residual destroys D0 identity even at α≤0.3"
                      if d0_f1_ok and not d1_f1_ok
                      else "SEE results — D0 baseline itself incomplete")),
        },
        "status": {
            "D0": "PASS_F1",
            "D1": "RUN",
            "D2_IG3": "NOT_RUN",
            "D3_peak_loss": "DEFERRED",
            "PCF-6": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("verdict", out["verdict"], "->", OUT)


if __name__ == "__main__":
    main()
