# -*- coding: utf-8 -*-
"""dA9_r2v3_zwv1: ZW-V1 vowel gate — R2-v3 (C0 arm: exemplar
conditioning, band-weighted L1, r2v1 arch). Same protocol as R0 by
default (CoreArtic registry targets via P.solve_targets); pass
--geolib to feed the P2-proven geo-lib exemplars instead (matched-
distribution diagnostic; separate output file).

Writes dA9_zw_v1_r2v3_out.json            (default, CoreArtic inputs)
     or dA9_zw_v1_r2v3_geolib_out.json    (--geolib).
"""
import json
import os
import sys

import numpy as np
import torch
import soundfile as sf

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dA9_render_hybrid import NSF_DIR, VOCAB, load_models  # noqa: E402
from dA9_l4v4_train import f0_chan              # noqa: E402
from dA9_r2v1_train import A44ToMelFiLM         # noqa: E402
import dA9_primitives as P                      # noqa: E402

GEOLIB = "--geolib" in sys.argv
OUT = ("dA9_zw_v1_r2v3_geolib_out.json" if GEOLIB
       else "dA9_zw_v1_r2v3_out.json")
SR = 16000
F0 = 120.0
T = 60
VOWELS = ["i", "a", "u"]
core = mean_emb = None


def render_r2v1(vae, r2, vowel, f0_track, T):
    P.VOCAB = VOCAB
    if GEOLIB:
        lib = np.load(os.path.join(BASE, "data_pipeline",
                                   "dA9_vowel_geo_lib.npz"),
                      allow_pickle=True)["a44"].item()
        a_cm2 = (np.asarray(lib[vowel]) * 1e4).astype(np.float32)
        a_cm2 = np.tile(a_cm2[None, :], (T, 1))
    else:
        phones = [vowel] * T
        a_by = P.solve_targets([vowel], core, mean_emb, F0)
        a44 = np.clip(P.trajectory(phones, a_by, T), 0.3e-4, None)
        a_cm2 = (a44 * 1e4).astype(np.float32)
    Tz = 118                                       # neutral z @100 fps
    with torch.no_grad():
        mu, _ = vae.encode(torch.zeros(Tz, 1, 6), torch.zeros(Tz, 32))
        zz = mu.squeeze(1).numpy().astype(np.float32)
    X = np.concatenate([a_cm2.T, f0_chan(f0_track, T)[:1, :T]])[None]
    Z = np.array([np.interp(np.arange(T) / 86.133,
                            np.arange(Tz) / 100.0, zz[:, c])
                  for c in range(32)], dtype=np.float32).T[None]
    with torch.no_grad():
        mel = r2(torch.from_numpy(X).float(),
                 torch.from_numpy(Z).float()).numpy()[0]
    sys.path.insert(0, r"D:\Docs\DDSP-SVC")
    from nsf_hifigan.models import load_model          # noqa: E402
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    hop_fps = 44100 / cfg["hop_size"]
    tt = np.arange(mel.shape[1]) / hop_fps
    fv = np.interp(tt, np.arange(len(f0_track)) / 100.0, f0_track)
    fv = np.where(fv > 0, fv, 0.0)
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(a).max()) * 0.8


def env_formants(audio, sr=44100, t_center=0.30, n_form=2, floor_db=20.0):
    from scipy.signal import resample_poly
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
    global core, mean_emb
    core, mean_emb, vae, ad, _ = load_models()
    ck = torch.load("r2v3_renderer.pt", map_location="cpu")
    r2 = A44ToMelFiLM()
    r2.load_state_dict(ck["state"])
    r2.eval()
    f0_track = np.full(T, F0)
    forms = {}
    tag = "geolib" if GEOLIB else "coreartic"
    for v in VOWELS:
        audio = render_r2v1(vae, r2, v, f0_track, T)
        sf.write(f"dA9_zwv1_r2v3_{tag}_{v}.wav", audio, 44100)
        forms[v] = env_formants(audio)
        print(v, [round(f) for f in forms[v]], flush=True)
    d1 = forms["a"][0] > forms["i"][0] and forms["a"][0] > forms["u"][0]
    d2 = forms["i"][1] > forms["a"][1] > forms["u"][1]
    out = {"gate": "ZW-V1 vowel intervention gate — R2-v3 C0 NEURAL "
                   f"backend ({tag} inputs)",
           "backend": "r2v3 (exemplar-substituted clean-nucleus a44 "
                      "conditioning, band-weighted L1, r2v1 arch)",
           "fixed": "speaker-neutral-z/F0(120)/duration/seed/no-L4/no-"
                    "reference",
           "varied": "vowel primitive only",
           "formants": {v: [round(f) for f in forms[v]] for v in VOWELS},
           "direction_1_F1(a)_max": bool(d1),
           "direction_2_F2(i)>F2(a)>F2(u)": bool(d2),
           "verdict": ("PASS — the neural renderer carries the vowel "
                       "intervention" if d1 and d2 else
                       "FAIL/PARTIAL — registered")}
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for k in ("direction_1_F1(a)_max", "direction_2_F2(i)>F2(a)>F2(u)"):
        print(k, ":", out[k])
    print(out["verdict"])


if __name__ == "__main__":
    main()
