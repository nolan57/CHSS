# -*- coding: utf-8 -*-
"""identity_factory — DSS Extreme-Precision EP-01 v1 (OFFLINE only).

Never imported by Runtime for identity construction. See
docs/design/DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md
"""
from .aggregation import aggregate_formants, qg_roles
from .adoption import IF_GATES, REVERSE_WRITE_FORBIDDEN, adoption_allowed, authority_split
from .factory import IdentityFactory, IdentityPackage, default_observation
from .measurement import MeasuredAcousticIdentity, WindowMeasurement
from .observation import ObservationContext
from .provenance import ProvenanceRecord, file_shas, sha16_file, sha16_obj

__all__ = [
    "IdentityFactory", "IdentityPackage", "default_observation",
    "MeasuredAcousticIdentity", "WindowMeasurement",
    "ObservationContext", "ProvenanceRecord",
    "aggregate_formants", "qg_roles",
    "file_shas", "sha16_file", "sha16_obj",
    "IF_GATES", "REVERSE_WRITE_FORBIDDEN", "adoption_allowed", "authority_split",
]
