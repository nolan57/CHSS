# -*- coding: utf-8 -*-
"""dA9_render_hybrid: render the DSS-hybrid side of the D-A9 head-to-head.

Same-target protocol (registered, shift record D-A9):
  input = the 3 DDSP-SVC val clips' own observables (6D @100 fps + f0) and
  their phoneme timeline (SOFA cantonese alignment of the ASR lyrics) —
  same information class as DDSP-SVC's input (content + f0 from the source
  audio; no target waveform passes through).

Chain (the adopted hybrid architecture, D-A1):
  phoneme timeline -> arm-2 CoreArtic (singer-independent, mean-trained
      embedding) -> 10-D articulator params -> a44 [T,44]  (D6 contract)
  6D controls -> frozen BioLatentVAE + B-b-05 adapter -> refined_dsp [T,6]
  per 10 ms frame: lf_flow(f0, tension, airflow, omega, larynx, attack)
      -> KL lattice(areas_t) -> y_dsp @16 kHz
  L4 completion v1 (64-mel @16k denoiser) contributes an envelope delta
  NSF-HiFiGAN (44.1k, shared with DDSP-SVC) vocodes: vocoder-mel with the
      L4 delta applied on <=8 kHz bands, f0 = clip's own

Usage: python -X utf8 dA9_render_hybrid.py [--out dA9_render_out.json]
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
from scipy.signal import resample_poly

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.source_interface import (           # noqa: E402
    lf_flow, lf_to_lattice, ENGINE_RATE)
from tract.waveguide import TractWaveguide     # noqa: E402
from train_stg2_core import CoreArtic          # noqa: E402
from train_bb05_adapter import SingerAdapter   # noqa: E402
from bio_latent.bio_vae import BioLatentVAE    # noqa: E402

VAL = ["1986-11_024", "1986-11_026", "1986-11_027"]
PREP = os.path.join(BASE, "data_pipeline", "dA9_val")
SOFA_CSV = os.path.join(PREP, "sofa", "transcriptions", "transcriptions.csv")
CORE_CKPT = os.path.join(BASE, "stg2_arm2_out", "stg2_core.pt")
ADAPTER_CKPT = os.path.join(BASE, "bb05_adapter.pt")
VAE_CKPT = os.path.join(BASE, "checkpoints", "bio_latent_final.pth")
L4_CKPT = os.path.join(BASE, "l4_completion.pt")
NSF_DIR = r"D:\Docs\DDSP-SVC\pretrain\nsf_hifigan"
VOCAB = json.load(open(os.path.join(
    BASE, "data_pipeline", "data03_stg2_real_geo", "stg2_real_vocab.json"),
    encoding="utf-8"))["phn"]

# IPA rime token -> jyutping final (invert of dA9_prep_val.RIMES)
RIME_TOKEN_TO_FINAL = {
    "ɐ": "a", "a:": "aa", "a:i": "aai", "a:u": "aau",
    "ɐi": "ai", "ɐu": "au", "ˈɛ:": "e", "ɛ:": "e",
    "i:": "i", "i:u": "iu", "ɔ:": "o", "ɔ:i": "oi", "ou": "ou",
    "u:": "u", "u:i": "ui", "œ:": "oe", "ɵy": "eoi", "ɵ": "eon",
    "y:": "yu", "ɪ": "i", "ʊ": "u", "m̩": "m",
}
FINAL_MAP = {
    "a": "a", "aa": "a", "aai": "ai", "aau": "ao",
    "am": "an", "aam": "an", "an": "an", "aan": "an",
    "ang": "ang", "aang": "ang", "ap": "a", "aap": "a",
    "at": "a", "aat": "a", "ak": "a", "aak": "a",
    "ai": "ai", "au": "ao",
    "e": "e", "ei": "ei", "eng": "eng", "ek": "e",
    "i": "i", "iu": "iu", "im": "in", "in": "in",
    "ing": "ing", "ik": "i", "ip": "i",
    "o": "o", "oi": "ai", "ou": "ou", "on": "ong", "ong": "ong",
    "ot": "o", "ok": "o",
    "u": "u", "ui": "ui", "un": "un", "ung": "ong",
    "ut": "u", "uk": "u",
    "oe": "e", "oeng": "ong", "oek": "o",
    "eoi": "vn", "eon": "un", "eot": "un",
    "yu": "v", "yun": "vn", "yut": "v",
    "m": "en", "ng": "en",
}


def build_timeline(clip, T, csv_path=None):
    """SOFA ph_seq/ph_dur -> per-frame Mandarin-final id [T] (58-vocab);
    consonant frames are coarticulated with their syllable's final."""
    csv_path = csv_path or SOFA_CSV
    row = None
    for r in csv.DictReader(open(csv_path, encoding="utf-8")):
        if r["name"] == clip:
            row = r
    assert row is not None, f"{clip} not in {csv_path}"
    ph = row["ph_seq"].split()
    dur = [float(x) for x in row["ph_dur"].split()]
    frames = np.full(T, VOCAB.index("SP"), dtype=np.int64)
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
        rime = next((x for x in toks if x in RIME_TOKEN_TO_FINAL), None)
        jyut_final = RIME_TOKEN_TO_FINAL.get(rime) if rime else None
        mand = FINAL_MAP.get(jyut_final)
        fid = VOCAB.index(mand) if mand else VOCAB.index("SP")
        a, b = t, t + sum(dur[i:j])
        ia, ib = int(a * 100), min(int(np.ceil(b * 100)), T)
        if ib > ia:
            frames[ia:ib] = fid
        t = b
        i = j
    return frames


class L4Completion(torch.nn.Module):
    """matches train_l4_completion.py exactly (n_mels=64, hidden=128)."""

    def __init__(self, n_mels=64, hidden=128):
        super().__init__()
        self.enc = torch.nn.Sequential(
            torch.nn.Conv1d(n_mels, hidden, 3, 1, 1), torch.nn.GELU(),
            torch.nn.Conv1d(hidden, hidden, 3, 1, 1), torch.nn.GELU(),
            torch.nn.Conv1d(hidden, hidden, 3, 1, 1), torch.nn.GELU())
        self.dec = torch.nn.Sequential(
            torch.nn.Conv1d(hidden, hidden, 3, 1, 1), torch.nn.GELU(),
            torch.nn.Conv1d(hidden, hidden, 3, 1, 1), torch.nn.GELU(),
            torch.nn.Conv1d(hidden, n_mels, 3, 1, 1))
        self.gate = torch.nn.Parameter(torch.tensor(0.5))

    def forward(self, x):
        return x + self.gate * self.dec(self.enc(x))


def load_models():
    ck = torch.load(CORE_CKPT, map_location="cpu")
    assert ck.get("arm") == "artic", "arm-2 checkpoint required"
    core = CoreArtic(ck["phn_dim"], singer_dim=ck["singer_dim"])
    core.load_state_dict(ck["state"])
    core.eval()
    held = set(ck.get("heldout_ids", []))
    trained = [i for i in range(ck["singer_dim"]) if i not in held]
    with torch.no_grad():
        mean_emb = core.singer_emb(
            torch.tensor(trained, dtype=torch.long)).mean(0).detach()
    vae_ck = torch.load(VAE_CKPT, map_location="cpu")
    va = vae_ck.get("args", {}) or {}
    vae = BioLatentVAE(
        control_dim=6, hidden_dim=va.get("hidden", 64),
        cond_dim=va.get("cond", 32), style_dim=va.get("style", 16),
        n_styles=va.get("n_styles", 8),
        n_speakers=vae_ck["model"]["speaker_bank.weight"].shape[0])
    vae.load_state_dict(vae_ck["model"], strict=False)
    vae.eval()
    for p in vae.parameters():
        p.requires_grad_(False)
    ad = SingerAdapter()
    ad.load_state_dict(torch.load(ADAPTER_CKPT, map_location="cpu")["state"])
    ad.eval()
    l4 = L4Completion()
    l4.load_state_dict(torch.load(L4_CKPT, map_location="cpu")["state"])
    l4.eval()
    return core, mean_emb, vae, ad, l4


def render_clip(core, mean_emb, vae, ad, clip, wg):
    z = np.load(os.path.join(PREP, clip + ".npz"))
    f0 = z["f0"].astype(np.float64)                    # Hz, 0 = unvoiced
    ctrl = z["controls"].astype(np.float32)            # [T,6] canonical
    T = len(f0)
    fid = build_timeline(clip, T)
    phn = np.zeros((T, len(VOCAB)), dtype=np.float32)
    phn[np.arange(T), fid] = 1.0
    logf0 = np.where(f0 > 0, np.log(np.maximum(f0, 1e-6)), 0.0)

    t0 = time.time()
    with torch.no_grad():
        _, a44 = core(torch.from_numpy(phn),
                      torch.from_numpy(logf0.astype(np.float32)).unsqueeze(1),
                      torch.zeros(len(phn), dtype=torch.long),
                      singer_emb_override=mean_emb)
        a44 = a44.squeeze(1).numpy()                    # [T,44] m^2
        c_t = torch.from_numpy(ctrl).unsqueeze(1)       # [T,1,6]
        mu, _ = vae.encode(c_t, torch.zeros(T, 32))
        dz = ad(torch.from_numpy(ctrl))
        out = vae(c_t, style=torch.zeros(T, dtype=torch.long),
                  speaker=torch.zeros(T, dtype=torch.long),
                  z_override=(mu.squeeze(1) + dz).unsqueeze(1))
        refined = out["refined_dsp"].squeeze(1).numpy()  # [T,6] canonical
    prep_s = time.time() - t0

    # canonical cols [f0n, cent, tilt, rms, attack, omega] ->
    # lf params: tension=cent, airflow=rms, larynx_r=tilt,
    #            omega=omega, attack=attack
    tens, airflow = refined[:, 1], refined[:, 3]
    laryn, omeg, atk = refined[:, 2], refined[:, 5], refined[:, 4]

    n16f = int(round(0.01 * ENGINE_RATE))
    nlatf = int(round(0.01 * wg.sample_rate))
    parts = []
    t0 = time.time()
    phase = 0.0                                  # glottal phase, periods
    for t in range(T):
        f0t = float(f0[t])
        if f0t <= 0:
            u_lat = torch.zeros(1, nlatf)
        else:
            u_g, _ = lf_flow(f0t, float(tens[t]), float(airflow[t]),
                             float(omeg[t]), float(laryn[t]), float(atk[t]),
                             n16f, noise_bias=-6.0)  # P3-H1 clean modal fix
            u = u_g.detach().numpy().ravel()
            # phase-continuous framing: rotate this frame's harmonic source
            # by the accumulated phase (fractional-sample shift) so pulses
            # do not reset every 10 ms (a 100 Hz frame-rate buzz otherwise)
            shift = (phase * ENGINE_RATE / f0t) % (ENGINE_RATE / f0t)
            idx = np.arange(n16f) + shift
            u_s = np.interp(idx, np.arange(n16f), u,
                            period=n16f) if False else np.interp(
                idx, np.arange(n16f), u, left=u[0], right=u[-1])
            u_g = torch.from_numpy(u_s.astype(np.float32)).unsqueeze(0)
            phase = (phase + f0t * n16f / ENGINE_RATE) % 1.0
            u_lat = lf_to_lattice(u_g, wg.sample_rate)
        areas = torch.from_numpy(a44[t]).float().unsqueeze(0)
        p = wg(areas, u_lat)
        p16 = torch.nn.functional.interpolate(
            p.unsqueeze(1), size=n16f, mode="linear",
            align_corners=False).squeeze(1)
        parts.append(p16.detach().numpy().ravel())
    y = np.concatenate(parts)[:T * n16f]
    render_s = time.time() - t0
    stats = dict(frames=int(T), prep_s=round(prep_s, 1),
                 render_s=round(render_s, 1),
                 rtf=round(render_s / (T * 0.01), 2))
    return y, a44, f0, stats


def mel64_16k(y16):
    """train_l4_completion mel convention (doubled-power dB)."""
    m = librosa.feature.melspectrogram(
        y=y16, sr=16000, n_fft=1024, hop_length=160, n_mels=64)
    return librosa.power_to_db(m ** 2 + 1e-12)          # [64, T16]


def vocode(y16, f0):
    """NSF-HiFiGAN on the pure y_dsp vocoder-mel (no L4 delta in round 1:
    L4 v1 has never seen physics renders — its delta corrupts the vocoder
    input; the render-paired L4 v2 is the registered round-2 fix layer)."""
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
    Th = mel128.shape[1]
    hop_fps = 44100 / cfg["hop_size"]
    t128 = np.arange(Th) / hop_fps
    fv = np.interp(t128, np.arange(len(f0)) / 100.0, f0)
    fv = np.where(fv > 0, fv, 0.0)
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel128[None]).float(),
                    torch.from_numpy(fv[None]).float())
    return audio.squeeze().numpy(), dict(mel_frames=Th, l4_delta=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dA9_render_out.json")
    args = ap.parse_args()
    os.chdir(BASE)
    core, mean_emb, vae, ad, l4 = load_models()
    wg = TractWaveguide()
    rep = {"component": "D-A9 DSS-hybrid same-target render v0",
           "chain": "SOFA-cantonese timeline -> arm-2 CoreArtic (mean-emb) "
                    "-> a44 -> 6D(frozen VAE + bb05 adapter) LF -> KL "
                    "lattice @16k -> L4 v1 envelope delta -> shared "
                    "NSF-HiFiGAN @44.1k",
           "vocoder": "NSF-HiFiGAN 44.1k/128mel, same model as DDSP-SVC",
           "caveats": [
               "jyutping->Mandarin 58-vocab final approximation (map in "
               "dA9_val_prep_out.json)",
               "L4 v1 = denoising pretrain, not render-paired completion "
               "(v2 pending background paired training)",
               "alignment confidence ~0.45 (SOFA cantonese ckpt)",
           ],
           "clips": {}}
    for clip in VAL:
        y16, a44, f0, stats = render_clip(core, mean_emb, vae, ad, clip, wg)
        y16n = y16 / max(1e-9, np.abs(y16).max()) * 0.8
        sf.write(f"dA9_ydsp_{clip}.wav", y16n, 16000)
        audio, vstats = vocode(y16, f0)
        peak = float(np.abs(audio).max())
        if peak > 0:
            audio = audio / peak * 0.8
        sf.write(f"dA9_hybrid_{clip}.wav", audio, 44100)
        a_cm2 = a44 * 1e4
        rep["clips"][clip] = dict(**stats, **vstats,
                                  finite=bool(np.isfinite(audio).all()),
                                  peak=round(peak, 3),
                                  a44_min_cm2=round(float(a_cm2.min()), 3),
                                  a44_max_cm2=round(float(a_cm2.max()), 3),
                                  a44_contract=bool((a_cm2 >= 0.3).all()
                                                    and (a_cm2 <= 12.0).all()),
                                  voiced_pct=round(float((f0 > 0).mean()
                                                         * 100), 1))
        print(clip, rep["clips"][clip], flush=True)
    json.dump(rep, open(args.out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("evidence ->", args.out)


if __name__ == "__main__":
    main()
