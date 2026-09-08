"""EGG (electroglottograph) feature extraction — the physics-AWARE ground
truth that replaces the M5.0 surrogate targets (review item #11 / Action 2).

Conventions (documented, unit-tested against synthetic oracles):
  - EGG polarity is normalized so CONTACT = HIGH value.
  - GCI (glottal closure instant) = the steepest RISE of the EGG = positive
    peak of dEGG/dt, picked with scipy.find_peaks using a minimum distance
    derived from an autocorrelation F0 estimate (60-600 Hz band).
  - Closed quotient (CQ) = fraction of the cycle where the smoothed EGG is
    above cq_frac (default 0.3) of the cycle amplitude — the contact interval
    straddles the cycle start (the GCI).
  - Collision strength = GCI closing velocity |dEGG/dt| at the GCI,
    normalized by the global peak velocity (vocal-fold collision impact
    proxy, DECGA-style).
  - F0 per cycle = 1/cycle duration; jitter/shimmer = cycle perturbations.
"""
import numpy as np
from scipy.signal import find_peaks


def _smooth(x, win):
    if win <= 1:
        return x
    k = np.ones(win) / win
    return np.convolve(x, k, mode="same")


def _contact_high(egg):
    """Flip polarity so contact (max contact area) = high values."""
    n10 = max(len(egg) // 10, 1)
    top = np.sort(egg)[-n10:].mean()
    return -egg if top < egg.mean() else egg


def _f0_spec(egg, fs, f0_lo, f0_hi):
    """F0 estimate = dominant spectral peak in the physiological band
    (robust for duty-cycle-shaped EGG, where autocorrelation locks onto
    subharmonics)."""
    spec = np.abs(np.fft.rfft(egg - egg.mean()))
    freqs = np.fft.rfftfreq(len(egg), 1.0 / fs)
    band = (freqs >= f0_lo) & (freqs <= f0_hi)
    if not band.any():
        return 0.5 * (f0_lo + f0_hi)
    return float(freqs[band][int(np.argmax(spec[band]))])


def find_gci(egg, fs, f0_lo=60.0, f0_hi=600.0):
    """GCI indices (positive dEGG/dt peaks) with autocorrelation-informed
    minimum peak distance. Returns (gci, decg)."""
    egg = _contact_high(_smooth(egg, max(fs // 4000, 4)))
    egg = egg / (np.max(np.abs(egg)) + 1e-12)
    decg = np.gradient(egg) * fs
    decg = decg / (np.max(np.abs(decg)) + 1e-12)
    f0_est = _f0_spec(egg, fs, f0_lo, f0_hi)  # EGG fundamental (decg has 2 spikes/cycle)
    dist = max(int(0.7 * fs / f0_est), 2)
    peaks, _ = find_peaks(decg, distance=dist, prominence=0.15)
    # snap each peak to the midpoint of its plateau (kills plateau jitter)
    refined = []
    for pk in peaks:
        lo = pk
        while lo > 0 and decg[lo - 1] >= decg[pk] - 1e-9:
            lo -= 1
        hi = pk
        while hi < len(decg) - 1 and decg[hi + 1] >= decg[pk] - 1e-9:
            hi += 1
        mid = (lo + hi) / 2.0
        # parabolic sub-sample interpolation on the plateau-free peak
        if 0 < pk < len(decg) - 1:
            a, b, c = decg[pk - 1], decg[pk], decg[pk + 1]
            den = a - 2 * b + c
            if abs(den) > 1e-12:
                mid = pk + 0.5 * (a - c) / den
        refined.append(mid)
    return np.asarray(refined, dtype=float), decg


def cycle_features(egg, fs, f0_lo=60.0, f0_hi=600.0, cq_frac=0.3,
                   return_gci=False):
    """Per-cycle (CQ, collision, F0, amplitude) from an EGG channel.
    return_gci=True appends the GCI sample indices of the KEPT cycles."""
    egg = _contact_high(_smooth(egg, max(fs // 4000, 4)))
    egg = egg - egg.mean()
    egg = egg / (np.max(np.abs(egg)) + 1e-12)
    gci, decg = find_gci(egg, fs, f0_lo, f0_hi)
    cq, collision, f0, amp_out, gci_keep = [], [], [], [], []
    for a in range(len(gci) - 1):
        t0, t1 = int(round(gci[a])), int(round(gci[a + 1]))
        dur = t1 - t0
        if dur < fs / f0_hi or dur > fs / f0_lo:
            continue
        cyc = egg[t0:t1]
        amp = np.max(cyc) - np.min(cyc)
        if amp < 1e-6:
            continue
        gci_keep.append(t0)
        thr = np.min(cyc) + cq_frac * amp
        # contact quotient = fraction of the cycle above the contact
        # threshold (standard amplitude-threshold CQ)
        cq.append(float(np.count_nonzero(cyc >= thr)) / dur)
        # collision strength v2 (DECGA-style): max closing velocity within
        # the cycle, SELF-NORMALIZED by the cycle amplitude — removes the
        # global-max dependence that created the v0 noise floor
        g_cyc = np.abs(np.gradient(cyc))
        collision.append(float(g_cyc.max()) / (amp + 1e-12))
        f0.append(fs / dur)
        amp_out.append(amp)
    out = (np.asarray(cq), np.asarray(collision), np.asarray(f0),
           np.asarray(amp_out))
    return out + (np.asarray(gci_keep, dtype=int),) if return_gci else out


def perturbation(f0, amp=None):
    """Jitter (relative F0 perturbation) and shimmer (relative amplitude
    perturbation) over the per-cycle series."""
    f0 = np.asarray(f0, dtype=float)
    jitter = float(np.mean(np.abs(np.diff(f0))) / (np.mean(f0) + 1e-12))
    if amp is None:
        return jitter, None
    amp = np.asarray(amp, dtype=float)
    shimmer = float(np.mean(np.abs(np.diff(amp))) / (np.mean(amp) + 1e-12))
    return jitter, shimmer


def synth_egg(f0, cq, seconds, fs=16000, edge=0.04, jitter=0.0, seed=0):
    """Synthetic EGG with a KNOWN closed quotient (unit-test oracle).

    Contact interval of `cq` per cycle (centered on the closure instant),
    with linear contact ramps of `edge` cycle-fraction on each side."""
    rng = np.random.RandomState(seed)
    n = int(seconds * fs)
    t = np.arange(n) / fs
    phase = ((f0 * (1.0 + jitter * np.sin(2 * np.pi * 3.0 * t)) * t) % 1.0
             + 1.0) % 1.0
    half = cq / 2.0
    # circular distance from the closure instant (phase 0): contact for
    # d <= cq/2, linear ramps of width `edge` on each side
    d = np.minimum(phase, 1.0 - phase)
    shape = np.clip((half + edge - d) / edge, 0.0, 1.0)
    sig = shape + 0.01 * rng.randn(n)
    return _smooth(sig, max(fs // 4000, 4))


def hnr_proxy(y, sr, fps=100, f0_lo=60.0, f0_hi=500.0):
    """Per-frame harmonics-to-noise proxy via autocorr periodicity:
    HNR = ac_peak / ac(0) in [0,1]; turbulence (breathiness) = 1 - HNR."""
    frame = int(sr / fps)
    n = len(y) // frame
    lag_lo, lag_hi = int(sr / f0_hi), int(sr / f0_lo)
    out = np.full(n, np.nan)
    for i in range(n):
        x = y[i * frame:(i + 1) * frame]
        x = x - x.mean()
        e0 = float((x ** 2).sum())
        if e0 < 1e-9:
            continue
        ac = np.correlate(x, x, mode="full")[frame - 1:]
        seg = ac[lag_lo:lag_hi] if lag_hi < len(ac) else ac[lag_lo:]
        if seg.size == 0:
            continue
        out[i] = float(seg.max() / e0)
    return out


def channel_is_egg(ch, fs):
    """EGG vs speech-like channel: EGG (smoothed contact signal) has almost
    no energy above 1.5 kHz; speech harmonics/noise do."""
    ch = ch[: fs * 2]
    spec = np.abs(np.fft.rfft(ch - np.mean(ch))) ** 2
    freqs = np.fft.rfftfreq(len(ch), 1.0 / fs)
    hf = spec[freqs > 1500].sum() / (spec.sum() + 1e-12)
    return hf < 0.05
