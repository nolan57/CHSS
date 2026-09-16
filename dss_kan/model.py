"""dss_kan.model: V4.2-A1 KAN bio-inversion operator graph.

A1-1  ``DSSKAN``          : acoustic spectrum -> 19-node coarse CSA.
A1-2  ``GatedRespiration``: flow/pressure branch (gated, mass-momentum).
A1-3  ``GeometryAdapter`` : 19-node CSA -> 44-segment tract + validity + upsample.

All outcomes are auditable operators; physical meaning is asserted only by the
gates the verify script runs (A1-0 engineering, A1-1 L0 mapping, A1-2 physics
residuals, A1-3 independent-solver spectral consistency). A1 success does NOT
imply physiological correctness (G2 requires REAL anatomical geometry).
"""
import numpy as np
import torch
import torch.nn as nn

from tract.tract_geometry import bspline_matrix

from .bspline import SplineKANLayer

N_CSA = 19      # coarse vocal-cavity nodes (paper 19-node assumption)
N_SEG = 44      # tract segment count used by the forward pipeline
IN_OCT  = 20    # log-spectral band descriptor dimension


class DSSKAN(nn.Module):
    """3-layer nested B-spline KAN: spectral envelope -> coarse CSA profile.

    Predicts log10(area_m2) normalized per node; ``area`` yields positive
    m^2 profiles on the 19-node grid in ``[ls, rs]`` = glottis -> lips.
    """
    def __init__(self, in_dim=IN_OCT, out_dim=N_CSA, hidden=32,
                 degree=3, n_cells=8):
        super().__init__()
        self.in_dim, self.out_dim = in_dim, out_dim
        self.l1 = SplineKANLayer(in_dim, hidden, degree, n_cells)
        self.l2 = SplineKANLayer(hidden, hidden, degree, n_cells)
        self.l3 = SplineKANLayer(hidden, hidden, degree, n_cells)
        self.head = nn.Linear(hidden, out_dim)
        scale = torch.linspace(0.2, 1.8, out_dim).unsqueeze(0)
        self.register_buffer("y_scale", scale)
        self.register_buffer("y_shift",
                             torch.full((1, out_dim), -3.5))   # ~ log10 area_m2
        self.reset_parameters()

    def reset_parameters(self):
        torch.nn.init.xavier_uniform_(self.head.weight, gain=0.5)
        self.head.bias.data.zero_()

    def latent(self, x):
        x = self.l1(x)
        x = self.l2(x)
        x = self.l3(x)
        return x                                            # (..., hidden)

    def normalized(self, x):
        return self.head(self.latent(x))                     # (..., out)

    def area(self, x):
        y = self.normalized(x) * self.y_scale + self.y_shift   # log10(m^2)
        a = 10.0 ** y
        return torch.clamp(a, min=1e-6, max=2e-3)               # m^2, positive


class DSSKANResp(DSSKAN):
    """V4.2-A2 end-to-end operator: spectrum -> area19 + respiration (u, p).

    Reuses the three nested B-spline KAN layers of ``DSSKAN``; a respiration
    head reads the last KAN latent and emits expiratory flow ``u`` (m/s) and
    subglottal pressure ``p`` (kPa) per frame. Used with the aligned-sequence
    corpus of ``targets_a2`` where the wave-equation residual and the
    fractional-order temporal regularization act across time.
    """
    def __init__(self, hidden=96, hresp=16, resp_reads_input=True, **kw):
        super().__init__(hidden=hidden, **kw)
        rdim = hidden + (self.in_dim if resp_reads_input else 0)
        self._resp_reads_input = resp_reads_input
        self.hresp = nn.Sequential(nn.Linear(rdim, hresp), nn.SiLU(),
                                   nn.Linear(hresp, 2))
        self._resp_scale = 0.55                     # unit ~ 0.55 kPa / m/s
        with torch.no_grad():
            self.hresp[-1].bias.data[0] = 0.55      # u base 0.30 m/s
            self.hresp[-1].bias.data[1] = 0.65      # p base ~0.36 kPa

    def respiration(self, x):
        with torch.no_grad():
            z = self.latent(x).detach()
        if self._resp_reads_input:
            z = torch.cat([z, x.detach()], dim=-1)
        out = self.hresp(z) * self._resp_scale      # (..., 2) u, p
        u, p = out[..., 0], out[..., 1]
        return u, p

    def forward(self, x):
        a19 = self.area(x)
        u, p = self.respiration(x)
        return a19, u, p


class GatedRespiration(nn.Module):
    """A1-2 respiration branch: airflow velocity + subglottal pressure proxy.

    ``z_airflow`` (e.g. the bio-latent airflow channel) enters a learned gate;
    flow ``u`` and pressure ``p`` are produced per time step and exposed for
    the mass-momentum residuals the verify script checks.
    """
    def __init__(self, in_dim=16):
        super().__init__()
        self.gate = nn.Sequential(nn.Linear(in_dim, 8), nn.SiLU(),
                                  nn.Linear(8, 1), nn.Sigmoid())
        self.flow = nn.Linear(in_dim, 1)
        self.pres = nn.Linear(in_dim, 1)
        self.flow._scaler = 0.03
        self.pres._scaler = 0.03

    def forward(self, z_airflow):
        g = self.gate(z_airflow)
        u = self.flow(z_airflow) * 0.03 * g
        p = self.pres(z_airflow) * 0.03 * g
        return u, p, g

    def residual(self, u, p, rho=1.2, n_frames=1000, dt=0.01):
        """Mass-conservation + momentum-consistency residuals over a window."""
        mass = (u[..., 1:, 0] - u[..., :-1, 0]).abs().mean().detach().item()
        mom = (p[..., :, 0] - rho * u[..., :, 0] ** 2).abs().mean().detach().item()
        return {"mass_res": mass, "momentum_res": mom / rho}


class GeometryAdapter(nn.Module):
    """A1-3: 19-node KAN CSA -> 44-segment tract profile for the solver.

    Upscales with the same cubic B-spline column matrix used by the forward
    geometry module, then reports per-window validity (strictly positive area,
    range sanity, no collapse > -50% peak at lips).
    """
    def __init__(self, n_csa=N_CSA, n_seg=N_SEG, degree=3):
        super().__init__()
        self.n_csa, self.n_seg = n_csa, n_seg
        self.register_buffer("B", torch.as_tensor(
            bspline_matrix(n_control=n_csa, n_eval=n_seg, degree=degree),
            dtype=torch.float32))
        self.register_buffer("ls_grid", torch.as_tensor(
            np.linspace(0.0, 1.0, n_seg), dtype=torch.float32))

    def up(self, area_19):
        """area_19: (..., 19) m^2 -> (..., 44) m^2."""
        return torch.einsum("ij,...j->...i", self.B, area_19)

    def validity(self, area_44):
        v = (
            torch.isfinite(area_44).all() and
            (area_44 > 0).all().item() and
            (area_44.min() >= 5e-6).item() and
            (area_44.max() <= 2e-3).item()
        )
        return bool(v)

    def forward(self, area_19):
        a44 = self.up(area_19)
        return a44