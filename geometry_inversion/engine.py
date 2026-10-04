# -*- coding: utf-8 -*-
"""GeometryInversionEngine — EP-04-1 entry point.

GeometryInversionEngine.solve(target) -> GeometryCandidateSet

Offline. Never called from Runtime. Output is a SET (EP-04-2).
Objective layer 1 only (F1/F2/F3) per EP-03 BW/Q finding.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from .candidates import GeometryCandidate, GeometryCandidateSet, make_candidate
from .constraints import all_hard_ok
from .pareto import pareto_front
from .solver import invert_multi
from .targets import InversionTarget


class GeometryInversionEngine:
    def __init__(self, n_start: int = 8, seed: int = 20261004,
                 max_rel_err: float = 0.25):
        self.n_start = n_start
        self.seed = seed
        self.max_rel_err = max_rel_err

    def solve(self, target: InversionTarget) -> GeometryCandidateSet:
        f_tgt = target.formants()
        sols = invert_multi(f_tgt, n_start=self.n_start,
                            seed=self.seed + sum(ord(c) for c in target.phoneme_id))
        cands: List[GeometryCandidate] = []
        rejected: List[Dict[str, Any]] = []
        for s in sols:
            if s["a44"] is None or not np.isfinite(s["rel_err"]):
                rejected.append({"x0": s.get("x0_index"), "reason": "no solution"})
                continue
            if s["rel_err"] > self.max_rel_err:
                rejected.append({
                    "x0": s.get("x0_index"), "rel_err": s["rel_err"],
                    "reason": f"rel_err > {self.max_rel_err}",
                })
                continue
            cand = make_candidate(
                target.phoneme_id, s["a44"], f_tgt,
                rel_err=s["rel_err"], obj=s["obj"],
                solver={"method": s.get("solver"), "x0_index": s.get("x0_index"),
                        "nit": s.get("nit")},
                q_g=target.q_g,
                seed=s.get("x0_index", 0),
            )
            if not all_hard_ok(cand.constraint_status):
                rejected.append({
                    "candidate_id": cand.candidate_id,
                    "reason": "hard constraint fail",
                })
                continue
            cands.append(cand)

        # keep distinct candidates (round a44 to 1e-8)
        uniq: Dict[str, GeometryCandidate] = {}
        for c in cands:
            key = ",".join(f"{x:.8e}" for x in c.a44)
            uniq[key] = c
        cands = list(uniq.values())
        # always retain at least one if any finite solution existed
        cset = GeometryCandidateSet(
            phoneme_id=target.phoneme_id,
            target=target.to_dict(),
            candidates=cands,
            rejected=rejected,
        )
        cset.pareto_ids = pareto_front(cands) if cands else []
        return cset
