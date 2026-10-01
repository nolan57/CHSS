# -*- coding: utf-8 -*-
"""dA9_primitives_render: re-render the 3 OpenSinger utts through the
REGISTRY + TRAJECTORY engine (per-phoneme primitives, compositional),
final config. A/B against the previous schedule renders.

Writes dA9_opensinger/<utt>_prim.wav + dA9_primitives_render_out.json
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
from tract.tract_geometry import nasal_branch_areas  # noqa: E402
from dA9_render_hybrid import NSF_DIR, VOCAB, load_models  # noqa: E402
from dA9_l4v4_train import mel128_44, f0_chan  # noqa: E402
from dA9_l4v5_train import UNetFiLM            # noqa: E402
import dA9_schedule as S                       # noqa: E402
import dA9_primitives as P                     # noqa: E402
import dA9_opensinger_test as M                # noqa: E402

V6_CKPT = os.path.join(BASE, "l4_completion_v6.pt")
OUT = os.path.join(BASE, "dA9_primitives_render_out.json")


def vocode(y16, f0, ctrl, vae, model):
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
        zz = mu.squeeze(1).numpy().astype(np.float32)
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


def render_primitives(core, mean_emb, vae, ad, wg, ph, dur, f0, ctrl):
    T = min(len(f0), int(sum(dur) * 100) + 1)
    f0 = f0[:T]
    ctrl = ctrl[:T]
    P.VOCAB = VOCAB
    phones, constr, velum, evg, node, voiceless = P.build_score(ph, dur, T)
    a_by = P.solve_targets(sorted(set(phones)), core, mean_emb,
                           float(np.median(f0[f0 > 0])) if (f0 > 0).any()
                           else 200.0)
    a44 = P.trajectory(phones, a_by, T)
    a44 = S.apply_constriction(a44, constr)
    # refined 6D for the LF source
    with torch.no_grad():
        c_t = torch.from_numpy(ctrl).unsqueeze(1)
        mu, _ = vae.encode(c_t, torch.zeros(T, 32))
        dz = ad(torch.from_numpy(ctrl))
        out = vae(c_t, style=torch.zeros(T, dtype=torch.long),
                  speaker=torch.zeros(T, dtype=torch.long),
                  z_override=(mu.squeeze(1) + dz).unsqueeze(1))
        refined = out["refined_dsp"].squeeze(1).numpy()
    tens, airflow = refined[:, 1], refined[:, 3]
    laryn, omeg, atk = refined[:, 2], refined[:, 5], refined[:, 4]
    N_LAT_F = int(round(0.01 * wg.sample_rate))
    n16f = int(round(0.01 * ENGINE_RATE))
    voiced = (f0 > 0) & (~voiceless)
    f0b = np.where(voiced, f0, 100.0)
    u_g, _ = lf_flow(torch.from_numpy(f0b).float(),
                     torch.from_numpy(np.where(voiced, tens, 0.5)).float(),
                     torch.from_numpy(np.where(voiced, airflow, 0.4)).float(),
                     torch.from_numpy(np.where(voiced, omeg, 0.5)).float(),
                     torch.from_numpy(np.where(voiced, laryn, 0.5)).float(),
                     torch.from_numpy(np.where(voiced, atk, 0.3)).float(),
                     n16f, noise_bias=-6.0)
    u = u_g.detach().numpy()
    period = ENGINE_RATE / np.maximum(f0b, 1e-6)
    phase = np.cumsum(np.where(voiced, f0, 0.0) * n16f / ENGINE_RATE) % 1.0
    shift = (phase * period) % period
    idx0 = np.arange(n16f)
    rows = np.empty((T, n16f), dtype=np.float32)
    for t in range(T):
        if not voiced[t]:
            rows[t] = 0.0
            continue
        rows[t] = np.interp(idx0 + shift[t], idx0, u[t],
                            left=u[t][0], right=u[t][-1])
    u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
    nas = np.asarray(nasal_branch_areas(), dtype=np.float32)
    nas_all = np.stack([nas * float(v) for v in velum])
    groups = {}
    for t in range(T):
        g = int(node[t]) if evg[t] > 0 else 33
        groups.setdefault(g if g in (19, 30, 33, 41) else 33, []).append(t)
    p16f = [None] * T
    from scipy.signal import butter, sosfilt
    for g, idxs in groups.items():
        idxs = np.array(idxs)
        ev = np.zeros((len(idxs), N_LAT_F), dtype=np.float32)
        has = evg[idxs] > 0
        if has.any():
            sos = butter(4, [300 / (wg.sample_rate / 2),
                             7500 / (wg.sample_rate / 2)],
                         btype="band", output="sos")
            for j2, t in enumerate(idxs[has]):
                x = np.random.RandomState(7 + int(t) * 3).randn(N_LAT_F)
                yy = sosfilt(sos, x)
                ev[j2] = evg[t] * S.EVENT_GAIN * yy / (yy.std() + 1e-12)
        kw = {}
        if g in (19, 30, 33, 41):
            kw = dict(event_source=torch.from_numpy(ev), event_node=g)
        p = wg(torch.from_numpy(a44[idxs]).float(), u_lat[idxs],
               nasal_areas=torch.from_numpy(nas_all[idxs]), **kw)
        p16 = torch.nn.functional.interpolate(
            p.unsqueeze(1), size=n16f, mode="linear",
            align_corners=False).squeeze(1).detach().numpy()
        for j2, t in enumerate(idxs):
            p16f[t] = p16[j2]
    return np.concatenate(p16f)[:T * n16f]


def main():
    os.chdir(BASE)
    S.PARAMS.update({"gain_scale": 1.4})
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    ck = torch.load(V6_CKPT, map_location="cpu")
    model = UNetFiLM()
    model.load_state_dict(ck["state"])
    model.eval()
    rep = {"component": "registry+trajectory engine renders (per-phoneme "
                        "primitives, final config, L4-v6)",
           "utts": {}}
    for spk, name, phs, durs in M.load_utts(2, 1):
        wavp = M.wav_of(name)
        y16, f0, ctrl = M.extract6d_rmvpe(wavp)
        y = render_primitives(core, mean_emb, vae, ad, wg, phs, durs,
                              f0, ctrl)
        audio = vocode(y, f0, ctrl, vae, model)
        out = os.path.join(M.OUT_DIR, name + "_prim.wav")
        sf.write(out, audio, 44100)
        rep["utts"][name] = {"finite": bool(np.isfinite(audio).all())}
        print(name, flush=True)
    json.dump(rep, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("evidence ->", OUT)


if __name__ == "__main__":
    main()
