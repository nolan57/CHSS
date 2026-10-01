# -*- coding: utf-8 -*-
"""dA9_render_hybrid_v7: round-7 val renders — the COMPLETE technical-gap
chain: full articulation schedule (stops+nasals+fricatives+glides,
dA9_schedule) via the batched renderer + L4-v5 (Zbio-FiLM, retrained on
articulation-integrated renders) + shared NSF-HiFiGAN.

Writes dA9_hybrid_v7_<clip>.wav + dA9_render_v7_out.json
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
from dA9_render_hybrid import (                # noqa: E402
    VAL, PREP, NSF_DIR, VOCAB, load_models)
from dA9_l4v4_train import mel128_44, f0_chan  # noqa: E402
from dA9_l4v5_train import UNetFiLM            # noqa: E402
import dA9_schedule as S                       # noqa: E402
import dA9_l4v2_render_v2 as R2                # noqa: E402

VAL_CSV = os.path.join(PREP, "sofa", "transcriptions", "transcriptions.csv")
V5_CKPT = os.path.join(BASE, "l4_completion_v5.pt")
OUT = os.path.join(BASE, "dA9_render_v7_out.json")


def vocode_v7(y16, f0, ctrl, vae, ad, model):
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
        c_t = torch.from_numpy(ctrl).unsqueeze(1)
        mu, _ = vae.encode(c_t, torch.zeros(T, 32))
        dz = ad(torch.from_numpy(ctrl))
        zz = (mu.squeeze(1) + dz).numpy().astype(np.float32)
    Th = min(mel128.shape[1], m_ln.shape[1])
    delta_in = np.stack([m_ln[:, :Th],
                         np.broadcast_to(f0_chan(f0, Th), (128, Th))])[None]
    Z = np.array([np.interp(np.arange(Th) / 86.133,
                            np.arange(T) / 100.0, zz[:, c])
                  for c in range(32)], dtype=np.float32)[None]
    with torch.no_grad():
        delta = model(torch.from_numpy(delta_in).float(),
                      torch.from_numpy(Z).float()).numpy()[0, 0]
    k = 5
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
    return a / max(1e-9, np.abs(a).max()) * 0.8, dict(mel_frames=Th)


def main():
    os.chdir(BASE)
    S.VOCAB = VOCAB
    from dA9_render_hybrid import RIME_TOKEN_TO_FINAL, FINAL_MAP
    S.RIME_TOKEN_TO_FINAL = RIME_TOKEN_TO_FINAL
    S.FINAL_MAP = FINAL_MAP
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    ck = torch.load(V5_CKPT, map_location="cpu")
    model = UNetFiLM()
    model.load_state_dict(ck["state"])
    model.eval()
    rep = {"component": "D-A9 round-7 renders (all technical gaps closed: "
                        "full articulation + Zbio-FiLM L4 retrained on "
                        "articulation-integrated renders)",
           "config": {"schedule": "stops+affricates (closure/burst/"
                                  "aspiration) + nasals (velum A4 profile "
                                  "+ voiced) + fricatives (s/f slit+event, "
                                  "h open+aspiration) + rime nucleus/glide",
                      "l4": "v5 UNetFiLM retrained on renders_v2 "
                            "(articulation-integrated)",
                      "vocoder": "shared NSF-HiFiGAN"},
           "clips": {}}
    R2.DATA = PREP          # val 6D npz live in dA9_val, not can_bb06_6d
    for clip in VAL:
        y16, a44, f0, st = R2.render_clip_batched(
            core, mean_emb, vae, ad, clip, VAL_CSV, wg)
        ctrl = np.nan_to_num(np.load(
            os.path.join(PREP, clip + ".npz"),
            allow_pickle=False)["controls"]).astype(np.float32)
        audio, vst = vocode_v7(y16, f0, ctrl, vae, ad, model)
        sf.write(f"dA9_hybrid_v7_{clip}.wav", audio, 44100)
        rep["clips"][clip] = dict(**st, **vst,
                                  finite=bool(np.isfinite(audio).all()))
        print(clip, rep["clips"][clip], flush=True)
    json.dump(rep, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("evidence ->", OUT)


if __name__ == "__main__":
    main()
