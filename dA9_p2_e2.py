# -*- coding: utf-8 -*-
"""dA9_p2_e2: P2 Phase-E2 — exemplar/cluster vowel-target substitution
through the FULL final chain (KL render + L4-v6 + shared NSF), replacing
mean targets with the P1-arbiter-selected extreme exemplars.

Arms: /i/ /a/ /u/ (+ /e/ /o/ for coverage), 385 Hz soprano carrier (the
demonstrated register) AND 120 Hz male (compression stress test).

Writes dA9_p2_e2_out.json + dA9_e2_{v}_{reg}.wav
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
import dA9_target_arbiter as TA                # noqa: E402  (reuses B2 build)

OUT = "dA9_p2_e2_out.json"
SR = 16000
REGISTERS = {"soprano": 385.0, "male": 120.0}
VOWELS = ["i", "a", "u", "e", "o"]


def render_kl(core, vae, ad, wg, a44_44, f0_track, T):
    a44 = np.clip(np.tile(a44_44[None, :], (T, 1)).astype(np.float32),
                  0.3e-4, None)
    nlat = int(round(0.01 * wg.sample_rate))
    n16f = int(round(0.01 * ENGINE_RATE))
    voiced = f0_track > 0
    u_g, _ = lf_flow(float(np.median(f0_track[voiced])) if voiced.any()
                     else F0, 0.5, 0.4, 0.5, 0.5, 0.3, T * 160,
                     noise_bias=-6.0)
    u = u_g.detach().numpy().ravel()
    period = ENGINE_RATE / np.maximum(f0_track, 1e-6)
    phase = np.cumsum(np.where(voiced, f0_track, 0.0) * n16f
                      / ENGINE_RATE) % 1.0
    shift = (phase * period) % period
    idx0 = np.arange(n16f)
    rows = np.empty((T, n16f), dtype=np.float32)
    for t in range(T):
        if not voiced[t]:
            rows[t] = 0.0
            continue
        seg = u[t * n16f // (n16f // 160) * (160 // 1):][:n16f] if False             else u[t * 160:(t + 1) * 160]
        rows[t] = np.interp(idx0, np.arange(n16f), seg,
                            left=seg[0], right=seg[-1])
    u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
    p = wg(torch.from_numpy(a44).float(), u_lat)
    p16 = torch.nn.functional.interpolate(
        p.unsqueeze(1), size=n16f, mode="linear",
        align_corners=False).squeeze(1).detach().numpy()
    return np.concatenate(p16)[:T * n16f]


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
                         np.broadcast_to(f0_chan(f0_track, Th), (128, Th))])
    Z = np.array([np.interp(np.arange(Th) / 86.133,
                            np.arange(T) / 100.0, zz[:, c])
                  for c in range(32)], dtype=np.float32)[None]
    with torch.no_grad():
        delta = model(torch.from_numpy(delta_in[None]).float(),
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


def env_formants(audio, sr=44100, f0=385.0, n_form=2, floor_db=20.0):
    if torch.is_tensor(audio):
        audio = audio.detach().cpu().numpy()
    y = resample_poly(np.asarray(audio, dtype=np.float64), 16000, sr)
    c = int(0.30 * 16000)
    half = 1200
    seg = y[max(0, c - half):c + half] * np.hanning(2 * half)
    spec = np.abs(np.fft.rfft(seg, n=8192))
    freqs = np.fft.rfftfreq(8192, 1.0 / 16000.0)
    db = 20.0 * np.log10(spec + 1e-12)
    db[freqs < 2.0 * f0] = float(db[freqs >= 2.0 * f0].min())
    k = 135
    pad = np.pad(db, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    env = env - env.max()
    out = []
    for i in range(2, len(freqs) - 2):
        if env[i] >= env[i - 1] and env[i] >= env[i + 1] \
                and freqs[i] >= 2.0 * f0 and env[i] >= -floor_db:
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
        tail = [(f, l) for f, l in out if f >= f1 + 300.0]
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
    # rebuild the extreme exemplars exactly as the P1 arbiter did
    z = np.load(os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo",
                             "geo_library.npz"), allow_pickle=True)
    fin = np.array([str(x) for x in z["rec_final"]])
    nasal = z["rec_nasal"].astype(bool)
    qg = z["rec_qg"].astype(np.float64)
    a19 = z["rec_a19"].astype(np.float64)
    forms_meas = z["rec_formants"].astype(np.float64)
    B2 = {}
    for v in ("i", "a", "u"):
        m = (fin == v) & (~nasal) & (qg >= 0.3)
        if v == "i":
            sel = np.argmax(forms_meas[m][:, 1] + 0.3 * forms_meas[m][:, 0])
        elif v == "u":
            sel = np.argmin(forms_meas[m][:, 0] + forms_meas[m][:, 1])
        else:
            sel = np.argmax(forms_meas[m][:, 0])
        import verify_b_b04 as b4
        B2[v] = np.asarray(b4.up44(a19[m][sel]), dtype=np.float64)
    # /e/ /o/: extreme by measured F2 high/low among their windows
    for v, hi in (("e", True), ("o", False)):
        m = (fin == v) & (~nasal) & (qg >= 0.3)
        sel = np.argmax(forms_meas[m][:, 1]) if hi \
            else np.argmin(forms_meas[m][:, 1])
        import verify_b_b04 as b4
        B2[v] = np.asarray(b4.up44(a19[m][sel]), dtype=np.float64)

    results = {"gate": "P2 E2 — exemplar target substitution, full final "
                       "chain, both registers", "arms": {}}
    for reg, f0 in REGISTERS.items():
        f0_track = np.full(60, f0)
        for v in VOWELS:
            y16 = render_kl(core, vae, ad, wg, B2[v], f0_track, 60)
            audio = vocode(y16, f0_track, model, vae)
            sf.write(f"dA9_e2_{v}_{reg}.wav", audio, 44100)
            forms = env_formants(audio, 44100, f0)
            results["arms"].setdefault(
                reg, {})[v] = {"F1F2": forms,
                               "finite": bool(np.isfinite(audio).all())}
            print(reg, v, forms, flush=True)
    # per-register differentiation
    for reg in REGISTERS:
        f1 = [results["arms"][reg][v]["F1F2"][0] for v in VOWELS
              if results["arms"][reg][v]["F1F2"][0]]
        f2 = [results["arms"][reg][v]["F1F2"][1] for v in VOWELS
              if len(results["arms"][reg][v]["F1F2"]) > 1]
        d1 = (max(f1) - min(f1)) if len(f1) == len(VOWELS) else None
        d2 = (max(f2) - min(f2)) if len(f2) == len(VOWELS) else None
        results["arms"].setdefault(reg, {})
        results["arms"][reg]["dF1"] = round(d1) if d1 else None
        results["arms"][reg]["dF2"] = round(d2) if d2 else None
        print(reg, "dF1", results["arms"][reg]["dF1"],
              "dF2", results["arms"][reg]["dF2"], flush=True)
    json.dump(results, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("evidence ->", OUT)


if __name__ == "__main__":
    main()
