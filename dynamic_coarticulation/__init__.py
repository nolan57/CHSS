# -*- coding: utf-8 -*-
"""dynamic_coarticulation — EP-09 TransitionModel v1 (offline planning)."""
from .transition_model import (
    TransitionInput, TransitionModelV1, TransitionTrajectory,
    smoothstep, trajectory_metrics,
)

__all__ = [
    "TransitionModelV1", "TransitionInput", "TransitionTrajectory",
    "smoothstep", "trajectory_metrics",
]
