# -*- coding: utf-8 -*-
"""rq_rqd_v0: Renderer Quality Diagnostic v0 (independent of P0/P1).

Hypothesis (user 2026-10-03): c3_re FAIL is a renderer realization issue
("dull / not clear"), not phoneme mispronunciation. C1 6/6 + c3_120 0.8
keep identity/architecture out of scope.

RQD items (first round):
  RQD-1  H(f) / spectral-envelope comparison
  RQD-2  F1/F2/F3 + bandwidth/Q realization
  RQD-3  HF spectral tilt / spectral centroid
  RQD-4  Lip radiation / output radiation behavior (approx: >2 kHz slope)
  RQD-5  Loudness-normalized spectral difference (0–8 kHz)

Uses pyin-matched pairs:
  rq_gt_pair/c3_re/{real,render}_c3_re_{v}.wav     (natural F0)
  rq_gt_pair/c3_120/{real,render}_c3_120_{v}.wav   (@120 Hz)

Writes rq_rqd_v0_out.json + rq_rqd_v0_envelopes.png (optional).

Hard rule: do NOT modify formants_meas, AcousticState, P1 geometry,
phoneme targets, or C3 bars.

Run:  python -X utf8 rq_rqd_v0.py
"""
from __future__ import annotations
from pathlib import Path

import json
import math
import os
import sys
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
OUT = os.path.join(BASE, "rq_rqd_v0_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
SR = 44100
# analysis bands (Hz)
BANDS = {
    "low_0_1k": (0, 1000),
    "mid_1_3k": (1000, 3000),
    "high_3_5k": (3000, 5000),
    "air_5_8k": (5000, 8000),
}
FORMANT_SEARCH = {
    "F1": (200, 1000),
    "F2": (800, 2500),
    "F3": (2000, 3500),
}


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        y = y.astype(np.float64) / 32768.0
    return y, sr


def frame_spectra(y, sr, n_fft=4096, hop=1024):
    """Hann-window STFT magnitude, power spectrum averaged over frames."""
    if y.size < n_fft:
        y = np.pad(y, (0, n_fft - y.size))
    win = np.hanning(n_fft)
    frames = []
    for i in range(0, y.size - n_fft + 1, hop):
        seg = y[i:i + n_fft] * win
        spec = np.abs(np.fft.rfft(seg)) ** 2
        frames.append(spec)
    if not frames:
        frames = [np.abs(np.fft.rfft(y[:n_fft] * win)) ** 2]
    psd = np.mean(frames, axis=0)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    return freqs, psd


def env_db(freqs, psd, smooth_hz=50.0):
    """Power PSD → dB envelope, lightly smoothed on log-freq."""
    p = psd + 1e-20
    db = 10.0 * np.log10(p)
    # moving average in frequency bins
    k = max(1, int(smooth_hz / (freqs[1] - freqs[0] + 1e-12)))
    if k > 1:
        ker = np.ones(k) / k
        db = np.convolve(db, ker, mode="same")
    return db


def band_energy_db(freqs, psd, lo, hi):
    m = (freqs >= lo) & (freqs < hi)
    if not np.any(m):
        return float("nan")
    return float(10.0 * np.log10(np.mean(psd[m]) + 1e-20))


def spectral_centroid(freqs, psd, fmax=8000.0):
    m = freqs <= fmax
    f, p = freqs[m], psd[m]
    s = p.sum()
    return float((f * p).sum() / s) if s > 0 else float("nan")


def spectral_tilt_db_per_oct(freqs, psd, f_lo=500.0, f_hi=4000.0):
    """Linear fit of dB vs log2(f) in [f_lo, f_hi] → slope dB/octave."""
    m = (freqs >= f_lo) & (freqs <= f_hi)
    f, p = freqs[m], psd[m]
    if f.size < 8:
        return float("nan")
    db = 10.0 * np.log10(p + 1e-20)
    x = np.log2(f)
    # least squares slope
    x_mean, db_mean = x.mean(), db.mean()
    num = ((x - x_mean) * (db - db_mean)).sum()
    den = ((x - x_mean) ** 2).sum()
    return float(num / den) if den > 0 else float("nan")


def pick_formant_peaks(freqs, db_env, f_lo, f_hi):
    """Peak in dB envelope within band → (freq, level_db, -3dB BW approx)."""
    m = (freqs >= f_lo) & (freqs <= f_hi)
    if not np.any(m):
        return None
    f = freqs[m]
    d = db_env[m]
    i = int(np.argmax(d))
    f0 = float(f[i])
    l0 = float(d[i])
    # bandwidth: first bins where env drops 3 dB on each side
    def edge(step):
        j = i
        while 0 <= j < d.size and (l0 - d[j]) < 3.0:
            j += step
        return float(f[j]) if 0 <= j < d.size else f[i]
    f_hi3 = edge(+1)
    f_lo3 = edge(-1)
    bw = max(1.0, f_hi3 - f_lo3)
    q = f0 / bw if bw > 0 else float("nan")
    return {"f_hz": round(f0, 1), "level_db": round(l0, 2),
            "bw_hz": round(bw, 1), "Q": round(q, 2)}


def hf_radiation_proxy(freqs, psd):
    """Approx lip radiation: slope of PSD in 1–6 kHz (radiation is +6 dB/oct ideal)."""
    return spectral_tilt_db_per_oct(freqs, psd, 1000.0, 6000.0)


def analyze_pair(real_path, render_path, tag, vowel):
    yr, _ = read_wav(real_path)
    ys, _ = read_wav(render_path)
    # loudness normalize for RQD-5
    def nrm(y):
        r = float(np.sqrt(np.mean(y ** 2)))
        return y / r if r > 1e-9 else y
    yr_n, ys_n = nrm(yr), nrm(ys)

    fr, pr = frame_spectra(yr_n, SR)
    fs, ps = frame_spectra(ys_n, SR)
    er = env_db(fr, pr)
    es = env_db(fs, ps)

    # RQD-1: envelope distance (0–8 kHz)
    m8 = fr <= 8000
    env_l1 = float(np.mean(np.abs(er[m8] - es[m8])))
    env_max = float(np.max(np.abs(er[m8] - es[m8])))

    # RQD-2: formants
    form = {}
    for name, (lo, hi) in FORMANT_SEARCH.items():
        pr_ = pick_formant_peaks(fr, er, lo, hi)
        ps_ = pick_formant_peaks(fs, es, lo, hi)
        d_f = (ps_["f_hz"] - pr_["f_hz"]) if (pr_ and ps_) else None
        form[name] = {
            "real": pr_, "render": ps_,
            "delta_f_hz": round(d_f, 1) if d_f is not None else None,
            "delta_bw_hz": (
                round(ps_["bw_hz"] - pr_["bw_hz"], 1)
                if (pr_ and ps_) else None),
        }

    # RQD-3: centroid + tilt
    cen_r = spectral_centroid(fr, pr)
    cen_s = spectral_centroid(fs, ps)
    tilt_r = spectral_tilt_db_per_oct(fr, pr, 500, 4000)
    tilt_s = spectral_tilt_db_per_oct(fs, ps, 500, 4000)

    # RQD-4: radiation proxy
    rad_r = hf_radiation_proxy(fr, pr)
    rad_s = hf_radiation_proxy(fs, ps)

    # RQD-5: band energy deltas (loudness-normalized)
    bands = {}
    for bn, (lo, hi) in BANDS.items():
        er_b = band_energy_db(fr, pr, lo, hi)
        es_b = band_energy_db(fs, ps, lo, hi)
        bands[bn] = {
            "real_db": round(er_b, 2), "render_db": round(es_b, 2),
            "delta_db": round(es_b - er_b, 2),
        }

    # HF deficit specifically (3–8 kHz)
    hf_r = band_energy_db(fr, pr, 3000, 8000)
    hf_s = band_energy_db(fs, ps, 3000, 8000)

    return {
        "tag": tag, "vowel": vowel,
        "RQD1_envelope": {
            "l1_db": round(env_l1, 2), "max_abs_db": round(env_max, 2),
        },
        "RQD2_formants": form,
        "RQD3_tilt_centroid": {
            "centroid_real_hz": round(cen_r, 1),
            "centroid_render_hz": round(cen_s, 1),
            "delta_centroid_hz": round(cen_s - cen_r, 1),
            "tilt_real_db_oct": round(tilt_r, 2),
            "tilt_render_db_oct": round(tilt_s, 2),
            "delta_tilt_db_oct": round(tilt_s - tilt_r, 2),
        },
        "RQD4_radiation_proxy": {
            "slope_real_db_oct": round(rad_r, 2),
            "slope_render_db_oct": round(rad_s, 2),
            "delta_db_oct": round(rad_s - rad_r, 2),
        },
        "RQD5_band_energy": bands,
        "HF_3_8k": {
            "real_db": round(hf_r, 2), "render_db": round(hf_s, 2),
            "delta_db": round(hf_s - hf_r, 2),
        },
    }


def main() -> int:
    rows = []
    for tag, folder, rpat, spat in (
        ("c3_re", "c3_re", "real_c3_re_{v}.wav", "render_c3_re_{v}.wav"),
        ("c3_120", "c3_120", "real_c3_120_{v}.wav", "render_c3_120_{v}.wav"),
    ):
        d = os.path.join(GT, folder)
        for v in VOWELS:
            rp = os.path.join(d, rpat.format(v=v))
            sp = os.path.join(d, spat.format(v=v))
            if not (os.path.exists(rp) and os.path.exists(sp)):
                rows.append({"tag": tag, "vowel": v, "missing": True})
                continue
            rows.append(analyze_pair(rp, sp, tag, v))

    # aggregate hypotheses
    def mean(key_fn, tag):
        vals = [key_fn(r) for r in rows
                if r.get("tag") == tag and not r.get("missing")]
        vals = [v for v in vals if v is not None and math.isfinite(v)]
        return round(float(np.mean(vals)), 2) if vals else None

    agg = {}
    for tag in ("c3_re", "c3_120"):
        agg[tag] = {
            "mean_env_l1_db": mean(lambda r: r["RQD1_envelope"]["l1_db"], tag),
            "mean_delta_centroid_hz": mean(
                lambda r: r["RQD3_tilt_centroid"]["delta_centroid_hz"], tag),
            "mean_delta_tilt_db_oct": mean(
                lambda r: r["RQD3_tilt_centroid"]["delta_tilt_db_oct"], tag),
            "mean_HF_3_8k_delta_db": mean(
                lambda r: r["HF_3_8k"]["delta_db"], tag),
            "mean_delta_F1_hz": mean(
                lambda r: r["RQD2_formants"]["F1"]["delta_f_hz"], tag),
            "mean_delta_F2_hz": mean(
                lambda r: r["RQD2_formants"]["F2"]["delta_f_hz"], tag),
            "mean_delta_F3_hz": mean(
                lambda r: r["RQD2_formants"]["F3"]["delta_f_hz"], tag),
            "mean_rad_delta_db_oct": mean(
                lambda r: r["RQD4_radiation_proxy"]["delta_db_oct"], tag),
        }

    # interpretation flags (diagnostic, not gate)
    dark = []
    for r in rows:
        if r.get("missing"):
            continue
        hf = r["HF_3_8k"]["delta_db"]
        if hf is not None and hf <= -3.0:
            dark.append(f"{r['tag']}/{r['vowel']} HF {hf} dB")

    # computed status (credibility-audit repair 2026-10-04): PASS = execution
    # validity only; the finding is computed from measurements, never asserted.
    n_expected = 2 * len(VOWELS)
    n_valid = sum(1 for r in rows if not r.get("missing"))
    agg_complete = all(
        v is not None and math.isfinite(v)
        for tag in agg.values() for v in tag.values()
    )
    execution_ok = bool(n_valid == n_expected and agg_complete)
    hf_re = agg["c3_re"]["mean_HF_3_8k_delta_db"]
    dark_supported = bool(hf_re is not None and hf_re <= -3.0)

    payload = {
        "gate": "RQD v0 — renderer quality diagnostic (independent of P0/P1)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hypothesis": (
            "c3_re FAIL is renderer realization (dull / low HF), "
            "not phoneme mispronunciation. Identity/architecture out of scope."
        ),
        "hard_rule": (
            "do not modify formants_meas / AcousticState / P1 geometry / "
            "phoneme targets / C3 bars"
        ),
        "items": [
            "RQD-1 H(f) spectral envelope",
            "RQD-2 F1/F2/F3 + BW/Q",
            "RQD-3 HF tilt / centroid",
            "RQD-4 lip radiation proxy",
            "RQD-5 loudness-normalized band energy 0–8 kHz",
        ],
        "rows": rows,
        "aggregate": agg,
        "candidates_dark_render": dark,
        "verdict_template": (
            "If F1–F3 ~aligned and HF_3_8k_delta << 0 → "
            "renderer spectral realization too dark (not identity FAIL)."
        ),
        "finding": {
            "renderer_too_dark_supported": dark_supported,
            "criterion": "mean HF 3-8k delta <= -3.0 dB on c3_re",
            "mean_HF_3_8k_delta_db_c3_re": hf_re,
            "dark_cells_ge_3db": len(dark),
            "note": (
                "diagnostic, non-gating; PASS below = execution validity, "
                "not a quality verdict"
            ),
        },
        "G1C_freeze_unchanged": {
            "c3_120": "PASS 0.8",
            "c3_re_natural": "FAIL 0.4",
            "overall": "OPEN",
            "architecture": "CLOSED",
        },
        "PASS": execution_ok,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("AGGREGATE")
    for tag, a in agg.items():
        print(tag, a)
    print("finding: too_dark_supported", dark_supported,
          "| execution_ok", execution_ok)
    print("dark HF candidates:", dark)
    for r in rows:
        if r.get("missing"):
            continue
        print(r["tag"], r["vowel"],
              "envL1", r["RQD1_envelope"]["l1_db"],
              "HF", r["HF_3_8k"]["delta_db"],
              "cen", r["RQD3_tilt_centroid"]["delta_centroid_hz"],
              "F1d", r["RQD2_formants"]["F1"]["delta_f_hz"],
              "F2d", r["RQD2_formants"]["F2"]["delta_f_hz"],
              "F3d", r["RQD2_formants"]["F3"]["delta_f_hz"],
              "tilt", r["RQD3_tilt_centroid"]["delta_tilt_db_oct"])
    return 0 if execution_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
