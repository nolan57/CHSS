"""Independent frequency-domain reference solver for the tract lattice.

V4.0-A1 validation counterpart (A16-style: two solvers, one model).

The time-domain module `waveguide.py` implements the Kelly–Lochbaum
scattering recurrence directly (a per-sample recursion). THIS module computes
the frequency response of the SAME discrete recurrence by a structurally
independent route: state-space resolvent.

The recurrence is a linear time-invariant system of dimension 2N
(states = right-going f_j and left-going b_j for each segment):

    s[t+1] = A s[t] + B u[t]
    y[t]   = C s[t]

whose steady-state Bode response to u[t] = e^{j*w*t} is

    H(w) = C (e^{j*w} I - A)^{-1} B

The matrix A is assembled here BY HAND from the scattering equations (not by
"reading" the waveguide code), so the two solvers share the model but not
their numerical machinery (time-domain recursion vs. linear algebra on the
resolvent). Agreement between them is therefore a genuine two-solver check.

The A1 acceptance gate uses the smoothed |H(w)| envelope as the reference:
    render (FFT of the time-domain impulse response) ~= reference envelope
    within LSD < 2 dB over [80, 7000] Hz on /a/ and /u/.
"""
import numpy as np

from .waveguide import (C, RHO, N_SEG, A_GLOTTIS, LOSS_ALPHA, R_LIP,
                        SR_LATTICE)


def state_space_matrices(areas_m2, tract_len=0.175):
    """Assemble (A, B, C) for a concrete area profile.

    args:
        areas_m2: (N,) segment areas in m^2, index 0 = glottis end.
        tract_len: total tract length in m (default 0.175 — the certified
            value; the female-variant layer passes a shorter length).
    returns:
        A  (2N, 2N) complex-able float64
        B  (2N,) float64
        C  (2N,) float64
    """
    areas = np.asarray(areas_m2, dtype=np.float64)
    n = areas.shape[-1]
    dx = tract_len / n
    loss = np.exp(-LOSS_ALPHA * dx)

    zc0 = RHO * C / areas[0]
    zg = RHO * C / A_GLOTTIS
    r_g = (zg - zc0) / (zg + zc0)
    k = RHO * C / (areas[0] + A_GLOTTIS)

    r_j = (areas[:-1] - areas[1:]) / (areas[:-1] + areas[1:])
    t_f = 1.0 + r_j
    t_b = 1.0 - r_j

    A = np.zeros((2 * n, 2 * n))
    B = np.zeros(2 * n)
    c_out = np.zeros(2 * n)

    # rows 0..n-1 = f (right-going), rows n..2n-1 = b (left-going)
    A[0, n] = r_g * loss                       # f0' depends on b0 (glottis)
    B[0] = k * loss                            # source enters f0 (lossed)
    for j in range(1, n):                      # junction j-1 for f
        A[j, j - 1] = t_f[j - 1] * loss        # f_j' += T f_{j-1}
        A[j, n + j] = -r_j[j - 1] * loss       # f_j' += -R b_j
    for j in range(n - 1):                     # junction j for b
        A[n + j, j] = r_j[j] * loss            # b_j' += R f_j
        A[n + j, n + j + 1] = t_b[j] * loss    # b_j' += T b_{j+1}
    A[2 * n - 1, n - 1] = R_LIP * loss         # b_{n-1}' = r_lip f_{n-1}

    c_out[n - 1] = 1.0 + R_LIP                 # y = (1 + r_lip) f_{n-1}
    return A, B, c_out


def reference_tract_transfer(areas_m2, f_hz, tract_len=0.175):
    """H(f) = C (e^{j w} I - A)^{-1} B for w = 2*pi*f (Bode of the lattice).

    Args:
        areas_m2: (N,) segment areas in m^2, index 0 = glottis end.
        f_hz:     (F,) frequencies in Hz.
        tract_len: total tract length in m — the lattice rate and the
            segment delay BOTH follow it (the 2026-10-31 female-variant
            parameterization; the 0.175 default is byte-identical to the
            pre-parameterization behavior).
    Returns:
        (F,) complex (P_lip/U_s) per frequency.
    """
    A, B, c_out = state_space_matrices(areas_m2, tract_len=tract_len)
    f = np.asarray(f_hz, dtype=np.float64)
    n = A.shape[0]
    n_seg = np.asarray(areas_m2).shape[-1]        # the SEGMENT count (44),
    sr_lat = n_seg * C / tract_len                # NOT the state dim (2N)
    w = 2.0 * np.pi * f / sr_lat                  # — the 2026-10-31 fix
    e_jw = np.exp(1j * w)
    M = e_jw[:, None, None] * np.eye(n)[None, :, :] - A[None, :, :]
    Bb = np.broadcast_to(B[None, :, None], (len(f), n, 1))   # (F, n, 1) for batched solve
    x = np.linalg.solve(M, Bb)[..., 0]
    return x @ c_out


def envelope_db(transfer, f_hz, f_lo=80.0, f_hi=7000.0,
                half_band_hz=120.0):
    """Smoothed |H| envelope in dB (boxcar smoothing), band-limited."""
    mag_db = 20.0 * np.log10(np.abs(transfer) + 1e-12)
    mask = (f_hz >= f_lo) & (f_hz <= f_hi)
    f = f_hz[mask]
    y = mag_db[mask]
    half = max(4, int(round(half_band_hz / (f[1] - f[0]) / 2.0)))
    win = np.hanning(2 * half + 1)
    win /= win.sum()
    y = np.convolve(y, win, mode='same')
    return f, y - y.mean()                 # normalized (shape only)


def formant_peaks(f_hz, mag_db, n_peaks=3, f_lo=100.0, f_hi=5000.0):
    """Locate the first `n_peaks` local maxima of a |H| (dB) spectrum."""
    f = np.asarray(f_hz)
    y = np.asarray(mag_db)
    m = (f >= f_lo) & (f <= f_hi)
    f, y = f[m], y[m]
    peaks = []
    for i in range(1, len(f) - 1):
        if y[i] > y[i - 1] and y[i] >= y[i + 1]:
            peaks.append((f[i], y[i]))
    peaks.sort(key=lambda p: -p[1])
    return peaks[:n_peaks]