"""dss_kan.bspline: self-contained B-spline KAN primitives.

V4.2-A1 (KAN bio-inversion operator). Implementation is our own, aligned to
the KAN functional form (spline basis + residual base), written so every
behaviour is auditable: grid layout, knot extension, partition of unity,
boundary handling and gradients.

Scope policy (execution WBS, R2 evidence ladder):
  - this module is a *mathematical operator*, not a physics model;
  - third-party KAN packages (pykan / efficient_kan) are NON-authoritative
    references only and never enter the production dependency graph;
  - ``backend="reference"`` is the default; an optimized backend may later
    replace the inner kernel after an equivalence gate (max_abs_error < eps,
    gradient cosine >= 0.999), keeping this operator contract unchanged.
"""
import math

import torch
import torch.nn as nn


def extended_grid(x_lo, x_hi, n_cells, degree):
    """Clamped knot vector: end multiplicity degree+1, distinct breakpoints.

    Total length ``n_cells + 2*degree + 1`` -> ``n_cells + degree`` basis
    functions (partition of unity on ``[x_lo, x_hi]``)."""
    t = torch.linspace(x_lo, x_hi, n_cells + 1)
    lo = t[0].repeat(degree + 1)
    hi = t[-1].repeat(degree + 1)
    return torch.cat([lo, t[1:-1], hi])


def bspline_basis(x, knots, degree):
    """Evaluate the B-spline basis functions of ``degree`` on ``knots``.

    ``x`` is clamped into ``[knots[0], knots[-1]]`` (extrapolation == constant).
    Cox-de Boor half-open evaluation; the exact right endpoint ``x == hi`` is
    treated explicitly as the clamped B-spline convention (last basis = 1, all
    others = 0) so the partition of unity holds at the endpoint without any
    input perturbation. Returns ``(*x.shape, nbasis)``,
    ``nbasis = len(knots) - degree - 1``.
    """
    lo = knots[0].item()
    hi = knots[-1].item()
    xc = x.unsqueeze(-1).clamp(min=lo, max=hi)
    b = ((knots[:-1].view(1, -1) <= xc) & (xc < knots[1:].view(1, -1))).float()
    # b: (..., T-1)
    for p in range(1, degree + 1):
        n = knots.numel() - p - 1
        d1 = knots[p:-1] - knots[:-p - 1]
        d2 = knots[p + 1:] - knots[1:-p]
        s1 = torch.where(d1 == 0, torch.ones_like(d1), d1)
        s2 = torch.where(d2 == 0, torch.ones_like(d2), d2)
        w1 = (xc - knots[:-p - 1].view(1, -1)) / s1.view(1, -1)
        w2 = (knots[p + 1:].view(1, -1) - xc) / s2.view(1, -1)
        w1 = torch.where(d1.view(1, -1) == 0, torch.zeros_like(w1), w1)
        w2 = torch.where(d2.view(1, -1) == 0, torch.zeros_like(w2), w2)
        left = w1 * b[..., :n]
        right = w2 * b[..., 1:n + 1]
        b = left + right
    # explicit right-endpoint override (clamped convention, no input shift)
    end = torch.zeros_like(b)
    end[..., -1] = 1.0
    b = torch.where((xc.squeeze(-1) >= hi).unsqueeze(-1), end, b)
    return b


class SplineBasis(nn.Module):
    """Learnable per-input-node B-spline basis (the KAN primitive).

    Parameters
    ----------
    in_dim : int
        number of input nodes (each gets its own basis family, shared grid).
    out_dim : int
        number of output nodes.
    degree : int
        spline degree (>= 1). degree=3 -> C^2 continuity across knots.
    n_cells : int
        grid cells in [x_lo, x_hi].
    x_lo, x_hi : float
        clamp range. The basis layer maps any real input into this range
        (documented boundary handling; extrapolation is clamped == constant).

    ``weight`` has shape ``(in_dim, out_dim, n_cells + degree)``; one
    coefficient per output node and basis. The residual base terms ``wbase`` /
    ``bias`` keep the identity achievable (KAN form).
    """
    def __init__(self, in_dim, out_dim, degree=3, n_cells=8,
                 x_lo=-2.0, x_hi=2.0):
        super().__init__()
        if degree < 1:
            raise ValueError("degree must be >= 1")
        if n_cells < 2:
            raise ValueError("n_cells must be >= 2")
        self.in_dim, self.out_dim = in_dim, out_dim
        self.degree, self.n_cells = degree, n_cells
        self.x_lo, self.x_hi = float(x_lo), float(x_hi)
        self.nbasis = n_cells + degree
        knots = extended_grid(self.x_lo, self.x_hi, n_cells, degree)
        self.register_buffer("knots", knots)
        self.weight = nn.Parameter(
            torch.randn(in_dim, out_dim, self.nbasis) * 0.05)
        self.wbase = nn.Parameter(torch.ones(in_dim, out_dim) * 0.05)
        self.bias = nn.Parameter(torch.zeros(out_dim))

    @property
    def coef(self):
        return self.weight

    def symbolic_map(self, x):
        """Audit helper: raw per-output weighted-combination value map.

        Uses the ACTUAL coefficient ``weight`` (identical to forward), so a
        symbolic audit never diverges from the trained operator."""
        b = bspline_basis(x, self.knots, self.degree)
        return torch.einsum("...ib,iob->...o", b, self.weight)

    def forward(self, x):
        b = bspline_basis(x, self.knots, self.degree)
        out = torch.einsum("...ib,iob->...o", b, self.weight)
        out = out + torch.einsum("...i,io->...o", x, self.wbase) + self.bias
        return out


class SplineKANLayer(nn.Module):
    """In->out spline-KAN layer (SiLU input, spline + residual base).

    Same split as the paper's ``phi``: a learnable spline per input node and a
    small linear residual so identity is representable.
    """
    def __init__(self, in_dim, out_dim, degree=3, n_cells=8,
                 x_lo=-2.0, x_hi=2.0):
        super().__init__()
        self.act = nn.SiLU()
        self.spline = SplineBasis(in_dim, out_dim, degree, n_cells, x_lo, x_hi)

    def forward(self, x):
        return self.spline(self.act(x))

    def symbolic_str(self, x):
        return self.spline.symbolic_map(x)