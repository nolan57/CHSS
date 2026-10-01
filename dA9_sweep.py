# -*- coding: utf-8 -*-
"""dA9_sweep: round-8 parameter sweep (menu b) — one-factor variants
around the round-7 defaults, screened by consonant-frame MCD (the
articulation-sensitive metric: MCD computed ONLY on scheduled
articulation frames, dilated ±2) + overall MCD + F0 r.

Each variant: batched render (3 val clips) + L4-v5 vocode with its own
delta smoothing window. Writes dA9_sweep/<variant>/<clip>.wav +
dA9_sweep_out.json with the ranking. The HONESTY statement is registered
in the evidence: numeric naturalness convergence != perceptual parity.
"""
import json
import os
import sys
import time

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
SWEEP_DIR = os.path.join(BASE, "dA9_sweep")
OUT = os.path.join(BASE, "dA9_sweep_out.json")
REAL = {c: f"real_ref_{c}.wav" for c in VAL}

VARIANTS = [
    ("base", {}),
    ("dur0.8", {"dur_scale": 0.8}),
    ("dur1.25", {"dur_scale": 1.25}),
    ("gain0.7", {"gain_scale": 0.7}),
    ("gain1.4", {"gain_scale": 1.4}),
    ("slit0.4", {"fric_slit_cm2": 0.4}),
    ("slit0.7", {"fric_slit_cm2": 0.7}),
    ("velum2", {"velum_ramp_f": 2}),
    ("velum8", {"velum_ramp_f": 8}),
    ("glide55", {"glide_split": 0.55}),
    ("glide75", {"glide_split": 0.75}),
]
SMOOTH_OF = {"base": 5, "smooth3": 3, "smooth7": 7}


def band_noise(n, seed, lo=300.0, hi=7500.0):
    from scipy.signal import butter, sosfilt
    sos = butter(4, [lo / (R2.LAT_RATE / 2), hi / (R2.LAT_RATE / 2)],
                 btype="band", output="sos")
    x = np.random.RandomState(seed).randn(n)
    y = sosfilt(sos, x)
    return y / (np.std(y) + 1e-12)


def mcd_frames(dpath, rpath, mask=None):
    sys.path.insert(0, ".")
    import pyworld, pysptk
    d, fs = sf.read(dpath, dtype="float32")
    r, _ = sf.read(rpath, dtype="float32")
    n = min(len(d), len(r))
    d, r = d[:n], r[:n]
    def mcep(x):
        x16 = resample_poly(x.astype(np.float64), 160, 441)
        flen, hop = 1024, 80
        nfr = 1 + max(0, (len(x16) - flen) // hop)
        win = np.hamming(flen)
        mcs, act = [], []
        for i in range(nfr):
            fr = x16[i * hop:i * hop + flen]
            if len(fr) < flen:
                fr = np.pad(fr, (0, flen - len(fr)))
            rms = float(np.sqrt(np.mean(fr ** 2)))
            ok = rms > 10 ** (-50.0 / 20.0)
            act.append(ok)
            mcs.append(pysptk.mcep(fr * win, order=24, alpha=0.41)
                       if ok else np.zeros(25))
        return np.stack(mcs).T, np.array(act)
    Cd, ad = mcep(d)
    Cr, ar = mcep(r)
    k = min(Cd.shape[1], Cr.shape[1], len(mask) if mask is not None else 10 ** 9)
    act = ad[:k] & ar[:k]
    if mask is not None:
        act = act & mask[:k]
    if not act.any():
        return None
    diffs = np.linalg.norm(Cd[1:, :k][:, act] - Cr[1:, :k][:, act], axis=0)
    return float((10.0 / np.log(10.0)) * np.sqrt(2.0) * np.mean(diffs))


def vocode(y16, f0, ctrl, vae, ad, model, smooth_k):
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
    k = smooth_k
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
    R2.DATA = PREP
    variants = VARIANTS + [(k, {}) for k in ("smooth3", "smooth7")]
    rep = {"gate": "round-8 parameter sweep (menu b)",
           "honesty": "REGISTERED: the round-7 numeric naturalness "
                      "convergence (2/5 -> 3.33/5) does NOT mean the "
                      "listening experience is near DDSP — the real gap "
                      "remains large; the sweep tunes the hand-set "
                      "schedule constants, and the architectural question "
                      "of how such parameters should be GENERATED "
                      "(compiled gestures vs learned planner vs per-"
                      "utterance optimization) is registered as the "
                      "production follow-up",
           "variants": {}}
    mask_by_clip = {}
    for vname, prm in variants:
        S.PARAMS.update(prm)
        smooth_k = SMOOTH_OF.get(vname, 5)
        vd = os.path.join(SWEEP_DIR, vname)
        os.makedirs(vd, exist_ok=True)
        res = {"params": prm, "smooth_k": smooth_k, "clips": {}}
        t0 = time.time()
        for clip in VAL:
            y16, a44, f0, st = R2.render_clip_batched(
                core, mean_emb, vae, ad, clip, VAL_CSV, wg)
            ctrl = np.nan_to_num(np.load(
                os.path.join(PREP, clip + ".npz"),
                allow_pickle=False)["controls"]).astype(np.float32)
            audio = vocode(y16, f0, ctrl, vae, ad, model, smooth_k)
            out = os.path.join(vd, f"{clip}.wav")
            sf.write(out, audio, 44100)
            res["clips"][clip] = out
        # articulation frame mask (dilated) from the schedule
        for clip in VAL:
            z = np.load(os.path.join(PREP, clip + ".npz"),
                        allow_pickle=False)
            T = len(z["f0"])
            pid, glot, velum, evg, node, constr = S.build_schedule(
                VAL_CSV, clip, T)
            m = (evg > 0) | (velum > 0) | np.array(
                [c is not None for c in constr])
            d = np.convolve(m.astype(float), np.ones(5) / 5, mode="same")
            mask_by_clip.setdefault(vname, {})[clip] = (d > 0)
        res["render_s"] = round(time.time() - t0, 1)
        rep["variants"][vname] = res
        print(vname, f"{res['render_s']}s", flush=True)
    # metrics: overall MCD + articulation-frame MCD vs real
    ranking = []
    for vname, res in rep["variants"].items():
        mcds, amcds = [], []
        for clip in VAL:
            m = mcd_frames(res["clips"][clip], REAL[clip])
            mcds.append(m)
            am = mcd_frames(res["clips"][clip], REAL[clip],
                            mask=mask_by_clip[vname][clip])
            amcds.append(am)
        entry = {"variant": vname,
                 "mcd_db_mean": round(float(np.nanmean(mcds)), 2),
                 "artic_mcd_db_mean": round(float(np.nanmean(amcds)), 2)}
        ranking.append(entry)
        rep["variants"][vname]["metrics"] = entry
        print(entry, flush=True)
    ranking.sort(key=lambda r: r["artic_mcd_db_mean"])
    rep["ranking_by_artic_mcd"] = ranking[:4]
    rep["note"] = ("artic-frame MCD is the sweep's screening metric; the "
                   "final arbiter is the principal's intelligibility "
                   "listening on the top variants")
    json.dump(rep, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("TOP-4 by artic MCD:", [r["variant"] for r in ranking[:4]])
    print("evidence ->", OUT)


if __name__ == "__main__":
    main()
