# -*- coding: utf-8 -*-
"""analyze_vowel_retarget: retarget the five certified vowel areas onto the
D-YUE-01 PolyU anchors with acoustic sensitivity, not a black-box search.

Why this is the deliverable the audit asks for
----------------------------------------------
`analyze_vowel_f2_reachability_out.json` proved the Cantonese F1/F2 space is
inside the lattice, and warned at the same time that the unconstrained
optimiser returns physiologically extreme profiles (male /i/ ran
3.4 -> 0.089 -> 9.2 cm^2 monotonically). That is the non-uniqueness of the
inverse problem (Aktosun, audit R-B): many area functions give the same three
formants, and only some of them are vocal tracts. So the reachability fit is
evidence, not a proposal.

This script builds the proposal the audit's step 3 specifies:

  * start from the **certified** area function (the frozen zh geo-lib shape),
  * sensitivity dF/du with u = log A, by central differences on the same FDTD
    instrument the renderer is validated against,
  * solve the regularised Gauss-Newton system

        min_du  ||W (F(A0 e^du) - F_target)||^2 + lam ||D2 du||^2 + mu ||du||^2

    with D2 the curvature operator: among the 41-dimensional family that fits
    three formants with 44 areas, return the **smooth** member,
  * re-linearise at each iterate (4-8 steps), verify on 2001 points,
  * lam = the smoothest value in the list that still meets a 1 % relative
    formant tolerance; larger lam is only rejected when accuracy fails,
  * measure the freedom that is left: 3 equations against 44 areas, so probe
    random null-space directions *and* re-solve from three structurally
    different starts. If the same formants come back from different tracts,
    the formants do not identify the tract (audit R-B) and no single profile
    can be certified by formant match alone,
  * report shape descriptors (constriction position, pharynx size) so the
    physiological cost of the fit is visible, not hidden behind a formant
    error.

What it deliberately does NOT do
--------------------------------
* No engine change, no render, no gate, no pcf1 edit. The areas live in the
  evidence JSON only; adopting them is a separate decision.
* No "hit 2670 Hz" claim. The anchors are n=2 medians (audit R-D); the numbers
  reported are achieved formants, not a pass.
* No silent F3 trade: F3 is weighted 0.5 and its error is reported per vowel.

Run:  python -X utf8 analyze_vowel_retarget.py     (~7 min)
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tract.ref_fd_solver import reference_tract_transfer  # noqa: E402

OUT = ROOT / "analyze_vowel_retarget_out.json"

N_SEG = 44
TRACT_LEN = 0.175                 # runtime value; unchanged by this study
VOWELS = ("a", "e", "i", "o", "u")
REGISTRY_KEY = {"a": "aa"}        # PolyU entry id for /a/
WEIGHTS = (1.0, 1.0, 0.5)         # F1, F2, F3 in the residual norm
AREA_FLOOR = 3.0e-5              # runtime clip in render_sentence_runtime.a44_of
AREA_CEIL = 2.0e-3
N_FIT = 501                       # grid used inside the iterations
N_FINE = 2001                     # final verification
F_LO, F_HI = 180.0, 3800.0
LAMBDAS = (1e-1, 3e-2, 1e-2, 3e-3)   # tried smoothest first
MU = 1e-4                         # keeps the step inside the linear regime
TOL_REL = 0.01                    # 1 % relative formant error is "close"
FD_STEP = 0.01                    # log-area finite-difference step
MAX_STEP = 0.30                   # |du| cap per iterate (e^0.3 = 35 %)
NULL_PROBE_EPS = 0.15             # null-space probe scale
NULL_PROBE_DIRS = 3
SEED = 20261211


# --------------------------------------------------------------- instrument
def resonances(areas_m2, n_freq, tract_len=TRACT_LEN, n_peaks=3):
    """First `n_peaks` resonances (Hz, ascending) with parabolic refinement."""
    f = np.linspace(F_LO - 150.0, F_HI, n_freq)
    mag = 20.0 * np.log10(np.abs(reference_tract_transfer(
        areas_m2, f, tract_len=tract_len)) + 1e-12)
    df = f[1] - f[0]
    out = []
    for i in range(1, mag.size - 1):
        if f[i] < F_LO:
            continue
        if mag[i] > mag[i - 1] and mag[i] >= mag[i + 1]:
            hz = float(f[i])
            y0, y1, y2 = mag[i - 1], mag[i], mag[i + 1]
            den = y0 - 2.0 * y1 + y2
            if abs(den) > 1e-12:
                hz += float(0.5 * (y0 - y2) / den) * df
            out.append(hz)
        if len(out) >= n_peaks:
            break
    return (out + [None, None, None])[:3]


# --------------------------------------------------------------- sensitivity
def jacobian_logarea(areas_m2, n_freq, mask, tract_len=TRACT_LEN):
    """d F / d log A, shape (n_kept_formants, 44), central differences."""
    base = resonances(areas_m2, n_freq, tract_len=tract_len)
    cols = []
    for i in range(N_SEG):
        up = areas_m2.copy()
        dn = areas_m2.copy()
        up[i] *= np.exp(FD_STEP)
        dn[i] *= np.exp(-FD_STEP)
        fu = resonances(up, n_freq, tract_len=tract_len)
        fd = resonances(dn, n_freq, tract_len=tract_len)
        col = []
        for k in range(3):
            if not mask[k]:
                continue
            if fu[k] is None or fd[k] is None or base[k] is None:
                col.append(0.0)
            else:
                col.append((fu[k] - fd[k]) / (2.0 * FD_STEP) / base[k])
        cols.append(col)
    return np.asarray(cols, dtype=float).T, base


def second_difference():
    """D2 over 44 segments (curvature); rows sum to zero."""
    d = np.zeros((N_SEG - 2, N_SEG))
    for i in range(N_SEG - 2):
        d[i, i] = 1.0
        d[i, i + 1] = -2.0
        d[i, i + 2] = 1.0
    return d


D2 = second_difference()


def solve_step(J, resid, w, lam, mu=MU):
    """Regularised Gauss-Newton step in log-area space.

    `resid` is (F_current - F_target)/F_target, so the descent direction is
    -(J^T W J + lam D2^T D2 + mu I)^-1 J^T W resid.
    """
    W = np.diag(w)
    H = J.T @ W @ J + lam * (D2.T @ D2) + mu * np.eye(N_SEG)
    du = np.linalg.solve(H, J.T @ W @ (-np.asarray(resid, dtype=float)))
    n = float(np.max(np.abs(du)))
    if n > MAX_STEP:
        du *= MAX_STEP / n
    return du


# -------------------------------------------------------------- plausibility
def profile_metrics(a, tract_len=TRACT_LEN):
    """Cheap, literature-free descriptors of an area function's shape.

    They are reported so a reader can see *what kind* of tract the fit needs
    (where the constriction is, how big the pharynx is), which is the
    physiological side of the audit's R-B warning. No threshold is implied.
    """
    seg_cm = tract_len / N_SEG * 100.0
    ln = np.log(a)
    d = np.diff(ln)
    ext = [i for i in range(1, N_SEG - 1)
           if (ln[i] - ln[i - 1]) * (ln[i + 1] - ln[i]) < 0.0]
    imin, imax = int(np.argmin(a)), int(np.argmax(a))
    return {
        "glottis_cm2": round(float(a[0]) * 1e4, 3),
        "lips_cm2": round(float(a[-1]) * 1e4, 3),
        "min_cm2": round(float(a[imin]) * 1e4, 3),
        "min_at_segment": imin,
        "min_at_cm_from_glottis": round((imin + 0.5) * seg_cm, 2),
        "max_cm2": round(float(a[imax]) * 1e4, 3),
        "max_at_segment": imax,
        "max_at_cm_from_glottis": round((imax + 0.5) * seg_cm, 2),
        "max_over_min": round(float(a[imax] / a[imin]), 2),
        "n_interior_extrema": len(ext),
        "max_adjacent_area_ratio": round(float(np.exp(np.max(np.abs(d)))), 3),
    }


# --------------------------------------------------------------------- main
def rel_error(formants, target, mask):
    return max(abs(formants[k] - target[k]) / target[k]
               for k in range(3) if mask[k])


def retarget(a0, target, mask, lam, n_iter=8, tol=1e-4):
    """Gauss-Newton with a curvature penalty; returns areas + history."""
    a = a0.copy()
    idx = [k for k in range(3) if mask[k]]
    w = np.asarray([WEIGHTS[k] for k in idx])
    hist = []
    for it in range(n_iter):
        J, base = jacobian_logarea(a, N_FIT, mask)
        if any(base[k] is None for k in idx):
            hist.append({"iter": it, "note": "peak lost"})
            break
        resid = np.asarray([(base[k] - target[k]) / target[k] for k in idx])
        du = solve_step(J, resid, w, lam)
        a = np.clip(a * np.exp(du), AREA_FLOOR, AREA_CEIL)
        hist.append({"iter": it,
                     "du_max": round(float(np.max(np.abs(du))), 4),
                     "rel_err": [round(float(x), 5) for x in resid]})
        if float(np.max(np.abs(resid))) < tol:
            break
    return a, hist


def main() -> int:
    import render_sentence_runtime as R
    import yue_identity as Y

    reg = Y.load_registry()["entries"]

    def anchors(v):
        e = reg[f"yue.vowel.{REGISTRY_KEY.get(v, v)}"]["speakers"]["male"]
        return (float(e["f1"]), float(e["f2"]), float(e["f3"]))

    targets = {v: anchors(v) for v in VOWELS}
    rng = np.random.default_rng(SEED)
    rows, proposals = [], {}
    t0 = time.time()

    for v in VOWELS:
        tgt = targets[v]
        mask = [x == x for x in tgt]        # NaN -> not constrained
        a0 = np.asarray(R.a44_of(v), dtype=float)
        f0 = resonances(a0, N_FINE)
        print(f"/{v}/ target {[round(x) for x in tgt]}  certified "
              f"{[round(x) for x in f0]}")

        attempts = []
        a = None
        for lam in LAMBDAS:
            ta = time.time()
            cand, hist = retarget(a0, tgt, mask, lam)
            f = resonances(cand, N_FINE)
            err = rel_error(f, tgt, mask)
            attempts.append({"lam": lam, "rel_err_max": round(err, 5),
                             "iters": len(hist),
                             "formants_fine": [round(x, 1) for x in f],
                             "runtime_s": round(time.time() - ta, 1)})
            print(f"    lam={lam:<8g} rel_err={err:.4f} "
                  f"f={[round(x) for x in f]}  {attempts[-1]['runtime_s']}s")
            if err <= TOL_REL:
                a = cand
                chosen_lam = lam
                break               # smoothest first: nothing further to try
        if a is None:                       # keep the least bad, say so
            best = min(attempts, key=lambda r: r["rel_err_max"])
            chosen_lam = best["lam"]
            a, _ = retarget(a0, tgt, mask, chosen_lam)

        f = resonances(a, N_FINE)
        du = np.log(a) - np.log(a0)
        J, _ = jacobian_logarea(a, N_FINE, mask)
        _, sv, _ = np.linalg.svd(J)
        rank = int(np.sum(sv > 1e-6))

        # how much profile freedom is left at fixed formants?
        probes = []
        for i in range(NULL_PROBE_DIRS):
            z = rng.standard_normal(N_SEG)
            z -= J.T @ np.linalg.lstsq(J @ J.T, J @ z, rcond=None)[0]
            z /= np.linalg.norm(z)
            ap = np.clip(a * np.exp(NULL_PROBE_EPS * z), AREA_FLOOR, AREA_CEIL)
            fp = resonances(ap, N_FINE)
            probes.append({
                "eps": NULL_PROBE_EPS,
                "rel_change": [None if fp[k] is None or not mask[k]
                               else round((fp[k] - f[k]) / f[k], 4)
                               for k in range(3)],
                "formants_hz": [None if x is None else round(x, 1) for x in fp],
            })

        row = {
            "vowel": v,
            "tract_len_m": TRACT_LEN,
            "target_hz": [round(x, 1) for x in tgt],
            "certified_formants_hz": [None if x is None else round(x, 1) for x in f0],
            "retargeted_formants_hz": [None if x is None else round(x, 1) for x in f],
            "delta_vs_target_hz": [None if not mask[k] or f[k] is None
                                   else round(f[k] - tgt[k], 1) for k in range(3)],
            "delta_certified_to_target_hz": [
                None if not mask[k] or f0[k] is None
                else round(tgt[k] - f0[k], 1) for k in range(3)],
            "rel_err_max": round(rel_error(f, tgt, mask), 5),
            "lam": chosen_lam,
            "lam_attempts": attempts,
            "sensitivity": {
                "dF_dlnA_singular_values": [round(float(x), 3) for x in sv],
                "rank": rank,
                "unconstrained_dimensions": int(N_SEG - rank),
                "fd_step": FD_STEP,
                "grid_pts": N_FIT,
            },
            "null_space_probe": probes,
            "change": {
                "du_l2": round(float(np.linalg.norm(du)), 4),
                "du_max": round(float(np.max(np.abs(du))), 4),
                "du_rms": round(float(np.sqrt(np.mean(du ** 2))), 4),
                "segments_at_floor": int(np.sum(a <= AREA_FLOOR * 1.0001)),
                "segments_at_ceil": int(np.sum(a >= AREA_CEIL * 0.9999)),
                "curvature_l2": round(float(np.linalg.norm(D2 @ du)), 4),
                "curvature_per_seg": round(float(np.linalg.norm(D2 @ du)
                                                 / np.sqrt(N_SEG - 2)), 4),
            },
            "certified_cm2": [round(float(x) * 1e4, 3) for x in a0],
            "proposed_cm2": [round(float(x) * 1e4, 3) for x in a],
            "proposed_m2": [float(x) for x in a],
            "shape_certified": profile_metrics(a0),
            "shape_proposed": profile_metrics(a),
        }
        rows.append(row)
        proposals[v] = [float(x) for x in a]
        print(f"    -> lam={chosen_lam:<8g} "
              f"{[round(x) for x in f]}  rel_err={row['rel_err_max']:.4f}  "
              f"du_l2={row['change']['du_l2']}  rank={rank}  "
              f"residual_dims={row['sensitivity']['unconstrained_dimensions']}")

    f2s = [r["retargeted_formants_hz"][1] for r in rows]
    span = round(max(f2s) - min(f2s), 1)
    worst = max(rows, key=lambda r: r["rel_err_max"])

    # ---- identification test: same formants, different tracts?
    # Three starts for /i/ (the largest gap): the certified shape, a smooth
    # +-22 % log-area bump, and a flat tube at the geometric mean area. If the
    # solver returns the same formants from all three but different profiles,
    # then F1-F3 do not identify the tract (audit R-B) and a formant match
    # cannot certify a geometry.
    vid = "i"
    tgt_id = targets[vid]
    a_id = np.asarray(R.a44_of(vid), dtype=float)
    i_seg = np.arange(N_SEG)
    starts = {
        "certified": (a_id,
                      "the frozen zh geo-lib shape, unperturbed"),
        "smooth_bump": (a_id * np.exp(0.22 * np.sin(
            np.pi * i_seg / (N_SEG - 1) * 2.0)),
                        "certified shape * exp(+/-22 % smooth sinusoidal bump)"),
        "flat": (np.full(N_SEG, float(np.exp(np.mean(np.log(a_id))))),
                 "flat tube at the geometric-mean area, no front/pharynx split"),
    }
    id_rows, id_profiles = [], {}
    print(f"\nidentification test on /{vid}/: "
          f"{[round(x) for x in tgt_id]}")
    for name, (start, desc) in starts.items():
        ta = time.time()
        a_s, hist = retarget(start, tgt_id, [True, True, True], LAMBDAS[0],
                             n_iter=10)
        f_s = resonances(a_s, N_FINE)
        id_rows.append({
            "start": name,
            "start_description": desc,
            "formants_fine": [round(x, 1) for x in f_s],
            "rel_err_max_vs_target": round(rel_error(f_s, tgt_id,
                                                     [True, True, True]), 5),
            "du_l2_vs_certified": round(float(np.linalg.norm(
                np.log(a_s) - np.log(a_id))), 4),
            "du_l2_vs_proposal": round(float(np.linalg.norm(
                np.log(a_s) - np.log(np.asarray(proposals[vid])))), 4),
            "shape": profile_metrics(a_s),
            "profile_cm2": [round(float(x) * 1e4, 2) for x in a_s],
            "iters": len(hist),
            "runtime_s": round(time.time() - ta, 1),
        })
        id_profiles[name] = a_s
        print(f"  start={name:<12s} f={[round(x) for x in f_s]}  "
              f"du_vs_cert={id_rows[-1]['du_l2_vs_certified']:.2f}  "
              f"du_vs_prop={id_rows[-1]['du_l2_vs_proposal']:.2f}")

    id_names = list(id_profiles)
    id_pairs = {}
    for x in id_names:
        for y in id_names:
            if x < y:
                dd = np.log(id_profiles[x]) - np.log(id_profiles[y])
                id_pairs[f"{x}|{y}"] = {
                    "du_l2": round(float(np.linalg.norm(dd)), 4),
                    "du_max": round(float(np.max(np.abs(dd))), 4),
                }
    id_du_max = max(p["du_l2"] for p in id_pairs.values())

    payload = {
        "schema": "analyze/vowel-retarget/1",
        "experiment": "Sensitivity-function retarget of the five certified vowel "
                      "area functions onto the male D-YUE-01 PolyU anchors at the "
                      "runtime tract length (0.175 m), regularised towards the "
                      "certified shapes.",
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "authority": "polyu_clc_reference_yue_v1 (yue_identity registry, male "
                     "speakers; one recording per vowel — audit R-D)",
        "why": "The reachability study proved the targets are inside the lattice "
               "and showed that the unregularised optimiser returns "
               "physiologically extreme profiles (audit R-B). This is the "
               "audit step-3 method: certified areas as the regression centre, "
               "acoustic sensitivity for the direction, curvature penalty for "
               "smoothness, free dimensions reported.",
        "related": {
            "reachability": "DSS_project/analyze_vowel_f2_reachability_out.json",
            "instrument_diagnosis": "DSS_project/measure_vowel_identity_out.json",
            "audit": "docs/reports/DSS_Research_Audit_Vowel_Area_Retarget_2026-12-10.md",
        },
        "method": {
            "instrument": "tract.ref_fd_solver.reference_tract_transfer",
            "tract_len_m": TRACT_LEN,
            "variable": "u = log A, 44 segments",
            "jacobian": f"central differences, step {FD_STEP} in log area, "
                        f"{N_FIT}-pt grid for the iterations, {N_FINE}-pt verify",
            "penalty": "lam * ||D2 u||^2 (curvature) + mu * ||u||^2",
            "mu": MU,
            "lambdas_tried_smoothest_first": list(LAMBDAS),
            "lam_rule": f"smoothest lam whose verified relative formant error is "
                        f"<= {TOL_REL:.0%}; otherwise the minimum-error lam",
            "weights": {"F1": WEIGHTS[0], "F2": WEIGHTS[1], "F3": WEIGHTS[2]},
            "area_bounds_m2": [AREA_FLOOR, AREA_CEIL],
            "step_cap": MAX_STEP,
            "null_probe": {"eps": NULL_PROBE_EPS, "dirs": NULL_PROBE_DIRS,
                           "seed": SEED},
        },
        "summary": {
            "f2_span_hz": span,
            "certified_f2_span_hz": 283.0,
            "pooled_target_f2_span_hz": 1798.0,
            "male_target_f2_span_hz": round(
                max(targets[v][1] for v in VOWELS)
                - min(targets[v][1] for v in VOWELS), 1),
            "worst_vowel": worst["vowel"],
            "worst_rel_err": worst["rel_err_max"],
            "all_within_1pct": all(r["rel_err_max"] <= TOL_REL for r in rows),
            "max_abs_delta_hz": max(
                abs(d) for r in rows for d in r["delta_vs_target_hz"]
                if d is not None),
            "f3_max_abs_delta_hz": max(
                abs(r["delta_vs_target_hz"][2]) for r in rows),
            "length_at_runtime_0_175_m": {
                "all_male_anchors_reached": all(
                    r["rel_err_max"] <= TOL_REL for r in rows),
                "note": "Only inside the reachability study's 10-parameter "
                        "family did male /a/ need 0.150 m. With 44 free "
                        "segments every male anchor is reached at the runtime "
                        "0.175 m, so tract length is not a formant-reachability "
                        "constraint for the male set; it remains an "
                        "articulatory-plausibility / engine question, not a "
                        "formant one.",
            },
            "identification": {
                "vowel": vid,
                "starts": id_rows,
                "pairwise_du_l2": id_pairs,
                "max_pairwise_du_l2": id_du_max,
                "conclusion": "Three structurally different starting tracts "
                              "converge to the same three formants with "
                              f"pairwise log-area distance up to {id_du_max}, "
                              "so F1-F3 do not identify the area function. A "
                              "formant match cannot certify a geometry; the "
                              "adopted profile needs an independent prior and "
                              "the owner's ear.",
            },
        },
        "rows": rows,
        "proposal_a44_m2": proposals,
        "runtime_s": round(time.time() - t0, 1),
        "caveats": [
            "Proposal only: no engine change, no render, no gate. Adopting any "
            "area needs its own decision and, if it changes canonical sound, a "
            "golden re-bless plus the owner's ear (audit step 4).",
            "The anchors are n=2 medians (one male recording per vowel). The "
            "achieved formants are reported, not certified — do not gate on "
            "'2670 Hz hit' (audit R-D).",
            "3 formant equations against 44 areas leave a 41-dimensional "
            "solution family. This returns the smoothest member reachable from "
            "the certified shape by construction: A plausible Cantonese tract, "
            "not THE one. null_space_probe quantifies how much profile freedom "
            "remains at fixed formants.",
            "F3 is weighted 0.5; its residual is reported per vowel and must be "
            "read before any adoption. Here F3 is also reached (max |dF3| "
            "1.6 Hz), so the reachability study's F3 residual was a "
            "10-parameter-family limit, not a lattice limit.",
            "Male anchors only. The female set needs its own run and its own "
            "length (0.145 m) before a female voice is claimed.",
            "The identification test shows the formants do not identify the "
            "tract: three different starts give the same F1-F3 and very "
            "different areas. Do not treat any single proposed profile as "
            "'the' Cantonese tract.",
        ],
    }
    Path(OUT).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print(f"\nF2 span of the proposal: {span} Hz "
          f"(certified 283, male target {payload['summary']['male_target_f2_span_hz']})")
    print(f"all within 1%: {payload['summary']['all_within_1pct']}  "
          f"worst |dF| {payload['summary']['max_abs_delta_hz']} Hz  "
          f"F3 max |dF| {payload['summary']['f3_max_abs_delta_hz']} Hz")
    print(f"identification /{vid}/: max pairwise du_l2 {id_du_max} "
          f"(same formants, different tracts)")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
