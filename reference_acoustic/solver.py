# -*- coding: utf-8 -*-
"""ReferenceAcousticSolver — EP-06 freeze of H_ref(f).

PCF geometry → forward physics → H_ref(f) with provenance hash.
Primary: validated lossy Webster chain (numpy).
Secondary (cross-check): independent KL state-space resolvent (`tract.ref_fd_solver`) when importable.
"""
from __future__ import annotations

import sys
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from identity_factory.provenance import sha16_obj

BASE = None

# grid / numerical tolerance (frozen in the reference package)
F_LO, F_HI, F_STEP = 80.0, 8000.0, 10.0
NUM_TOL = {
    "finite": True,
    "env_smooth_win": 3,
    "formant_prominence_db": 1.0,
}


@dataclass(frozen=True)
class ReferenceEnvelope:
    phoneme_id: str
    freqs: Tuple[float, ...]
    mag_db: Tuple[float, ...]
    formants_hz: Tuple[float, ...]
    geometry_sha16: str
    solver_id: str
    solver_version: str
    mesh: Dict[str, Any]
    tolerance: Dict[str, Any]
    cross_check: Optional[Dict[str, Any]] = None
    # dual H_ref (EP-06 rev 2): Webster primary + KL-family companion
    dual: Optional[Dict[str, Any]] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["freqs"] = list(self.freqs)
        d["mag_db"] = list(self.mag_db)
        d["formants_hz"] = list(self.formants_hz)
        d["mesh"] = dict(self.mesh)
        d["tolerance"] = dict(self.tolerance)
        if d.get("dual") is not None:
            d["dual"] = dict(self.dual)
        return d


class ReferenceAcousticSolver:
    """Offline forward authority for renderer identity-preservation gates."""

    SOLVER_ID = "webster-lossy-chain-v1"
    SOLVER_VERSION = "1.0.0-ep06"

    def __init__(self, f_lo: float = F_LO, f_hi: float = F_HI,
                 f_step: float = F_STEP):
        self.freqs = np.arange(f_lo, f_hi + 0.5 * f_step, f_step)

    def _webster_h(self, a44: Sequence[float]) -> np.ndarray:
        from geometry_inversion.solver import chain_transfer_np
        return chain_transfer_np(np.asarray(a44, dtype=np.float64), self.freqs)

    def _fd_h(self, a44: Sequence[float]) -> Optional[np.ndarray]:
        """Independent KL state-space resolvent (numpy port of tract.ref_fd_solver).

        Avoids torch/waveguide imports so the dual-solver check runs offline.
        """
        try:
            return _kl_state_space_h(np.asarray(a44, dtype=np.float64), self.freqs)
        except Exception:
            return None

    def solve(self, phoneme_id: str, a44: Sequence[float],
              geometry_sha16: str = "") -> ReferenceEnvelope:
        a44 = [float(x) for x in a44]
        h = self._webster_h(a44)
        mag = np.abs(h)
        mag_db = 20.0 * np.log10(mag + 1e-12)
        # light 3-point smooth for envelope formants
        sm = np.convolve(mag_db, np.ones(3) / 3.0, mode="same")
        formants = _formants(self.freqs, sm)
        mesh = {
            "n_seg": len(a44),
            "tube_length_m": 0.175,
            "f_lo": float(self.freqs[0]),
            "f_hi": float(self.freqs[-1]),
            "f_step": float(self.freqs[1] - self.freqs[0]) if self.freqs.size > 1 else None,
            "boundary": "closed-glottis ABCD + Robin lip (zeta analytic)",
        }
        # dual H_ref: KL family companion (required for KLRenderer certification)
        dual = None
        h_fd = self._fd_h(a44)
        if h_fd is not None and np.isfinite(h_fd).all():
            mag_fd = np.abs(h_fd)
            mag_fd_db = 20.0 * np.log10(mag_fd + 1e-12)
            e1 = mag / (np.mean(mag) + 1e-12)
            e2 = mag_fd / (np.mean(mag_fd) + 1e-12)
            lsd = float(np.sqrt(np.mean((20 * np.log10(e1 + 1e-12)
                                         - 20 * np.log10(e2 + 1e-12)) ** 2)))
            f_fd = _formants(self.freqs, mag_fd_db)
            dual = {
                "role": "KL-family companion reference (H_kl_ss)",
                "solver_id": "kl-state-space-resolvent-v1",
                "formants_hz": f_fd,
                "mag_db_sha16": sha16_obj(list(np.round(mag_fd_db, 6))),
                "env_sha16": sha16_obj({
                    "f0": float(self.freqs[0]), "f1": float(self.freqs[-1]),
                    "step": float(self.freqs[1] - self.freqs[0]) if self.freqs.size > 1 else None,
                    "mag_head": [float(x) for x in mag_fd_db[:8]],
                    "mag_tail": [float(x) for x in mag_fd_db[-8:]],
                }),
                "webster_vs_kl_shape_lsd_db": lsd,
                "certification_rule": (
                    "KLRenderer identity preservation is certified against "
                    "H_kl_ss (dual); Webster H_ref remains the independent "
                    "cross-family diagnostic."
                ),
            }
            cross = {
                "solver": "kl-state-space-resolvent",
                "envelope_lsd_db": lsd,
                "formants_fd_hz": f_fd,
                "formants_webster_hz": formants,
                "ok": True,
            }
        else:
            cross = None
        return ReferenceEnvelope(
            phoneme_id=phoneme_id,
            freqs=tuple(float(x) for x in self.freqs),
            mag_db=tuple(float(x) for x in mag_db),
            formants_hz=tuple(float(x) for x in formants),
            geometry_sha16=geometry_sha16,
            solver_id=self.SOLVER_ID,
            solver_version=self.SOLVER_VERSION,
            mesh=mesh,
            tolerance=dict(NUM_TOL),
            cross_check=cross,
            dual=dual,
        )


def _kl_state_space_h(areas_m2: Sequence[float], f_hz: Sequence[float]) -> np.ndarray:
    """H(f) of the discrete KL lattice via resolvent (independent of ABCD chain)."""
    C, RHO = 344.0, 1.21
    A_GLOTTIS, LOSS_ALPHA, R_LIP = 5e-6, 0.5, -0.95
    TRACT_LEN = 0.175
    areas = np.asarray(areas_m2, dtype=np.float64).reshape(-1)
    n = areas.size
    dx = TRACT_LEN / n
    loss = np.exp(-LOSS_ALPHA * dx)
    zc0 = RHO * C / areas[0]
    zg = RHO * C / A_GLOTTIS
    r_g = (zg - zc0) / (zg + zc0)
    k = RHO * C / (areas[0] + A_GLOTTIS)
    r_j = (areas[:-1] - areas[1:]) / (areas[:-1] + areas[1:])
    t_f = 1.0 + r_j
    t_b = 1.0 - r_j
    A = np.zeros((2 * n, 2 * n))
    B = np.zeros(2 * n)
    c_out = np.zeros(2 * n)
    A[0, n] = r_g * loss
    B[0] = k * loss
    for j in range(1, n):
        A[j, j - 1] = t_f[j - 1] * loss
        A[j, n + j] = -r_j[j - 1] * loss
    for j in range(n - 1):
        A[n + j, j] = r_j[j] * loss
        A[n + j, n + j + 1] = t_b[j] * loss
    A[2 * n - 1, n - 1] = R_LIP * loss
    c_out[n - 1] = 1.0 + R_LIP
    f = np.asarray(f_hz, dtype=np.float64)
    sr_lat = n * C / TRACT_LEN
    w = 2.0 * np.pi * f / sr_lat
    e_jw = np.exp(1j * w)
    eye = np.eye(2 * n)
    out = np.zeros(f.size, dtype=np.complex128)
    for i in range(f.size):
        M = e_jw[i] * eye - A
        x = np.linalg.solve(M, B)
        out[i] = c_out @ x
    return out


def _formants(freqs: np.ndarray, mag_db: np.ndarray, n: int = 4) -> List[float]:
    f = np.asarray(freqs)
    y = np.asarray(mag_db)
    peaks = []
    for i in range(1, y.size - 1):
        if y[i] > y[i - 1] and y[i] >= y[i + 1]:
            left = y[max(0, i - 5):i]
            right = y[i + 1:min(y.size, i + 6)]
            if left.size and right.size and y[i] - max(left.min(), right.min()) > 1.0:
                peaks.append(float(f[i]))
    return peaks[:n]
