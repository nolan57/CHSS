# -*- coding: utf-8 -*-
"""dA9_zwv1_soprano: 385 Hz carrier arbitration (option a) — the register
where Cantonese 027 was intelligible. Same real-geometry library targets,
same L4-v6 + NSF chain; F0 raised to the 385 Hz soprano register for BOTH
the render and the measurement.

Arbitration question: in the register where the chain has already
demonstrated word intelligibility, do real-geometry targets carry FULL
vowel contrast (F1 ordering + F2 ordering + differentiation)?

Writes dA9_zwv1_soprano_out.json.
"""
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
from dA9_render_hybrid import NSF_DIR, load_models  # noqa: E402
from dA9_l4v4_train import mel128_44, f0_chan  # noqa: E402
from dA9_l4v5_train import UNetFiLM            # noqa: E402
import dA9_schedule as S                       # noqa: E402

OUT = "dA9_zwv1_soprano_out.json"
SR = 16000
F0 = 385.0
T = 60
VOWELS = ["i", "a", "u"]
LIB = np.load(os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz"),
              allow_pickle=True)


def render_kl_geolib(core, vae, ad, wg, vowel, f0_track, T):
    a44 = np.clip(LIB["a44"].item()[vowel].astype(np.float32),
                  0.3e-4, None)
    a44 = np.tile(a44[None, :], (T, 1))
    nlat = int(round(0.01 * wg.sample_rate))
    n16f = int(round(0.01 * ENGINE_RATE))
    voiced = f0_track > 0
    u_g, _ = lf_flow(F0, 0.5, 0.4, 0.5, 0.5, 0.3, T * 160, noise_bias=-6.0)
    u = u_g.detach().numpy().ravel()
    rows = np.stack([u[t * 160:(t + 1) * 160] for t in range(T)])
    u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
    p = wg(torch.from_numpy(a44).float(), u_lat)
    p16 = torch.nn.functional.interpolate(
        p.unsqueeze(1), size=n16f, mode="linear",
        align_corners=False).squeeze(1).detach().numpy()
    return np.concatenate(p16)[:T * 160]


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
    if torch.is_tensor(audio):
        audio = audio.detach().cpu().numpy()
    y = resample_poly(np.asarray(audio, dtype=np.float64), 16000, sr)
    c = int(t_center * 16000)
    half = 1200
    seg = y[max(0, c - half):c + half] * np.hanning(2 * half)
    spec = np.abs(np.fft.rfft(seg, n=8192))
    freqs = np.fft.rfftfreq(8192, 1.0 / 16000.0)
    db = 20.0 * np.log10(spec + 1e-12)
    db[freqs < 2.0 * F0] = float(db[freqs >= 2.0 * F0].min())
    k = 135
    pad = np.pad(db, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    env = env - env.max()
    out = []
    for i in range(2, len(freqs) - 2):
        if env[i] >= env[i - 1] and env[i] >= env[i + 1] \
                and freqs[i] >= 2.0 * F0 and env[i] >= -floor_db:
            out.append((float(freqs[i]), float(env[i])))
    merged = []
    for fr, lv in out:
        if merged and fr - merged[-1][0] < 250.0:
            if lv > merged[-1][1]:
                merged[-1] = (fr, lv)
        else:
            merged.append((fr, lv))
    if len(merged) >= n_form:
        return [fr for fr, _ in merged[:n_form]]
    if merged:
        f1 = merged[0][0]
        tail = [(fr, lv) for fr, lv in out if fr >= f1 + 300.0]
        if tail:
            return [merged[0][0], max(tail, key=lambda x: x[1])[0]]
    return [fr for fr, _ in merged]


def main():
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    ck = torch.load("l4_completion_v6.pt", map_location="cpu")
    model = UNetFiLM()
    model.load_state_dict(ck["state"])
    model.eval()
    f0_track = np.full(T, F0)
    forms = {}
    for v in VOWELS:
        y16 = render_kl_geolib(core, vae, ad, wg, v, f0_track, T)
        audio = vocode(y16, f0_track, model, vae)
        sf.write(f"dA9_sop_{v}.wav", audio, 44100)
        forms[v] = env_formants(audio)
        print(v, [round(f) for f in forms[v]], flush=True)
    d1 = forms["a"][0] > forms["i"][0] and forms["a"][0] > forms["u"][0]
    d2 = forms["i"][1] > forms["a"][1] > forms["u"][1]
    meas = {v: [round(float(LIB["formants_meas"].item()[v][0])),
                round(float(LIB["formants_meas"].item()[v][1]))]
            for v in VOWELS}
    out = {"gate": "ZW-V1 — 385 Hz soprano carrier arbitration "
                   "(real-geometry targets, R0 KL + L4-v6)",
           "carrier_register": "385 Hz (the register where Cantonese 027 "
                               "carried 5 genuinely-heard words)",
           "formants": {v: [round(f) for f in forms[v]] for v in VOWELS},
           "library_measured_F1F2": meas,
           "direction_1_F1(a)_max": bool(d1),
           "direction_2_F2(i)>F2(a)>F2(u)": bool(d2),
           "verdict": ("PASS — at the demonstrated register the "
                       "real-geometry chain carries full vowel contrast"
                       if d1 and d2 else
                       "PARTIAL/FAIL — see directions")}
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(out["verdict"])


if __name__ == "__main__":
    main()
