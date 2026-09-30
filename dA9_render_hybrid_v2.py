# -*- coding: utf-8 -*-
"""dA9_render_hybrid_v2: round-2 head-to-head renders — the same chain as
dA9_render_hybrid.py plus the RENDER-PAIRED L4 v2 completion applied as an
envelope delta on the NSF-HiFiGAN input mel (<=8 kHz bands), reusing the
cached val y_dsp renders (chain outputs unchanged between rounds).

Writes dA9_hybrid_v2_<clip>.wav + dA9_render_v2_out.json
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
from dA9_render_hybrid import (               # noqa: E402
    VAL, PREP, NSF_DIR, mel64_16k, L4Completion)

V2_CKPT = os.path.join(BASE, "l4_completion_v2.pt")
OUT = os.path.join(BASE, "dA9_render_v2_out.json")


def vocode_v2(y16, f0, l4):
    dds = r"D:\Docs\DDSP-SVC"
    sys.path.insert(0, dds)
    from nsf_hifigan.models import load_model          # noqa: E402
    from nsf_hifigan.nvSTFT import STFT                # noqa: E402
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    y44 = resample_poly(y16, 441, 160).astype(np.float32)
    stft = STFT(sr=44100, n_mels=128, n_fft=2048, win_size=2048,
                hop_length=512, fmin=40.0, fmax=16000.0)
    mel128 = stft.get_mel(torch.from_numpy(y44[None, :]))[0].numpy()
    Th = mel128.shape[1]

    raw64 = mel64_16k(y16)
    with torch.no_grad():
        corr64 = l4(torch.from_numpy(raw64[None]).float()).numpy()[0]
    delta_ln = (corr64 - raw64) * (np.log(10.0) / 20.0)   # dB(pow2)->ln(pow)

    edges = librosa.mel_frequencies(n_mels=66, fmin=0.0, fmax=8000.0)
    centers64 = (edges[:-2] + edges[2:]) / 2
    e128 = librosa.mel_frequencies(n_mels=130, fmin=40.0, fmax=16000.0)
    centers128 = (e128[:-2] + e128[2:]) / 2
    hop_fps = 44100 / cfg["hop_size"]
    t128 = np.arange(Th) / hop_fps
    t64 = np.arange(delta_ln.shape[1]) * 0.01

    spliced = mel128.copy()
    n_low = 0
    for i, fc in enumerate(centers128):
        if fc > 8000.0:
            continue
        j = int(np.argmin(np.abs(centers64 - fc)))
        spliced[i] = mel128[i] + np.interp(t128, t64, delta_ln[j])
        n_low += 1
    fv = np.interp(t128, np.arange(len(f0)) / 100.0, f0)
    fv = np.where(fv > 0, fv, 0.0)
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    with torch.no_grad():
        audio = gen(torch.from_numpy(spliced[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(a).max()) * 0.8, dict(mel_frames=Th,
                                                      low_bands=n_low)


def main():
    os.chdir(BASE)
    l4 = L4Completion()
    l4.load_state_dict(torch.load(V2_CKPT, map_location="cpu")["state"])
    l4.eval()
    rep = {"component": "D-A9 round-2 renders (render-paired L4 v2)",
           "l4v2": json.load(open(
               os.path.join(BASE, "l4_completion_v2_out.json"),
               encoding="utf-8")), "clips": {}}
    for clip in VAL:
        y16, _sr = sf.read(f"dA9_ydsp_{clip}.wav", dtype="float32")
        z = np.load(os.path.join(PREP, clip + ".npz"))
        audio, st = vocode_v2(y16.astype(np.float64), z["f0"], l4)
        sf.write(f"dA9_hybrid_v2_{clip}.wav", audio, 44100)
        rep["clips"][clip] = dict(**st, finite=bool(np.isfinite(audio).all()))
        print(clip, rep["clips"][clip], flush=True)
    json.dump(rep, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("evidence ->", OUT)


if __name__ == "__main__":
    main()
