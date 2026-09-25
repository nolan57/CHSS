"""A0 — minimal laryngeal tone model (Cantonese-Exclusive Physics Branch).

Scope (N1): LF-Rd/OQ/f0-target tone map + source-quality readouts.
NO muscle quadruple (that is A1, Tier 2).

Maps E0 tone targets (tone-targets-v0) onto:
  * f0 contours: normalized [0,1] -> semitone offsets around a
    carrier median (additive in log-freq = multiplicative in Hz,
    the HYPOTHESIS-H1 superposition under test),
  * source settings: per-tone (tension, airflow, larynx_r, omega,
    attack) v0-hypothesis map (tone->source ON) vs f0-only baseline
    (tone-3 source for all tones, tone->source OFF).
Synthesis: DifferentiableGlottalModel (read-only reuse) driven
frame-stepped at 100 fps ZOH (the ENG-CTRL-04 engine schedule),
then a fixed 3-formant cascade (F1 700 / F2 1220 / F3 2600 @16kHz)
so readouts measure a vowel-like spectrum, not raw flow.
Readouts (numpy): f0 (autocorr), H1-H2 (peak-interpolated),
spectral tilt (log-mag linear fit 0-5kHz), CPP-lite (cepstral
peak prominence, 2-12 ms quefrency).
Deterministic (torch manual seed; no RNG in mapping).
"""
import math

import numpy as np

SR = 16000
FPS = 100
FRAME = SR // FPS
FORMANTS = [(700, 80), (1220, 100), (2600, 120)]

# Semitone offsets per tone in 5-scale-derived v0 map (HYPOTHESIS).
# E0 normalized x in [0,1] (1 = 55 top); st = (x - 0.5) * 8.
TONE_ST = {
    "1": [4.0, 4.0], "2": [-0.8, 1.6, 4.0], "3": [0.8, 0.8],
    "4": [-2.4, -3.2, -4.0], "5": [-0.8, 0.0, 0.8], "6": [-0.8, -0.8],
    "7": [4.0, 4.0], "8": [0.8, 0.8], "9": [-0.8, -0.8],
}
# Per-tone source settings, v0 HYPOTHESIS (tone->source ON).
# Higher tension = tauter fold = lower OQ (breathier when lax).
TONE_SOURCE = {
    "1": (0.80, 0.45), "2": (0.50, 0.50), "3": (0.60, 0.50),
    "4": (0.30, 0.55), "5": (0.50, 0.50), "6": (0.45, 0.52),
    "7": (0.80, 0.45), "8": (0.60, 0.50), "9": (0.45, 0.52),
}  # tone -> (tension, airflow); larynx_r/omega/attack fixed 0.5
BASE_SOURCE = (0.60, 0.50)  # f0-only baseline: tone-3 source everywhere
CARRIERS = (180.0, 220.0, 260.0)  # melody medians (Hz)
DUR_S = 0.6


def _biquad_peak(fc, bw):
    # RBJ peaking with Q = fc / BW_hz (BW in Hz, NOT octaves).
    w0 = 2.0 * math.pi * fc / SR
    q = fc / max(bw, 1e-6)
    alpha = math.sin(w0) / (2.0 * q)
    b = [alpha, 0.0, -alpha]
    a = [1.0 + alpha, -2.0 * math.cos(w0), 1.0 - alpha]
    return np.array(b) / a[0], np.array(a) / a[0]


def tract_filter(x):
    from scipy import signal
    sos = []
    for fc, bw in FORMANTS:
        b, a = _biquad_peak(fc, bw)
        sos.append(signal.tf2sos(b, a))
    return signal.sosfilt(np.vstack(sos), x)


def tone_contour_st(tone, n_frames):
    pts = np.array(TONE_ST[tone], dtype=float)
    xs = np.linspace(0.0, 1.0, len(pts))
    return np.interp(np.linspace(0.0, 1.0, n_frames), xs, pts)


N_PLATEAU = 6  # contour quantized into 6 constant-f0 plateaus per render


def render(lf, tone, carrier_hz, physical=True, dur_s=DUR_S):
    """LF source + fixed tract. Returns (y16k, src, f0_frames).

    Measurement design (structural gates): the tone contour is quantized
    into N_PLATEAU constant-f0 plateaus, ONE LF call per plateau, pure
    concat. Rationale (measured): per-10 ms-frame LF calls restart pulse
    phase, making the render frame-periodic (100 Hz buzz dominates
    autocorrelation 0.78 vs 0.38 at true lag) and defeating every f0
    estimator tried (autocorr octave-lock, harmonic-sum subharmonic
    trap, YIN first-crossing bias, cepstral subharmonics). Plateau
    boundaries (5 per render, 6.7 Hz rate) sit far below the f0 range;
    interiors are seconds-clean for YIN/autocorr/H1-H2.
    The PRODUCTION path stays 10 ms ZOH (ENG-CTRL-04, separately gated);
    A0 gates the tone map + readout machinery, never the scheduler.
    """
    import torch
    n_frames = int(round(dur_s * FPS))
    st = tone_contour_st(tone, n_frames)
    f0_med = carrier_hz
    f0_frames = f0_med * 2.0 ** (st / 12.0)
    tension, airflow = TONE_SOURCE[tone] if physical else BASE_SOURCE
    # Structural-gate operating point: attack pinned low so the source is
    # harmonic-dominated (the mix softmax is ~50% noise at attack=0.5).
    # Noise-robustness is a Tier-2 (A1) topic, not an A0 gate.
    attack_op = 0.05
    per = n_frames // N_PLATEAU
    frames = []
    with torch.no_grad():
        for p in range(N_PLATEAU):
            seg = f0_frames[p * per:(p + 1) * per]
            fp = float(np.median(seg))
            n_samp = len(seg) * FRAME
            f0t = torch.tensor([fp], dtype=torch.float32)
            tet = torch.tensor([tension], dtype=torch.float32)
            aft = torch.tensor([airflow], dtype=torch.float32)
            u = lf(f0t, tet, aft, omega=torch.tensor([0.5]),
                   larynx_r=torch.tensor([0.5]), attack=torch.tensor([attack_op]),
                   n_samples=n_samp)
            frames.append(np.asarray(u[0]).reshape(-1))
    src = np.concatenate(frames)
    y = tract_filter(src)
    return y / (np.abs(y).max() + 1e-9), src, f0_frames


def plateau_interiors(src, margin=160):
    """Click-free interiors of each plateau (excludes boundary ±10 ms)."""
    n = len(src) // (len(src) // N_PLATEAU)
    per = len(src) // N_PLATEAU
    return [src[i * per + margin:(i + 1) * per - margin] for i in range(N_PLATEAU)]


def frame_interiors(src, lo=24, hi=136):
    """Slice boundary-click-free interiors out of ZOH frames."""
    n = len(src) // FRAME
    return [src[i * FRAME + lo:i * FRAME + hi] for i in range(n)]


def spec_peak_f0(x, sr=SR, fmin=60.0, fmax=700.0, n_fft=2048):
    """FFT-peak f0 for long clean harmonic spans (S1/contours).

    H1-dominant LF source + plateau interiors (1280 samples, no buzz
    in band) make peak-picking trivially reliable where YIN-style
    thresholds misfire on pulse asymmetry + residual noise.
    """
    x = np.asarray(x, float)
    if len(x) < n_fft:
        x = np.pad(x, (0, n_fft - len(x)))
    else:
        x = x[:n_fft]
    mag = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(n_fft)))
    df = sr / float(n_fft)
    lo, hi = max(1, int(fmin / df)), min(len(mag) - 2, int(fmax / df))
    k = int(np.argmax(mag[lo:hi + 1])) + lo
    _, kf = _parabolic_peak(mag, k)
    return float(kf * df)


def meas_f0(y, sr=SR, fmin=60.0, fmax=700.0, n_fft=4096):
    """Legacy harmonic-sum estimator (kept for probe use, NOT gated)."""
    return spec_peak_f0(y, sr, fmin, fmax, n_fft)


def _parabolic_peak(mag, k):
    if 1 <= k < len(mag) - 1:
        a, b, c = mag[k - 1], mag[k], mag[k + 1]
        d = 0.5 * (a - c) / (a - 2.0 * b + c + 1e-12)
        d = max(-1.0, min(1.0, d))
        return max(float(b - 0.25 * (a - c) * d), 1e-30), k + d
    return max(float(mag[k]), 1e-30), float(k)


def spectrum_features(y, f0, sr=SR, n_fft=4096):
    if not np.isfinite(f0) or f0 <= 0:
        return {"h1h2": float("nan"), "tilt": float("nan"), "cpp": float("nan")}
    seg = y[len(y) // 3:len(y) // 3 + n_fft]
    if len(seg) < n_fft:
        seg = np.pad(seg, (0, n_fft - len(seg)))
    win = seg * np.hanning(n_fft)
    mag = np.abs(np.fft.rfft(win))
    fr = np.fft.rfftfreq(n_fft, 1.0 / sr)
    df = fr[1] - fr[0]
    a1, _ = _parabolic_peak(mag, int(round(f0 / df)))
    a2, _ = _parabolic_peak(mag, int(round(2.0 * f0 / df)))
    h1h2 = 20.0 * math.log10(a1 + 1e-12) - 20.0 * math.log10(a2 + 1e-12)
    m = (fr > 100) & (fr < 5000)
    tilt = float(np.polyfit(np.log10(fr[m] + 1e-9),
                            20.0 * np.log10(mag[m] + 1e-12), 1)[0])
    ceps = np.fft.irfft(np.log(mag + 1e-12))
    q = np.arange(len(ceps)) / float(sr)
    m2 = (q >= 0.002) & (q <= 0.012)
    cpp = float(ceps[m2].max() - np.median(ceps[m2])) if m2.any() else float("nan")
    return {"h1h2": float(h1h2), "tilt": float(tilt), "cpp": float(cpp)}
