# -*- coding: utf-8 -*-
"""dA9_l4off_ablation: L4 domain-mismatch probe.

The L4-v5 completion was trained ONLY on the Cantonese soprano's
render->real pairs (385 Hz median). For OpenSinger male voices (~110-160
Hz) the harmonic-comb density in the mel differs -> the trained delta may
be actively destroying articulation cues (explains 'all worse' despite
the timeline fixes).

Renders the 3 Mandarin utts with the L4 delta DISABLED (pure physics
render + shared NSF) for an A/B against the L4-on finals.

Writes dA9_opensinger/<utt>_l4off.wav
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
import dA9_schedule as S                       # noqa: E402
import dA9_opensinger_test as M                # noqa: E402


def vocode_nol4(y16, f0):
    sys.path.insert(0, r"D:\Docs\DDSP-SVC")
    from nsf_hifigan.models import load_model          # noqa: E402
    from nsf_hifigan.nvSTFT import STFT                # noqa: E402
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    y44 = resample_poly(y16, 441, 160).astype(np.float32)
    stft = STFT(sr=44100, n_mels=128, n_fft=2048, win_size=2048,
                hop_length=512, fmin=40.0, fmax=16000.0)
    mel128 = stft.get_mel(torch.from_numpy(y44[None, :]))[0].numpy()
    Th = mel128.shape[1]
    hop_fps = 44100 / cfg["hop_size"]
    t128 = np.arange(Th) / hop_fps
    fv = np.interp(t128, np.arange(len(f0)) / 100.0, f0)
    fv = np.where(fv > 0, fv, 0.0)
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel128[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(a).max()) * 0.8


def main():
    os.chdir(BASE)
    S.VOCAB = __import__("dA9_render_hybrid",
                         fromlist=["VOCAB"]).VOCAB
    S.PARAMS.update({"gain_scale": 1.4})
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    utts = M.load_utts(2, 1)
    rep = {"component": "L4-off ablation (Mandarin utts)"}
    for spk, name, phs, durs in utts:
        wavp = M.wav_of(name)
        y16, f0, ctrl = M.extract6d_rmvpe(wavp)
        y = M.render(core, mean_emb, vae, ad, wg, phs, durs, f0, ctrl)
        audio = vocode_nol4(y, f0)
        out = os.path.join(OUT_DIR := M.OUT_DIR, name + "_l4off.wav")
        sf.write(out, audio, 44100)
        print(name, "->", out, flush=True)
    json.dump(rep, open("dA9_l4off_out.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
