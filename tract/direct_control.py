"""V4.0-B2: Direct 6D control -> tract control-point mapping (single-owner axes).

Each control axis OWNS exactly one physical tract effect, consistent with the
A_GROUP adjacency (bio_latent/bio_vae.py) lifted to the tract interface:

    Z_GROUPS        glottal  airflow  resonance  expression
    f0       (boundary)     .  .   .       .            .      -> tract LENGTH scaling
    tension                  .  .   resonance .          .      -> articulation (F2 up)
    airflow                  .  airflow  .       .       .      -> FORBIDDEN (zero column)
    larynx                   .  glottal  resonance .     .      -> height (pharyngeal + damp)
    omega                    .  .   .       .       expression -> DAMPING (resonance-adjacent loss)
    attack                   .  airflow  .       expression      -> FORBIDDEN (zero column)

Observables used by the gate (each monotone in its owner axis, all others frozen
at mid-float):
    f0      -> fd F1 (formant scale): length-warp proxy lowers all F when the
               tract is lengthened, so +f0 (pitch up) is auto-signed to RAISE F1.
    tension -> fd F2 (reuse V4.0-B1 analytic tongue-fronting direction).
    larynx  -> fd spectral centroid (reuse V4.0-B1 pharyngeal + damping).
    omega   -> RENDERED long-term spectral centroid (time-domain: the fd solver
               is damping-blind, so this axis is measured through the waveguide).
    airflow/attack -> zero columns; geometry bit-identical to cp_base.

Implements the V4.0-B2 gate: "each axis monotonic observable partial corr
>= 0.7 on sweeps". Frozen (non-learnable) like the B1 head.
"""
import os

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")

import numpy as np
import torch
import torch.nn as nn

from tract.resonance_control import (N_CAUSES, CONTROL_KEYS, TENSION_SCALE,
                                     _area_to_dof_delta,
                                     _f2_raising_direction,
                                     _larynx_direction, tract_formants,
                                     spectral_centroid, fit_control_points)
from tract.tract_geometry import BSplineTractModel

DAMP_HI = 2.0                       # A6 stability ceiling for the damping curve
OMEGA_DAMP_SCALE = 0.9              # keep softplus(cp_damp + 0.5) <= DAMP_HI
LEN_SCALE = 0.005                   # per-Hz formant scaling (f0 is in Hz: a
                                    # 200 Hz pitch step moves F1 by ~+15 Hz)


def _length_warp_direction(model, cp_base, kappa=1.10):
    """Tract-length-scaling proxy direction in DOF space (f0 axis).

    Re-sampled area profile drawn over a (1+kappa-1) longer tube, linearized
    through the B-spline diameter head. Auto-signed so that a POSITIVE control
    raises F1 (pitch-up ~ shortened tract), monotone over the cp pal tube.

    Returns a (70,) unit-of-travel delta (area-scale, damping block zero).
    """
    areas0, _ = model(cp_base[None])
    a0 = areas0[0].detach().numpy()                 # (44,) m^2
    u = np.linspace(0.0, 1.0, areas0.shape[1])
    pos = np.clip(u * kappa, 0.0, 1.0)
    aw = np.interp(pos, u, a0)
    darea = torch.from_numpy(aw - a0).float()
    d = _area_to_dof_delta(model, cp_base, darea)
    f1b = tract_formants(model, cp_base, n=2)[0][0]
    f1p = tract_formants(model, cp_base + 0.05 * d, n=2)[0][0]
    if not (f1p > f1b):
        d = -d
    if not np.isfinite(tract_formants(model, cp_base + 0.05 * d, n=2)[0][0]):
        raise RuntimeError("length-warp direction invalidated by fd solver")
    return d


def _damping_direction(model):
    d = torch.zeros(model.n_dof)
    d[model.n_oral + model.n_sub:] = torch.linspace(0.0, OMEGA_DAMP_SCALE,
                                                    model.n_damp)
    return d


class DirectControlMap(nn.Module):
    """Direct, frozen, single-owner 6D -> tract control-point map.

    control_points(c) = cp_base + W @ c  with W a (70, 6) column stack:
    [len-warp, F2-raise, ZERO, larynx, damping, ZERO].
    """

    def __init__(self, vowel="a", seed=0):
        super().__init__()
        self.model = BSplineTractModel()
        self.cp_base = fit_control_points(vowel, seed=seed)

        d_f2 = _f2_raising_direction(self.model, self.cp_base)
        d_lar = _larynx_direction(self.model, self.cp_base)
        d_len = _length_warp_direction(self.model, self.cp_base)
        d_dmp = _damping_direction(self.model)

        W = torch.zeros(self.model.n_dof, N_CAUSES)
        W[:, 0] = LEN_SCALE * d_len            # f0 -> length scaling
        W[:, 1] = TENSION_SCALE * d_f2         # tension -> F2
        W[:, 3] = d_lar                        # larynx -> height/brightness
        W[:, 4] = d_dmp                        # omega -> damping
        # airflow (2) / attack (5) columns stay zero (A_GROUP forbidden)
        self.register_buffer("W", W)

    def control_points(self, controls):
        c = controls if controls.ndim == 2 else controls[None]
        return self.cp_base + c @ self.W.T       # (B, 70)

    def forward(self, controls):
        cp = self.control_points(controls)
        return self.model(cp)                    # (areas, damping)

    def jacobian(self):
        return self.W.clone()                    # dcp/dc, analytic


def rendered_centroid(model, wg, cp, source, rate=1600, f_lo=200.0,
                      f_hi=3800.0):
    """Long-term spectral centroid of a waveguide render (time-domain)."""
    areas, damping = model(cp[None])
    with torch.no_grad():
        p = wg(areas, source, damping=damping)
    p16 = torch.nn.functional.interpolate(p[:, None, :], size=rate * 8,
                                          mode="linear",
                                          align_corners=False)[0, 0]
    spec = torch.stft(p16[None], n_fft=2048, hop_length=256,
                      return_complex=True,
                      window=torch.hann_window(2048))
    mag = spec[0].abs().mean(dim=1)
    freqs = torch.fft.rfftfreq(2048, 1.0 / rate)
    m = (freqs > f_lo) & (freqs < f_hi)
    w = mag[m].float() ** 2
    return float((freqs[m] * w).sum() / w.sum())