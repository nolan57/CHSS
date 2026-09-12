"""LF glottal source -> lattice-waveguide interface (V4.0-A5).

The DSS v6 LF source is `differentiable.diff_glottal.DifferentiableGlottalModel`
(16 kHz sample-level API, volume-velocity-like normalized waveform). The tract
lattice runs at ~86.5 kHz (one sample per 44-segment/17.5 cm tube). A5 bridges
the two without touching the LF model itself (the WBS keeps the glottal
authority chart locked to v6/B-spline control):

  1. synthesize U_g at the engine rate (16 kHz) with the v6 LF model,
  2. resample linearly to the lattice rate and scale to physical m^3/s,
  3. drive `TractWaveguide.forward` at the lattice rate,
  4. resample the radiated pressure back to the 16 kHz engine timeline.

Acceptance (WBS V4.0-A5, see verify_v40_a5_interface.py):
    G1   voiced render keeps f0 within +-1 cent of the target,
    G2   no reflection blow-up over 2 s (finite, bounded amplification),
    G3   engine-timeline round trip (16k) is finite and near-identical to the
         lattice signal (relative LSD < 1% over [80, 7000] Hz).
"""
import torch
import torch.nn as nn
import torch.nn.functional as F

from .waveguide import TractWaveguide

ENGINE_RATE = 16000
# nominal peak glottal flow at A0 = 1 (voice-source authority chart): a
# relaxed singer produces ~0.4-0.6 L/s peak flow -> 5e-4 m^3/s.
GLOTTAL_FLOW_GAIN = 5e-4


def lf_flow(f0, tension, airflow, omega, larynx_r, attack, n_16k,
            sample_rate=ENGINE_RATE, device="cpu"):
    """v6 LF volume-velocity at 16 kHz (scalar controls, (B,) each)."""
    from differentiable.diff_glottal import DifferentiableGlottalModel
    dev = torch.device(device)
    controls = {
        "f0": torch.as_tensor(f0, device=dev).float().reshape(-1),
        "tension": torch.as_tensor(tension, device=dev).float().reshape(-1),
        "airflow": torch.as_tensor(airflow, device=dev).float().reshape(-1),
        "omega": torch.as_tensor(omega, device=dev).float().reshape(-1),
        "larynx_r": torch.as_tensor(larynx_r, device=dev).float().reshape(-1),
        "attack": torch.as_tensor(attack, device=dev).float().reshape(-1),
    }
    B = controls["f0"].shape[0]
    for k in ("tension", "airflow", "omega", "larynx_r", "attack"):
        if controls[k].numel() == 1:
            controls[k] = controls[k].expand(B)
    gl = DifferentiableGlottalModel(sample_rate=sample_rate)
    gl.noise_generator = torch.Generator().manual_seed(123)
    u_g = gl(**controls, n_samples=n_16k)          # (B, 16k) normalized
    return u_g, gl


def resample_linear(x_chw, dst_len):
    """(B, 1, S) -> (B, 1, dst_len) linear resampling (Band-limited-STFT-free)."""
    return F.interpolate(x_chw, size=dst_len, mode="linear", align_corners=False)


def lf_to_lattice(u_g_16k, lattice_rate, duration_s=None, gain=GLOTTAL_FLOW_GAIN):
    """Resample 16 kHz LF flow to the lattice and scale to physical m^3/s."""
    B, n = u_g_16k.shape
    if duration_s is None:
        duration_s = n / float(ENGINE_RATE)
    n_lat = int(round(duration_s * lattice_rate))
    u_lat = resample_linear(u_g_16k.unsqueeze(1), n_lat).squeeze(1)
    return u_lat * gain          # (B, n_lat) m^3/s


def render_voiced(areas, f0=200.0, duration=2.0, nasal_areas=None, velum_idx=22,
                  controls=None, wg=None, return_glottal=False):
    """End-to-end voiced render: LF -> lattice -> radiated pressure (B, S).

    areas: (B, N) m^2 (or (N,) 1D, batch = 1). A5 default controls target a
    neutral modal voice: Ra=Re=Rk=0.5, airflow=0.4, attack=0.3.
    """
    if wg is None:
        wg = TractWaveguide()
    if controls is None:
        controls = {}
    tension = controls.get("tension", 0.5)
    omega = controls.get("omega", 0.5)
    larynx_r = controls.get("larynx_r", 0.5)
    airflow = controls.get("airflow", 0.4)
    attack = controls.get("attack", 0.3)

    dev = areas.device if isinstance(areas, torch.Tensor) else torch.device("cpu")
    f0 = torch.as_tensor(f0, device=dev).float()
    n_16k = int(round(duration * ENGINE_RATE))
    u_g, gl = lf_flow(f0, tension, airflow, omega, larynx_r, attack, n_16k,
                      device=str(dev))
    u_lat = lf_to_lattice(u_g, wg.sample_rate)
    if areas.dim() == 1:
        areas = areas.unsqueeze(0)
    p_lat = wg(areas, u_lat, nasal_areas=nasal_areas, velum_idx=velum_idx)
    if return_glottal:
        return p_lat, u_lat, gl
    return p_lat


def render_engine_16k(areas, f0=200.0, duration=2.0, nasal_areas=None,
                      velum_idx=22, controls=None, wg=None):
    """Lattice render downsampled to the 16 kHz engine timeline."""
    if wg is None:
        wg = TractWaveguide()
    p_lat = render_voiced(areas, f0=f0, duration=duration,
                          nasal_areas=nasal_areas, velum_idx=velum_idx,
                          controls=controls, wg=wg)
    n16 = int(round(duration * ENGINE_RATE))
    p_16k = resample_linear(p_lat.unsqueeze(1), n16).squeeze(1)
    return p_16k, p_lat


def estimate_f0(y, sample_rate, f0_lo=60.0, f0_hi=600.0):
    """Autocorrelation-based f0 estimate (Hz) with parabolic refinement.

    Works on the radiated acoustics time series (either 16k or lattice rate).
    """
    import numpy as np
    x = y if isinstance(y, torch.Tensor) else torch.from_numpy(y)
    x = x.double().squeeze()
    x = x - x.mean()
    lo = int(round(sample_rate / f0_hi))
    hi = int(round(sample_rate / f0_lo))
    n = x.shape[0]
    # AC peak search per window; ac index `L-1+t` == lag t (conv of seg with itself)
    best, best_lag, best_ac = -1.0, 0, None
    wins = np.linspace(0, max(n - 2 * hi, 0), 6).astype(int)
    for s in wins:
        seg_np = x[s:s + min(2 * hi, n - s - 1)].numpy()
        seg_np = seg_np - seg_np.mean()
        e = float(np.dot(seg_np, seg_np)) + 1e-12
        # linear autocorrelation via FFT (zero-padded to 2L-1)
        L = seg_np.shape[0]
        sp = np.fft.rfft(seg_np, n=2 * L)
        ac = np.fft.irfft(sp * np.conj(sp), n=2 * L)[:L] / e
        peak = float(ac[lo:hi].max())
        arg = int(np.argmax(ac[lo:hi]))
        lag = lo + arg
        if peak > best:
            best, best_lag, best_ac = peak, lag, ac
    # parabolic refinement around the lag
    ac = best_ac
    f = np.asarray([ac[best_lag - 1], ac[best_lag], ac[best_lag + 1]], dtype=np.float64)
    denom = f[0] + f[2] - 2.0 * f[1]
    shift = 0.5 * (f[0] - f[2]) / denom if abs(denom) > 1e-12 else 0.0
    return float(torch.as_tensor(sample_rate / (best_lag + shift)).item())


def hps_f0(y, sample_rate, f0_lo=60.0, f0_hi=600.0, n_harm=8, max_hz=8000.0):
    """Harmonic-summing f0 estimator (Hz) with parabolic refinement.

    More robust than plain autocorrelation when a single tract resonance
    dominates the spectrum (A5 G1 measures the SOURCE->TRACT interface, so the
    estimate must track the glottal fundamental, not the formant ring).
    """
    import numpy as np
    x = y if isinstance(y, torch.Tensor) else torch.from_numpy(y)
    x = x.double().squeeze().numpy()
    Y = np.abs(np.fft.rfft(x))
    f = np.fft.rfftfreq(x.shape[0], d=1.0 / sample_rate)
    cands = np.linspace(f0_lo, f0_hi, 600)
    best, best_i = -1.0, 0
    for i, c in enumerate(cands):
        s = 0.0
        for k in range(1, n_harm + 1):
            hz = k * c
            if hz > max_hz:
                break
            idx = int(round(hz / (sample_rate / 2) * (f.shape[0] - 1)))
            s += Y[min(idx, f.shape[0] - 1)]
        if s > best:
            best, best_i = s, i
    c0 = cands[best_i]
    if 0 < best_i < len(cands) - 1:
        s = np.asarray([cands[best_i - 1], c0, cands[best_i + 1]])
    else:
        return float(c0)
    # parabolic refinement
    denom = s[0] + s[2] - 2.0 * s[1]
    shift = 0.5 * (s[0] - s[2]) / denom if abs(denom) > 1e-12 else 0.0
    return float(c0 + shift * (cands[1] - cands[0]))


def cep_f0(y, sample_rate, f0_lo=60.0, f0_hi=600.0):
    """Cepstral f0 estimate (Hz) with parabolic refinement.

    Cepstral analysis looks for the pitch-period peak in the quefrency domain,
    which is invariant to strong formant resonances -- the right tool for the
    A5 gate, where the LF fundamental must be recovered from a signal that the
    tract colours with a dominant F1 resonance.
    """
    import numpy as np
    x = y if isinstance(y, torch.Tensor) else torch.from_numpy(y)
    x = x.double().squeeze().numpy()
    S = np.abs(np.fft.rfft(x)) + 1e-12
    ceptrum = np.real(np.fft.irfft(np.log(S)))
    lo = int(round(sample_rate / f0_hi))
    hi = int(round(sample_rate / f0_lo))
    seg = ceptrum[lo:hi]
    arg = int(np.argmax(seg))
    lag = lo + arg
    f = np.asarray([ceptrum[lag - 1], ceptrum[lag], ceptrum[lag + 1]])
    denom = f[0] + f[2] - 2.0 * f[1]
    shift = 0.5 * (f[0] - f[2]) / denom if abs(denom) > 1e-12 else 0.0
    return float(sample_rate / (lag + shift))


def lsd_db(reference, candidate, sample_rate, f_lo=80.0, f_hi=7000.0,
           half_band_hz=120.0):
    """Smoothed-envelope LSD between two (equal-length) signals (dB)."""
    import numpy as np
    r = np.array(reference, dtype=np.float64)
    c = np.array(candidate, dtype=np.float64)
    R = np.abs(np.fft.rfft(r)) + 1e-12
    C = np.abs(np.fft.rfft(c)) + 1e-12
    f = np.fft.rfftfreq(len(r), d=1.0 / sample_rate)
    m = (f >= f_lo) & (f <= f_hi)
    f, R, C = f[m], R[m], C[m]
    R = 20.0 * np.log10(R); C = 20.0 * np.log10(C)
    half = max(4, int(round(half_band_hz / (f[1] - f[0]) / 2.0)))
    win = np.hanning(2 * half + 1); win /= win.sum()
    R = np.convolve(R - R.mean(), win, mode="same")
    C = np.convolve(C - C.mean(), win, mode="same")
    return float(np.sqrt(np.mean((R - C) ** 2)))