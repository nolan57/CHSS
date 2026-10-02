# -*- coding: utf-8 -*-
"""pcf7d_p13_ig3_instrument: P1.3 — register-safe IG-3 F1 instrument.

220 Hz cause is INSTRUMENT (P1.2): identity exists in physical mel and
NSF audio (soft centroid) but production env_formants peak pick collapses.

This arm replaces ONLY the F1 measurement implementation inside IG-3.
Unchanged: geo-lib, renderer ckpt, α, R1/R2 semantics, thresholds.

Instrument (minimal F0-aware harmonic-aware):
  * known F0
  * F1 := energy-weighted soft centroid in the F1 analysis window
    (same family as the P1.2 diagnostic that recovered identity)
  * peak picker retained as DIAGNOSTIC only; peaks locked to n·F0 (n≥2)
    are demoted and never used as the IG-3 F1 observable
  * gate bars unchanged: R1 F1(a)>F1(i),F1(u) · R2 |F1-geo_lib|≤200 Hz

Also writes a side-by-side audit table (old env_formants vs new IG-3).
Does NOT overwrite pcf7b/pcf7c evidence.

Run:  python -X utf8 pcf7d_p13_ig3_instrument.py
Writes pcf7d_p13_out.json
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
from dA9_r2v3_train import render_mel128, f0_chan, VOWS
from pcf3_pilot_train import build_model, load_geo_cm2, vid_to_1hot
from pcf4_a2_zwv1_indep import env_formants  # OLD instrument (regression)

OUT = os.path.join(BASE, "pcf7d_p13_out.json")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
PILOT = ["i", "a", "u"]
F0S = [120.0, 220.0, 300.0, 385.0]
ALPHAS = [0.0, 0.1]
T = 60

# IG-3 R2 bar — UNCHANGED from freeze
F1_BASIN_TOL = 200.0
# F1 analysis window — UNCHANGED semantics (fixed, not target-centered)
F1_WIN = (250.0, 800.0)
FORM_TAU = 0.25
HARM_TOL = 30.0   # peak within this of n·F0 (n≥2) is harmonic-locked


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


def audio_envelope(audio, sr=44100, t_center=0.30):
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
    return env - env.max(), freqs


def is_harmonic_locked(fr, f0, tol=HARM_TOL):
    """True if fr ≈ n·F0 for n≥2 (harmonic lattice, not a free formant)."""
    if f0 <= 0:
        return False, None
    n = int(round(fr / f0))
    if n < 2:
        return False, None
    return abs(fr - n * f0) <= tol, n


def ig3_f1_new(audio, f0):
    """Register-safe F1: soft centroid in F1 window.

    Harmonic-locked peaks are demoted (diagnostic only) and never become
    the IG-3 F1 value. Identity criterion = energy center, matching the
    P1.2 diagnostic that independently proved NSF keeps identity.
    """
    env, freqs = audio_envelope(audio)
    # soft centroid (energy-weighted) in fixed F1 window
    t = torch.as_tensor(freqs, dtype=torch.float64)
    e = torch.as_tensor(env, dtype=torch.float64)
    mask = (t >= F1_WIN[0]) & (t <= F1_WIN[1])
    if int(mask.sum()) < 3:
        return None, []
    w = torch.softmax(e[mask] / FORM_TAU, dim=-1)
    c1 = float((w * t[mask]).sum())
    # diagnostic peaks + harmonic lock labels
    peaks = []
    for i in range(2, len(freqs) - 2):
        if env[i] >= env[i - 1] and env[i] >= env[i + 1] \
                and freqs[i] >= 180.0 and env[i] >= -20.0:
            locked, n = is_harmonic_locked(float(freqs[i]), f0)
            peaks.append({
                "f": round(float(freqs[i]), 1),
                "harmonic_locked": bool(locked),
                "n": n,
            })
    # demote harmonic-locked peaks from being 'the F1 peak'
    free = [p for p in peaks if not p["harmonic_locked"]]
    return c1, {"peaks": peaks, "free_peaks": free,
                "F1_soft_centroid": round(c1, 1)}


def ig3_r1_r2(f1_map, fm_lib):
    f1 = {v: f1_map[v] for v in PILOT}
    r1 = bool(f1["a"] > f1["i"] and f1["a"] > f1["u"])
    basin = {v: abs(f1[v] - float(fm_lib[v][0])) <= F1_BASIN_TOL
             for v in PILOT}
    r2 = all(basin.values())
    return {
        "F1": {v: round(f1[v], 1) for v in PILOT},
        "R1_F1_a_max": r1,
        "R2_basin": r2,
        "basin_detail": basin,
        "PASS": bool(r1 and r2),
    }


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44 = lib["a44"].item()
    fm_lib = lib["formants_meas"].item()
    geo = load_geo_cm2()

    model, _ = build_model("r2")
    model.load_state_dict(torch.load(A2_CKPT, map_location="cpu")["state"])
    model.eval()

    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop_fps = 44100 / cfg["hop_size"]

    matrix = {}
    audit = []
    for alpha in ALPHAS:
        matrix[str(alpha)] = {}
        for f0 in F0S:
            new_f1, old_f1 = {}, {}
            diag = {}
            for v in PILOT:
                vi = VOWS.index(v)
                y16 = render_kl_y16(a44[v], f0)
                mp = render_mel128(y16)
                a44g = geo[vi][None, :].repeat(T, 0)
                f_s = f0_chan(np.full(100, f0), T)[0, :T]
                X = np.concatenate([a44g.T, f_s[None, :]], 0)[None]
                Z = torch.zeros(1, T, 32)
                Vt = torch.from_numpy(
                    vid_to_1hot(np.full(T, vi, np.int64), T)[None]).float()
                with torch.no_grad():
                    mn = model(torch.from_numpy(X).float(), Z, Vt).numpy()[0]
                Th = min(mp.shape[1], mn.shape[1])
                mel = mp[:, :Th] + alpha * (mn[:, :Th] - mp[:, :Th])
                Tm = mel.shape[1]
                tt = np.arange(Tm) / hop_fps
                fv = np.interp(tt, np.arange(100) / 100.0,
                               np.full(100, f0))
                fv = np.where(fv > 0, fv, 0.0)
                with torch.no_grad():
                    audio = gen(torch.from_numpy(mel[None]).float(),
                                torch.from_numpy(fv[None]).float())
                a = audio.squeeze().numpy()
                a = a / max(1e-9, np.abs(a).max()) * 0.8

                c1, d = ig3_f1_new(a, f0)
                new_f1[v] = c1
                diag[v] = d
                old = env_formants(a)   # OLD instrument
                old_f1[v] = old[0] if old else None
                audit.append({
                    "alpha": alpha, "f0": int(f0), "vowel": v,
                    "old_env_formants_F1": round(old_f1[v], 1)
                    if old_f1[v] else None,
                    "new_IG3_soft_centroid_F1": round(c1, 1),
                    "geo_lib_F1": round(float(fm_lib[v][0]), 1),
                    "harmonic_locked_peaks": [
                        p for p in d["peaks"] if p["harmonic_locked"]],
                })
                print(f"α={alpha} f0={f0} {v} old={old_f1[v] and round(old_f1[v])} "
                      f"new={c1:.1f} lib={float(fm_lib[v][0]):.0f}", flush=True)

            gate_new = ig3_r1_r2(new_f1, fm_lib)
            gate_old = ig3_r1_r2(
                {v: old_f1[v] for v in PILOT if old_f1[v] is not None}
                if all(old_f1[v] is not None for v in PILOT) else new_f1,
                fm_lib) if all(old_f1[v] is not None for v in PILOT) else None
            matrix[str(alpha)][str(int(f0))] = {
                "new_IG3": gate_new,
                "old_env_formants_R1": (
                    bool(old_f1["a"] > old_f1["i"] and old_f1["a"] > old_f1["u"])
                    if all(old_f1[v] is not None for v in PILOT) else None),
                "diag": diag,
            }
            print(f"  IG-3 new PASS={gate_new['PASS']} "
                  f"R1={gate_new['R1_F1_a_max']} R2={gate_new['R2_basin']}",
                  flush=True)

    # hard acceptance: 220 R1/R2 under NEW instrument
    g220 = matrix["0.0"]["220"]["new_IG3"]  # α=0 canonical
    g220_ok = g220["PASS"]
    all_f0 = all(
        matrix[str(a)][str(int(f))]["new_IG3"]["PASS"]
        for a in ALPHAS for f in F0S)
    f0_list = [int(f) for f in F0S]
    per_f0 = {str(f): all(
        matrix[str(a)][str(f)]["new_IG3"]["PASS"] for a in ALPHAS)
        for f in f0_list}

    out = {
        "gate": "P1.3 — register-safe IG-3 F1 instrument",
        "changes": "F1 measurement implementation only",
        "unchanged": [
            "geo-lib identity source", "renderer checkpoint", "α set",
            "IG-3 R1/R2 semantics", "F1_BASIN_TOL=200", "F1_WIN fixed",
        ],
        "instrument": {
            "F1_observable": "energy-weighted soft centroid in F1_WIN",
            "harmonic_policy": "peaks within 30 Hz of n·F0 (n≥2) demoted "
                               "from IG-3 F1 (diagnostic only)",
            "thresholds": "unchanged — estimator swapped, gate bars kept",
        },
        "audit_side_by_side": audit,
        "matrix": matrix,
        "hard_acceptance": {
            "F0_220_R1R2_new": g220,
            "F0_220_PASS": bool(g220_ok),
            "per_F0_PASS": per_f0,
            "all_F0_all_alpha_PASS": bool(all_f0),
        },
        "verdict": {
            "P1_F0_uniformity": (
                "CLOSED" if all_f0 else
                "OPEN" if not g220_ok else
                "PARTIAL"),
            "220_hz": (
                "INSTRUMENT_CLOSED" if g220_ok else "STILL_OPEN"),
            "note": (
                "new estimator recovers identity already proven in physical "
                "mel + NSF soft centroid (P1.2); not a threshold rescue"
                if g220_ok else "see audit"),
        },
        "regression_baseline_kept": [
            "pcf7b_p11_out.json", "pcf7c_p12_out.json",
            "pcf7c_p12_centroid_diag.json",
        ],
        "status": {
            "P1_2": "INSTRUMENT_CONFIRMED",
            "P1_3": "RUN",
            "P3": "GUARDED_PILOT_ELIGIBLE",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("VERDICT", out["verdict"], "->", OUT)


if __name__ == "__main__":
    main()
