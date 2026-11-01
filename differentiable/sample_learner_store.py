# -*- coding: utf-8 -*-
"""differentiable/sample_learner_store.py — WP7 (Sample Learner Ruling
2026-11-01): the per-instance config store + same-phoneme variance
recorder. Per-instance parameters are KNOWLEDGE ASSETS (Ruling section
0): every fitted instance is recorded and clustered into a
"phoneme -> physical-parameter distribution" store, never discarded.

Schema (version 1):
{
  "schema": "dss-sample-learner-store/1",
  "initial_rd": 1.1,                       # G0 R2 unification
  "instances": [
    {"instance_id": "w6_pà", "phoneme_key": "nucleus:a",
     "theta": {"rd": .., "airflow": .., "aspiration": ..},
     "confidence": .., "flags": ["nasal_coda"], "legality": "pass",
     "observables": {"h21_env_db": ..}, "timestamp": ..}
  ],
  "per_phoneme_variance": {"nucleus:a": {"rd": {mean,std,min,max,n}}}
}
"""
import json
import statistics
from pathlib import Path

SCHEMA = "dss-sample-learner-store/1"


class SampleLearnerStore:
    def __init__(self, path: str = "yueding_012_render/"
                                   "sample_learner_store.json",
                 initial_rd: float = 1.1):
        self.path = Path(path)
        self.data = {"schema": SCHEMA, "initial_rd": initial_rd,
                     "instances": [], "per_phoneme_variance": {}}
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))

    def record(self, instance_id: str, phoneme_key: str, theta: dict,
               confidence: float, flags: list, legality: str,
               observables: dict, timestamp: str) -> None:
        self.data["instances"].append({
            "instance_id": instance_id, "phoneme_key": phoneme_key,
            "theta": theta, "confidence": confidence, "flags": flags,
            "legality": legality, "observables": observables,
            "timestamp": timestamp})

    def recompute_variance(self) -> None:
        """Same-phoneme variance recorder (N2/N3): per phoneme_key, the
        distribution of each theta component across instances."""
        by_ph = {}
        for inst in self.data["instances"]:
            by_ph.setdefault(inst["phoneme_key"], []).append(inst["theta"])
        var = {}
        for key, thetas in by_ph.items():
            if len(thetas) < 2:
                continue
            entry = {}
            for comp in thetas[0]:
                vals = [float(t[comp]) for t in thetas if comp in t]
                if len(vals) >= 2:
                    entry[comp] = {"mean": round(statistics.mean(vals), 4),
                                   "std": round(statistics.pstdev(vals), 4),
                                   "min": round(min(vals), 4),
                                   "max": round(max(vals), 4), "n": len(vals)}
            var[key] = entry
        self.data["per_phoneme_variance"] = var

    def save(self) -> None:
        self.recompute_variance()
        self.path.write_text(json.dumps(self.data, ensure_ascii=False,
                                        indent=1), encoding="utf-8")
