# -*- coding: utf-8 -*-
"""GeometryCandidate / GeometryCandidateSet — EP-04-2 (no single-best)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np

from .constraints import all_hard_ok, constraint_vector


def coarse_a19(a44: np.ndarray) -> np.ndarray:
    """44 → 19 packaging projection (interpolation; not D6 redefinition)."""
    x44 = np.linspace(0.0, 1.0, a44.size)
    x19 = np.linspace(0.0, 1.0, 19)
    return np.interp(x19, x44, a44)


@dataclass
class GeometryCandidate:
    phoneme_id: str
    a44: List[float]
    a19: List[float]
    objective_vector: Dict[str, float]
    constraint_status: Dict[str, Any]
    q_g: float
    solver_status: Dict[str, Any]
    provenance: Dict[str, Any]
    candidate_id: str = ""

    def to_dict(self) -> dict:
        return {
            "candidate_id": self.candidate_id,
            "phoneme_id": self.phoneme_id,
            "a44": self.a44,
            "a19": self.a19,
            "objective_vector": self.objective_vector,
            "constraint_status": self.constraint_status,
            "q_g": self.q_g,
            "solver_status": self.solver_status,
            "provenance": self.provenance,
        }


@dataclass
class GeometryCandidateSet:
    """EP-04-2: SET not single Geometry."""
    phoneme_id: str
    target: Dict[str, Any]
    candidates: List[GeometryCandidate] = field(default_factory=list)
    pareto_ids: List[str] = field(default_factory=list)
    rejected: List[Dict[str, Any]] = field(default_factory=list)
    engine: str = "GeometryInversionEngine v1"
    objective_layers: Dict[str, bool] = field(default_factory=lambda: {
        "layer1_F1F2F3": True, "layer2_BWQ": False,
        "layer3_Hf": False, "layer4_dynamic": False,
    })

    def n(self) -> int:
        return len(self.candidates)

    def to_dict(self) -> dict:
        return {
            "phoneme_id": self.phoneme_id,
            "target": self.target,
            "engine": self.engine,
            "objective_layers": self.objective_layers,
            "n_candidates": self.n(),
            "candidates": [c.to_dict() for c in self.candidates],
            "pareto_ids": list(self.pareto_ids),
            "rejected": list(self.rejected),
            "policy": {
                "single_best_forbidden": True,
                "identity_source": "target formants (geo-lib); geometry does not redefine identity",
                "bw_q": "EP-03 diagnostic only — not in objective",
            },
        }


def make_candidate(phoneme_id: str, a44: np.ndarray, f_tgt: Sequence[float],
                   rel_err: float, obj: float, solver: Mapping[str, Any],
                   q_g: float = 1.0, seed: int = 0) -> GeometryCandidate:
    cv = constraint_vector(a44)
    fk_err = {
        "rel_err_F1F2F3": float(rel_err),
        "obj_total": float(obj),
    }
    return GeometryCandidate(
        phoneme_id=phoneme_id,
        a44=[float(x) for x in a44],
        a19=[float(x) for x in coarse_a19(a44)],
        objective_vector=fk_err,
        constraint_status=cv,
        q_g=float(q_g),
        solver_status=dict(solver),
        provenance={
            "seed": int(seed),
            "target_f1_f2_f3": list(f_tgt),
            "family": "10-D articulator (go,ph,k,tp,tw,td,bp,bw,bd,la)",
            "forward": "validated lossy Webster chain (chain_transfer_np)",
            "a19_projection": "19-point interpolation of a44 (packaging; D6 unchanged)",
        },
        candidate_id=f"{phoneme_id}_cand_{seed:03d}",
    )
