# -*- coding: utf-8 -*-
"""dA9_render_hybrid_v6: round-6 — nasal branch + Zbio-FiLM L4.

Two architecture fold-backs (audit §3i):
  1. NASAL BRANCH (designed: D6 nw + velum, T2-03-validated machinery):
     nasal phones (m, n, ŋ, m̩ — onsets AND codas) = oral constriction at
     the nasal place + VELUM OPEN (canonical A4 nasal profile
     nasal_branch_areas via wg nasal_areas) + VOICED source = nasal murmur.
     Voicing continues through nasals (they are sonorants).
  2. Zbio-FiLM L4 (v4): the completion is conditioned on the adapted Zbio
     (frozen VAE + B-b-05 residual) — the designed identity modulation.

Everything else = round 5 (stops geometry, rime nucleus/glide splits,
shared NSF vocoder).

Writes dA9_hybrid_v6_<clip>.wav + dA9_render_v6_out.json
"""
import csv
import json
import os
import sys
import time

import numpy as np
import torch
import librosa
import soundfile as sf
from scipy.signal import resample_poly, butter, sosfilt

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.source_interface import (           # noqa: E402
    lf_flow, lf_to_lattice, ENGINE_RATE)
from tract.waveguide import TractWaveguide     # noqa: E402
from tract.tract_geometry import nasal_branch_areas  # noqa: E402
from dA9_render_hybrid import (                # noqa: E402
    VAL, PREP, NSF_DIR, VOCAB, RIME_TOKEN_TO_FINAL, FINAL_MAP,
    load_models)
from dA9_l4v4_train import UNetFiLM, mel128_44, f0_chan  # noqa: E402

SOFA_CSV = os.path.join(PREP, "sofa", "transcriptions", "transcriptions.csv")
V4_CKPT = os.path.join(BASE, "l4_completion_v4.pt")
OUT = os.path.join(BASE, "dA9_render_v6_out.json")

EVENT_GAIN = 3e-4
PLACE = {"p": (39, 43), "pʰ": (39, 43),
         "t": (31, 36), "tʰ": (31, 36), "ts": (31, 36), "tsʰ": (31, 36),
         "k": (16, 22), "kʰ": (16, 22), "kʷ": (16, 22), "kʷʰ": (16, 22),
         # nasal places (oral side closure; velum opens in parallel)
         "m": (39, 43), "m̩": (39, 43), "n": (31, 36), "ŋ": (16, 22)}
STOPS = {"p", "pʰ", "t", "tʰ", "k", "kʰ", "kʷ", "kʷʰ", "ts", "tsʰ"}
ASPIRATED = {"pʰ", "tʰ", "kʰ", "kʷʰ"}
AFFRICATES = {"ts", "tsʰ"}
NASALS = {"m", "n", "ŋ", "m̩"}
ONSET_MAP = {"p": "p", "pʰ": "p", "t": "t", "tʰ": "t", "k": "k",
             "kʰ": "k", "kʷ": "k", "kʷʰ": "k", "ts": "z", "tsʰ": "c",
             "m": "m", "n": "n"}
VELUM_IDX = 22
VELUM_RAMP_F = 4          # ~40 ms open ramp at 100 fps
DIPHTHONG = {
    "aai": ("a", "i"), "aau": ("a", "u"), "ai": ("a", "i"),
    "au": ("a", "u"), "ei": ("e", "i"), "ou": ("o", "u"),
    "oi": ("o", "i"), "iu": ("i", "u"), "ui": ("u", "i"),
    "eoi": ("e", "v"),
}
IPAFINAL_TO_JYUT = {v: k for k, v in RIME_TOKEN_TO_FINAL.items()}
NASAL_PROFILE = None      # set from wg (lattice-rate independent)


def band_noise(n, seed, lo=300.0, hi=7500.0):
    rng = np.random.RandomState(seed)
    x = rng.randn(n)
    sos = butter(4, [lo / (LAT_RATE / 2), hi / (LAT_RATE / 2)],
                 btype="band", output="sos")
    y = sosfilt(sos, x)
    return y / (np.std(y) + 1e-12)


def phone_rows(clip):
    for r in csv.DictReader(open(SOFA_CSV, encoding="utf-8")):
        if r["name"] == clip:
            return r["ph_seq"].split(), [float(x) for x in
                                         r["ph_dur"].split()]
    raise AssertionError(clip)


def frames_of(a, b, T):
    return int(a * 100), min(int(np.ceil(b * 100)), T)


def build_schedule(clip, T):
    """per-frame: phoneme_id, glot_gate, velum (0..1), event_gain, node,
    constriction band or None."""
    ph, dur = phone_rows(clip)
    pid = np.full(T, VOCAB.index("SP"), dtype=np.int64)
    glot = np.ones(T, dtype=np.float64)
    velum = np.zeros(T, dtype=np.float64)
    evg = np.zeros(T, dtype=np.float64)
    node = np.full(T, 37, dtype=np.int64)
    constr = [None] * T
    t = 0.0
    i = 0
    while i < len(ph):
        if ph[i] in ("SP", "AP"):
            t += dur[i]
            i += 1
            continue
        j = i
        while j < len(ph) and ph[j] not in ("SP", "AP"):
            j += 1
        toks, ds = ph[i:j], dur[i:j]
        a, b = t, t + sum(ds)
        rime = next((x for x in toks if x in RIME_TOKEN_TO_FINAL), None)
        rb = b
        if rime is not None and rime in toks:
            r_start = a + sum(ds[:toks.index(rime)])
        else:
            r_start = a
        jyut = IPAFINAL_TO_JYUT.get(rime) if rime else None
        rn = rb - r_start
        if jyut in DIPHTHONG and rn > 0.12:
            nuc, gli = DIPHTHONG[jyut]
            cut = r_start + 0.65 * rn
            ia1, ib1 = frames_of(r_start, cut, T)
            ia2, ib2 = frames_of(cut, rb, T)
            if ib1 > ia1:
                pid[ia1:ib1] = VOCAB.index(FINAL_MAP[nuc])
            if ib2 > ia2:
                pid[ia2:ib2] = VOCAB.index(FINAL_MAP[gli])
        else:
            mand = FINAL_MAP.get(jyut)
            if mand:
                ia, ib = frames_of(r_start, rb, T)
                if ib > ia:
                    pid[ia:ib] = VOCAB.index(mand)
        tt = a
        for tok, d in zip(toks, ds):
            ta, tb = tt, tt + d
            tt = tb
            if tok not in PLACE:
                continue
            lo, hi = PLACE[tok]
            ia2, ib2 = frames_of(ta, tb, T)
            for k in range(ia2, ib2):
                constr[k] = (lo, hi)
            if tok in NASALS:
                # sonorant: voicing ON, velum opens with a ramp and stays
                for k in range(ia2, ib2):
                    ramp = min(1.0, (k - ia2 + 1) / VELUM_RAMP_F)
                    velum[k] = max(velum[k], ramp)
                if ONSET_MAP.get(tok) and ib2 > ia2:
                    pid[ia2:ib2] = VOCAB.index(ONSET_MAP[tok])
                continue
            if ONSET_MAP.get(tok) and ib2 > ia2:
                pid[ia2:ib2] = VOCAB.index(ONSET_MAP[tok])
            rb2 = min(ib2 - 1, T - 1)
            evg[rb2] = 1.0
            node[rb2] = (lo + hi) // 2
            n_rel = int(round(0.03 * 100)) if tok in ASPIRATED else \
                (int(round(0.06 * 100)) if tok in AFFRICATES else 0)
            g = 0.4 if tok in ASPIRATED else 0.5
            for k in range(1, n_rel + 1):
                if rb2 + k < T:
                    evg[rb2 + k] = g
                    node[rb2 + k] = node[rb2]
                    constr[rb2 + k] = (lo, hi)
                    glot[rb2 + k] = 0.0
        t = b
        i = j
    return pid, glot, velum, evg, node, constr


def apply_constriction(a44_t, constr):
    a = a44_t.copy()
    for t, c in enumerate(constr):
        if c is not None:
            a[t, c[0]:c[1] + 1] = 0.3e-4
    return a


def render_clip_v6(core, mean_emb, vae, ad, clip, wg, zcache):
    global LAT_RATE
    z = np.load(os.path.join(PREP, clip + ".npz"))
    f0 = z["f0"].astype(np.float64)
    ctrl = np.nan_to_num(z["controls"]).astype(np.float32)
    T = len(f0)
    pid, glot, velum, evg, node, constr = build_schedule(clip, T)
    phn = np.zeros((T, len(VOCAB)), dtype=np.float32)
    phn[np.arange(T), pid] = 1.0
    logf0 = np.where(f0 > 0, np.log(np.maximum(f0, 1e-6)), 0.0)

    with torch.no_grad():
        _, a44 = core(torch.from_numpy(phn),
                      torch.from_numpy(logf0.astype(np.float32)).unsqueeze(1),
                      torch.zeros(T, dtype=torch.long),
                      singer_emb_override=mean_emb)
        a44 = a44.squeeze(1).numpy()
        c_t = torch.from_numpy(ctrl).unsqueeze(1)
        mu, _ = vae.encode(c_t, torch.zeros(T, 32))
        dz = ad(torch.from_numpy(ctrl))
        out = vae(c_t, style=torch.zeros(T, dtype=torch.long),
                  speaker=torch.zeros(T, dtype=torch.long),
                  z_override=(mu.squeeze(1) + dz).unsqueeze(1))
        refined = out["refined_dsp"].squeeze(1).numpy()
    a44 = apply_constriction(a44, constr)
    tens, airflow = refined[:, 1], refined[:, 3]
    laryn, omeg, atk = refined[:, 2], refined[:, 5], refined[:, 4]

    LAT_RATE = wg.sample_rate
    N_LAT_F = int(round(0.01 * LAT_RATE))
    n16f = int(round(0.01 * ENGINE_RATE))
    nas = np.asarray(nasal_branch_areas(), dtype=np.float32)
    parts = []
    seeds = 0
    t0 = time.time()
    phase = 0.0
    for t in range(T):
        f0t = float(f0[t])
        ev = None
        if f0t <= 0 or glot[t] <= 0:
            u_lat = torch.zeros(1, N_LAT_F)
        else:
            u_g, _ = lf_flow(f0t, float(tens[t]), float(airflow[t]),
                             float(omeg[t]), float(laryn[t]), float(atk[t]),
                             n16f, noise_bias=-6.0)
            u = u_g.detach().numpy().ravel()
            shift = (phase * ENGINE_RATE / f0t) % (ENGINE_RATE / f0t)
            idx = np.arange(n16f) + shift
            u_s = np.interp(idx, np.arange(n16f), u,
                            left=u[0], right=u[-1])
            phase = (phase + f0t * n16f / ENGINE_RATE) % 1.0
            u_lat = lf_to_lattice(
                torch.from_numpy(u_s.astype(np.float32)).unsqueeze(0),
                LAT_RATE)
        if evg[t] > 0:
            ev = (evg[t] * EVENT_GAIN
                  * band_noise(N_LAT_F, 7 + seeds * 3)).astype(np.float32)
            seeds += 1
        areas = torch.from_numpy(a44[t]).float().unsqueeze(0)
        kw = {}
        if velum[t] > 0:
            kw["nasal_areas"] = torch.from_numpy(
                nas * float(velum[t])).unsqueeze(0)
        if ev is not None:
            kw["event_source"] = torch.from_numpy(ev).unsqueeze(0)
            kw["event_node"] = int(node[t])
        p = wg(areas, u_lat, **kw)
        p16 = torch.nn.functional.interpolate(
            p.unsqueeze(1), size=n16f, mode="linear",
            align_corners=False).squeeze(1)
        parts.append(p16.detach().numpy().ravel())
    y = np.concatenate(parts)[:T * n16f]
    stats = dict(frames=int(T), render_s=round(time.time() - t0, 1),
                 constriction_frames=sum(1 for c in constr
                                         if c is not None),
                 nasal_frames=int((velum > 0).sum()),
                 rtf=round((time.time() - t0) / (T * 0.01), 2))
    return y, f0, ctrl, stats


def vocode_v6(y16, f0, ctrl, vae, ad, model):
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
    m_ln_T = m_ln.shape[1]
    Th = min(mel128.shape[1], m_ln_T)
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
    return a / max(1e-9, np.abs(a).max()) * 0.8, dict(mel_frames=Th,
                                                      film=True)


def main():
    os.chdir(BASE)
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    ck = torch.load(V4_CKPT, map_location="cpu")
    model = UNetFiLM()
    model.load_state_dict(ck["state"])
    model.eval()
    rep = {"component": "D-A9 round-6 renders (nasal branch + "
                        "Zbio-FiLM L4)",
           "config": {"nasals": sorted(NASALS),
                      "mechanism": "oral constriction at nasal place + "
                                   "velum open (canonical A4 profile, "
                                   "40ms ramp) + voiced source = murmur",
                      "l4": "v4 UNetFiLM (Zbio FiLM at bottleneck), "
                            "5-frame smoothing, <=8kHz mask, cap [-4,4]"},
           "clips": {}}
    for clip in VAL:
        y16, f0, ctrl, stats = render_clip_v6(core, mean_emb, vae, ad,
                                              clip, wg, None)
        audio, vst = vocode_v6(y16, f0, ctrl, vae, ad, model)
        sf.write(f"dA9_hybrid_v6_{clip}.wav", audio, 44100)
        rep["clips"][clip] = dict(**stats, **vst,
                                  finite=bool(np.isfinite(audio).all()))
        print(clip, rep["clips"][clip], flush=True)
    json.dump(rep, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("evidence ->", OUT)


if __name__ == "__main__":
    main()
