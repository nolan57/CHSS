# -*- coding: utf-8 -*-
"""dA9_render_hybrid_v6b: re-render the 3 OpenSinger test utts with the
MULTI-SINGER L4-v6 (58 utts / ~58 speakers, holdout = 6 unseen speakers:
mel L1 12.72 -> 4.75). Z conditioning = frozen-VAE mu only (matches v6
training; no adapter — bb05 stays a target-singer lever).

Writes dA9_opensinger/<utt>_v6.wav + dA9_render_v6b_out.json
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
from dA9_render_hybrid import NSF_DIR, load_models  # noqa: E402
from dA9_l4v4_train import mel128_44, f0_chan      # noqa: E402
from dA9_l4v5_train import UNetFiLM                # noqa: E402
import dA9_schedule as S                           # noqa: E402
import dA9_opensinger_test as M                    # noqa: E402

V6_CKPT = os.path.join(BASE, "l4_completion_v6.pt")
OUT = os.path.join(BASE, "dA9_render_v6b_out.json")


def vocode_v6(y16, f0, ctrl, vae, model):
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
    T = ctrl.shape[0]
    with torch.no_grad():
        mu, _ = vae.encode(torch.from_numpy(ctrl).unsqueeze(1),
                           torch.zeros(T, 32))
        zz = mu.squeeze(1).numpy().astype(np.float32)   # no adapter
    Th = min(mel128.shape[1], m_ln.shape[1])
    delta_in = np.stack([m_ln[:, :Th],
                         np.broadcast_to(f0_chan(f0, Th), (128, Th))])[None]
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
    t128 = np.arange(Th) / hop_fps
    fv = np.interp(t128, np.arange(len(f0)) / 100.0, f0)
    fv = np.where(fv > 0, fv, 0.0)
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    with torch.no_grad():
        audio = gen(torch.from_numpy(spliced[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(a).max()) * 0.8


def main():
    os.chdir(BASE)
    S.VOCAB = __import__("dA9_render_hybrid", fromlist=["VOCAB"]).VOCAB
    S.PARAMS.update({"gain_scale": 1.4})
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    ck = torch.load(V6_CKPT, map_location="cpu")
    model = UNetFiLM()
    model.load_state_dict(ck["state"])
    model.eval()
    rep = {"component": "OpenSinger utts re-rendered with MULTI-SINGER "
                        "L4-v6 (58 spk, holdout 6 unseen spk: 12.72->4.75)",
           "z": "frozen-VAE mu only (matches v6 training)", "utts": {}}
    for spk, name, phs, durs in M.load_utts(2, 1):
        wavp = M.wav_of(name)
        y16, f0, ctrl = M.extract6d_rmvpe(wavp)
        y = M.render(core, mean_emb, vae, ad, wg, phs, durs, f0, ctrl)
        audio = vocode_v6(y, f0, ctrl, vae, model)
        out = os.path.join(M.OUT_DIR, name + "_v6.wav")
        sf.write(out, audio, 44100)
        rep["utts"][name] = {"finite": bool(np.isfinite(audio).all())}
        print(name, flush=True)
    json.dump(rep, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("evidence ->", OUT)


if __name__ == "__main__":
    main()
