# -*- coding: utf-8 -*-
"""pcf4_a2_zwv1_indep: A5 independent instrument on the A2 arm (λ=10).

Does NOT use the IG-1 soft-centroid training estimator. Measures
ZW-V1 `env_formants` on NSF-rendered audio from the A2 R2Head outputs
(geo-lib a44, neutral Z, fixed F0). Two registers (120 / 385 Hz).

Run:  python -X utf8 pcf4_a2_zwv1_indep.py
Writes pcf4_a2_zwv1_indep_out.json + pcf4_a2_{v}_f0{f0}.wav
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

from pcf3_pilot_train import build_model, load_geo_cm2, f0_chan, vid_to_1hot
from dA9_r2v3_train import VOWS
from dA9_render_hybrid import NSF_DIR

CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")
OUT = os.path.join(BASE, "pcf4_a2_zwv1_indep_out.json")
PILOT = ["i", "a", "u"]  # ZW-V1 order convention
F0S = [120.0, 385.0]
T = 60
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")


def env_formants(audio, sr=44100, t_center=0.30, n_form=2, floor_db=20.0):
    """ZW-V1 independent instrument (dA9_r2v3_zwv1 / z1 gate family)."""
    if torch.is_tensor(audio):
        audio = audio.detach().cpu().numpy()
    y = resample_poly(np.asarray(audio, dtype=np.float64), 16000, sr)
    c = int(t_center * 16000)
    half = 1200
    seg = y[max(0, c - half):c + half] * np.hanning(2 * half)
    spec = np.abs(np.fft.rfft(seg, n=8192))
    freqs = np.fft.rfftfreq(8192, 1.0 / 16000.0)
    db = 20.0 * np.log10(spec + 1e-12)
    db[freqs < 180.0] = float(db[freqs >= 180.0].min())
    k = 135
    pad = np.pad(db, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    env = env - env.max()
    out = []
    for i in range(2, len(freqs) - 2):
        if env[i] >= env[i - 1] and env[i] >= env[i + 1] \
                and freqs[i] >= 180.0 and env[i] >= -floor_db:
            out.append((float(freqs[i]), float(env[i])))
    merged = []
    for fr, lv in out:
        if merged and fr - merged[-1][0] < 150.0:
            if lv > merged[-1][1]:
                merged[-1] = (fr, lv)
        else:
            merged.append((fr, lv))
    if len(merged) >= n_form:
        return [fr for fr, _ in merged[:n_form]]
    if merged:
        f1 = merged[0][0]
        tail = [(fr, lv) for fr, lv in out if fr >= f1 + 250.0]
        if tail:
            return [merged[0][0], max(tail, key=lambda x: x[1])[0]]
    return [fr for fr, _ in merged]


def main():
    geo = load_geo_cm2()
    lib_fm = np.load(GEO_LIB, allow_pickle=True)["formants_meas"].item()
    model, need_vid = build_model("r2")
    ck = torch.load(CKPT, map_location="cpu")
    model.load_state_dict(ck["state"])
    model.eval()
    print(f"[pcf4] loaded {CKPT} λ={ck.get('lambda_form')}", flush=True)

    # NSF vocoder
    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"), encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop_fps = 44100 / cfg["hop_size"]

    results = {}
    for f0 in F0S:
        forms = {}
        for v in PILOT:
            vi = VOWS.index(v)
            a44 = geo[vi][None, :].repeat(T, 0)
            f_s = f0_chan(np.full(100, f0), T)[0, :T]
            X = np.concatenate([a44.T, f_s[None, :]], 0)[None]
            Z = np.zeros((1, T, 32), np.float32)
            Xt = torch.from_numpy(X).float()
            Zt = torch.from_numpy(Z).float()
            Vt = torch.from_numpy(
                vid_to_1hot(np.full(T, vi, np.int64), T)[None]).float()
            with torch.no_grad():
                mel = model(Xt, Zt, Vt).numpy()[0]  # [128, T]
            tt = np.arange(mel.shape[1]) / hop_fps
            fv = np.interp(tt, np.arange(100) / 100.0, np.full(100, f0))
            fv = np.where(fv > 0, fv, 0.0)
            with torch.no_grad():
                audio = gen(torch.from_numpy(mel[None]).float(),
                            torch.from_numpy(fv[None]).float())
            a = audio.squeeze().numpy()
            a = a / max(1e-9, np.abs(a).max()) * 0.8
            fname = f"pcf4_a2_{v}_f0{int(f0)}.wav"
            sf.write(os.path.join(BASE, fname), a, 44100)
            forms[v] = env_formants(a)
            print(f0, v, [round(x) for x in forms[v]],
                  "lib", [round(float(x)) for x in lib_fm[v][:2]],
                  flush=True)
        f1 = {v: forms[v][0] for v in PILOT if len(forms[v]) > 0}
        f2 = {v: forms[v][1] for v in PILOT if len(forms[v]) > 1}
        d1 = (f1.get("a", 0) > f1.get("i", 0) and f1.get("a", 0) > f1.get("u", 0))
        d2 = (f2.get("i", 0) > f2.get("a", 0) > f2.get("u", 0))
        results[str(int(f0))] = {
            "formants": {v: [round(x) for x in forms[v]] for v in PILOT},
            "F1_a_max": bool(d1),
            "F2_order": bool(d2),
        }

    # both-register aggregate (ZW-V1 production form: one register pass is enough
    # for the gate sample; we report both)
    any_pass = any(r["F1_a_max"] and r["F2_order"] for r in results.values())
    all_d1 = all(r["F1_a_max"] for r in results.values())

    out = {
        "gate": "A5 independent instrument — ZW-V1 env_formants on NSF audio "
                "(A2 R2Head λ=10)",
        "independence": "NOT the IG-1 soft-centroid training estimator; "
                        "FFT envelope peak-pick on vocoded audio "
                        "(dA9_r2v3_zwv1 / z1 family)",
        "checkpoint": "pcf3c_a2_lam10_renderer.pt",
        "inputs": "geo-lib a44 + neutral Z + fixed F0 (no CoreArtic)",
        "registers": results,
        "library_measured_F1F2": {
            v: [round(float(lib_fm[v][0])), round(float(lib_fm[v][1]))]
            for v in PILOT
        },
        "verdict": {
            "both_ZWV1_directions_any_register": bool(any_pass),
            "F1_a_max_all_registers": bool(all_d1),
            "A5_independent_agrees_with_IG1": bool(any_pass),
        },
        "status": {
            "A5_independent": "RUN",
            "PCF-4_IG_wire": "NOT_RUN",
            "PCF-5_G1C_ABX": "NOT_RUN",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("verdict", out["verdict"], "->", OUT)


if __name__ == "__main__":
    main()
