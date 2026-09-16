"""dss_kan.targets_a2: V4.2-A2 aligned acoustic–physiological proxy corpus.

A2 trains on *sequences* of aligned speech–physiology pairs so that the
wave-equation residual and the fractional-order temporal regularization are
meaningful (both act across time). Each sequence is a smooth trajectory of the
6-D articulator parameters -> per-frame 44-seg area, solver spectrum, and 19-node
coarse CSA, PLUS a deterministic respiration target channel (expiratory
flow u and subglottal pressure p) derived from the tract's glottal channel.

Respiration synthesis (auditable, physical units):
    a_g(t) in [0.8, 2.0]   <- glottal channel of the parametrized tract
    d(t)    = clip((a_g-0.8)/1.2, 0, 1)        # glottal drive, smooth
    u(t)    = U_MIN + (U_MAX-U_MIN)*d(t)       # m/s expiratory flow
    p(t)    = P_OFF + P_K * u(t)^2             # kPa, Bernoulli-style
So {p(t)} depends only on the geometry trajectory -> it is a PROXY target
(machine-derivable from the same reference model), ladder L1, G1-only. No REAL
physiology is claimed.

The fractional-order operator used for regularization is the Grunwald-Letnikov
derivative (ginac-style binomial recurrence):
    D^alpha u(t) = dt^-alpha * sum_k (-1)^k C(alpha,k) u(t - k dt)
"""
import numpy as np

from tract.ref_fd_solver import reference_tract_transfer
from tract.tract_geometry import ParametricTractModel
from dss_kan.targets import (N_F, N_CAP, F_GRID, BAND, coarse_projection)

U_MIN = 0.3            # m/s minimal expiratory flow
U_MAX = 1.2            # m/s maximal expiratory flow
P_OFF = 0.25           # kPa baseline subglottal pressure
P_K = 1.0              # kPa / (m/s)^2 Bernoulli coefficient
P_SC = U_MAX**2        # kPa full-scale pressure swing (1.44)

PARAM_RANGES = dict(
    tongue_pos=[0.25, 0.75],
    tongue_w=[0.04, 0.28],
    tongue_degree=[1.0, 6.0],
    lip_aperture=[0.1, 0.9],
    pharynx_w=[3.0, 9.0],
    glottal_open=[0.8, 2.0],
)
PARAM_NAMES = list(PARAM_RANGES)


def _trajectory(rng, T, seed):
    """Smooth bounded trajectory of the 6-D articulator params (T,6)."""
    rs = np.random.RandomState(seed)
    lo = np.array([PARAM_RANGES[k][0] for k in PARAM_NAMES], dtype=np.float64)
    hi = np.array([PARAM_RANGES[k][1] for k in PARAM_NAMES], dtype=np.float64)
    p0 = rng.uniform(lo, hi)
    p1 = rng.uniform(lo, hi)
    amp = rng.uniform(0.05, 0.25, size=6) * (hi - lo)
    ph = rng.uniform(0.0, 2.0 * np.pi, size=6)
    wterm = np.linspace(0.0, 1.0, T)[:, None]
    wt = 0.5 - 0.5 * np.cos(np.pi * wterm)                    # smooth bob
    pos = p0[None, :] * (1 - wt) + p1[None, :] * wt
    ripple = amp[None, :] * np.sin(
        np.pi * wterm + ph[None, :] + 0.5 * np.sin(2.0 * np.pi * wterm))
    return np.clip(pos + ripple, lo[None, :], hi[None, :])


def _resp_from_param(traj):
    """u, p targets (kPa / m/s) from the (T,6) trajectory (documented, L1)."""
    ag = np.clip(traj[:, PARAM_NAMES.index("glottal_open")], 0.8, 2.0)
    d = np.clip((ag - 0.8) / 1.2, 0.0, 1.0)
    u = U_MIN + (U_MAX - U_MIN) * d
    p = P_OFF + P_K * u ** 2
    return u, p


def _frame(csa_params):
    """Single-frame (a44, a19, feats96, feats96_raw, feats20, H)."""
    a44 = ParametricTractModel().area(
        tongue_pos=csa_params[0], tongue_w=csa_params[1],
        tongue_degree=csa_params[2], lip_aperture=csa_params[3],
        pharynx_w=csa_params[4], glottal_open=csa_params[5])
    H = reference_tract_transfer(a44, F_GRID)
    lmag = np.log10(np.maximum(np.abs(H), 1e-9))
    f96 = lmag - lmag.mean()
    f96 = f96 / (np.linalg.norm(f96) + 1e-12)
    a19 = coarse_projection(a44)
    w = []
    for lo, hi in zip(BAND[:-1], BAND[1:]):
        sel = (F_GRID >= lo) & (F_GRID < hi)
        w.append(np.mean(np.abs(H)[sel] ** 2) if sel.sum() else 0.0)
    w = np.asarray(w, dtype=np.float64)
    nw = np.linalg.norm(w)
    return a44, a19, f96, lmag, (w / nw if nw > 0 else w)


def make_proxy_corpus(n_seq_train=400, n_seq_val=24, T=40, seed=7):
    """Aligned sequence corpus; train -> held-out val split.

    returns dict: feats96 (NS,T,96) raw unit-L2; feats96_raw (NS,T,96);
    area19/area44 (NS,T,19/44) m^2; u/p (NS,T) target channels; traj (NS,T,6);
    slices train/val; f_grid; meta.
    """
    rng = np.random.RandomState(seed)
    n_seq = n_seq_train + n_seq_val
    feats96 = np.zeros((n_seq, T, N_F), dtype=np.float64)
    feats96_raw = np.zeros((n_seq, T, N_F), dtype=np.float64)
    feats = np.zeros((n_seq, T, N_CAP), dtype=np.float64)
    area19 = np.zeros((n_seq, T, 19), dtype=np.float64)
    area44 = np.zeros((n_seq, T, 44), dtype=np.float64)
    traj = np.zeros((n_seq, T, 6), dtype=np.float64)
    u = np.zeros((n_seq, T), dtype=np.float64)
    p = np.zeros((n_seq, T), dtype=np.float64)
    for s in range(n_seq):
        tr = _trajectory(rng, T, seed=seed + 1000 * s)
        for t in range(T):
            a44, a19, f96, fraw, w = _frame(tr[t])
            feats96[s, t] = f96
            feats96_raw[s, t] = fraw
            feats[s, t] = w
            area19[s, t] = a19
            area44[s, t] = a44
        traj[s] = tr
        u[s], p[s] = _resp_from_param(tr)
    return {
        "feats96": feats96, "feats96_raw": feats96_raw, "feats": feats,
        "area19": area19, "area44": area44, "u": u, "p": p, "traj": traj,
        "f_grid": F_GRID,
        "train": slice(0, n_seq_train), "val": slice(n_seq_train, n_seq),
        "T": T, "seed": seed,
        "meta": {"u_min": U_MIN, "u_max": U_MAX, "p_off": P_OFF, "p_k": P_K,
                 "units_u": "m/s", "units_p": "kPa",
                 "evidence": "PROXY training evidence, ladder L1, G1 only"},
    }


def _gl_binom_coeffs(alpha, kmax):
    c = np.empty(kmax + 1, dtype=np.float64)
    c[0] = 1.0
    for k in range(1, kmax + 1):
        c[k] = c[k - 1] * (k - 1 - alpha) / k
    return c


def frac_deriv_gl(x, alpha, dt):
    """Grunwald-Letnikov fractional derivative along the LAST axis.

    ``x``: (..., T); returns same shape. First samples use partial history
    (short-memory at t=0, still well-defined)."""
    x = np.asarray(x, dtype=np.float64)
    out = np.zeros_like(x)
    T = x.shape[-1]
    kmax = T - 1
    c = _gl_binom_coeffs(alpha, kmax)
    pref = dt ** (-alpha)
    flat = x.reshape(-1, T)
    of = out.reshape(-1, T)
    for k in range(T):
        # c[:k+1][::-1] multiplies u(t - (k - j)) for j=0..k
        of[:, k] = pref * (c[:k + 1][::-1] * flat[:, :k + 1]).sum(axis=1)
    return out


def seq_oracle_ceiling(corpus):
    """1-NN retrieval ceiling on held-out frames (feats96 raw unit-L2)."""
    tr = corpus["train"]; va = corpus["val"]
    Xtr = corpus["feats96"][tr].reshape(-1, N_F)
    Xva = corpus["feats96"][va].reshape(-1, N_F)
    A = corpus["area19"][va].reshape(-1, 19)
    A44 = corpus["area44"][va].reshape(-1, 44)
    P = corpus["p"][va].ravel()
    U = corpus["u"][va].ravel()
    nn = np.empty((len(Xva),), dtype=np.int64)
    for i in range(len(Xva)):
        nn[i] = int(np.argmin(np.linalg.norm(Xtr - Xva[i], axis=1)))
    area_mae_cm2 = np.abs(A - corpus["area19"][tr].reshape(-1, 19)[nn]).mean() * 1e4
    p_rmse = np.sqrt(((P - corpus["p"][tr].ravel()[nn]) ** 2).mean())
    u_rmse = np.sqrt(((U - corpus["u"][tr].ravel()[nn]) ** 2).mean())
    return {"area_mae_cm2": float(area_mae_cm2), "p_rmse_kpa": float(p_rmse),
            "u_rmse_ms": float(u_rmse), "nn": nn}