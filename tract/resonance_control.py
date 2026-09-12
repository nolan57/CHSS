"""V4.0-B1: Z_resonance -> tract control-point causal mapping (causal geometry head).

WBS V4.0-B1: "Z_resonance -> tract control-point causal mapping under A_bio mask
(A6): cluster Z_resonance (8D) to B-spline control points via masked linear/Conv
head; Jacobian leakage penalty active."

Causal structure (bio_latent.bio_vae A_GROUP row 2, all resonance-relevant):
    Z_resonance is reachable ONLY from `tension` and `larynx`.
    f0 is a BOUNDARY input (never reaches any Z group); airflow / omega / attack
    never reach Z_resonance. Those four cause dimensions are therefore FROZEN at
    zero through the whole resonance -> geometry pathway.

Design (kept fully deterministic and gate-verifiable):
    1. `populate(c, W_cause)`: Z_resonance activation z = c @ W_cause^T, where
       W_cause (8,6) is FROZEN with unit basis columns on the two allowed causes
       (`tension` -> z[0], `larynx` -> z[1]) and exact zeros on the forbidden
       causes and the f0 boundary. This is the A_bio-level freeze ("forbidden
       dims frozen at ~0"): the forbidden controls have ZERO population in the
       resonance subspace, hence zero geometry response.
    2. `forward(z)`: a MASKED linear head W_head (70,8) maps Z_resonance to
       B-spline control-point deltas (70 DOF). The head columns for the
       non-populated Z dims are FROZEN at zero ("forbidden dims masked"); the
       two active columns are the analytic articulator directions:
         - tension column  = linearized B-spline inversion of the empirical
           F2-raising area direction (tongue-fronting measured on /a/; sign
           auto-flipped so +tension RAISES F2),
         - larynx column   = damping-profile direction (pharyngeal loss ->
           brightness/tilt), signed so the observable is monotone.
       The head is built by construction here; an end-to-end fitted path can
       learn W_head against the very same Jacobian-loss term the verification
       measures.
    3. `jacobian_leak(c)`: the L_causal-style penalty
           L = mean || (1 - A_bio) (.) J ||^2,   J = dcp/dcontrols (6 x 70),
       computed exactly from J = W_head @ W_cause (analytic). Forbidden-cause
       rows are 0 by construction -> leak == 0.0 (reported by the verifier).

Acceptance gates (reproduced in verify_v40_b1_mapping.py):
    G1 forbidden leakage < 5 cents of formant position,
    G2 allowed-path monotone response with corr(tension, F2) >= 0.7 and
       corr(larynx, spectral centroid) >= 0.7 (Spearman >= 0.95 -> B3 reuse).
"""
import os
# Single-threaded BLAS: the batched np.linalg.solve at 7000 x 88 x 88 grids
# intermittently stack-overflows (0xC00000FD) with OpenBLAS threading.
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")

import numpy as np
import torch
import torch.nn as nn

from .ref_fd_solver import reference_tract_transfer, formant_peaks
from .tract_geometry import BSplineTractModel, ParametricTractModel, \
    vowel_tract_areas

N_CAUSES = 6
Z_RES_DIM = 8
# Order follows bio_latent CONTROL_KEYS; A_GROUP row 2 gives the resonance col.
CONTROL_KEYS = ["f0", "tension", "airflow", "larynx", "omega", "attack"]
ALLOWED_RESONANCE_CAUSES = [1, 3]     # tension, larynx (reachable), per A_GROUP
FORBIDDEN_CAUSES = [0, 2, 4, 5]       # f0(boundary), airflow, omega, attack

TENSION_SCALE = 0.5   # keeps the tension->F2 direction in its monotone regime
                      # over the full [0, 1] control range (sat/overshoot free).


def fit_control_points(vowel="a", iters=1500, lr=0.01, seed=0):
    """Fit B-spline control points reproducing a canonical vowel area profile.

    Returns a (70,) control-point tensor (oral/sub populated, damping flat).
    This mirrors the A2 expressiveness fit (relative error < 10%; we verify
    tighter directly via the fd-transfer formants).
    """
    model = BSplineTractModel()
    target = torch.from_numpy(vowel_tract_areas(vowel)).float().unsqueeze(0)
    torch.manual_seed(seed)
    cp = nn.Parameter(torch.zeros(1, model.n_dof))
    opt = torch.optim.Adam([cp], lr=lr)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=iters)
    for _ in range(iters):
        opt.zero_grad()
        areas, _ = model(cp)
        loss = torch.nn.functional.mse_loss(areas * 1e4, target * 1e4)
        loss.backward()
        opt.step()
        sch.step()
    return cp.detach().clone().squeeze(0)


def _tract_spectrum(model, cp, f_lo=60.0, f_hi=None, res_hz=2.0):
    """|H(f)| of the lattice for a control-point vector (independent fd solver)."""
    if f_hi is None:
        f_hi = min(6000.0, (model.n_seg + 1) * 1000.0)
    areas, _ = model(cp[None])
    a = areas[0].detach().numpy()
    f = np.arange(f_lo, f_hi + 0.5 * res_hz, res_hz)
    H = reference_tract_transfer(a, f)
    return f, 20.0 * np.log10(np.abs(H) + 1e-12)


def tract_formants(model, cp, n=4):
    """Lowest `n` formant peaks (Hz, dB) sorted by frequency."""
    f, db = _tract_spectrum(model, cp)
    peaks = formant_peaks(f, db, n_peaks=n, f_lo=100.0, f_hi=5000.0)
    return sorted(peaks, key=lambda p: p[0])


def _f2_of(model, cp):
    ps = tract_formants(model, cp, n=2)
    return ps[1][0] if len(ps) >= 2 else float("nan")


def spectral_centroid(model, cp, f_lo=200.0, f_hi=3800.0):
    """First-moment spectral centroid of |H|^2 (brightness / tilt observable)."""
    f, db = _tract_spectrum(model, cp, f_lo=f_lo, f_hi=f_hi)
    mag = 10.0 ** (db / 20.0)
    w = mag ** 2
    return float(np.sum(f * w) / np.sum(w))


def _area_to_dof_delta(model, cp_base, darea):
    """Linearized inverse of the B-spline diameter head: area delta -> cp delta.

    D = softplus(B_c @ cp_c + base) + 1e-4 approx B_c @ cp_c + base (positive);
    dA = (pi/2) D dD  =>  dD = 2 dA / (pi D);  dcp_c = pinv(B_c) dD.
    Returns a (70,) delta with the damping block zero.
    """
    areas, _ = model(cp_base[None])
    D = torch.sqrt(4.0 * areas[0] / np.pi)
    dD = torch.as_tensor(darea, dtype=areas.dtype) * (2.0 / (np.pi * D))
    B_c = torch.cat([model.basis_oral, model.basis_sub], dim=1)   # (44, 40)
    sol = torch.linalg.lstsq(B_c, dD[:, None]).solution[:, 0]
    d = torch.zeros(model.n_dof)
    d[: sol.numel()] = sol
    return d


def _f2_raising_direction(model, cp_base):
    """Empirical F2-raising area direction (tongue fronting), auto-signed so
    that a POSITIVE perturbation raises F2 measured on /a/ by the fd solver."""
    ptm = ParametricTractModel()
    a0 = ptm.area()
    a1 = ptm.area(tongue_pos=0.30)                     # fronted tongue
    darea = torch.from_numpy(a1).float() - torch.from_numpy(a0).float()
    d = _area_to_dof_delta(model, cp_base, darea)
    f2b = _f2_of(model, cp_base)
    f2p = _f2_of(model, cp_base + 0.05 * d)
    if not (f2p > f2b):
        d = -d
    if not np.isfinite(_f2_of(model, cp_base + 0.05 * d)):
        raise RuntimeError("F2-raising direction invalidated by fd solver")
    return d


def _damping_direction(model):
    """Glottis-weighted damping-offset direction in DOF space (larynx path)."""
    d = torch.zeros(model.n_dof)
    d[model.n_oral + model.n_sub:] = torch.linspace(0.0, 1.0, model.n_damp)
    return d


def _larynx_direction(model, cp_base, peak_cm2=0.15, width=6, damp_scale=0.5):
    """Pharyngeal-lengthening proxy + glottal damping for the larynx cause.

    The independent fd solver only sees geometry (not the loss curve), so a
    pure damping column would be invisible to every fd-based gate. Physically,
    larynx lowering lengthens the pharynx (lowers F1 / brightness) and adds
    glottal loss. We build a raised-cosine pharyngeal area bump (fd-visible,
    auto-signed to LOWER the spectral centroid) plus a damping-offset
    component that acts in time-domain renders.
    """
    n = model.n_seg
    s = np.arange(n, dtype=float)
    center = 0.32 * n
    g = np.exp(-0.5 * ((s - center) / (width / 2.0)) ** 2)
    g = g / g.max()
    darea = peak_cm2 * 1e-4 * g                          # m^2 bump
    d_geo = _area_to_dof_delta(model, cp_base,
                               torch.as_tensor(darea, dtype=cp_base.dtype))
    c0 = spectral_centroid(model, cp_base)
    c1 = spectral_centroid(model, cp_base + 0.05 * d_geo)
    if not (c1 < c0):                                    # +larynx must darken
        d_geo = -d_geo
    if not np.isfinite(spectral_centroid(model, cp_base + 0.05 * d_geo)):
        raise RuntimeError("larynx direction invalidated by fd solver")
    d = d_geo + damp_scale * _damping_direction(model)
    return d


class ResonanceTractHead(nn.Module):
    """Masked linear causal head: Z_resonance (8D) -> B-spline CP deltas (70)."""

    def __init__(self, vowel="a", allowed=ALLOWED_RESONANCE_CAUSES,
                 seed=0, freeze=True):
        super().__init__()
        self.allowed = list(allowed)
        self.model = BSplineTractModel()
        self.cp_base = fit_control_points(vowel, seed=seed)

        # 1) causal population map (frozen): unit columns on allowed causes.
        Wc = torch.zeros(Z_RES_DIM, N_CAUSES)
        for k, j in enumerate(self.allowed):
            Wc[k, j] = 1.0
        self.register_buffer("W_cause", Wc)

        # 2) masked linear head: analytic articulation directions on the
        #    active Z dims, zeros (frozen) on every other dim. Columns keep
        #    their NATURAL articulator scale so a unit control causes a
        #    tangible (monotone) formant/brightness change.
        d_f2 = _f2_raising_direction(self.model, self.cp_base)
        d_lar = _larynx_direction(self.model, self.cp_base)
        W = torch.zeros(self.model.n_dof, Z_RES_DIM)
        W[:, : len(self.allowed)] = torch.stack([TENSION_SCALE * d_f2, d_lar],
                                                dim=1)
        self.register_buffer("W_head", W)

        self._freeze = freeze

    # -- causal pathway ------------------------------------------------------
    def populate(self, controls):
        """controls (B,6) -> Z_resonance (B,8) with forbidden causes frozen."""
        c = torch.as_tensor(controls, dtype=self.W_cause.dtype)
        return c @ self.W_cause.T

    def forward(self, z):
        """Z_resonance (B,8) -> control-point deltas (B,70)."""
        z = torch.as_tensor(z, dtype=self.W_head.dtype)
        return z @ self.W_head.T

    def control_points(self, controls):
        """(B,6) -> (B,70) absolute B-spline control points."""
        return self.cp_base + self.forward(self.populate(controls))

    def control_points_from_z(self, z):
        return self.cp_base + self.forward(z)

    # -- Jacobian leak (L_causal-style) --------------------------------------
    def jacobian_leak(self):
        """Analytic L = mean || (1 - A_bio) (.) dcp/dc ||^2 over the whole
        matrix (diagonal excluded per the M5 L_causal convention)."""
        J = (self.W_head @ self.W_cause).T                 # (6, 70) dcp/dc
        A_bio_tract = torch.zeros(N_CAUSES)
        A_bio_tract[self.allowed] = 1.0                     # allowed controls
        mask = (1.0 - A_bio_tract)[:, None]                 # penalize forbidden rows
        leak = (mask * J.pow(2)).mean()
        return float(leak), J.detach()