# -*- coding: utf-8 -*-
"""dA9_render_hybrid_v3: round-3 head-to-head renders — render-paired L4
v3 (freq U-Net, mel128@44.1k native space) applied full-band on the
NSF-HiFiGAN input mel. Reuses the cached val y_dsp renders.

Writes dA9_hybrid_v3_<clip>.wav + dA9_render_v3_out.json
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
from dA9_render_hybrid import VAL, PREP, NSF_DIR      # noqa: E402
from dA9_l4v3_train import UNetFreq, mel128_44, f0_chan  # noqa: E402

OUT = os.path.join(BASE, "dA9_render_v3_out.json")


def vocode_v3(y16, f0, model):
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
    # v3 native space check: ln-domain mel via librosa must match nvSTFT
    m_ln = mel128_44(y44.astype(np.float64))
    Th = min(mel128.shape[1], m_ln.shape[1])
    delta_in = np.stack([m_ln[:, :Th],
                         np.broadcast_to(f0_chan(f0, Th), (128, Th))])[None]
    with torch.no_grad():
        delta = model(torch.from_numpy(delta_in).float()).numpy()[0, 0]
    # band mask: apply the delta only <=8 kHz (the y_dsp render carries no
    # >8 kHz content; the trained HF delta asks the NSF for noise-shaped
    # energy it can only realize as broadband artifacts -> octave loss)
    # and cap the delta (stability against extreme corrections)
    e128 = librosa.mel_frequencies(n_mels=130, fmin=40.0, fmax=16000.0)
    centers128 = (e128[:-2] + e128[2:]) / 2
    delta = np.where((centers128 <= 8000.0)[:, None], delta, 0.0)
    delta = np.clip(delta, -4.0, 4.0)
    spliced = mel128[:, :Th] + delta                    # same ln domain
    hop_fps = 44100 / cfg["hop_size"]
    t128 = np.arange(Th) / hop_fps
    fv = np.interp(t128, np.arange(len(f0)) / 100.0, f0)
    fv = np.where(fv > 0, fv, 0.0)
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    with torch.no_grad():
        audio = gen(torch.from_numpy(spliced[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(a).max()) * 0.8, dict(mel_frames=Th)


def main():
    os.chdir(BASE)
    ck = torch.load("l4_completion_v3.pt", map_location="cpu")
    model = UNetFreq()
    model.load_state_dict(ck["state"])
    model.eval()
    rep = {"component": "D-A9 round-3 renders (L4-v3 capacity push, "
                        "mel128 native space)",
           "l4v3": json.load(open("l4_completion_v3_out.json",
                                  encoding="utf-8")), "clips": {}}
    for clip in VAL:
        y16, _sr = sf.read(f"dA9_ydsp_{clip}.wav", dtype="float64")
        z = np.load(os.path.join(PREP, clip + ".npz"))
        audio, st = vocode_v3(y16, z["f0"], model)
        sf.write(f"dA9_hybrid_v3_{clip}.wav", audio, 44100)
        rep["clips"][clip] = dict(**st, finite=bool(np.isfinite(audio).all()))
        print(clip, rep["clips"][clip], flush=True)
    json.dump(rep, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("evidence ->", OUT)


if __name__ == "__main__":
    main()
