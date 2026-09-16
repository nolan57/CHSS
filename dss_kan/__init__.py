"""dss_kan: V4.2-A1 KAN bio-inversion operator (self-contained).

Self-contained DSS operator: third-party KAN packages are non-authoritative
references only. G1 is the first production-relevant geometry gate; G2 remains
unmeasurable until REAL anatomical geometry is available.
"""
from .bspline import SplineBasis, SplineKANLayer, bspline_basis, extended_grid
from .model import (DSSKAN, DSSKANResp, GatedRespiration, GeometryAdapter,
                    N_CSA, N_SEG, IN_OCT)
from .targets_a2 import (frac_deriv_gl, make_proxy_corpus,
                         seq_oracle_ceiling, PARAM_NAMES)

__all__ = [
    "SplineBasis", "SplineKANLayer", "bspline_basis", "extended_grid",
    "DSSKAN", "DSSKANResp", "GatedRespiration", "GeometryAdapter", "N_CSA",
    "N_SEG", "IN_OCT",
    "frac_deriv_gl", "make_proxy_corpus", "seq_oracle_ceiling", "PARAM_NAMES",
]