# -*- coding: utf-8 -*-
"""dA9_render_hybrid_v4: round-4 — ARTICULATION INTEGRATION (stops+affricates).

Adds the path-③ consonant layer for ONE class (the principal's quick-confirm
pick): oral stops p/pʰ/t/tʰ/k/kʰ/kʷ/kʷʰ and affricates ts/tsʰ.
  closure  = glottal gate 0 across the SOFA phone span (voiceless stop)
  release  = 1-frame burst at the validated EVENT_GAIN=3e-4, injected at a
             place-motivated lattice node (p->42 lips, t/ts->37 alveolar
             [BB-C1-validated], k->24 velar [place heuristic, unvalidated])
  aspirated (pʰ/tʰ/kʰ/kʷʰ): +~30 ms aspiration at 0.4x gain
  affricates (ts/tsʰ): +~60 ms frication at 0.5x gain
Everything else identical to round 3 (vowels = arm-2 geometry + L4-v3 delta
[ temporally SMOOTHED per the principal's 'v3 rougher than v2' note ],
shared NSF-HiFiGAN). Nasals/fricatives/approximants stay coarticulated
(next rounds).

Writes dA9_hybrid_v4_<clip>.wav + dA9_render_v4_out.json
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
from dA9_render_hybrid import (                # noqa: E402
    VAL, PREP, NSF_DIR, VOCAB, RIME_TOKEN_TO_FINAL, FINAL_MAP,
    load_models, mel64_16k)
from dA9_l4v3_train import UNetFreq, mel128_44, f0_chan  # noqa: E402

SOFA_CSV = os.path.join(PREP, "sofa", "transcriptions", "transcriptions.csv")
V3_CKPT = os.path.join(BASE, "l4_completion_v3.pt")
OUT = os.path.join(BASE, "dA9_render_v4_out.json")

EVENT_GAIN = 3e-4          # validated P3-H1 event amplitude (m^3/s peak)
NODE = {"p": 42, "pʰ": 42, "t": 37, "tʰ": 37, "ts": 37, "tsʰ": 37,
        "k": 24, "kʰ": 24, "kʷ": 24, "kʷʰ": 24}   # 37 = BB-C1-validated
STOPS = set(NODE)
ASPIRATED = {"pʰ", "tʰ", "kʰ", "kʷʰ"}
AFFRICATES = {"ts", "tsʰ"}
LAT_RATE = None            # set from wg
N_LAT_F = None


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


def build_schedule(clip, T):
    """per-frame: final_id (58-vocab), glot_gate, event_gain, event_node."""
    ph, dur = phone_rows(clip)
    fid = np.full(T, VOCAB.index("SP"), dtype=np.int64)
    glot = np.ones(T, dtype=np.float64)
    evg = np.zeros(T, dtype=np.float64)
    node = np.full(T, 37, dtype=np.int64)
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
        toks = ph[i:j]
        # vowel geometry: first rime token's final (coarticulation incl
        # non-stop consonants — unchanged from round 3)
        rime = next((x for x in toks if x in RIME_TOKEN_TO_FINAL), None)
        mand = FINAL_MAP.get(RIME_TOKEN_TO_FINAL.get(rime)
                             if rime else None)
        vid = VOCAB.index(mand) if mand else VOCAB.index("SP")
        a, b = t, t + sum(dur[i:j])
        ia, ib = int(a * 100), min(int(np.ceil(b * 100)), T)
        if ib > ia:
            fid[ia:ib] = vid
        # stop/affricate articulation inside the syllable
        tt = a
        for tok, d in zip(toks, dur[i:j]):
            ta, tb = tt, tt + d
            tt = tb
            if tok not in STOPS:
                continue
            ia2, ib2 = int(ta * 100), min(int(np.ceil(tb * 100)), T)
            if ib2 > ia2:
                glot[ia2:ib2] = 0.0                 # closure: silent
            rb = min(int(np.ceil(tb * 100)), T - 1)  # release frame
            evg[rb] = 1.0                            # burst (x EVENT_GAIN)
            node[rb] = NODE[tok]
            n_asp = int(round(0.03 * 100)) if tok in ASPIRATED else 0
            n_fri = int(round(0.06 * 100)) if tok in AFFRICATES else 0
            g = 0.4 if tok in ASPIRATED else 0.5
            for k in range(1, max(n_asp, n_fri) + 1):
                if rb + k < T:
                    evg[rb + k] = g
                    node[rb + k] = NODE[tok]
                    glot[rb + k] = 0.0
        t = b
        i = j
    return fid, glot, evg, node


def render_clip_v4(core, mean_emb, vae, ad, clip, wg):
    global LAT_RATE, N_LAT_F
    z = np.load(os.path.join(PREP, clip + ".npz"))
    f0 = z["f0"].astype(np.float64)
    ctrl = z["controls"].astype(np.float32)
    T = len(f0)
    fid, glot, evg, node = build_schedule(clip, T)
    phn = np.zeros((T, len(VOCAB)), dtype=np.float32)
    phn[np.arange(T), fid] = 1.0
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
    tens, airflow = refined[:, 1], refined[:, 3]
    laryn, omeg, atk = refined[:, 2], refined[:, 5], refined[:, 4]

    LAT_RATE = wg.sample_rate
    N_LAT_F = int(round(0.01 * LAT_RATE))
    n16f = int(round(0.01 * ENGINE_RATE))
    parts = []
    ev_seeds = 0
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
                  * band_noise(N_LAT_F, 7 + ev_seeds * 3)).astype(np.float32)
            ev_seeds += 1
            if glot[t] > 0 and f0t > 0:
                pass  # event rides alongside voicing (not in stop spans)
        areas = torch.from_numpy(a44[t]).float().unsqueeze(0)
        kw = {}
        if ev is not None:
            kw = dict(event_source=torch.from_numpy(ev).unsqueeze(0),
                      event_node=int(node[t]))
        p = wg(areas, u_lat, **kw)
        p16 = torch.nn.functional.interpolate(
            p.unsqueeze(1), size=n16f, mode="linear",
            align_corners=False).squeeze(1)
        parts.append(p16.detach().numpy().ravel())
    y = np.concatenate(parts)[:T * n16f]
    stats = dict(frames=int(T), render_s=round(time.time() - t0, 1),
                 stop_events=int((evg >= 1.0).sum()),
                 rtf=round((time.time() - t0) / (T * 0.01), 2))
    return y, a44, f0, stats


def vocode_v4(y16, f0, model):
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
    delta_in = np.stack([m_ln[:, :Th],
                         np.broadcast_to(f0_chan(f0, Th), (128, Th))])[None]
    with torch.no_grad():
        delta = model(torch.from_numpy(delta_in).float()).numpy()[0, 0]
    # temporal smoothing of the delta (v2-smoother observation: 5-frame box)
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
                                                      delta_smooth=k)


def main():
    os.chdir(BASE)
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    ck = torch.load(V3_CKPT, map_location="cpu")
    model = UNetFreq()
    model.load_state_dict(ck["state"])
    model.eval()
    rep = {"component": "D-A9 round-4 renders (stops+affricates "
                        "articulation integration)",
           "class": {"stops": sorted(STOPS),
                     "mechanism": "closure (glottal gate 0) + 1-frame burst "
                                  "at EVENT_GAIN=3e-4 (P3-H1 validated) + "
                                  "aspiration 30ms@0.4x (aspirated) / "
                                  "frication 60ms@0.5x (affricates)",
                     "nodes": "p->42, t/ts->37 (BB-C1 validated), k->24 "
                              "(place heuristic, unvalidated)"},
           "l4": "v3 delta, 5-frame temporal smoothing, <=8 kHz mask, "
                 "ln-cap [-4,4]",
           "clips": {}}
    for clip in VAL:
        y16, a44, f0, stats = render_clip_v4(core, mean_emb, vae, ad,
                                             clip, wg)
        audio, vst = vocode_v4(y16, f0, model)
        sf.write(f"dA9_hybrid_v4_{clip}.wav", audio, 44100)
        rep["clips"][clip] = dict(**stats, **vst,
                                  finite=bool(np.isfinite(audio).all()))
        print(clip, rep["clips"][clip], flush=True)
    json.dump(rep, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("evidence ->", OUT)


if __name__ == "__main__":
    main()
