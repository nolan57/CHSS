# -*- coding: utf-8 -*-
"""dA9_opensinger_test: MANDARIN-native test of the FINAL D-A9 chain.

OpenSinger = Mandarin songs with EXISTING SOFA pinyin alignments (76
speakers, ph_seq/ph_dur in the 58-vocab family) — bypasses the three
Cantonese-side approximations (ASR lyrics, jyutping mapping, SOFA
re-alignment) and tests the phoneme->gesture->physics core directly.

Mandarin articulation schedule (final config gain1.4 + smooth-3):
  stops b d g / aspirated p t k: closure + burst (+30ms aspiration)
  affricates z c zh ch j q: closure + burst + 60ms frication
  fricatives s sh x (slit+event) / h (open+event) / f (slit+event)
  nasal onsets m n: closure + velum + voiced
  finals: n/ng coda = last 35% nasal; i/u/v medial = first 25% glide;
          i/u offglide = last 35% glide

Usage: python -X utf8 dA9_opensinger_test.py [--n-male 2 --n-female 1]
Writes data_pipeline/dA9_opensinger/ + dA9_opensinger_out.json
"""
import argparse
import csv
import json
import os
import sys
import time

import numpy as np
import torch
import librosa
import soundfile as sf
from scipy.signal import butter, sosfilt, resample_poly

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide     # noqa: E402
from tract.source_interface import (           # noqa: E402
    lf_flow, lf_to_lattice, ENGINE_RATE)
from tract.tract_geometry import nasal_branch_areas  # noqa: E402
from dA9_render_hybrid import (                # noqa: E402
    NSF_DIR, VOCAB, load_models)
from dA9_l4v4_train import mel128_44, f0_chan  # noqa: E402
from dA9_l4v5_train import UNetFiLM            # noqa: E402
import dA9_schedule as S                       # noqa: E402

MANIFEST = r"D:\Docs\SOFA\opensinger\manifest.csv"
LABELS = r"D:\Docs\SOFA\opensinger\labels"
OUT_DIR = os.path.join(BASE, "data_pipeline", "dA9_opensinger")
OUT = os.path.join(BASE, "dA9_opensinger_out.json")
SR = 16000

M_STOP = {"b": ("p", False), "d": ("t", False), "g": ("k", False),
          "p": ("p", True), "t": ("t", True), "k": ("k", True)}
M_AFFR = {"z": ("t", True), "c": ("t", True), "zh": ("t", True),
          "ch": ("t", True), "j": ("t", True), "q": ("t", True)}
M_FRIC = {"s": "s", "sh": "s", "x": "s", "h": "h", "f": "f"}
M_NASAL = {"m", "n"}
PLACE_OF = {"p": (39, 43), "t": (31, 36), "k": (16, 22)}
FRIC_NODE = {"s": 33, "h": 30, "f": 41}
SINGLE_VOWELS = {"a", "o", "e", "i", "u", "v", "er"}
FALLBACK = {"iong": "ong", "ue": "e", "ir": "i", "i0": "i", "E": "e",
            "En": "an", "uai": "uai", "iang": "iang"}


def parse_final(tok):
    """final -> (onglide|None, nucleus, coda|None, offglide|None)."""
    tok = FALLBACK.get(tok, tok)
    if tok not in VOCAB:
        tok = FALLBACK.get(tok[:2], FALLBACK.get(tok[0], "e"))
    if tok in SINGLE_VOWELS:
        return None, tok, None, None
    coda = core = tok
    if tok.endswith("ng") and len(tok) > 2:
        coda, core = "ng", tok[:-2]
    elif tok.endswith("n") and len(tok) > 1:
        coda, core = "n", tok[:-1]
    onglide = None
    if len(core) > 1 and core[0] in "iuv":
        onglide, core = core[0], core[1:]
        if core not in VOCAB:
            core = FALLBACK.get(core, "a")
    offglide = None
    if coda is None and len(core) > 1 and core[-1] in "iu":
        offglide, core = core[-1], core[:-1]
        if core not in VOCAB:
            core = FALLBACK.get(core, "a")
    if core not in VOCAB:
        core = "a"
    return onglide, core, coda, offglide


def mandarin_schedule(ph, dur, T):
    pid = np.full(T, VOCAB.index("SP"), dtype=np.int64)
    glot = np.ones(T, dtype=np.float64)
    velum = np.zeros(T, dtype=np.float64)
    evg = np.zeros(T, dtype=np.float64)
    node = np.full(T, 33, dtype=np.int64)
    constr = [None] * T
    gsc = S.PARAMS["gain_scale"]

    def fo(a, b, TT=None):
        TT = T if TT is None else TT
        return int(a * 100), min(int(np.ceil(b * 100)), TT)

    def open_velum(ia2, ib2):
        for k in range(ia2, ib2):
            ramp = min(1.0, (k - ia2 + 1) / S.PARAMS["velum_ramp_f"])
            velum[k] = max(velum[k], ramp)

    # OpenSinger convention: SP between EVERY syllable (~0.1-0.26 s) even
    # mid-phrase — the real audio sings through them. Only long gaps are
    # true pauses; short SPs are absorbed into the syllable's span
    # (G1: the timeline must be INTERPRETED, not consumed verbatim).
    GAP_S = 0.35
    sylls = []          # (start, toks, durs, end) with short SPs absorbed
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
        syl_a = t
        toks, ds = ph[i:j], dur[i:j]
        t += sum(ds)
        while j < len(ph) and ph[j] in ("SP", "AP") and dur[j] < GAP_S:
            t += dur[j]
            j += 1
        sylls.append((syl_a, toks, ds, t))
        i = j
    for syl_a, toks, ds, syl_b in sylls:
        a, b = syl_a, syl_b
        # onset minimum duration: the pinyin aligner gives onsets ~10 ms
        # (1 frame) — crush the closure/burst machinery. Enforce an
        # articulatory minimum by borrowing from the final's span
        # (G1 parameter-generation, first concrete instance).
        fin_span = ds[-1]
        MIN_ONSET = {"stop": 0.045, "fric": 0.055, "nasal": 0.040}
        tt = a
        for tok, d in zip(toks, ds):
            ta, tb = tt, tt + d
            tt = tb
            is_stop = tok in M_STOP or tok in M_AFFR
            is_fric = tok in M_FRIC
            is_nas = tok in M_NASAL
            if (is_stop or is_fric or is_nas) and len(toks) > 1:
                need = MIN_ONSET["stop"] if is_stop else                     (MIN_ONSET["fric"] if is_fric else MIN_ONSET["nasal"])
                cur = tb - ta
                if cur < need:
                    borrow = min(need - cur, fin_span * 0.5)
                    tb = tb + borrow          # expand into the final
                    if is_stop:
                        ta = ta - (need - borrow - cur) * 0.5                             if (need - borrow) > cur else ta
            ia2, ib2 = fo(ta, tb)
            if tok in M_STOP or tok in M_AFFR:
                pl, asp = M_STOP.get(tok) or M_AFFR[tok]
                lo, hi = PLACE_OF[pl]
                for k in range(ia2, ib2):
                    constr[k] = (lo, hi, S.STOP_FLOOR)
                pid[ia2:ib2] = VOCAB.index(pl)
                rb2 = min(ib2 - 1, T - 1)
                evg[rb2] = gsc
                node[rb2] = S.NODE_OF[pl]
                n_rel = 3 if asp and tok in M_STOP else 6
                g = 0.4 * gsc if asp and tok in M_STOP else 0.5 * gsc
                for k in range(1, n_rel + 1):
                    if rb2 + k < T:
                        evg[rb2 + k] = g
                        node[rb2 + k] = node[rb2]
                        constr[rb2 + k] = (lo, hi, S.STOP_FLOOR)
                        glot[rb2 + k] = 0.0
            elif tok in M_FRIC:
                g = S.FRIC_GAIN[M_FRIC[tok]] * gsc
                for k in range(ia2, ib2):
                    glot[k] = 0.0
                    evg[k] = g
                    node[k] = FRIC_NODE[M_FRIC[tok]]
                if M_FRIC[tok] in ("f", "s"):
                    lo, hi = (39, 43) if M_FRIC[tok] == "f" else (31, 36)
                    for k in range(ia2, ib2):
                        constr[k] = (lo, hi, 0.5e-4)
            elif tok in M_NASAL:
                lo, hi = PLACE_OF["p" if tok == "m" else "t"]
                for k in range(ia2, ib2):
                    constr[k] = (lo, hi, S.STOP_FLOOR)
                open_velum(ia2, ib2)
                pid[ia2:ib2] = VOCAB.index(tok)
        # final structure
        fin = toks[-1]
        fa = a if len(toks) == 1 else a + sum(ds[:-1])
        span = b - fa
        onglide, core, coda, offglide = parse_final(fin)
        pos = fa
        if onglide and span > 0.12:
            cut = pos + 0.25 * span
            ia1, ib1 = fo(pos, cut, T)
            if ib1 > ia1:
                pid[ia1:ib1] = VOCAB.index(onglide)
            pos = cut
        if coda and span > 0.12:
            cut = fb = b - 0.35 * span
            ia1, ib1 = fo(pos, cut, T)
            if ib1 > ia1:
                pid[ia1:ib1] = VOCAB.index(core)
            ia2, ib2 = fo(cut, b, T)
            if ib2 > ia2:
                pid[ia2:ib2] = VOCAB.index(core)
                lo, hi = PLACE_OF["t" if coda == "n" else "k"]
                for k in range(ia2, ib2):
                    constr[k] = (lo, hi, S.STOP_FLOOR)
                open_velum(ia2, ib2)
        elif offglide and span > 0.12:
            cut = b - 0.35 * span
            ia1, ib1 = fo(pos, cut, T)
            if ib1 > ia1:
                pid[ia1:ib1] = VOCAB.index(core)
            ia2, ib2 = fo(cut, b, T)
            if ib2 > ia2:
                pid[ia2:ib2] = VOCAB.index(offglide)
        else:
            ia1, ib1 = fo(pos, b, T)
            if ib1 > ia1:
                pid[ia1:ib1] = VOCAB.index(core)
    return pid, glot, velum, evg, node, constr


def load_utts(n_male, n_female):
    picked = []
    for sex, want in (("Man", n_male), ("Woman", n_female)):
        got = 0
        spks = sorted(d for d in os.listdir(LABELS) if d.startswith(sex))
        for spk in spks:
            csvp = os.path.join(LABELS, spk, "transcriptions.csv")
            for r in csv.DictReader(open(csvp, encoding="utf-8")):
                if len(r["ph_seq"].split()) >= 8:
                    picked.append((spk, r["name"],
                                   r["ph_seq"].split(),
                                   [float(x) for x in
                                    r["ph_dur"].split()]))
                    got += 1
                    break
            if got >= want:
                break
    return picked


def wav_of(name):
    for r in csv.DictReader(open(MANIFEST, encoding="utf-8")):
        sw = r.get("src_wav", "")
        if os.path.splitext(os.path.basename(sw))[0] == name:
            return sw
    return None


def extract6d_rmvpe(wavp):
    sys.path.insert(0, r"D:\Docs\SoulX-Singer")
    from preprocess.tools.f0_extraction import RMVPE  # noqa: E402
    from can_bb06_extract6d import extract_6d, norm01  # noqa: E402
    rm = RMVPE(r"D:/Docs/SoulX-Singer/pretrained_models/"
               r"SoulX-Singer-Preprocess/rmvpe/rmvpe.pt",
               is_half=False, device="cpu")
    y, sr = sf.read(wavp)
    if y.ndim > 1:
        y = y.mean(1)
    y16 = librosa.resample(np.asarray(y, float), orig_sr=sr, target_sr=SR)
    f0 = rm.infer_from_audio(y16.astype(np.float32), thred=0.03)
    rms, cent, tilt, n = extract_6d(y16)
    m = min(n, len(f0), len(y16) // 160)
    f0 = np.nan_to_num(f0[:m]).astype(np.float32)
    rms, cent, tilt = rms[:m], cent[:m], tilt[:m]
    voiced = np.isfinite(f0) & (f0 > 0)
    omega = np.full(m, np.nan)
    dv = np.diff(np.where(voiced, f0, np.nan))
    omega[:-1][np.isfinite(dv)] = np.abs(dv[np.isfinite(dv)])
    attack = np.zeros(m)
    attack[1:] = np.maximum(rms[1:] - rms[:-1], 0.0)
    ctrl = np.stack([norm01(np.where(voiced, f0, np.nan)), norm01(cent),
                     norm01(tilt), norm01(rms), norm01(attack),
                     norm01(omega)], axis=1)
    return y16[:m * 160], f0, np.nan_to_num(ctrl).astype(np.float32)


def vocode(y16, f0, ctrl, vae, ad, model):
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


def render(core, mean_emb, vae, ad, wg, ph, dur, f0, ctrl, return_a44=False):
    T = len(f0)
    pid, glot, velum, evg, node, constr = mandarin_schedule(ph, dur, T)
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
    a44 = S.apply_constriction(a44, constr)
    tens, airflow = refined[:, 1], refined[:, 3]
    laryn, omeg, atk = refined[:, 2], refined[:, 5], refined[:, 4]
    N_LAT_F = int(round(0.01 * wg.sample_rate))
    n16f = int(round(0.01 * ENGINE_RATE))
    voiced = (f0 > 0) & (glot > 0)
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
    y = np.concatenate(p16f)[:T * n16f]
    if return_a44:
        return y, a44
    return y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-male", type=int, default=2)
    ap.add_argument("--n-female", type=int, default=1)
    args = ap.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)
    S.VOCAB = VOCAB
    S.PARAMS.update({"gain_scale": 1.4})
    core, mean_emb, vae, ad, _ = load_models()
    wg = TractWaveguide()
    ck = torch.load(os.path.join(BASE, "l4_completion_v5.pt"),
                    map_location="cpu")
    model = UNetFiLM()
    model.load_state_dict(ck["state"])
    model.eval()
    utts = load_utts(args.n_male, args.n_female)
    rep = {"component": "D-A9 Mandarin-native test (OpenSinger, final "
                        "config gain1.4+smooth3)", "utts": {}}
    for spk, name, phs, durs in utts:
        wavp = wav_of(name)
        if not wavp or not os.path.exists(wavp):
            print("skip", name, "no wav")
            continue
        t0 = time.time()
        y16, f0, ctrl = extract6d_rmvpe(wavp)
        y = render(core, mean_emb, vae, ad, wg, phs, durs, f0, ctrl)
        audio = vocode(y, f0, ctrl, vae, ad, model)
        out = os.path.join(OUT_DIR, name + "_final.wav")
        sf.write(out, audio, 44100)
        sf.write(os.path.join(OUT_DIR, name + "_real.wav"),
                 sf.read(wavp)[0], sf.read(wavp)[1])
        rep["utts"][name] = {
            "speaker": spk, "frames": int(len(f0)),
            "render_s": round(time.time() - t0, 1),
            "phones": " ".join(phs)[:160], "final_wav": out,
            "finite": bool(np.isfinite(audio).all())}
        print(name, rep["utts"][name]["render_s"], "s", flush=True)
    json.dump(rep, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("evidence ->", OUT)


if __name__ == "__main__":
    main()
