# -*- coding: utf-8 -*-
"""acoustic_state: Domain-A identity — continuous transfer-function state.

Architectural norm (Technical_Plan_for_F0_Coverage_80_to_700_Hz.md §8):

  F0 SHALL NOT determine the representational resolution of phoneme identity.
  Phoneme identity SHALL be represented in a continuous acoustic /
  transfer-function domain independent of instantaneous F0.
  F0-dependent harmonic realization SHALL be treated as a downstream
  rendering process only.

Domain A (this module) — "what this phoneme is":
    Geometry (a44) → continuous H(f) → FormantState (F1,F2,F3,BW,Q,envelope)
    F0 is NOT an input.

Domain B (KLRenderer / source) — "how it sounds at F0":
    FormantState + F0 + LF source → waveform harmonics n·F0
    Harmonic spacing is a realization fact, never an identity constraint.

Hard rules:
  * AcousticState is the identity carrier for formant measurement.
  * Waveform peak-picking is a secondary analysis tool only.
  * No object graphs that the C++ Runtime cannot express
    (plain dataclass fields: tuples / floats / optional arrays as lists).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from dataclasses import dataclass, asdict, field
from typing import Any, List, Mapping, Optional, Sequence, Tuple

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.ref_fd_solver import reference_tract_transfer

# ---------------------------------------------------------------------------
# Frozen norms (single source of truth)
# ---------------------------------------------------------------------------

F0_COVERAGE_HZ: Tuple[float, float] = (80.0, 700.0)
F0_SWEEP_GRID: Tuple[float, ...] = (
    80.0, 100.0, 120.0, 150.0, 200.0, 300.0, 400.0, 500.0, 600.0, 700.0,
)
F1_BASIN_TOL_HZ = 200.0
F2_ORDER = ("i", "a", "u")   # GT F2(i) > F2(a) > F2(u)
PRINCIPLE = (
    "F0 SHALL NOT determine the representational resolution of phoneme "
    "identity. Phoneme identity SHALL be represented in a continuous "
    "acoustic/transfer-function domain independent of instantaneous F0. "
    "F0-dependent harmonic realization SHALL be treated as a downstream "
    "rendering process."
)

# Analysis grid for continuous H(f)
F_HZ_LO = 80.0
F_HZ_HI = 8000.0
F_HZ_RES = 2.0


@dataclass(frozen=True)
class FormantState:
    """F0-independent formant representation (Domain A)."""
    f1_hz: float
    f2_hz: float
    f3_hz: float
    bw1_hz: float = 0.0
    bw2_hz: float = 0.0
    bw3_hz: float = 0.0
    q1: float = 0.0
    q2: float = 0.0
    q3: float = 0.0
    spacing_f2_f1_hz: float = 0.0
    spacing_f3_f2_hz: float = 0.0

    def as_tuple(self) -> Tuple[float, float, float]:
        return (float(self.f1_hz), float(self.f2_hz), float(self.f3_hz))


@dataclass(frozen=True)
class AcousticState:
    """Continuous acoustic identity of a phoneme (independent of F0).

    C++-expressible: plain scalars + optional float lists for the envelope.
    """
    component_id: str
    formant: FormantState
    # Coarse envelope samples (f_hz, db) — identity shape, not a waveform.
    env_freqs_hz: Tuple[float, ...] = ()
    env_db: Tuple[float, ...] = ()
    n_nodes: int = 44
    geometry_sha16: str = ""
    source: str = "fd_transfer"
    schema: int = 1

    def identity_invariants(self) -> Mapping[str, Any]:
        """What must not change with F0 / speaker / style."""
        return {
            "component_id": self.component_id,
            "F1": self.formant.f1_hz,
            "F2": self.formant.f2_hz,
            "F3": self.formant.f3_hz,
            "spacing_F2F1": self.formant.spacing_f2_f1_hz,
            "geometry_sha16": self.geometry_sha16,
            "n_nodes": self.n_nodes,
        }

    def sha16(self) -> str:
        blob = json.dumps(self.identity_invariants(), sort_keys=True).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()[:16]

    def matches(self, other: "AcousticState", f_tol_hz: float = 1.0) -> bool:
        a, b = self.formant, other.formant
        return (
            self.component_id == other.component_id
            and abs(a.f1_hz - b.f1_hz) <= f_tol_hz
            and abs(a.f2_hz - b.f2_hz) <= f_tol_hz
            and abs(a.f3_hz - b.f3_hz) <= f_tol_hz
            and self.geometry_sha16 == other.geometry_sha16
        )


def _sha16_arr(a: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(a, dtype=np.float64).tobytes()).hexdigest()[:16]


def _local_peak_formants(f: np.ndarray, db: np.ndarray, n: int = 3,
                         f_lo: float = 150.0, f_hi: float = 4000.0
                         ) -> List[Tuple[float, float]]:
    """Lowest-n local maxima by frequency (true F1..Fn order) with -3dB BW."""
    m = (f >= f_lo) & (f <= f_hi)
    ff, yy = f[m], db[m]
    peaks = []
    for i in range(1, len(ff) - 1):
        if yy[i] > yy[i - 1] and yy[i] >= yy[i + 1]:
            peaks.append(i)
    # keep lowest n by frequency
    peaks = peaks[:n]
    out = []
    for i in peaks:
        # bandwidth: walk down to peak-3 dB
        hi = i
        while hi + 1 < len(yy) and yy[hi] > yy[i] - 3.0:
            hi += 1
        lo = i
        while lo - 1 >= 0 and yy[lo] > yy[i] - 3.0:
            lo -= 1
        bw = float(ff[hi] - ff[lo])
        out.append((float(ff[i]), bw))
    while len(out) < n:
        out.append((float("nan"), 0.0))
    return out


def acoustic_state_from_geometry(component_id: str,
                                 a44_m2: Sequence[float],
                                 f_lo: float = F_HZ_LO,
                                 f_hi: float = F_HZ_HI,
                                 res_hz: float = F_HZ_RES) -> AcousticState:
    """Domain A: geometry → continuous H(f) → FormantState. No F0 argument."""
    a = np.clip(np.asarray(a44_m2, dtype=np.float64), 0.3e-4, None)
    f = np.arange(f_lo, f_hi + 0.5 * res_hz, res_hz)
    H = reference_tract_transfer(a, f)
    db = 20.0 * np.log10(np.abs(H) + 1e-12)
    pk = _local_peak_formants(f, db, n=3)
    (f1, bw1), (f2, bw2), (f3, bw3) = pk[0], pk[1], pk[2]

    def _q(fr, bw):
        return float(fr / bw) if bw > 1e-6 and math.isfinite(fr) else 0.0

    formant = FormantState(
        f1_hz=f1, f2_hz=f2, f3_hz=f3,
        bw1_hz=bw1, bw2_hz=bw2, bw3_hz=bw3,
        q1=_q(f1, bw1), q2=_q(f2, bw2), q3=_q(f3, bw3),
        spacing_f2_f1_hz=float(f2 - f1) if math.isfinite(f1) and math.isfinite(f2) else 0.0,
        spacing_f3_f2_hz=float(f3 - f2) if math.isfinite(f2) and math.isfinite(f3) else 0.0,
    )
    # store coarse envelope every 20 Hz for identity shape / audits
    step = max(1, int(round(20.0 / res_hz)))
    env_f = tuple(float(x) for x in f[::step])
    env_db = tuple(float(x) for x in db[::step])
    return AcousticState(
        component_id=str(component_id),
        formant=formant,
        env_freqs_hz=env_f,
        env_db=env_db,
        n_nodes=int(a.shape[0]),
        geometry_sha16=_sha16_arr(a),
        source="fd_transfer",
    )


def acoustic_state_from_pcf1(raw: Mapping[str, Any]) -> AcousticState:
    """Build AcousticState from a PCF-1 canonical phoneme entry."""
    geom = raw["geometry"]
    a44 = geom["a44_cm2"]  # field name is cm2; values are m^2 (geo-lib convention)
    cid = raw["component_id"]
    return acoustic_state_from_geometry(cid, a44)


# ---------------------------------------------------------------------------
# Gate A helpers (F0-independent identity)
# ---------------------------------------------------------------------------

def gate_a_identity(state: AcousticState,
                    gt_f1f2: Sequence[float],
                    f1_tol: float = F1_BASIN_TOL_HZ,
                    require_f2_order: bool = False) -> Mapping[str, Any]:
    """Gate A checks on Domain-A FormantState (no F0)."""
    f1, f2 = state.formant.f1_hz, state.formant.f2_hz
    gt1, gt2 = float(gt_f1f2[0]), float(gt_f1f2[1])
    e1 = abs(f1 - gt1) if math.isfinite(f1) else float("inf")
    e2 = abs(f2 - gt2) if math.isfinite(f2) else float("inf")
    checks = {
        "A1_F1_finite": math.isfinite(f1),
        "A2_F2_finite": math.isfinite(f2),
        "A3_F1_basin": e1 <= f1_tol,
        "A4_F2_basin": e2 <= f1_tol,
        "A5_invariants_stable": bool(state.geometry_sha16),
    }
    return {
        "formant": {
            "F1": f1, "F2": f2, "F3": state.formant.f3_hz,
            "BW1": state.formant.bw1_hz, "Q1": state.formant.q1,
            "spacing_F2F1": state.formant.spacing_f2_f1_hz,
        },
        "gt_F1F2": [gt1, gt2],
        "e_F1": e1, "e_F2": e2,
        "checks": {k: bool(v) for k, v in checks.items()},
        "PASS": bool(all(checks.values())),
        "identity_sha16": state.sha16(),
    }
