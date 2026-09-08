"""Measured-target corpus builder (re-verification ①) — replaces the M5.0
synthetic surrogates with MEASURED biology from Track A (AVID EGG).

Per analysis window (10 s, 100 fps) of each AVID speaker:
  controls (model input, 6D):
    f0      <- EGG cycle F0 track (precise, measured)
    tension <- EGG measured CQ inverted through the documented physiological
               map (cq = 0.25 + 0.55*tn - 0.15*af  =>  tn = (cq - 0.25
               + 0.15*af)/0.55). HONEST CIRCULARITY NOTE: the tn<->cq scalar
               map remains an assumption; what is MEASURED is the CQ
               trajectory itself (real vibrato/irregularity dynamics). The
               map is a one-line placeholder pending independent calibration.
    airflow <- speech RMS (measured loudness axis)
    larynx  <- speech tilt (measured spectral slope)
    omega   <- EGG F0 inter-cycle variability band
    attack  <- speech onset slope
  Head B targets (MEASURED):
    closure_quotient  <- EGG CQ (the circularity fix: measured, not mapped)
    collision_strength<- EGG closing velocity (measured)
    turbulence        <- speech HNR-based breathiness proxy
    tract_posture     <- speech tilt (normalized)
  Head C targets (MEASURED acoustic features):
    spectral_tilt, H1-H2 (harmonic magnitudes), CPP (cepstral peak
    prominence), jitter / shimmer (EGG cycle perturbations)

Output: data_pipeline/measured_corpus.npz with controls [N,T,6],
bio [N,T,4], aco [N,T,5], speaker [N], plus per-sequence metadata.
"""
import os
import sys

import numpy as np
from scipy.io import wavfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from egg_features import cycle_features, perturbation

BASE = os.path.dirname(os.path.abspath(__file__))
FPS = 100
WIN_S = 10.0
SR = 16000
SPEAKERS = ["10", "15", "16", "17", "19", "1", "11", "12", "13", "14"]
FEMALE = {"1", "11", "12", "13", "14"}
TEST_SPEAKERS = {"19", "14"}            # held-out speakers (M5.5-09 #3)


def load_speaker(spk):
    path = None
    for f in os.listdir(BASE):
        if f.startswith(f"avid_Spk{spk}_") and f.endswith(".wav"):
            path = os.path.join(BASE, f)
            break
    if path is None:
        return None
    from scipy.signal import resample_poly
    sr, data = wavfile.read(path)
    data = data.astype(np.float64)
    data /= np.max(np.abs(data), axis=0, keepdims=True) + 1e-9
    speech, egg = data[:, 0], data[:, 1]
    if sr != SR:
        g = np.gcd(int(sr), SR)
        speech = resample_poly(speech, SR // g, sr // g)
        egg = resample_poly(egg, SR // g, sr // g)
    return speech, egg


def frame_obs(y, sr, fps=FPS):
    frame = int(sr / fps)
    n = len(y) // frame
    y = y[: n * frame].reshape(n, frame)
    rms = np.sqrt((y ** 2).mean(axis=1))
    f, t, Z = __import__("scipy.signal", fromlist=["stft"]).stft(
        y.reshape(-1), fs=sr, nperseg=1024, noverlap=1024 - frame // 2)
    mag = np.abs(Z)
    idx = np.clip((t * fps).astype(int), 0, n - 1)
    cent = (f[:, None] * mag).sum(0) / (mag.sum(0) + 1e-12)
    lo, hi = (f >= 200) & (f <= 400), (f >= 1600) & (f <= 3200)
    tilt = np.log2((mag[hi].sum(0) + 1e-12) / (mag[lo].sum(0) + 1e-12))[idx]
    h1 = mag[(f >= 300) & (f <= 500)].sum(0)
    h2 = mag[(f >= 600) & (f <= 1000)].sum(0)
    h1h2 = np.log2((h1 + 1e-12) / (h2 + 1e-12))[idx]
    # CPP (simplified cepstral peak prominence)
    cep = np.abs(np.fft.rfft(np.log(mag + 1e-12), axis=1))
    q = np.arange(cep.shape[0])
    band = (q >= int(0.0025 * SR)) & (q <= int(0.01 * SR))
    cpp = (cep[band].max(axis=0) - np.median(cep[band], axis=0))[idx]
    return rms, cent, tilt, h1h2, cpp, n


def norm01(x):
    x = np.asarray(x, dtype=float)
    lo, hi = np.nanpercentile(x, 2), np.nanpercentile(x, 98)
    return np.clip((x - lo) / max(hi - lo, 1e-9), 0, 1)


def window_sample(speech, egg, a, win):
    sl_s, sl_e = speech[a:a + win], egg[a:a + win]
    if len(sl_e) < win // 2:
        return None
    cq, coll, f0_egg, amp, gci = cycle_features(
        sl_e, SR, f0_lo=60, f0_hi=400, return_gci=True)
    if len(cq) < 100:                       # need >= 1 s of voiced cycles
        return None
    rms, cent, tilt, h1h2, cpp, n = frame_obs(sl_s, SR)
    # frame-wise measured tracks
    f0 = np.full(n, np.nan)
    for gi, fv in zip(gci, f0_egg):
        j = int(gi / SR * FPS)
        if 0 <= j < n:
            f0[j] = fv
    med = np.nanmedian(f0[np.isfinite(f0)])
    f0 = np.where(np.isfinite(f0), f0, med if np.isfinite(med) else 200.0)
    # per-frame CQ: interpolate cycle CQ over GCI positions
    gpos = np.array(gci) / SR * FPS
    cq_f = np.interp(np.arange(n), gpos, cq)
    coll_f = np.interp(np.arange(n), gpos, coll)
    # controls
    tn = np.clip((cq_f - 0.25 + 0.15 * norm01(rms)) / 0.55, 0, 1)
    f0c = np.clip(f0, 60, 1200)
    d2 = np.diff(f0, 2)
    d2 = d2[np.isfinite(d2)]
    vib = float(np.std(d2)) if d2.size else 0.0
    parts = [f0c[:n], tn[:n], norm01(rms)[:n], norm01(tilt)[:n],
             np.full(n, np.clip(vib / 8.0, 0, 1)),
             (norm01(np.gradient(rms)) * 0.5 + 0.25)[:n]]
    ctl = np.stack(parts, axis=1)
    # Head B measured targets: cq/collision MEASURED from EGG; turbulence =
    # 1 - autocorr periodicity (HNR proxy, measured breathiness — replaces
    # the v0 RMS proxy per M5.5-09 #2); posture v0 = tilt-derived
    jitter, shimmer = perturbation(f0_egg, amp)
    from egg_features import hnr_proxy
    hnr = hnr_proxy(sl_s, SR)
    turb = np.clip(1.0 - hnr, 0, 1)
    turb = np.where(np.isfinite(turb), turb, 0.0)
    turb_f = turb[:n] if len(turb) >= n else np.pad(turb, (0, n - len(turb)))
    bio = np.stack([np.clip(cq_f[:n], 0.02, 0.98),
                    np.clip(coll_f[:n], 0.02, 0.98),
                    np.clip(turb_f[:n] * 0.8 + 0.1, 0.02, 0.98),
                    np.clip(norm01(tilt)[:n] * 0.6 + 0.2, 0.02, 0.98)],
                   axis=1)
    # Head C measured acoustic targets (standardized by construction constants)
    aco = np.stack([tilt[:n], h1h2[:n], (cpp / 10.0)[:n],
                    np.full(n, (jitter or 0) * 100),
                    np.full(n, (shimmer or 0) * 100)], axis=1)
    return ctl, bio, aco, {"jitter": jitter, "shimmer": shimmer,
                           "cq_mean": float(np.mean(cq))}


def build(windows_per_speaker=6, win_s=WIN_S):
    win = int(SR * win_s)
    ctls, bios, acos, spks = [], [], [], []
    metas = []
    for spk in SPEAKERS:
        res = load_speaker(spk)
        if res is None:
            print(f"[skip] Spk{spk}")
            continue
        speech, egg = res
        start0 = int(SR * 30)
        made = 0
        for w in range(windows_per_speaker * 2):
            if made >= windows_per_speaker:
                break
            a = start0 + w * win
            s = window_sample(speech, egg, a, win * 1)
            if s is None:
                continue
            ctl, bio, aco, meta = s
            ctls.append(ctl)
            bios.append(bio)
            acos.append(aco)
            spks.append(float(SPEAKERS.index(spk)))   # per-speaker style slot 0..9
            metas.append({"spk": spk, "window": w, **meta})
            made += 1
        print(f"[Spk{spk}] {made} windows", flush=True)
    out = {"controls": np.stack(ctls).astype(np.float32),
           "bio": np.stack(bios).astype(np.float32),
           "aco": np.stack(acos).astype(np.float32),
           "speaker": np.array(spks, dtype=np.float32),
           "split": np.array(["test" if m["spk"] in TEST_SPEAKERS else "train"
                              for m in metas]),
           "meta": metas}
    path = os.path.join(BASE, "measured_corpus.npz")
    np.savez_compressed(path, **out)
    print("saved", path, "| controls", out["controls"].shape)
    return path


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--windows", type=int, default=6)
    a = ap.parse_args()
    build(windows_per_speaker=a.windows)
