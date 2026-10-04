# -*- coding: utf-8 -*-
"""PhonemeIdentitySet — EP-02 schema + deterministic K=1/2/3 candidates.

IdentitySet expands evidence representation; it does NOT replace canonical
authority (geo-lib formants_meas). PCF-2 is CANDIDATE only.

Binding EP-02 constraint: only K=1,2,3 deterministic candidate comparison.
Do not invent cluster structure to prove the set is valuable.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from .measurement import WindowMeasurement
from .provenance import sha16_obj


# ---------------------------------------------------------------------------
# d_id metric interface (weights NOT frozen to production in EP-02)
# ---------------------------------------------------------------------------
D_ID_WEIGHTS = {"w_p": 0.7, "w_s": 0.3, "status": "INTERFACE_ONLY_not_production"}


def position_distance(f_a: Sequence[float], f_b: Sequence[float],
                      scales: Sequence[float]) -> float:
    a = np.asarray(f_a, dtype=np.float64)
    b = np.asarray(f_b, dtype=np.float64)
    s = np.asarray(scales, dtype=np.float64)
    return float(np.mean(np.abs(a - b) / s))


def spacing_distance(f_a: Sequence[float], f_b: Sequence[float],
                     scales: Sequence[float]) -> float:
    a = np.asarray(f_a, dtype=np.float64)
    b = np.asarray(f_b, dtype=np.float64)
    s = np.asarray(scales, dtype=np.float64)
    sp_a = np.array([a[1] / max(a[0], 1.0), a[2] / max(a[1], 1.0)])
    sp_b = np.array([b[1] / max(b[0], 1.0), b[2] / max(b[1], 1.0)])
    return float(np.mean(np.abs(sp_a - sp_b) / s[:2]))


def d_id(f_a: Sequence[float], f_b: Sequence[float],
         scales: Sequence[float] = (200.0, 300.0, 400.0),
         weights: Optional[Mapping[str, float]] = None) -> float:
    """Continuous identity distance (interface). AM-1: no artificial separation."""
    w = dict(D_ID_WEIGHTS)
    if weights:
        w.update(weights)
    return (float(w["w_p"]) * position_distance(f_a, f_b, scales)
            + float(w["w_s"]) * spacing_distance(f_a, f_b, scales))


# ---------------------------------------------------------------------------
# Deterministic clustering (K = 1, 2, 3 only)
# ---------------------------------------------------------------------------
def _kmeans_fixed(X: np.ndarray, k: int, max_iter: int = 50) -> Tuple[np.ndarray, np.ndarray]:
    """Deterministic k-means: init = k quantiles along F1 axis; no RNG."""
    n = X.shape[0]
    if k <= 1 or n <= k:
        return np.zeros(n, dtype=np.int64), X.mean(axis=0, keepdims=True)
    order = np.argsort(X[:, 0], kind="mergesort")
    qs = [int(round(q * (n - 1))) for q in np.linspace(0.0, 1.0, k)]
    centers = X[order[qs]].copy()
    labels = np.zeros(n, dtype=np.int64)
    for _ in range(max_iter):
        # assign
        d2 = ((X[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        new_labels = np.argmin(d2, axis=1).astype(np.int64)
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
        for j in range(k):
            m = labels == j
            if np.any(m):
                centers[j] = X[m].mean(axis=0)
    return labels, centers


def cluster_candidates(F: np.ndarray, max_k: int = 3) -> Dict[int, Dict[str, Any]]:
    """Compare K=1..max_k. K=1 is a valid outcome."""
    F = np.asarray(F, dtype=np.float64)
    out: Dict[int, Dict[str, Any]] = {}
    for k in range(1, max_k + 1):
        labels, centers = _kmeans_fixed(F, k)
        # within / between
        within = []
        for j in range(k):
            m = labels == j
            if np.any(m):
                within.append(float(np.mean(np.linalg.norm(F[m] - centers[j], axis=1))))
        within_mean = float(np.mean(within)) if within else 0.0
        if k > 1:
            between = float(np.mean([
                np.linalg.norm(centers[i] - centers[j])
                for i in range(k) for j in range(i + 1, k)
            ]))
        else:
            between = 0.0
        # silhouette-like stability proxy: assignment hash
        assignment_sha = sha16_obj(labels.tolist())
        out[k] = {
            "K": k,
            "labels": labels.tolist(),
            "centers": centers.tolist(),
            "within_mean": within_mean,
            "between_mean": between,
            "assignment_sha16": assignment_sha,
            "cluster_sizes": [int(np.sum(labels == j)) for j in range(k)],
        }
    return out


def choose_k(cands: Mapping[int, Mapping[str, Any]]) -> Dict[str, Any]:
    """EP-02 binding: treat multi-cluster as *experiment result*, not default.

    IdentitySet v1 supported layer is K=1 unless multi-cluster evidence is
    strong on ALL of:
      (a) within-mean reduction ≥ 35% vs K=1,
      (b) between-mean ≥ 2× residual within-mean (clear separation),
      (c) every cluster has ≥ 5% of N (no tiny artificial islands),
      (d) K=2 and K=3 both show the same story (not a one-K accident).
    Otherwise keep K=1 and record K=2/3 as diagnostic comparison only.
    IS-G05: never force 100% separation or manufacture clusters.
    """
    k1 = float(cands[1]["within_mean"])
    n_total = sum(int(cands[1].get("cluster_sizes", [0])[0]) for _ in (0,))
    # recover N from largest K sizes if present
    for k in (3, 2, 1):
        if k in cands and cands[k].get("cluster_sizes"):
            n_total = int(sum(cands[k]["cluster_sizes"]))
            break

    def _ok_multi(k: int) -> bool:
        if k not in cands or k1 <= 0:
            return False
        w = float(cands[k]["within_mean"])
        b = float(cands[k]["between_mean"])
        sizes = cands[k].get("cluster_sizes") or []
        min_frac = (min(sizes) / n_total) if n_total and sizes else 0.0
        return (w <= 0.65 * k1) and (b >= 2.0 * max(w, 1e-9)) and (min_frac >= 0.05)

    e2, e3 = _ok_multi(2), _ok_multi(3)
    if e2 and e3:
        best = 2
        reason = ("multi-cluster evidenced on K=2 and K=3 "
                  "(≥35% within reduction, between≥2×within, no tiny islands); "
                  "retain smallest supported K=2")
        evidence = "STRONG"
    elif e2 or e3:
        best = 1
        reason = ("only one of K=2/K=3 clears the material bar — treat as "
                  "diagnostic, keep supported K=1 (do not manufacture clusters)")
        evidence = "PARTIAL_DIAGNOSTIC"
    else:
        best = 1
        reason = "default supported K=1 (no strong multi-cluster evidence)"
        evidence = "NONE"

    return {
        "chosen_K": best,
        "reason": reason,
        "k1_within": k1,
        "multi_cluster_evidence": evidence,
        "K2_ok": e2,
        "K3_ok": e3,
        "policy": "K=1/2/3 deterministic comparison; K=1 valid; no forced separation",
    }


# ---------------------------------------------------------------------------
# Exemplar selection (identity witnesses, not averages)
# ---------------------------------------------------------------------------
EXEMPLAR_RULES = {
    "a": ("f1", "max"),   # high-F1 region
    "i": ("f2", "max"),   # high-F2 region
    "u": ("f1f2", "min"),  # low F1+F2
    "e": ("f2", "mid"),
    "o": ("f2", "mid"),
}


def select_exemplars(phoneme_id: str, windows: Sequence[WindowMeasurement],
                     n: int = 5) -> List[Dict[str, Any]]:
    if not windows:
        return []
    rule = EXEMPLAR_RULES.get(phoneme_id, ("f2", "mid"))
    key, mode = rule
    scored = []
    for w in windows:
        if key == "f1":
            s = w.f1
        elif key == "f2":
            s = w.f2
        else:  # f1f2
            s = w.f1 + w.f2
        scored.append((s, w))
    if mode == "max":
        scored.sort(key=lambda t: (-t[0], -t[1].q_g, t[1].window_id))
    elif mode == "min":
        scored.sort(key=lambda t: (t[0], -t[1].q_g, t[1].window_id))
    else:  # mid — nearest to median score, then high q_g
        med = float(np.median([s for s, _ in scored]))
        scored.sort(key=lambda t: (abs(t[0] - med), -t[1].q_g, t[1].window_id))
    out = []
    for i, (s, w) in enumerate(scored[:n]):
        out.append({
            "exemplar_id": f"{phoneme_id}_ex{i:03d}",
            "observation_ref": w.window_id,
            "sample_id": w.sample_id,
            "F1": w.f1, "F2": w.f2, "F3": w.f3,
            "q_g": w.q_g,
            "regime": f"f0_bin={w.f0_bin}",
            "speaker_class": f"singer_{w.singer}",
            "score_key": key,
            "score_mode": mode,
            "score": float(s),
            "provenance": {
                "n_frames": w.n_frames,
                "rel_err": w.rel_err,
                "nasal": w.nasal,
                "slot": w.slot,
                "chain": "window → IdentityFactory package → corpus",
            },
        })
    return out


# ---------------------------------------------------------------------------
# Schema object
# ---------------------------------------------------------------------------
@dataclass
class PhonemeIdentitySet:
    identity_set_id: str
    phoneme_id: str
    canonical: Dict[str, Any]
    exemplars: List[Dict[str, Any]]
    clusters: List[Dict[str, Any]]
    distribution: Dict[str, Any]
    uncertainty: Dict[str, Any]
    regime_index: Dict[str, Any]
    provenance: Dict[str, Any]
    k_comparison: Dict[str, Any] = field(default_factory=dict)
    chosen_k: int = 1
    k_choice: Dict[str, Any] = field(default_factory=dict)
    d_id_interface: Dict[str, Any] = field(default_factory=lambda: dict(D_ID_WEIGHTS))

    SCHEMA_FIELDS = (
        "canonical", "exemplars", "clusters", "distribution",
        "uncertainty", "regime_index", "provenance",
    )

    def schema_ok(self) -> bool:
        return all(hasattr(self, f) and getattr(self, f) is not None
                   for f in self.SCHEMA_FIELDS)

    def to_dict(self) -> dict:
        return {
            "identity_set_id": self.identity_set_id,
            "phoneme_id": self.phoneme_id,
            "canonical": self.canonical,
            "exemplars": self.exemplars,
            "clusters": self.clusters,
            "distribution": self.distribution,
            "uncertainty": self.uncertainty,
            "regime_index": self.regime_index,
            "provenance": self.provenance,
            "k_comparison": self.k_comparison,
            "chosen_k": self.chosen_k,
            "k_choice": self.k_choice,
            "d_id_interface": self.d_id_interface,
            "invariants": {
                "EP2-I01": "PCF-1 unmodified",
                "EP2-I02": "canonical ⊂ IdentitySet",
                "EP2-I03": "Runtime read-only",
                "EP2-I04": "Geometry does not redefine Identity",
                "EP2-I05": "regime ≠ new phoneme",
            },
        }

    def package_sha16(self) -> str:
        return sha16_obj(self.to_dict())


def distribution_stats(F: np.ndarray) -> Dict[str, Any]:
    F = np.asarray(F, dtype=np.float64)
    q = np.percentile(F, [5, 25, 50, 75, 95], axis=0)
    return {
        "N": int(F.shape[0]),
        "robust_center": q[2].tolist(),
        "dispersion_iqr": (q[3] - q[1]).tolist(),
        "quantiles_5_25_50_75_95": q.tolist(),
        "median": q[2].tolist(),
        "iqr": (q[3] - q[1]).tolist(),
    }


def uncertainty_block(windows: Sequence[WindowMeasurement],
                      dist: Mapping[str, Any]) -> Dict[str, Any]:
    qg = np.asarray([w.q_g for w in windows], dtype=np.float64) if windows else np.zeros(1)
    return {
        "measurement": {
            "iqr_F1_F2_F3": dist.get("dispersion_iqr"),
            "note": "window IQR from IdentityFactory aggregation",
        },
        "aggregation": {
            "method": "q_g-weighted median",
            "q_g_mean": float(qg.mean()) if qg.size else 0.0,
        },
        "cluster": {
            "note": "populated when K>1 chosen; else null",
            "values": None,
        },
    }
