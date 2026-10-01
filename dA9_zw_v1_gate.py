# -*- coding: utf-8 -*-
"""dA9_zw_v1_gate: ZW-V1 Vowel Intervention Gate (renderer-pluggable).

Holds speaker/F0/duration/source/seed/L4 fixed; varies ONLY the vowel
primitive (/i/ /a/ /u/). Requires, on the FINAL audio:
  direction 1: F1(a) > F1(i)  and  F1(a) > F1(u)
  direction 2: F2(i) > F2(a) > F2(u)
plus human ABX at production tier (machine directions are the v0 gate).

Backends (renderer-pluggable, same interface render_fn(vowel) -> y16):
  kl  — R0 baseline, current smoothed-KL (registered first run: FAIL
        expected per Z1 — this IS the baseline data)
  webster / fdtd / neural — registered slots (ZW arbitration R1/R2)

Usage: python -X utf8 dA9_zw_v1_gate.py [--backend kl]
Writes dA9_zw_v1_<backend>_out.json.
"""
import argparse
import json
import os
import sys

import numpy as np
import torch
import librosa
import soundfile as sf
from scipy.signal import resample_poly

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide     # noqa: E402
from tract.source_interface import (           # noqa: E402
    lf_flow, lf_to_lattice, ENGINE_RATE)
from dA9_render_hybrid import NSF_DIR, VOCAB, load_models  # noqa: E402
from dA9_l4v4_train import mel128_44, f0_chan  # noqa: E402
from dA9_l4v5_train import UNetFiLM            # noqa: E402
import dA9_primitives as P                     # noqa: E402

OUT_FMT = "dA9_zw_v1_{backend}_out.json"
SR = 16000
F0 = 120.0
T = 60
VOWELS = ["i", "a", "u"]


def render_kl(core, mean_emb, wg, vowel, f0_track, T):
    P.VOCAB = VOCAB
    phones = [vowel] * T
    a_by = P.solve_targets([vowel], core, mean_emb, F0)
    a44 = np.clip(P.trajectory(phones, a_by, T), 0.3e-4, None)
    nlat = int(round(0.01 * wg.sample_rate))
    n16f = int(round(0.01 * ENGINE_RATE))
    u_g, _ = lf_flow(F0, 0.5, 0.4, 0.5, 0.5, 0.3, T * 160, noise_bias=-6.0)
    u = u_g.detach().numpy().ravel()
    rows = np.stack([u[t * n16f:(t + 1) * n16f] for t in range(T)])
    u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
    p = wg(torch.from_numpy(a44).float(), u_lat)
    p16 = torch.nn.functional.interpolate(
        p.unsqueeze(1), size=n16f, mode="linear",
        align_corners=False).squeeze(1).detach().numpy()
    return np.concatenate(p16)[:T * n16f], a44


def vocode(y16, f0_track, model, vae):
    sys.path.insert(0, r"D:\Docs\DDSP-SVC")
    from nsf_hifigan.models import load_model          # noqa: E402
    from nsf_hifigan.nvSTFT import STFT                # noqa: E402
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    y44 = resample_poly(y16, 441, 160).astype(np.float32)
    stft = STFT(sr=44100, n_mels=128, n_fft=2048, win_size=2048,
                hop_length=512, fmin=40.0, fmax=16000.0)
    mel128 = stft.get_mel(torch.from_numpy(y44[None, :]))[0].numpy()
    m_ln = mel128_44(y44.astype(np.float64))
    Th = min(mel128.shape[1], m_ln.shape[1])
    T = len(f0_track)
    with torch.no_grad():
        mu, _ = vae.encode(torch.zeros(T, 1, 6), torch.zeros(T, 32))
        zz = mu.squeeze(1).numpy().astype(np.float32)
    delta_in = np.stack([m_ln[:, :Th],
                         np.broadcast_to(f0_chan(f0_track, Th),
                                         (128, Th))])[None]
    Z = np.array([np.interp(np.arange(Th) / 86.133,
                            np.arange(T) / 100.0, zz[:, c])
                  for c in range(32)], dtype=np.float32)[None]
    with torch.no_grad():
        delta = model(torch.from_numpy(delta_in).float(),
                      torch.from_numpy(Z).float()).numpy()[0, 0]
    k = 3
    pad = np.pad(delta, ((0, 0), (k // 2, k // 2)), mode="edge")
    delta = np.stack([pad[:, i:i + delta.shape[1]]
                      for i in range(k)]).mean(0)
    e128 = librosa.mel_frequencies(n_mels=130, fmin=40.0, fmax=16000.0)
    centers128 = (e128[:-2] + e128[2:]) / 2
    delta = np.where((centers128 <= 8000.0)[:, None], delta, 0.0)
    delta = np.clip(delta, -4.0, 4.0)
    spliced = mel128[:, :Th] + delta
    hop_fps = 44100 / cfg["hop_size"]
    tt = np.arange(Th) / hop_fps
    fv = np.interp(tt, np.arange(len(f0_track)) / 100.0, f0_track)
    fv = np.where(fv > 0, fv, 0.0)
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    with torch.no_grad():
        audio = gen(torch.from_numpy(spliced[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(audio).max()) * 0.8


def env_formants(audio, sr=44100, t_center=0.30, n_form=2, floor_db=20.0):
    import librosa as lb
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="kl",
                    choices=["kl", "webster", "fdtd", "neural"])
    args = ap.parse_args()
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    ck = torch.load("l4_completion_v6.pt", map_location="cpu")
    model = UNetFiLM()
    model.load_state_dict(ck["state"])
    model.eval()
    f0_track = np.full(T, F0)
    forms = {}
    for v in VOWELS:
        y16, a44 = render_kl(core, mean_emb, wg, v, f0_track, T)
        audio = vocode(y16, f0_track, model, vae)
        sf.write(f"dA9_zwv1_{args.backend}_{v}.wav", audio, 44100)
        forms[v] = env_formants(audio)
        print(v, forms[v], flush=True)
    d1 = forms["a"][0] > forms["i"][0] and forms["a"][0] > forms["u"][0]
    d2 = forms["i"][1] > forms["a"][1] > forms["u"][1]
    out = {"gate": "ZW-V1 vowel intervention gate (R0 baseline)",
           "backend": args.backend,
           "fixed": "speaker/F0(120)/duration/source/seed/L4-v6",
           "varied": "vowel primitive only",
           "formants": {v: [round(f) for f in forms[v]] for v in VOWELS},
           "direction_1_F1(a)_max": bool(d1),
           "direction_2_F2(i)>F2(a)>F2(u)": bool(d2),
           "verdict": ("PASS — renderer carries the vowel intervention"
                       if d1 and d2 else
                       "FAIL — renderer does not carry the vowel "
                       "intervention (registered R0 baseline; Z1 "
                       "three-layer localization applies)")}
    json.dump(out, open(OUT_FMT.format(backend=args.backend),
                        "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(out["verdict"])


if __name__ == "__main__":
    main()
