# -*- coding: utf-8 -*-
"""pcf7c_p12_nsf_vs_instrument: P1.2 — is 220 Hz L3 collapse NSF or env_formants?

P1.1 showed: L1 physics + L2 physical mel keep F1 identity at 220;
L3 (NSF → env_formants) collapses. This probe splits L3 into:

  A  physical mel spectrum (no NSF) → peak pick
  B  NSF audio → env_formants 180 Hz floor   (current production instrument)
  C  NSF audio → env_formants 2*F0 floor     (high-F0 family: p2_e2 / soprano)
  D  NSF audio → env_formants 3*F0 floor
  E  harmonic-lattice check: are collapsed peaks on F0 harmonics?

Control F0=120 (known good) vs F0=220 (hole). α=0, geo-lib, no retrain.

Run:  python -X utf8 pcf7c_p12_nsf_vs_instrument.py
Writes pcf7c_p12_out.json
"""
import json
import os
import sys

import numpy as np
import torch
import librosa
from scipy.signal import resample_poly

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow, lf_to_lattice, ENGINE_RATE
from dA9_render_hybrid import NSF_DIR
from dA9_r2v3_train import render_mel128

OUT = os.path.join(BASE, "pcf7c_p12_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
PILOT = ["i", "a", "u"]
F0S = [120.0, 220.0]
T = 60


def render_kl_y16(a44_cm2, f0):
    wg = TractWaveguide()
    a44 = np.clip(a44_cm2.astype(np.float32), 0.3e-4, None)
    a44t = np.tile(a44[None, :], (T, 1))
    n16f = int(round(0.01 * ENGINE_RATE))
    u_g, _ = lf_flow(float(f0), 0.5, 0.4, 0.5, 0.5, 0.3, T * 160,
                     noise_bias=-6.0)
    u = u_g.detach().numpy().ravel()
    rows = np.stack([u[t * n16f:(t + 1) * n16f] for t in range(T)])
    u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
    p = wg(torch.from_numpy(a44t).float(), u_lat)
    p16 = torch.nn.functional.interpolate(
        p.unsqueeze(1), size=n16f, mode="linear",
        align_corners=False).squeeze(1).detach().numpy()
    y = np.concatenate(p16)[:T * n16f]
    return (y / max(1e-9, np.abs(y).max()) * 0.8).astype(np.float32)


def env_formants_floored(audio, sr=44100, t_center=0.30, n_form=2,
                         floor_db=20.0, f_lo=180.0):
    """ZW-V1 env_formants with configurable low-frequency cut."""
    if torch.is_tensor(audio):
        audio = audio.detach().cpu().numpy()
    y = resample_poly(np.asarray(audio, dtype=np.float64), 16000, sr)
    c = int(t_center * 16000)
    half = 1200
    seg = y[max(0, c - half):c + half] * np.hanning(2 * half)
    spec = np.abs(np.fft.rfft(seg, n=8192))
    freqs = np.fft.rfftfreq(8192, 1.0 / 16000.0)
    db = 20.0 * np.log10(spec + 1e-12)
    db[freqs < f_lo] = float(db[freqs >= f_lo].min())
    k = 135
    pad = np.pad(db, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    env = env - env.max()
    out = []
    for i in range(2, len(freqs) - 2):
        if env[i] >= env[i - 1] and env[i] >= env[i + 1] \
                and freqs[i] >= f_lo and env[i] >= -floor_db:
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


def mel_peaks_from_phys_mel(mel, n_form=2):
    """Peak pick on physical log-mel mean envelope (no NSF)."""
    env = mel.mean(axis=1)
    k = 5
    pad = np.pad(env, (k // 2, k // 2), mode="edge")
    sm = np.convolve(pad, np.ones(k) / k, mode="valid")
    sm = sm - sm.max()
    hz = librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0)
    peaks = []
    for i in range(2, len(sm) - 2):
        if sm[i] >= sm[i - 1] and sm[i] >= sm[i + 1] \
                and hz[i] >= 180.0 and sm[i] >= -25.0:
            peaks.append(float(hz[i]))
    merged = []
    for fr in peaks:
        if merged and fr - merged[-1] < 150.0:
            continue
        merged.append(fr)
    return merged[:n_form]


def f1_max(forms):
    f1 = {v: forms[v][0] for v in PILOT if forms[v]}
    if len(f1) < 3:
        return False, f1
    return bool(f1["a"] > f1["i"] and f1["a"] > f1["u"]), f1


def harmonic_hit(freq, f0, tol=25.0):
    if f0 <= 0:
        return None
    n = max(1, int(round(freq / f0)))
    return abs(freq - n * f0) <= tol, n


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44 = lib["a44"].item()

    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop_fps = 44100 / cfg["hop_size"]

    results = {}
    for f0 in F0S:
        A, B, C, D, E = {}, {}, {}, {}, {}
        for v in PILOT:
            y16 = render_kl_y16(a44[v], f0)
            mel = render_mel128(y16)
            # A — physical mel peaks (no NSF)
            A[v] = [round(x) for x in mel_peaks_from_phys_mel(mel)]
            # NSF
            Tm = mel.shape[1]
            tt = np.arange(Tm) / hop_fps
            fv = np.interp(tt, np.arange(100) / 100.0, np.full(100, f0))
            fv = np.where(fv > 0, fv, 0.0)
            with torch.no_grad():
                audio = gen(torch.from_numpy(mel[None]).float(),
                            torch.from_numpy(fv[None]).float())
            a = audio.squeeze().numpy()
            a = a / max(1e-9, np.abs(a).max()) * 0.8
            # B — production instrument
            B[v] = [round(x) for x in env_formants_floored(a, f_lo=180.0)]
            # C — 2*F0 floor (high-F0 family)
            C[v] = [round(x) for x in env_formants_floored(a, f_lo=2.0 * f0)]
            # D — 3*F0 floor
            D[v] = [round(x) for x in env_formants_floored(a, f_lo=3.0 * f0)]
            # E — harmonic lattice on B peaks
            hits = []
            for fr in B[v]:
                h = harmonic_hit(fr, f0)
                hits.append({"f": fr, "harmonic": h[0] if h else None,
                             "n": h[1] if h else None})
            E[v] = hits

        okA, fA = f1_max({v: A[v] for v in PILOT})
        okB, fB = f1_max({v: B[v] for v in PILOT})
        okC, fC = f1_max({v: C[v] for v in PILOT})
        okD, fD = f1_max({v: D[v] for v in PILOT})
        results[str(int(f0))] = {
            "A_mel_peaks_nonsf": A,
            "B_env_180": B,
            "C_env_2F0": C,
            "D_env_3F0": D,
            "E_harmonic_hits_B": E,
            "F1_a_max": {"A_mel": okA, "B_env180": okB, "C_env2F0": okC,
                         "D_env3F0": okD},
            "F1_maps": {"A": fA, "B": fB, "C": fC, "D": fD},
        }
        print(f0, "F1_a_max", results[str(int(f0))]["F1_a_max"], flush=True)
        print("  B", B, "C", C, flush=True)

    # decision
    b220 = results["220"]["F1_a_max"]
    if b220["B_env180"] and not b220["A_mel"]:
        verdict = "instrument A weak; B OK"
    elif (not b220["B_env180"]) and b220["C_env2F0"]:
        verdict = ("INSTRUMENT — 2*F0 floor restores identity at 220; "
                   "production env_formants 180 Hz floor is register-unsafe")
    elif (not b220["B_env180"]) and (not b220["C_env2F0"]) \
            and b220["A_mel"]:
        verdict = ("NSF — physical mel peaks OK but NSF audio fails even "
                   "with 2*F0 floor; vocoder collapses formant structure")
    elif (not b220["B_env180"]) and (not b220["C_env2F0"]) \
            and (not b220["A_mel"]):
        verdict = "BOTH — mel peaks and NSF/instruments fail at 220"
    else:
        verdict = "B_env180 already PASS at 220 — re-check P1.1"

    # harmonic fraction at 220
    h220 = results["220"]["E_harmonic_hits_B"]
    n_hit = sum(1 for v in PILOT for h in h220[v] if h["harmonic"])
    n_tot = sum(len(h220[v]) for v in PILOT)

    out = {
        "gate": "P1.2 — NSF vs env_formants instrument at 220 Hz",
        "question": "L3 collapse = vocoder or peak-extraction?",
        "results": results,
        "harmonic_hits_at_220_B_peaks": {"hit": n_hit, "total": n_tot},
        "verdict": verdict,
        "status": {
            "P1_1": "L3_fail_220",
            "P1_2": "RUN",
            "P3": "GUARDED_PILOT_ELIGIBLE",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("VERDICT:", verdict, "->", OUT)


if __name__ == "__main__":
    main()
