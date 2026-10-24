# -*- coding: utf-8 -*-
"""Multi-start 19-dof B-spline geometry re-derivation (normative closed loop).

DR: docs/design/DSS_Normative_Closed_Loop_Certification_DR_2026-10-05.md §2/§3
(PRE-REGISTERED thresholds; this module only executes the re-derivation).

Reuses the A2 refit protocol from analyze_19v44_f2_attribution.py verbatim
(elitist population ES in log-control space through the B-spline projection,
batched waveguide evaluation) with THREE Stage-1 changes only:
  1. multi-start (deterministic seeded starts, DR §2) to produce a candidate
     SET rather than a single refit;
  2. per-start provenance recorded (seed, start kind, objective history);
  3. the search parametrization is the 19 log-controls directly (a19 =
     exp(x)), so every candidate is an exact point of the 19-dof space —
     the B-spline round-trip residual (clip activity) is recorded.
Objective unchanged: rel-squared formant error vs formants_meas (ratio-class
positions) + B-spline smoothness + closed-floor penalty. Absolute H(dB)/
envelope targets stay excluded (Master Plan §1.2 #1).

Deterministic: every stochastic decision flows from
SEED_BASE + crc32("normative-closed-loop|<vowel>|<start_index>") and the
waveguide instrument is deterministic float64 CPU.
"""
from __future__ import annotations

import zlib
from typing import Any, Dict, List, Sequence

import numpy as np

# refit protocol constants — identical to the A2 arm (DR §2 "reused verbatim")
AREA_MIN, AREA_MAX = 5.0e-6, 2.0e-3     # m^2 (D6 validity window)
W_SMOOTH = 1.0e-4                       # 2nd-difference smoothness weight
CLOSED_FLOOR = 0.5e-4                   # m^2 (objective penalty floor)
ES_POP = 12
ES_GENS = 45
SEED_BASE = 20261005
SEED_TAG = "normative-closed-loop"
N_STARTS = 3                            # start 0 registered; 1.. perturbed
PERTURB_SIGMA = 0.15                    # log-area perturbation, non-start-0
START_KINDS = ["registered", "perturbed_s1", "perturbed_s2"]

# fields excluded from the C5 determinism comparison (wall-clock only)
DETERMINISM_STRIP_FIELDS = ("built_at_utc", "runtime_s")


def seed_for(vowel: str, start: int) -> int:
    return SEED_BASE + zlib.crc32(
        f"{SEED_TAG}|{vowel}|{start}".encode("utf-8"))


def rederive_vowel(solver, B: np.ndarray, a19_registered: np.ndarray,
                   tgt: Sequence[float], vowel: str,
                   x_bounds=None, n_starts: int = None) -> Dict[str, Any]:
    """Multi-start re-derivation for one vowel.

    solver: _WaveguideFormantSolver (shared instance -> geometry cache).
    B: (44, 19) B-spline projection matrix from GeometryAdapter.
    a19_registered: registered a19 (start-0 init; kept read-only).
    tgt: authority formants_meas (F1, F2, F3).
    x_bounds: optional (x_lo, x_hi) clamp on the log-area controls applied
        at EVERY use of x (init, perturbation, population candidates,
        selection). Default None = original Mandarin protocol, bit-exact.
        D-YUE-02 Amendment A1 (yue pilot): x_bounds=(log(C4 floor)+eps,
        log(AREA_MAX)) restricts the search to the C4-certifiable region;
        certification bars are unchanged.
    n_starts: optional override of the registered start count (default
        None = N_STARTS = 3, bit-exact for every existing caller). Used by
        the DR "Targeted re-derivation (Step 1 of 3a-2-1)" phase
        (n_starts=8, widened x_bounds, ext1r seed-label namespace) for the
        two wave-1 CERTIFICATION_FAILED units only; seeds remain
        SEED_BASE + crc32("<label>|<start_index>") per start, so any
        n_starts value extends deterministically. Starts beyond
        len(START_KINDS) are labelled f"start_{index}".

    Returns dict with `candidates` (one per start) — NOT yet deduplicated
    or certified (certify.py's job).
    """
    tgt = np.asarray(tgt, dtype=np.float64)
    B = np.asarray(B, dtype=np.float64)
    n_starts_eff = N_STARTS if n_starts is None else int(n_starts)
    x_lo = None if x_bounds is None else float(x_bounds[0])
    x_hi = None if x_bounds is None else float(x_bounds[1])

    def clamp_x(x: np.ndarray) -> np.ndarray:
        if x_lo is None:
            return x
        return np.clip(x, x_lo, x_hi)

    def project(x: np.ndarray) -> np.ndarray:
        return np.clip(B @ np.exp(clamp_x(np.asarray(x,
                                                     dtype=np.float64))),
                       AREA_MIN, AREA_MAX)

    def obj(a44: np.ndarray, picks) -> float:
        if picks is None or any(p is None for p in picks) or len(picks) < 3:
            return 10.0
        l_form = float(np.mean([((p - t) / t) ** 2
                                for p, t in zip(picks, tgt)]))
        d2 = np.diff(a44, 2) / (1.0 / (a44.size - 1)) ** 2
        l_closed = max(0.0, (CLOSED_FLOOR - float(a44.min())) / CLOSED_FLOOR) ** 2
        return l_form + W_SMOOTH * float(np.mean(d2 ** 2)) + 0.15 * l_closed

    candidates: List[Dict[str, Any]] = []
    for start in range(n_starts_eff):
        seed = seed_for(vowel, start)
        rng = np.random.RandomState(seed)
        x = np.log(np.clip(np.asarray(a19_registered, dtype=np.float64),
                           AREA_MIN, AREA_MAX))
        if start > 0:
            x = x + PERTURB_SIGMA * rng.randn(19)
        x = clamp_x(x)
        sigma = 0.05
        a_best = project(x)
        picks = solver.formants(tuple(float(v) for v in a_best))
        f_best = obj(a_best, picks)
        hist = [f_best]
        n_evals = 1
        for _gen in range(ES_GENS):
            cand = [x] + [x + sigma * rng.randn(19) for _ in range(ES_POP - 1)]
            areas = [project(c) for c in cand]
            pk = solver.formants_many([tuple(float(v) for v in a)
                                       for a in areas])
            objs = [obj(a, p) for p, a in zip(pk, areas)]
            n_evals += len(areas)
            i = int(np.argmin(objs))
            if objs[i] < f_best - 1e-9:
                x = clamp_x(cand[i])
                f_best = objs[i]
                a_best = areas[i]
                sigma = min(sigma * 1.25, 0.3)
            else:
                sigma = max(sigma * 0.7, 1e-3)
            hist.append(round(f_best, 6))
        a19 = np.exp(clamp_x(np.asarray(x, dtype=np.float64)))
        roundtrip = float(np.abs(B @ a19 - a_best).max())
        d2 = np.diff(a_best, 2)
        candidates.append({
            "start_index": start,
            "start_kind": (START_KINDS[start] if start < len(START_KINDS)
                           else f"start_{start}"),
            "seed": int(seed),
            "obj_init": round(hist[0], 9),
            "obj_final": round(f_best, 9),
            "generations": ES_GENS,
            "population": ES_POP,
            "waveguide_evals": n_evals,
            "a19": [float(v) for v in a19],
            "a44": [float(v) for v in a_best],
            "bspline_roundtrip_max_abs_m2": roundtrip,
            "area_min_m2": round(float(a_best.min()), 12),
            "area_max_m2": round(float(a_best.max()), 12),
            "mean_abs_d2": round(float(np.mean(np.abs(d2))), 12),
            "obj_history_first5": hist[:5],
            "obj_history_last5": hist[-5:],
        })
    return {"vowel": vowel, "candidates": candidates}
