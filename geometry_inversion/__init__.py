# -*- coding: utf-8 -*-
"""geometry_inversion — DSS EP-04 GeometryInversionEngine (offline).

Output is always GeometryCandidateSet. Never a single-best Geometry.
Identity authority remains measured F1/F2/F3 (geo-lib); geometry is carrier.
"""
from .candidates import GeometryCandidate, GeometryCandidateSet, coarse_a19, make_candidate
from .constraints import constraint_vector, all_hard_ok
from .engine import GeometryInversionEngine
from .pareto import pareto_front
from .targets import InversionTarget
from .validation import validate_set

__all__ = [
    "GeometryInversionEngine", "InversionTarget",
    "GeometryCandidate", "GeometryCandidateSet", "make_candidate", "coarse_a19",
    "constraint_vector", "all_hard_ok", "pareto_front", "validate_set",
]
