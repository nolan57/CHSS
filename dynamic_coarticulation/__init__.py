# -*- coding: utf-8 -*-
"""dynamic_coarticulation — EP-09 TransitionModel v2 (offline planning)."""
from .transition_model import (
    TransitionInput, TransitionModel, TransitionModelV1,
    TransitionTrajectory, smoothstep, trajectory_metrics,
)

__all__ = [
    "TransitionModel", "TransitionModelV1", "TransitionInput",
    "TransitionTrajectory", "smoothstep", "trajectory_metrics",
]
