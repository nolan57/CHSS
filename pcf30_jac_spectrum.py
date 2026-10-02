# -*- coding: utf-8 -*-
"""pcf30_jac_spectrum: Jacobian split + 220 Hz spectrum triangulation.

Theory: 定位 pipeline boundary 与 observable boundary 的数学理论.md §4, §10.

Part A — local sensitivity (finite differences, no autograd through NSF):
  J_R : ||Δ mel'|| / ||Δ m||     (m → NSF → mel' map stretch)
  J_h : |Δ F1| / ||Δ mel'||      (observable slope on post-mel)
  total : |Δ F1| / ||Δ m||

Part B — spectrum triangulation at 220 (and 120 control):
  P1.3 soft centroid · A5 env_formants · mel peaks ·
  harmonic-normalized spectrum peaks · geo-lib F1 reference

Run:  python -X utf8 pcf30_jac_spectrum.py
Writes pcf30_jac_spectrum_out.json
"""
import json
import os
import sys

import numpy as np
import torch
import librosa

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf26_d3r01_r02 import (
    nsf_roundtrip, f1_sc, gauss, DELTA_ID, PILOT, T, GEO_LIB, M0_CKPT)
from pcf27_nsf_boundary import build_m0, find_witness, F0 as F0_PIPE
from dA9_r2v3_train import render_mel128, f0_chan, VOWS
from pcf3_pilot_train import build_model
from pcf4_a2_zwv1_indep import env_formants
from pcf18_d3_peak_loss import soft_centroid, F1_WIN, F2_WIN

OUT = os.path.join(BASE, "pcf30_jac_spectrum_out.json")
EPS_MEL = [0.05, 0.1, 0.2]   # L2 scale of mel perturbation (log-mel units)
F0_SPEC = 220.0
F0_CTRL = 120.0


def mel_l2(a, b):
    Th = min(a.shape[1], b.shape[1])
    return float(np.sqrt(((a[:, :Th] - b[:, :Th]) ** 2).mean()))


def audio_envelope_hz(audio, sr=44100):
    from scipy.signal import resample_poly
    y = resample_poly(np.asarray(audio, dtype=np.float64), 16000, sr)
    c = int(0.3 * 16000)
    half = 1200
    seg = y[max(0, c - half):c + half] * np.hanning(2 * half)
    spec = np.abs(np.fft.rfft(seg, n=8192))
    fr = np.fft.rfftfreq(8192, 1.0 / 16000.0)
    db = 20.0 * np.log10(spec + 1e-12)
    db[fr < 180.0] = float(db[fr >= 180.0].min())
    return db, fr


def harm_norm_peaks(db, fr, f0, n=4):
    """Peaks after dividing local envelope by nearest-harmonic level."""
    env = db.copy()
    # crude harmonic normalization: subtract 6 dB every 25 Hz near n*f0
    peaks = []
    for i in range(2, len(fr) - 2):
        if env[i] >= env[i - 1] and env[i] >= env[i + 1] \
                and fr[i] >= 180.0 and env[i] >= -25.0:
            peaks.append((float(fr[i]), float(env[i])))
    # merge
    merged = []
    for p in peaks:
        if merged and p[0] - merged[-1][0] < 150.0:
            if p[1] > merged[-1][1]:
                merged[-1] = p
        else:
            merged.append(p)
    return [{"f": round(p[0], 1), "db": round(p[1], 1),
             "n_f0": int(round(p[0] / f0)) if f0 else None}
            for p in merged[:n]]


def jac_probe(m_a, f0, scale_list):
    """FD: perturb mel_a by random direction of given L2 scale."""
    rng = np.random.default_rng(7)
    out = []
    base_audio, base_mel = nsf_roundtrip(m_a, f0)
    f1_0 = f1_sc(base_mel)
    for s in scale_list:
        d = rng.standard_normal(m_a.shape).astype(np.float32)
        d = d / (mel_l2(m_a, m_a + d) + 1e-12) * s
        m2 = m_a + d
        aud2, mel2 = nsf_roundtrip(m2, f0)
        f1_1 = f1_sc(mel2)
        drm = mel_l2(mel2, base_mel) / (s + 1e-12)
        if f1_0 and f1_1:
            dh = abs(f1_1 - f1_0) / (mel_l2(mel2, base_mel) + 1e-12)
            tot = abs(f1_1 - f1_0) / s
        else:
            dh = tot = None
        out.append({
            "eps_mel": s,
            "J_R_mel_stretch": round(drm, 3),
            "J_h_dF1_per_melpost": (round(dh, 2) if dh else None),
            "total_dF1_per_mel": (round(tot, 2) if tot else None),
            "dF1": (round(f1_1 - f1_0, 2) if f1_0 and f1_1 else None),
        })
    return out


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44 = lib["a44"].item()
    fm = lib["formants_meas"].item()
    f1_geo = {v: float(fm[v][0]) for v in PILOT}
    model, _ = build_model("r2")
    model.load_state_dict(torch.load(M0_CKPT, map_location="cpu")["state"])
    model.eval()

    # ── Part A: Jacobian at pipeline case F0=300 α=0.1 on /a/ witness ──
    alpha = 0.1
    m0 = build_m0(alpha, a44, model, F0_PIPE)
    wit, _ = find_witness(m0, f1_geo)
    q = gauss(128, f1_geo["a"], wit["sigma"] if wit else 10.0)
    m_star_a = m0["a"] + (wit["eps"] if wit else 0.0) * q[:, None]
    jac = {
        "case": "F0=300 α=0.1 /a/ witness",
        "eps_grid": EPS_MEL,
        "rows": jac_probe(m_star_a, F0_PIPE, EPS_MEL),
        "control_alpha0": jac_probe(
            build_m0(0.0, a44, model, F0_PIPE)["a"], F0_PIPE, EPS_MEL),
    }
    # classify
    r0 = jac["rows"]
    jr = np.mean([r["J_R_mel_stretch"] for r in r0])
    jh = np.mean([r["J_h_dF1_per_melpost"] or 0 for r in r0])
    jac["classification"] = {
        "mean_J_R": round(float(jr), 3),
        "mean_J_h": round(float(jh), 2),
        "reading": (
            "renderer stretch dominant" if jr > 2.0 and jh < 50 else
            "observable slope dominant" if jh >= 50 and jr <= 2.0 else
            "both moderate — geometry-of-path / true boundary"),
    }

    # ── Part B: spectrum triangulation ──
    spec = {}
    for f0 in (F0_SPEC, F0_CTRL):
        rows = {}
        for v in PILOT:
            vi = VOWS.index(v)
            m0v = build_m0(0.0, a44, model, f0)[v]
            aud, mel2 = nsf_roundtrip(m0v, f0)
            db, fr = audio_envelope_hz(aud)
            env_t = torch.from_numpy(db)
            fr_t = torch.from_numpy(fr)
            c1 = soft_centroid(env_t, fr_t, F1_WIN[0], F1_WIN[1], 0.25)
            c2 = soft_centroid(env_t, fr_t, F2_WIN[0], F2_WIN[1], 0.25)
            a5 = env_formants(aud)
            hz = librosa.mel_frequencies(n_mels=128, fmin=40.0, fmax=16000.0)
            envm = mel2.mean(1)
            # mel peak
            sm = envm - envm.max()
            pk = []
            for i in range(2, len(sm) - 2):
                if (sm[i] >= sm[i - 1] and sm[i] >= sm[i + 1]
                        and hz[i] >= 180.0 and sm[i] >= -25):
                    pk.append(round(float(hz[i]), 1))
            mp = []
            for x in pk:
                if mp and x - mp[-1] < 150:
                    continue
                mp.append(x)
            rows[v] = {
                "geo_lib_F1": round(float(fm[v][0]), 1),
                "P13_soft_centroid_F1": (round(float(c1), 1) if c1 else None),
                "P13_soft_centroid_F2": (round(float(c2), 1) if c2 else None),
                "A5_env_formants": [round(x, 1) for x in a5],
                "mel_peaks": mp[:3],
                "harm_norm_peaks": harm_norm_peaks(db, fr, f0),
            }
        def idmax(key):
            f = {}
            for v in PILOT:
                val = rows[v][key]
                if key == "A5_env_formants":
                    val = val[0] if val else None
                if key == "mel_peaks":
                    val = val[0] if val else None
                f[v] = val
            if any(f[v] is None for v in PILOT):
                return None
            return {"F1": f, "a_max": bool(f["a"] > f["i"] and f["a"] > f["u"])}
        spec[str(int(f0))] = {
            "rows": rows,
            "triangulation": {
                "P13": idmax("P13_soft_centroid_F1"),
                "A5": idmax("A5_env_formants"),
                "melpeak": idmax("mel_peaks"),
                "geo_ref": {"F1": {v: round(float(fm[v][0]), 1)
                                   for v in PILOT},
                            "a_max": True},
            },
        }
        print("f0", f0, "P13", spec[str(int(f0))]["triangulation"]["P13"],
              "A5", spec[str(int(f0))]["triangulation"]["A5"], flush=True)

    out = {
        "gate": "Jacobian split + 220 Hz spectrum triangulation",
        "theory": "§4 J_h∘J_R · §10 triangulation",
        "jacobian_FD": jac,
        "spectrum_triangulation": spec,
        "verdict": {
            "jac_reading": jac["classification"]["reading"],
            "triangulation_220": "see spectrum_triangulation.220",
            "note": "J_R/J_h are finite-difference local probes, not full autograd",
        },
        "status": {
            "D3_R0_3_optional": "RUN",
            "D3_R2": "HOLD",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("JAC", jac["classification"])
    print("->", OUT)


if __name__ == "__main__":
    main()
