# -*- coding: utf-8 -*-
"""analyze_vowel_prior_retarget: fit one sex's PolyU vowel anchors under an
explicit anatomical prior ladder, and report what plausibility costs in Hz.

Why
---
Audit step 3 (`analyze_vowel_retarget.py`) showed the five male anchors are
reachable to <=1.6 Hz with 44 free segments -- and that the resulting tracts are
articulatorily borderline (max/min area ratio 17-25 against 3.3-6.9 for the
certified shapes) and not identifiable (rank 3, a 41-dimensional null space).
The owner A/B verdict (2026-12-12, ACCEPT/matched) then established that moving
toward the anchors *does* sound more Cantonese. So the target is real, and the
remaining question is anatomical:

    can a physiologically defensible tract reach these anchors, and what
    formant residual does plausibility cost?

This script answers that by fitting the SAME five anchors under an ordered
ladder of priors and reporting the residual at every level, instead of adopting
one prior and hiding the trade-off.

Orientation (checked, not assumed)
----------------------------------
`tract/ref_fd_solver.py` documents `areas_m2: index 0 = glottis end` and applies
the lip radiation `R_LIP` to the last state, so segment 0 is the glottis and
segment 43 is the lips. The certified /a/ is therefore already narrowest at the
glottis (0.90 cm^2) -- a small glottal aperture is normal. The L0 /a/ complaint
is not a "glottal constriction": it is a pharynx collapsed to ~0.5 cm^2
throughout, which is why the pharyngeal FLOOR below matters.

The ladder (each level adds one assumption)
-------------------------------------------
L0  unconstrained 44 segments, refitted here for BOTH sexes at the sex's
    runtime length (male 0.175 m, female 0.145 m) with one protocol. Audit
    step 3's own L0 file is not reused: its 8-iteration budget is not converged
    for every vowel (see "Iteration budget" below), and the ladder must be
    like-for-like within itself.

L1  anatomical envelope. Segments 5-22 (2.0-9.1 cm, the pharynx) are held to
    [0.6, 5.5] cm^2 and the whole tract to 8 cm^2 (certified max 6.23). This is
    the assumption held most firmly: real pharynges are ~1-4 cm^2, and the L0
    /i/ and /u/ solutions needed 8.6 and 9.7, while the L0 /a/ collapsed to
    ~0.5 throughout.

L2  L1 + glottal aperture. Segments 0-4 (0-2.0 cm) may move, but only within
    [0.5x, 2x] of their certified value. The glottal aperture changes with
    phonation and register, so freezing it is not defensible; bounding it is.

L3  L2 + oral constriction site. The narrowest point ABOVE the glottis must be
    attained inside one of the engine's own place bands, per vowel:
        e, i      -> alveolar  (segments 31-36 = 12.3-14.5 cm)
        o, u      -> velar (16-22) or labial (39-43)
        a         -> unconstrained (a low vowel has no oral constriction)
    The bands are `render_sentence_runtime.PLACE_BAND`, i.e. the regions the
    engine already treats as constriction sites. The constraint is on WHERE
    the minimum sits, not how narrow it is -- a real /i/ constriction is
    allowed to be 0.3 cm^2.

L4  L3 + glottis frozen at its certified values. The strict variant: it shows
    what the same anchors cost when the glottal aperture is not allowed to move
    at all, which is the limit the L2 band is protecting.

Iteration budget (why this is not cosmetic)
------------------------------------------
The step is capped at MAX_STEP = 0.30 in log-area per iterate, so a hard row
crawls: the female /u/ L0 fit needs ~50 iterations to reach its own optimum.
With a 6-iteration budget it stopped 159 Hz off and the residual looked like an
anatomical verdict when it was arithmetic. The fit therefore runs to a stop
test, not to a small number of steps:

  converged        relative residual < 1e-3  (0.1 %, ~1 Hz at 900 Hz: the
                   constraint set can hit the anchors; residual is noise)
  stalled_no_gain  less than 2 % relative improvement over 12 iterations --
                   a constraint boundary, i.e. a REAL residual
  budget           the 80-iteration cap was reached with no stall (reported,
                   never silently accepted)

The returned tract is the best iterate seen, not the last: at a boundary the
iterate limit-cycles around the optimum, so the last one is arbitrary. Every
row carries `fit_stop`, so "converged" and "boundary-limited" residuals are
never confused in the JSON.

What the ladder is not
----------------------
* Not an acceptance gate and not a claim that L3 is "correct anatomy". The
  levels are ordered assumptions, and the residual at each level is the point.
* Not an adoption path. Areas live in the evidence JSON only; no pcf1 edit, no
  engine/render change, no golden re-bless.
* Not a length study. The tract is the runtime length for the sex (male
  0.175 m, female 0.145 m) at every level; length is decoupled from formant
  reachability (audit step 3).
* Not a listening claim. The next step after this table is an A/B at 300 Hz.
* The female /i/ F3 anchor is missing in the registry (NaN), so /i/ is a
  two-formant fit (F1, F2) and its row reports a null F3. Nothing is imputed.

Run:  python -X utf8 analyze_vowel_prior_retarget.py
      python -X utf8 analyze_vowel_prior_retarget.py --sex female
      (converged budget: ~1-2 h CPU per sex; the 6-iteration version that
      needed 10-20 min was under-converged -- see "Iteration budget")
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from analyze_vowel_retarget import (  # noqa: E402
    AREA_CEIL, AREA_FLOOR, D2, FD_STEP, N_FINE, N_FIT, N_SEG, SEED, TRACT_LEN,
    VOWELS, WEIGHTS, jacobian_logarea, profile_metrics, rel_error, resonances,
    solve_step,
)

# --------------------------------------------------------------- memory
# `reference_tract_transfer` builds a (F, 2N, 2N) complex matrix per call. At
# F=N_FIT=501, N=44 that is ~59 MB, and one Jacobian makes ~88 such calls; on a
# busy box the allocation fails intermittently. Chunking the frequency axis caps
# each solve at ~12 MB without changing a single number (the transfer is
# element-wise in f). This wraps the solver inside analyze_vowel_retarget's
# namespace, so jacobian_logarea and resonances both route through it; the
# frozen `tract/ref_fd_solver.py` is untouched.
_CHUNK = 96


def _chunked_transfer(areas_m2, f_hz, tract_len=TRACT_LEN):
    from tract.ref_fd_solver import reference_tract_transfer as _rtt
    f = np.asarray(f_hz, dtype=np.float64)
    out = np.empty(f.shape, dtype=np.complex128)
    for i in range(0, f.size, _CHUNK):
        out[i:i + _CHUNK] = _rtt(areas_m2, f[i:i + _CHUNK],
                                 tract_len=tract_len)
    return out


import analyze_vowel_retarget as _avr  # noqa: E402
_avr.reference_tract_transfer = _chunked_transfer

OUT = ROOT / "analyze_vowel_prior_retarget_out.json"

# Runtime tract length per sex (audit step 3 / reachability pairing).
SEX_LEN = {"male": 0.175, "female": 0.145}
SEX = "male"

REGISTRY_KEY = {"a": "aa"}
LAMBDAS = (1e-1, 3e-2, 1e-2, 3e-3)  # smoothest first, same rule as step 3
TOL_REL = 0.01

# ---- iteration budget ------------------------------------------------------
# MAX_STEP caps the log-area step at 0.30, so hard rows crawl (the female /u/
# L0 fit needs ~50 iterations). A 6-iteration budget reported an arithmetic
# artefact as a physiological residual; these three settings replace it.
N_ITER = 80                        # hard cap; never reached by a converged row
TOL_STOP = 1e-3                    # relative residual that counts as converged
                                   # (0.1 % ~= 1 Hz at 900 Hz: below the 1 %
                                   #  bar and far below the n=2 anchor spread)
STALL_ITER = 12                    # window over which progress is measured
STALL_GAIN = 0.02                  # < 2 % relative gain over the window = a
                                   # constraint boundary, i.e. a REAL residual

# ---- prior definition ------------------------------------------------------
# The solver documents `index 0 = glottis end, index 43 = lip end`
# (tract/ref_fd_solver.py), so distances below are from the glottis.
GLOTTIS_SEGS = 5                   # 0..4  -> 0-2.0 cm above the glottis
PHARYNX_LO, PHARYNX_HI = GLOTTIS_SEGS, 23  # 2.0-9.1 cm: pharynx, above the
                                           # larynx up to the hard palate
CEIL_GLOBAL = 8.0e-4               # 8.0 cm^2 (certified max 6.23)
CEIL_PHARYNX = 5.5e-4              # 5.5 cm^2 (certified pharynx max 3.2)
FLOOR_PHARYNX = 0.6e-4             # 0.6 cm^2: a pharynx does not self-collapse
GLOTTIS_BAND_LO = 0.5              # L2: glottal aperture may vary with phonation
GLOTTIS_BAND_HI = 2.0              #      between 0.5x and 2x certified
PLACE_BAND = {                     # render_sentence_runtime.PLACE_BAND
    "labial": (39, 43),            # 15.5-17.5 cm
    "alveolar": (31, 36),          # 12.3-14.5 cm
    "velar": (16, 22),             # 6.4-8.9 cm
}
# Oral constriction site per vowel class (index >= GLOTTIS_SEGS). /a/ is a low
# vowel with no oral constriction, so L3 does not constrain it.
SITE = {
    "a": (),
    "e": ("alveolar",),
    "i": ("alveolar",),
    "o": ("velar", "labial"),
    "u": ("velar", "labial"),
}
LEVELS = (1, 2, 3, 4)
LEVEL_NAME = {
    0: "L0 unconstrained (44 free segments)",
    1: "L1 anatomical envelope: pharynx 0.6-5.5 cm^2, tract <= 8 cm^2",
    2: "L2 + glottal aperture within 0.5x-2x certified",
    3: "L3 + oral constriction site in the vowel's place band",
    4: "L4 + glottis frozen (strict variant)",
}


def allowed_segments(vowel):
    out = []
    for name in SITE[vowel]:
        lo, hi = PLACE_BAND[name]
        out.extend(range(lo, hi + 1))
    return sorted(out)


def _r1(x):
    """Round for JSON, keeping the registry's missing anchor as null."""
    return None if x is None or x != x else round(float(x), 1)


def project(a, level, vowel, a0):
    """Clamp to the level's constraint set (index 0 = glottis)."""
    if level >= 1:
        a = np.clip(a, AREA_FLOOR, CEIL_GLOBAL)
    else:
        # L0 is the unconstrained reference: use the step-3 area bounds
        # (0.3-20 cm^2) so the female L0 and the male L0 are the same family.
        a = np.clip(a, AREA_FLOOR, AREA_CEIL)
    if level >= 1:
        p = np.clip(a[PHARYNX_LO:PHARYNX_HI], FLOOR_PHARYNX, CEIL_PHARYNX)
        a[PHARYNX_LO:PHARYNX_HI] = p
    if level >= 2:
        lo = a0[:GLOTTIS_SEGS] * GLOTTIS_BAND_LO
        hi = a0[:GLOTTIS_SEGS] * GLOTTIS_BAND_HI
        a[:GLOTTIS_SEGS] = np.clip(a[:GLOTTIS_SEGS], lo, hi)
    if level >= 4:
        a[:GLOTTIS_SEGS] = a0[:GLOTTIS_SEGS]
    if level >= 3 and SITE[vowel]:
        # The narrowest point ABOVE the glottis must sit in the vowel's band.
        allow = np.asarray(allowed_segments(vowel))
        free = np.ones(N_SEG, dtype=bool)
        free[:GLOTTIS_SEGS] = False
        free[allow] = False
        m_band = float(a[allow].min())
        a[free] = np.maximum(a[free], m_band)
    a[:GLOTTIS_SEGS] = np.clip(a[:GLOTTIS_SEGS], AREA_FLOOR, CEIL_GLOBAL)
    return a


def retarget_level(a0, start, target, mask, lam, level, vowel,
                   n_iter=N_ITER, tol=TOL_STOP, stall_iter=STALL_ITER,
                   stall_gain=STALL_GAIN):
    """Gauss-Newton with the level's prior applied after every step.

    Stops on convergence (relative residual < `tol`) or on a stall (less than
    `stall_gain` relative improvement over `stall_iter` iterations -- a
    constraint boundary), and returns the BEST iterate, not the last: at a
    boundary the iterate limit-cycles around the optimum. `info["stop"]` says
    which test fired, so a boundary residual is never mistaken for arithmetic.
    """
    a = project(np.asarray(start, dtype=float).copy(), level, vowel, a0)
    idx = [k for k in range(3) if mask[k]]
    # J has one row per CONSTRAINED formant, so the weights must be the kept
    # ones; a 3-long w is only accidentally right when all three are masked
    # (the female /i/ row has no F3 anchor and blew up on the 3x3 diag).
    w = np.asarray([WEIGHTS[k] for k in idx])
    hist = []
    rel_trace = []
    best_err, best_a, best_it = np.inf, a.copy(), 0
    stop = "budget"
    for it in range(n_iter):
        J, base = jacobian_logarea(a, N_FIT, mask, tract_len=TRACT_LEN)
        if any(base[k] is None for k in idx):
            stop = "peak_lost"
            break
        if level >= 4:
            J[:, :GLOTTIS_SEGS] = 0.0      # frozen variables contribute nothing
        resid = np.asarray([(base[k] - target[k]) / target[k] for k in idx])
        r = float(np.max(np.abs(resid)))
        rel_trace.append(r)
        if r < best_err:
            best_err, best_a, best_it = r, a.copy(), it
        if r < tol:
            stop = "converged"
            break
        if (len(rel_trace) > stall_iter
                and r > rel_trace[-1 - stall_iter] * (1.0 - stall_gain)):
            stop = "stalled_no_gain"
            break
        du = solve_step(J, resid, w, lam)
        if level >= 4:
            du[:GLOTTIS_SEGS] = 0.0
        a = project(a * np.exp(du), level, vowel, a0)
        hist.append({"iter": it,
                     "du_max": round(float(np.max(np.abs(du))), 4),
                     "rel_err": [round(float(x), 6) for x in resid]})
    info = {"stop": stop,
            "n_steps": len(hist),
            "best_iter": best_it,
            "best_rel_seen": (None if not np.isfinite(best_err)
                              else round(best_err, 6))}
    return best_a, hist, info


def fit_level(a0, starts, target, mask, level, vowel):
    """Smoothest lambda first, best over starts.

    Two starts per level (the certified shape and the previous level's fit):
    each row must report the best this constraint set can do, not the basin a
    particular warm start happened to find. The fit is non-convex, so level
    residuals are not guaranteed monotone -- that is reported, not hidden.
    Each attempt carries `stop`, so "converged" is distinguishable from
    "boundary" in the JSON.
    """
    attempts, best = [], None
    for start_name, start in starts:
        for lam in LAMBDAS:
            t = time.time()
            cand, hist, info = retarget_level(a0, start, target, mask, lam,
                                              level, vowel)
            f = resonances(cand, N_FINE, tract_len=TRACT_LEN)
            err = rel_error(f, target, mask)
            rec = {"start": start_name, "lam": lam,
                   "rel_err_max": round(err, 5),
                   "iters": info["n_steps"],
                   "stop": info["stop"],
                   "formants_fine_hz": [None if x is None else round(x, 1)
                                        for x in f],
                   "runtime_s": round(time.time() - t, 1)}
            attempts.append(rec)
            if best is None or err < best["rel_err_max"]:
                best = dict(rec, areas=cand, hist=hist, info=info)
            if info["stop"] == "converged":
                # A converged fit sits at the anchors (residual < 1e-3), so no
                # other lambda can do better; return the smoothest one.
                return cand, hist, lam, start_name, attempts, info
    return (best["areas"], best["hist"], best["lam"], best["start"],
            attempts, best["info"])


def site_ok(a, vowel):
    """Does a place band contain the narrowest point ABOVE the glottis?

    /a/ has no oral constriction (empty SITE), so it is trivially OK. For the
    others the minimum over segments >= GLOTTIS_SEGS must sit in the band.
    """
    if not SITE[vowel]:
        return True, int(np.argmin(a[GLOTTIS_SEGS:])) + GLOTTIS_SEGS
    allow = np.asarray(allowed_segments(vowel))
    above = a[GLOTTIS_SEGS:]
    m_above = float(above.min())
    m_band = float(a[allow].min())
    imin = int(np.argmin(above)) + GLOTTIS_SEGS
    return bool(m_band <= m_above * 1.0001), imin


def row_for(vowel, level, areas, a0, target, mask, lam, start_name,
            attempts, hist, info):
    f = resonances(areas, N_FINE, tract_len=TRACT_LEN)
    ok, imin = site_ok(areas, vowel)
    seg_cm = TRACT_LEN / N_SEG * 100.0
    du = np.log(areas) - np.log(a0)
    J, _ = jacobian_logarea(areas, N_FINE, mask, tract_len=TRACT_LEN)
    n_frozen = GLOTTIS_SEGS if level >= 4 else 0
    Jf = J[:, n_frozen:]
    sv = np.linalg.svd(Jf, compute_uv=False)
    rank = int(np.sum(sv > 1e-6))
    glottis_share = (float(np.linalg.norm(J[:, :GLOTTIS_SEGS]))
                    / max(float(np.linalg.norm(J)), 1e-12))
    glottis_dev = float(np.max(np.abs(np.log(areas[:GLOTTIS_SEGS]
                                            / a0[:GLOTTIS_SEGS]))))
    a_cm = areas * 1e4
    narrow = a_cm <= a_cm.min() * 1.5
    run = cur = 0
    for x in narrow:
        cur = cur + 1 if x else 0
        run = max(run, cur)
    d = [None if not mask[k] or f[k] is None else round(f[k] - target[k], 1)
         for k in range(3)]
    return {
        "vowel": vowel,
        "level": level,
        "level_name": LEVEL_NAME[level],
        "tract_len_m": TRACT_LEN,
        "target_hz": [_r1(x) for x in target],
        "achieved_hz": [None if x is None else round(x, 1) for x in f],
        "delta_vs_target_hz": d,
        "max_abs_delta_hz": round(max(abs(x) for x in d if x is not None), 1),
        "rel_err_max": round(rel_error(f, target, mask), 5),
        "within_1pct": bool(rel_error(f, target, mask) <= TOL_REL),
        "lam": lam,
        "warm_start": start_name,
        "lam_attempts": attempts,
        "iters": len(hist),
        "fit_stop": info["stop"],
        "fit_best_iter": info["best_iter"],
        "fit_best_rel_seen": info["best_rel_seen"],
        "fit_budget": {"max_iter": N_ITER, "tol_rel": TOL_STOP,
                       "stall_iter": STALL_ITER, "stall_gain": STALL_GAIN},
        "change": {
            "du_l2": round(float(np.linalg.norm(du)), 4),
            "segments_at_floor": int(np.sum(areas <= AREA_FLOOR * 1.0001)),
            "segments_at_ceil": int(np.sum(
                areas >= (AREA_CEIL if level == 0 else CEIL_GLOBAL) * 0.9999)),
            "segments_at_pharynx_ceil": int(
                np.sum(areas[PHARYNX_LO:PHARYNX_HI] >= CEIL_PHARYNX * 0.9999)),
            "glottis_max_rel_dev_from_certified": round(glottis_dev, 4),
        },
        "sensitivity_free": {
            "singular_values": [round(float(x), 3) for x in sv],
            "rank": rank,
            "unconstrained_dimensions": int(N_SEG - n_frozen - rank),
            "glottis_authority_fraction": round(glottis_share, 4),
        },
        "shape": {**profile_metrics(areas, tract_len=TRACT_LEN),
                  "narrow_run_cm": round(run * seg_cm, 2)},
        "constriction": {
            "site_index": imin,
            "site_cm": round((imin + 0.5) * seg_cm, 2),
            "site_in_allowed_band": bool(ok),
            "allowed_bands_cm": [
                [round(lo * seg_cm, 2), round((hi + 1) * seg_cm, 2)]
                for lo, hi in (PLACE_BAND[n] for n in SITE[vowel])],
        },
        "cm2": [round(float(x) * 1e4, 3) for x in areas],
        "m2": [float(x) for x in areas],
    }


def main() -> int:
    global TRACT_LEN, SEX, OUT
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sex", choices=("male", "female"), default="male")
    ap.add_argument("--tract-len", type=float, default=None,
                    help="override the sex's runtime length (m)")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    SEX = args.sex
    TRACT_LEN = float(args.tract_len or SEX_LEN[SEX])
    OUT = (Path(args.out) if args.out else
           ROOT / ("analyze_vowel_prior_retarget_female_out.json"
                   if SEX == "female" else
                   "analyze_vowel_prior_retarget_out.json"))

    import render_sentence_runtime as R
    import yue_identity as Y

    reg = Y.load_registry()["entries"]

    def anchors(v):
        e = reg[f"yue.vowel.{REGISTRY_KEY.get(v, v)}"]["speakers"][SEX]
        return (float(e["f1"]), float(e["f2"]), float(e["f3"]))

    targets = {v: anchors(v) for v in VOWELS}

    rows = []
    proposals = {}

    # ---- L0: unconstrained reference, refitted for both sexes --------
    # Audit step 3's own L0 file is not reused: its 8-iteration budget is not
    # converged for every vowel, and the ladder must share one protocol.
    for v in VOWELS:
        tgt = targets[v]
        mask = [x == x for x in tgt]
        a0 = np.asarray(R.a44_of(v), dtype=float)
        gm = float(np.exp(np.mean(np.log(a0))))
        starts = (("certified", a0), ("flat", np.full(N_SEG, gm)))
        ta = time.time()
        areas, hist, lam, start_name, attempts, info = fit_level(
            a0, starts, tgt, mask, 0, v)
        row = row_for(v, 0, areas, a0, tgt, mask, lam, start_name,
                      attempts, hist, info)
        row["source"] = f"L0 refit here (44 free, {TRACT_LEN} m, converged)"
        rows.append(row)
        print(f"L0 /{v}/ target {[None if x != x else round(float(x)) for x in tgt]}  "
              f"got {[None if x is None else round(float(x)) for x in row['achieved_hz']]}  "
              f"max|d| {row['max_abs_delta_hz']:5.1f} Hz  "
              f"ratio {row['shape']['max_over_min']:5.1f}  "
              f"start {start_name}  stop {row['fit_stop']}  "
              f"({time.time() - ta:.0f}s)", flush=True)

    t0 = time.time()
    prev = {v: np.asarray(R.a44_of(v), dtype=float) for v in VOWELS}
    for level in LEVELS:
        for v in VOWELS:
            tgt = targets[v]
            mask = [x == x for x in tgt]
            a0 = np.asarray(R.a44_of(v), dtype=float)
            ta = time.time()
            starts = (("certified", a0), (f"L{level - 1}", prev[v]))
            areas, hist, lam, start_name, attempts, info = fit_level(
                a0, starts, tgt, mask, level, v)
            row = row_for(v, level, areas, a0, tgt, mask, lam, start_name,
                          attempts, hist, info)
            row["source"] = f"prior ladder L{level}"
            rows.append(row)
            prev[v] = areas
            print(f"L{level} /{v}/ target {[None if x != x else round(float(x)) for x in tgt]}  "
                  f"got {[None if x is None else round(float(x)) for x in row['achieved_hz']]}  "
                  f"max|d| {row['max_abs_delta_hz']:5.1f} Hz  "
                  f"ratio {row['shape']['max_over_min']:5.1f}  "
                  f"min@ {row['shape']['min_at_cm_from_glottis']:5.2f}cm  "
                  f"glottis dev {row['change']['glottis_max_rel_dev_from_certified']:.2f}  "
                  f"site_ok {row['constriction']['site_in_allowed_band']}  "
                  f"stop {row['fit_stop']}  "
                  f"start {start_name}  ({time.time() - ta:.0f}s)", flush=True)

    proposals = {v: next(r for r in rows
                         if r["vowel"] == v and r["level"] == 3)["m2"]
                 for v in VOWELS}

    # ------------------------------------------------------------- tables
    def by(v, level):
        return next(r for r in rows if r["vowel"] == v and r["level"] == level)

    ladder = []
    for v in VOWELS:
        entry = {"vowel": v, "target_hz": by(v, 0)["target_hz"], "levels": {}}
        for level in (0, *LEVELS):
            r = by(v, level)
            entry["levels"][f"L{level}"] = {
                "max_abs_delta_hz": r["max_abs_delta_hz"],
                "delta_f1_f2_f3_hz": r["delta_vs_target_hz"],
                "within_1pct": r["within_1pct"],
                "max_over_min": r["shape"]["max_over_min"],
                "min_at_cm": r["shape"]["min_at_cm_from_glottis"],
                "min_cm2": r["shape"]["min_cm2"],
                "max_cm2": r["shape"]["max_cm2"],
                "narrow_run_cm": r["shape"].get("narrow_run_cm"),
                "site_in_allowed_band": (None if r["constriction"] is None
                                         else r["constriction"]["site_in_allowed_band"]),
                "glottis_max_rel_dev": r["change"].get(
                    "glottis_max_rel_dev_from_certified"),
                "du_l2": r["change"]["du_l2"],
                "start": r.get("warm_start"),
            }
        ladder.append(entry)

    payload = {
        "schema": "analyze/vowel-prior-retarget/1",
        "experiment": f"Fit the five {SEX} PolyU vowel anchors under an ordered "
                      "anatomical prior ladder and report the formant residual "
                      f"each level costs. Tract length fixed at {TRACT_LEN} m "
                      "at every level.",
        "authority": "Diagnostic evidence only. Not an acceptance gate, not a "
                     "geometry adoption, not a listening result.",
        "sex": SEX,
        "tract_len_m": TRACT_LEN,
        "instrument": {
            "solver": "tract/ref_fd_solver.reference_tract_transfer",
            "fit_grid_points": N_FIT,
            "verification_grid_points": N_FINE,
            "fd_step": FD_STEP,
            "weights_f1_f2_f3": list(WEIGHTS),
            "lambdas_tried_smoothest_first": list(LAMBDAS),
            "tolerance_rel": TOL_REL,
            "stop_rules": {
                "max_iter": N_ITER,
                "converged_rel": TOL_STOP,
                "stall_iter": STALL_ITER,
                "stall_gain": STALL_GAIN,
                "returns": "best iterate seen, not the last",
            },
        },
        "prior": {
            "orientation": "index 0 = glottis end, index 43 = lip end "
                           "(tract/ref_fd_solver.py docstring + R_LIP)",
            "level_names": {str(k): v for k, v in LEVEL_NAME.items()},
            "glottis_segments": [0, GLOTTIS_SEGS - 1],
            "glottis_cm": [0.0, round(GLOTTIS_SEGS * TRACT_LEN / N_SEG
                                     * 100.0, 2)],
            "glottis_band_L2": [GLOTTIS_BAND_LO, GLOTTIS_BAND_HI],
            "ceil_global_cm2": round(CEIL_GLOBAL * 1e4, 2),
            "ceil_pharynx_cm2": round(CEIL_PHARYNX * 1e4, 2),
            "floor_pharynx_cm2": round(FLOOR_PHARYNX * 1e4, 2),
            "pharynx_segments": [PHARYNX_LO, PHARYNX_HI - 1],
            "place_bands_segments": {k: list(v) for k, v in PLACE_BAND.items()},
            "site_by_vowel": {k: list(v) for k, v in SITE.items()},
            "rationale": "Real pharynges are ~1-4 cm^2, so L1 keeps them in "
                         "[0.6, 5.5] and the tract under 8 (certified max 6.23). "
                         "The glottal aperture changes with phonation/register, "
                         "so L2 bounds it to [0.5x, 2x] certified instead of "
                         "freezing it; L4 shows the frozen limit. Vowel "
                         "constrictions sit where the engine already places "
                         "consonants (its own PLACE_BAND), so L3 constrains the "
                         "site above the glottis -- /a/ has no oral constriction "
                         "and is left free.",
        },
        "summary": {
            "targets_hz": {v: [_r1(x) for x in targets[v]] for v in VOWELS},
            "ladder": ladder,
            "max_abs_delta_hz_by_level": {
                f"L{level}": max(by(v, level)["max_abs_delta_hz"] for v in VOWELS)
                for level in (0, *LEVELS)},
            "all_within_1pct_by_level": {
                f"L{level}": all(by(v, level)["within_1pct"] for v in VOWELS)
                for level in (0, *LEVELS)},
            "all_sites_in_band_at_L3": all(
                by(v, 3)["constriction"]["site_in_allowed_band"] for v in VOWELS),
            "max_ratio_by_level": {
                f"L{level}": max(by(v, level)["shape"]["max_over_min"]
                                 for v in VOWELS)
                for level in (0, *LEVELS)},
            "glottis_authority_fraction_L3": {
                v: by(v, 3)["sensitivity_free"]["glottis_authority_fraction"]
                for v in VOWELS},
            "fit_stop_by_level": {
                f"L{level}": {v: by(v, level)["fit_stop"] for v in VOWELS}
                for level in (0, *LEVELS)},
            "n_rows_boundary_limited": int(sum(
                1 for r in rows if r["fit_stop"] != "converged")),
            "runtime_s": round(time.time() - t0, 1),
        },
        "proposal_a44_m2_L3": proposals,
        "rows": rows,
        "notes": [
            "L0 is refitted here for both sexes at the sex's runtime length "
            "with one converged protocol; audit step 3's own L0 file is not "
            "reused because its 8-iteration budget is not converged for every "
            "vowel.",
            "L1-L4 are nested prior sets and each level is fit from two starts "
            "(certified and the previous level's fit), keeping the best; the "
            "fit is non-convex, so residuals are not guaranteed monotone and "
            "that is reported, not hidden.",
            "`fit_stop` separates two very different residuals: `converged` "
            "(the constraint set reaches the anchors, residual is noise) and "
            "`stalled_no_gain`/`budget` (a constraint boundary -- the residual "
            "is the answer). A 6-iteration budget was previously read as "
            "anatomy when it was arithmetic: the female /u/ L0 fit needs ~50 "
            "iterations, so a small budget left it 159 Hz off.",
            "The residual at each level is the answer to 'can a plausible tract "
            "reach these anchors' -- reported in Hz and as a percentage, never "
            "as a pass.",
            "proposal_a44_m2_L3 is the candidate worth listening to (anatomical "
            "envelope + bounded glottal aperture + oral constriction site); L4 "
            "is the strict variant kept only to show what freezing the glottis "
            "costs.",
            "Anchors are per-sex single recordings (n=2, audit R-D); the "
            "target itself carries that uncertainty and this script adds none.",
            "Nothing is adopted: no pcf1 edit, no engine/render change, no "
            "golden re-bless. The next step is an A/B at 300 Hz.",
        ],
    }
    Path(OUT).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("\nmax |dF| by level:", payload["summary"]["max_abs_delta_hz_by_level"])
    print("all within 1% by level:",
          payload["summary"]["all_within_1pct_by_level"])
    print("max ratio by level:", payload["summary"]["max_ratio_by_level"])
    print("rows not converged:",
          payload["summary"]["n_rows_boundary_limited"], "/", len(rows))
    print(f"\nwrote {OUT}")
    return 0
    Path(OUT).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("\nmax |dF| by level:", payload["summary"]["max_abs_delta_hz_by_level"])
    print("all within 1% by level:",
          payload["summary"]["all_within_1pct_by_level"])
    print("max ratio by level:", payload["summary"]["max_ratio_by_level"])
    print(f"\nwrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
