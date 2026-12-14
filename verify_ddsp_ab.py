# -*- coding: utf-8 -*-
from pathlib import Path
"""D-A9 existential gate: DDSP-SVC vs real-reference objective metrics.

Registered protocol (DSS_Architecture_Shift_Decision_Record.md, D-A9):
same-target head-to-head; the DECIDER is the perceptual round
(ddsp_ab_listen.html, blind A/B + naturalness), this script records the
objective half: F0 tracking (cents RMSE / Pearson r on log-F0), mel-band
log-spectral distance (LSD, dB), and an MFCC-based MCD estimator, all
frame-aligned (conversion preserves the input timeline; verified by
duration match <= 20 ms).

Sanity gate (instrumentation, NOT a naturalness verdict):
  - every pair F0 Pearson r >= 0.90 on voiced-intersection frames
  - every pair output RMS > -60 dBFS and voiced-frame count >= 100
  - duration mismatch <= 20 ms per pair
Verdict: RECORDED (first machine-round data point) or FAILED (instrument).
"""
import json
import sys
import warnings

warnings.filterwarnings("ignore", message="pkg_resources is deprecated")

import librosa
import numpy as np
import pyworld
import pysptk

import soundfile as sf

PAIRS = [
    ("ddsp_out_1986-11_024.wav", "real_ref_1986-11_024.wav"),
    ("ddsp_out_1986-11_026.wav", "real_ref_1986-11_026.wav"),
    ("ddsp_out_1986-11_027.wav", "real_ref_1986-11_027.wav"),
]

FRAME_PERIOD_MS = 5.0
MEL_HOP = 512
MEL_N = 80


def f0_track(x, fs, pw):
    x64 = x.astype(np.float64)
    f0, t = pw.harvest(x64, fs, frame_period=FRAME_PERIOD_MS,
                       f0_floor=65.0, f0_ceil=1100.0)
    return f0


def mel_log_spec(x, fs):
    S = librosa.feature.melspectrogram(
        y=x, sr=fs, n_fft=2048, hop_length=MEL_HOP, n_mels=MEL_N,
        fmin=50.0, fmax=fs / 2, power=2.0)
    return 10.0 * np.log10(S + 1e-10)


def mcd_mcep(x, fs, pw):
    """Standard MCD estimator, pysptk recipe (python-MCD convention):
    downsample to 16 kHz, hamming-windowed 1024-pt frames at 5 ms hop,
    pysptk.mcep(order=24, alpha=0.41); returns (coeffs, frame_rms_mask).
    Silent frames (rms < -50 dBFS) are marked False in the mask and
    excluded at comparison time (MCD over digital silence is undefined)."""
    from scipy.signal import resample_poly
    x16 = resample_poly(x.astype(np.float64), 160, 441)
    fs16 = 16000
    flen, hop = 1024, int(fs16 * FRAME_PERIOD_MS / 1000.0)
    nfr = 1 + max(0, (len(x16) - flen) // hop)
    win = np.hamming(flen)
    mcs, mask = [], []
    for i in range(nfr):
        fr = x16[i * hop:i * hop + flen]
        if len(fr) < flen:
            fr = np.pad(fr, (0, flen - len(fr)))
        rms = float(np.sqrt(np.mean(fr ** 2)))
        mask.append(rms > 10 ** (-50.0 / 20.0))
        if mask[-1]:
            mcs.append(pysptk.mcep(fr * win, order=24, alpha=0.41))
        else:
            mcs.append(np.zeros(25))
    return np.stack(mcs).T, np.array(mask)


def eval_pair(dpath, rpath, pw):
    d, fs_d = sf.read(dpath, dtype="float32")
    r, fs_r = sf.read(rpath, dtype="float32")
    assert fs_d == fs_r == 44100, f"sr mismatch {fs_d} vs {fs_r}"
    n = min(len(d), len(r))
    dur_ms = abs(len(d) - len(r)) / fs_d * 1000.0
    d, r = d[:n], r[:n]

    f0d = f0_track(d, fs_d, pw)
    f0r = f0_track(r, fs_r, pw)
    m = min(len(f0d), len(f0r))
    f0d, f0r = f0d[:m], f0r[:m]
    both = (f0d > 0) & (f0r > 0)
    nvo = int(both.sum())
    if nvo >= 2:
        cents = 1200.0 * np.log2(f0d[both] / f0r[both])
        cents_rmse = float(np.sqrt(np.mean(cents ** 2)))
        lr = np.log(f0r[both])
        ld = np.log(f0d[both])
        r_f0 = float(np.corrcoef(lr, ld)[0, 1])
        f0_med_ref = float(np.median(f0r[both]))
    else:
        cents_rmse, r_f0, f0_med_ref = float("nan"), float("nan"), float("nan")

    Ld = mel_log_spec(d, fs_d)
    Lr = mel_log_spec(r, fs_r)
    k = min(Ld.shape[1], Lr.shape[1])
    lsd_frames = np.sqrt(np.mean((Ld[:, :k] - Lr[:, :k]) ** 2, axis=0))
    lsd = float(np.mean(lsd_frames))
    lsd_hi = float(np.percentile(lsd_frames, 95))

    Cd, mask_d = mcd_mcep(d, fs_d, pw)
    Cr, mask_r = mcd_mcep(r, fs_r, pw)
    k2 = min(Cd.shape[1], Cr.shape[1])
    both_active = mask_d[:k2] & mask_r[:k2]
    n_act = int(both_active.sum())
    diffs = np.linalg.norm(Cd[1:, :k2][:, both_active]
                           - Cr[1:, :k2][:, both_active], axis=0)
    mcd = float((10.0 / np.log(10.0)) * np.sqrt(2.0) * np.mean(diffs)) \
        if n_act else float("nan")

    rms_db = float(10.0 * np.log10(np.mean(d ** 2) + 1e-12))
    clip = float(np.mean(np.abs(d) >= 0.999))

    return {
        "pair": dpath, "ref": rpath,
        "duration_mismatch_ms": round(dur_ms, 2),
        "voiced_frames_both": nvo,
        "f0_ref_median_hz": round(f0_med_ref, 1),
        "f0_cents_rmse": round(cents_rmse, 1),
        "f0_pearson_r": round(r_f0, 4),
        "mel_lsd_db": round(lsd, 2),
        "mel_lsd_p95_db": round(lsd_hi, 2),
        "mcd_db": round(mcd, 2),
        "out_rms_dbfs": round(rms_db, 1),
        "out_clip_frac": round(clip, 5),
    }


def main():
    pw = pyworld
    per = [eval_pair(d, r, pw) for d, r in PAIRS]

    def agg(key):
        vals = [p[key] for p in per]
        return float(np.mean(vals))

    gate_f0r = all(p["f0_pearson_r"] >= 0.90 for p in per)
    gate_sig = all(p["out_rms_dbfs"] > -60.0 for p in per)
    gate_vo = all(p["voiced_frames_both"] >= 100 for p in per)
    gate_dur = all(p["duration_mismatch_ms"] <= 20.0 for p in per)
    ok = gate_f0r and gate_sig and gate_vo and gate_dur

    out = {
        "gate": "D-A9 DDSP-SVC same-target objective metrics",
        "protocol": "frame-aligned vs real reference; perceptual round "
                    "(ddsp_ab_listen.html) is the registered decider",
        "corpus": "B-b-06 target-singer corpus, 3 held-out val clips",
        "pairs": per,
        "summary": {
            "f0_pearson_r_mean": round(agg("f0_pearson_r"), 4),
            "f0_cents_rmse_mean": round(agg("f0_cents_rmse"), 1),
            "mel_lsd_db_mean": round(agg("mel_lsd_db"), 2),
            "mcd_db_mean": round(agg("mcd_db"), 2),
        },
        "sanity_gates": {
            "f0_r_ge_0.90_all": gate_f0r,
            "signal_above_-60dBFS_all": gate_sig,
            "voiced_frames_ge_100_all": gate_vo,
            "duration_mismatch_le_20ms_all": gate_dur,
        },
        "verdict": "RECORDED" if ok else "FAILED",
    }
    Path("ddsp_ab_out.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), 'utf-8')
    print(json.dumps(out["summary"], indent=1))
    for p in per:
        print(f"{p['pair']}: F0 r={p['f0_pearson_r']} cents={p['f0_cents_rmse']}"
              f" LSD={p['mel_lsd_db']}dB MCD={p['mcd_db']}dB"
              f" voiced={p['voiced_frames_both']}")
    print("verdict:", out["verdict"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
