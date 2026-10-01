# -*- coding: utf-8 -*-
"""D-A9 head-to-head objective metrics: DDSP-SVC vs DSS-hybrid vs the
same real references (frame-aligned, same estimators as verify_ddsp_ab).
Writes dA9_headtohead_out.json. Sanity gates per arm-pair as in D-A9.
"""
import json
import sys
import warnings

warnings.filterwarnings("ignore", message="pkg_resources is deprecated")

import numpy as np
import pyworld
import pysptk
import librosa
import soundfile as sf
from scipy.signal import resample_poly

sys.path.insert(0, ".")
from verify_ddsp_ab import f0_track, mel_log_spec  # noqa: E402

FRAME_PERIOD_MS = 5.0

ARMS = {
    "ddsp": [("ddsp_out_1986-11_024.wav", "real_ref_1986-11_024.wav"),
             ("ddsp_out_1986-11_026.wav", "real_ref_1986-11_026.wav"),
             ("ddsp_out_1986-11_027.wav", "real_ref_1986-11_027.wav")],
    "dss": [("dA9_hybrid_final_1986-11_024.wav", "real_ref_1986-11_024.wav"),
            ("dA9_hybrid_final_1986-11_026.wav", "real_ref_1986-11_026.wav"),
            ("dA9_hybrid_final_1986-11_027.wav", "real_ref_1986-11_027.wav")],
}


def mcd_mcep(x, fs):
    x16 = resample_poly(x.astype(np.float64), 160, 441)
    flen, hop = 1024, 80
    nfr = 1 + max(0, (len(x16) - flen) // hop)
    win = np.hamming(flen)
    mcs, mask = [], []
    for i in range(nfr):
        fr = x16[i * hop:i * hop + flen]
        if len(fr) < flen:
            fr = np.pad(fr, (0, flen - len(fr)))
        rms = float(np.sqrt(np.mean(fr ** 2)))
        mask.append(rms > 10 ** (-50.0 / 20.0))
        mcs.append(pysptk.mcep(fr * win, order=24, alpha=0.41)
                   if mask[-1] else np.zeros(25))
    return np.stack(mcs).T, np.array(mask)


def eval_pair(dpath, rpath):
    d, fs_d = sf.read(dpath, dtype="float32")
    r, fs_r = sf.read(rpath, dtype="float32")
    n = min(len(d), len(r))
    dur_ms = abs(len(d) - len(r)) / fs_d * 1000.0
    d, r = d[:n], r[:n]
    # resample the 16 kHz DSS render is not needed: soundfile reads native
    f0d = f0_track(d.astype(np.float64), fs_d, pyworld)
    f0r = f0_track(r.astype(np.float64), fs_r, pyworld)
    m = min(len(f0d), len(f0r))
    f0d, f0r = f0d[:m], f0r[:m]
    both = (f0d > 0) & (f0r > 0)
    nvo = int(both.sum())
    if nvo >= 2:
        cents = 1200.0 * np.log2(f0d[both] / f0r[both])
        cents_rmse = float(np.sqrt(np.mean(cents ** 2)))
        r_f0 = float(np.corrcoef(np.log(f0r[both]), np.log(f0d[both]))[0, 1])
        # octave-folded variant: harvest reads octaves unstably on the
        # DEF-01 buzz timbre; folding tests whether pitch is carried
        k = np.round(np.log2(f0d[both] / f0r[both]))
        folded = f0d[both] / 2.0 ** k
        r_fold = float(np.corrcoef(np.log(f0r[both]), np.log(folded))[0, 1])
        cents_fold = float(np.sqrt(np.mean(
            (1200.0 * np.log2(folded / f0r[both])) ** 2)))
        oct_ok = float(np.mean(k == 0))
    else:
        cents_rmse, r_f0 = float("nan"), float("nan")
        r_fold, cents_fold, oct_ok = float("nan"), float("nan"), float("nan")
    Ld = mel_log_spec(d.astype(np.float32), fs_d)
    Lr = mel_log_spec(r.astype(np.float32), fs_r)
    k = min(Ld.shape[1], Lr.shape[1])
    lsd_frames = np.sqrt(np.mean((Ld[:, :k] - Lr[:, :k]) ** 2, axis=0))
    Cd, mask_d = mcd_mcep(d.astype(np.float64), fs_d)
    Cr, mask_r = mcd_mcep(r.astype(np.float64), fs_r)
    k2 = min(Cd.shape[1], Cr.shape[1])
    act = mask_d[:k2] & mask_r[:k2]
    diffs = np.linalg.norm(Cd[1:, :k2][:, act] - Cr[1:, :k2][:, act], axis=0)
    mcd = float((10.0 / np.log(10.0)) * np.sqrt(2.0) * np.mean(diffs)) \
        if act.any() else float("nan")
    rms_db = float(10.0 * np.log10(np.mean(d ** 2) + 1e-12))
    return {"pair": dpath, "duration_mismatch_ms": round(dur_ms, 1),
            "voiced_frames_both": nvo,
            "f0_pearson_r": round(r_f0, 4),
            "f0_pearson_r_octave_folded": round(r_fold, 4),
            "f0_correct_octave_frac": round(oct_ok, 3),
            "f0_cents_rmse_folded": round(cents_fold, 1),
            "f0_cents_rmse": round(cents_rmse, 1),
            "mel_lsd_db": round(float(lsd_frames.mean()), 2),
            "mel_lsd_p95_db": round(float(np.percentile(lsd_frames, 95)), 2),
            "mcd_db": round(mcd, 2),
            "out_rms_dbfs": round(rms_db, 1)}


def main():
    out = {"gate": "D-A9 head-to-head objective metrics (DDSP vs DSS, "
                   "same real references, same estimators)",
           "note": "DSS renders 16 kHz upsampled to 44.1 kHz only inside "
                   "the NSF vocoder; band limit 8 kHz inherited from the "
                   "engine rate — LSD/MCD computed on the native files",
           "arms": {}, "verdict": "RECORDED"}
    for arm, pairs in ARMS.items():
        per = [eval_pair(a, b) for a, b in pairs]
        ok = (all(p["f0_pearson_r"] >= 0.90 for p in per)
              and all(p["out_rms_dbfs"] > -60.0 for p in per)
              and all(p["voiced_frames_both"] >= 100 for p in per))
        out["arms"][arm] = {
            "pairs": per,
            "mean": {k: round(float(np.mean([p[k] for p in per])), 4)
                     for k in ("f0_pearson_r", "f0_pearson_r_octave_folded",
                               "f0_correct_octave_frac", "mel_lsd_db",
                               "mcd_db")},
            "sanity_ok": ok}
        print(arm, out["arms"][arm]["mean"], "sanity_ok =", ok)
    with open("dA9_headtohead_final_out.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("evidence -> dA9_headtohead_out.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
