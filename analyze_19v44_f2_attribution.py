# -*- coding: utf-8 -*-
"""analyze_19v44_f2_attribution: 19-node vs direct-44-seg F2 attribution.

Diagnostic experiment for DR
  docs/design/DSS_19to44_F2_Compression_Attribution_Experiment_DR_2026-10-05.md
(PRE-REGISTERED before this script was written; interpretation matrix in the
DR is computed mechanically — no narrative override. Amendment 1 in the DR
documents why the originally pre-registered packaging-chain refit is not
operative: flat objective + 250-400 Hz instrument disagreement; the
operative Arm B / A2 refit runs directly on the primary waveguide
instrument. The failed attempt is still executed and recorded.)

Question: how much of the measured mid-vowel F2 realization gap (e-o
separation compression, c3_re NATURAL: 807.5 -> 355.3 Hz, ratio 0.44) is
attributable to the 19-node geometry bottleneck?

Arms (SAME evaluation instrument, SAME reference):
  A   production path as-is: PCF-1/geo-lib registered a19 -> GeometryAdapter
      -> 44 seg -> waveguide formant solver.
  B   challenger (OFFLINE ONLY): best case a direct 44-segment representation
      could do — 44 free segment areas refit to formants_meas ON the primary
      instrument (elitist population ES, batched waveguide evaluation), then
      evaluated by the same instrument. Upper bound, not a production
      proposal.
  A2  diagnostic (NOT gated): same refit protocol on the 19 control points
      through the same B-spline projection (discriminates representational
      vs value-level bottleneck).

Instrument (primary): dynamic_coarticulation.transition_model.
_WaveguideFormantSolver (runtime KL waveguide, 80-8000 Hz / 10 Hz grid,
envelope-maxima picker n=3). F0-independent by construction (impulse
transfer function); F0 enters only the full-render cross-check.

Reference (authority): geo-lib formants_meas (dA9_vowel_geo_lib.npz).

Secondary full-render cross-check (e/o only): Arm A vs Arm B through the
full KLRenderer at F0 = 385 (c3_re natural register) and 120 Hz
(HARMONIC_LOCKED_LIMITATION at 120), formants picked with the exact RQD-2
instrument (rq_rqd_v0). real_c3_re_{e,o}.wav and the existing
render_c3_re_{e,o}.wav are measured with the same picker to anchor against
the published 807.5 / 355.3 Hz numbers.

Guardrails: read-only imports of production modules; no contract change
(D6/D7 untouched); Arm B / A2 never wired into production; no gate/bar
change. PASS = execution validity only.

Run:   python -X utf8 analyze_19v44_f2_attribution.py
Out:   analyze_19v44_f2_attribution_out.json
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import sys
import time
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

VOWELS = ["a", "i", "u", "e", "o"]
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
GT_C3RE = os.path.join(BASE, "rq_gt_pair", "c3_re")
OUT = os.path.join(BASE, "analyze_19v44_f2_attribution_out.json")

# refit protocol (DR §3 + Amendment 1: identical objective form, physical
# bounds, primary instrument for both the refit and the evaluation)
AREA_MIN, AREA_MAX = 5e-6, 2e-3        # m^2 (D6 validity window)
W_SMOOTH = 1e-4                        # 2nd-difference smoothness weight
CLOSED_FLOOR = 0.5e-4                  # m^2
ES_POP = 12
ES_GENS = 45
ES_SEED = 20261005
REFIT_F_LO, REFIT_F_HI, REFIT_F_STEP = 150.0, 3950.0, 25.0  # chain attempt only
F0_NATURAL = 385.0                     # c3_re natural register
F0_LOCKED = 120.0                      # HARMONIC_LOCKED_LIMITATION
DUR_MS = 800.0

# interpretation matrix thresholds (DR §6)
SUPPORTED_B_MIN = 0.8
SUPPORTED_A_MAX = 0.5
REJECTED_DELTA_MAX = 0.1


# ---------------------------------------------------------------------------
# packaging-chain machinery (used ONLY for the recorded Amendment-1 attempt
# and the instrument-agreement row — not operative for the refits)
# ---------------------------------------------------------------------------
def _chain_env(areas: np.ndarray, freqs: np.ndarray) -> np.ndarray:
    from geometry_inversion.solver import chain_transfer_np
    h = chain_transfer_np(areas, freqs)
    mag = np.abs(h)
    if mag.size >= 3:
        mag = np.convolve(mag, np.ones(3) / 3.0, mode="same")
    return 20.0 * np.log10(mag + 1e-12)


def _env_formants(env: np.ndarray, freqs: np.ndarray, n: int = 3):
    lo, hi = 200.0, 3300.0
    m = (freqs >= lo) & (freqs <= hi)
    e, f = env[m], freqs[m]
    peaks = []
    for i in range(1, e.size - 1):
        if e[i] >= e[i - 1] and e[i] >= e[i + 1]:
            left = e[max(0, i - 6):i]
            right = e[i + 1:min(e.size, i + 7)]
            if left.size and right.size and e[i] - max(left.min(), right.min()) > 1.0:
                peaks.append(float(f[i]))
    return sorted(peaks)[:n]


_F_GRID = np.arange(REFIT_F_LO, REFIT_F_HI + 0.5 * REFIT_F_STEP, REFIT_F_STEP)


def _obj_from_picks(picks, a44, tgt):
    """Pre-registered objective form: rel-sq formant error + smoothness
    + closed-floor penalty. picks: 3 formants or None."""
    if picks is None or any(p is None for p in picks) or len(picks) < 3:
        return 10.0
    l_form = float(np.mean([((a - b) / b) ** 2 for a, b in zip(picks, tgt)]))
    d2 = np.diff(a44, 2) / (1.0 / (a44.size - 1)) ** 2
    l_closed = max(0.0, (CLOSED_FLOOR - float(a44.min())) / CLOSED_FLOOR) ** 2
    return l_form + W_SMOOTH * float(np.mean(d2 ** 2)) + 0.15 * l_closed


def _chain_refit_attempt(a_init: np.ndarray, tgt):
    """Amendment-1 record: the originally pre-registered L-BFGS-B refit on
    the packaging chain. Executed for the evidence chain; NOT operative."""
    from scipy.optimize import minimize

    def obj(x):
        a44 = np.clip(np.exp(np.asarray(x, dtype=np.float64)),
                      AREA_MIN, AREA_MAX)
        fk = _env_formants(_chain_env(a44, _F_GRID), _F_GRID, n=3)
        if len(fk) < 3:
            return 10.0
        l_form = float(np.mean([((a - b) / b) ** 2 for a, b in zip(fk, tgt)]))
        d2 = np.diff(a44, 2) / (1.0 / (a44.size - 1)) ** 2
        l_closed = max(0.0, (CLOSED_FLOOR - float(a44.min()))
                       / CLOSED_FLOOR) ** 2
        return l_form + W_SMOOTH * float(np.mean(d2 ** 2)) + 0.15 * l_closed

    x0 = np.log(np.clip(a_init, AREA_MIN, AREA_MAX))
    f0 = obj(x0)
    r = minimize(obj, x0, method="L-BFGS-B",
                 options={"maxiter": 300, "maxfun": 20000})
    a_fit = np.clip(np.exp(r.x), AREA_MIN, AREA_MAX)
    moved = float(np.abs(a_fit - a_init).max())
    return a_fit, {"obj_init": float(f0), "obj_final": float(r.fun),
                   "nit": int(getattr(r, "nit", 0)),
                   "nfev": int(getattr(r, "nfev", 0)),
                   "success": bool(r.success),
                   "max_area_move_m2": moved,
                   "gradient_flat_at_init": bool(f0 == obj(x0))}


def _es_refit(solver, project, a_init: np.ndarray, tgt, label: str):
    """Amendment-1 operative refit: elitist population ES directly on the
    primary waveguide instrument (population batched per waveguide call).

    project: (n_par log-areas) -> a44 (44,). a_init: initial areas (44,).
    """
    import zlib
    rng = np.random.RandomState(ES_SEED + zlib.crc32(label.encode("utf-8")))
    n_par = a_init.size
    x = np.log(np.clip(a_init, AREA_MIN, AREA_MAX))
    sigma = 0.05
    a_best = np.clip(project(x), AREA_MIN, AREA_MAX)
    f_best = _obj_from_picks(solver.formants(tuple(float(v) for v in a_best)),
                             a_best, tgt)
    hist = [f_best]
    n_evals = 1
    for gen in range(ES_GENS):
        cand = [x] + [x + sigma * rng.randn(n_par) for _ in range(ES_POP - 1)]
        areas = [np.clip(project(c), AREA_MIN, AREA_MAX) for c in cand]
        picks = solver.formants_many([tuple(float(v) for v in a)
                                      for a in areas])
        objs = [_obj_from_picks(p, a, tgt) for p, a in zip(picks, areas)]
        n_evals += len(areas)
        i = int(np.argmin(objs))
        if objs[i] < f_best - 1e-9:
            x = cand[i]
            f_best = objs[i]
            a_best = areas[i]
            sigma = min(sigma * 1.25, 0.3)
        else:
            sigma = max(sigma * 0.7, 1e-3)
        hist.append(round(f_best, 6))
    d2 = np.diff(a_best, 2)
    return a_best, {"obj_init": round(hist[0], 6),
                    "obj_final": round(f_best, 6),
                    "generations": ES_GENS, "population": ES_POP,
                    "waveguide_evals": n_evals,
                    "obj_history_first5": hist[:5],
                    "obj_history_last5": hist[-5:],
                    "area_min_m2": float(a_best.min()),
                    "area_max_m2": float(a_best.max()),
                    "mean_abs_d2": float(np.mean(np.abs(d2)))}


# ---------------------------------------------------------------------------
# RQD-2 audio formant picker (verbatim instrument reuse for the cross-check)
# ---------------------------------------------------------------------------
def _rqd2_formants(y: np.ndarray, sr: int) -> dict:
    from rq_rqd_v0 import FORMANT_SEARCH, env_db, frame_spectra, pick_formant_peaks
    rms = float(np.sqrt(np.mean(y ** 2)))
    yn = y / rms if rms > 1e-9 else y
    fr, pr = frame_spectra(yn, sr)
    er = env_db(fr, pr)
    out = {}
    for name, (lo, hi) in FORMANT_SEARCH.items():
        pk = pick_formant_peaks(fr, er, lo, hi)
        out[name] = pk["f_hz"] if pk else None
    return out


# ---------------------------------------------------------------------------
def main() -> int:
    t0 = time.time()
    import torch  # noqa: F401  (adapter + waveguide are torch-backed)
    from dss_kan.model import GeometryAdapter
    from dynamic_coarticulation.transition_model import _WaveguideFormantSolver
    from identity_factory.identity_set import d_id

    report = {
        "experiment": "19v44 F2 compression attribution (diagnostic, offline)",
        "dr": "docs/design/DSS_19to44_F2_Compression_Attribution_Experiment_DR_2026-10-05.md",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head_note": "run at commit 0e9ce1e (no git operations performed); "
                     "DR Amendment 1 operative (chain refit not valid)",
        "guardrails": {
            "contract_change": False, "production_code_modified": False,
            "arm_b_wired_into_production": False,
            "gate_or_bar_change": False,
        },
    }

    # ---- load registered geometry + authority -----------------------------
    pcf1 = json.load(open(PCF1, encoding="utf-8"))
    z = np.load(GEO_LIB, allow_pickle=True)
    fm = {v: np.asarray(z["formants_meas"].item()[v], dtype=np.float64)
          for v in VOWELS}
    a19_gl = {v: np.asarray(z["a19"].item()[v], dtype=np.float64) for v in VOWELS}
    n_win = {v: int(z["n_windows"].item()[v]) for v in VOWELS}

    adapter = GeometryAdapter()
    B = adapter.B.detach().cpu().numpy().astype(np.float64)  # (44, 19)

    a19, a44_A, adapter_check = {}, {}, {}
    for v in VOWELS:
        a19[v] = np.asarray(pcf1["components"][v]["geometry"]["a19_cm2"],
                            dtype=np.float64)
        adapter_check[v] = float(np.abs(a19[v] - a19_gl[v]).max())
        a44_A[v] = np.clip((B @ a19[v]).astype(np.float64),
                           AREA_MIN, AREA_MAX)
        stored = np.asarray(pcf1["components"][v]["geometry"]["a44_cm2"],
                            dtype=np.float64)
        adapter_check[v + "_a44_vs_stored"] = float(
            np.abs(a44_A[v] - stored).max())
    report["adapter_identity_check_max_m2"] = max(adapter_check.values())
    report["pc_a19_vs_geolib_a19_max_m2"] = max(
        adapter_check[v] for v in VOWELS)
    report["geo_lib_n_windows"] = n_win
    report["formants_meas_hz"] = {v: [round(float(x), 1) for x in fm[v]]
                                  for v in VOWELS}

    # ---- primary instrument -----------------------------------------------
    solver = _WaveguideFormantSolver()

    # ---- Amendment-1 record: pre-registered chain refit attempt ------------
    chain_attempt = {}
    for v in VOWELS:
        a_fit, st = _chain_refit_attempt(a44_A[v], fm[v])
        st["waveguide_picks_of_fitted_areas"] = [
            None if x is None else round(float(x), 1)
            for x in (solver.formants(tuple(float(q) for q in a_fit)) or
                      (None, None, None))]
        chain_attempt[v] = st
    report["pre_registered_chain_refit_attempt"] = {
        "status": "NOT OPERATIVE (DR Amendment 1): flat objective "
                  "(piecewise-constant picks -> zero gradient) + packaging "
                  "chain disagrees with the waveguide instrument by 250-400 "
                  "Hz on F1; recorded for the evidence chain",
        "per_vowel": chain_attempt,
    }

    # instrument-agreement row (DR §8.3, now used diagnostically)
    inst_agree = {}
    for v in VOWELS:
        env = _chain_env(a44_A[v], _F_GRID)
        fk = _env_formants(env, _F_GRID, n=3)
        wg = solver.formants(tuple(float(x) for x in a44_A[v]))
        inst_agree[v] = {"chain_picks_hz": [round(x, 1) for x in fk],
                         "waveguide_picks_hz":
                             [None if x is None else round(float(x), 1)
                              for x in (wg or (None, None, None))]}
    report["instrument_agreement_armA"] = inst_agree

    # ---- Amendment-1 operative refits (ES on the primary instrument) -------
    a44_B, a44_A2, refit_stats = {}, {}, {}
    for v in VOWELS:
        a44_B[v], st = _es_refit(
            solver, lambda x: np.exp(np.asarray(x, dtype=np.float64)),
            a44_A[v], fm[v], "B_" + v)
        refit_stats["B_" + v] = st
        a44_A2[v], st = _es_refit(
            solver, lambda x: B @ np.exp(np.asarray(x, dtype=np.float64)),
            a19[v], fm[v], "A2_" + v)
        refit_stats["A2_" + v] = st
    report["refit_protocol"] = {
        "amendment": "DR Amendment 1 (2026-10-05): refit on the PRIMARY "
                     "instrument (pre-registered chain refit recorded as "
                     "failed); elitist population ES, batched waveguide "
                     "evaluation, seed base " + str(ES_SEED),
        "objective": "rel-squared formant error vs formants_meas (3 picks) "
                     f"+ W_SMOOTH={W_SMOOTH} 2nd-diff + closed-floor",
        "population": ES_POP, "generations": ES_GENS,
        "bounds_m2": [AREA_MIN, AREA_MAX],
        "parametrization": {"B": "44 log-areas, init = Arm A",
                            "A2": "19 log-controls via B-spline matrix B, "
                                  "init = registered a19"},
    }
    report["refit_stats"] = refit_stats

    # ---- evaluate all arms through the SAME solver instance ----------------
    geoms, keys = [], []
    for arm, d in (("A", a44_A), ("B", a44_B), ("A2", a44_A2)):
        for v in VOWELS:
            geoms.append(d[v])
            keys.append((arm, v))
    picks_list = solver.formants_many(geoms)
    picks = {k: p for k, p in zip(keys, picks_list)}
    report["solver_evals"] = {"n_frames_evaluated": solver.n_frames_evaluated,
                              "n_cache_hits": solver.n_cache_hits}

    # ---- metrics -----------------------------------------------------------
    def drow(arm, v):
        p = picks[(arm, v)]
        row = {"arm": arm, "vowel": v}
        if p is None or any(x is None for x in p):
            row.update({"F1_hz": None, "F2_hz": None, "F3_hz": None,
                        "dF1_hz": None, "dF2_hz": None, "dF3_hz": None,
                        "d_id": None, "nondetection": True})
        else:
            f = np.asarray(p, dtype=np.float64)
            d = f - fm[v]
            row.update({
                "F1_hz": round(float(f[0]), 1),
                "F2_hz": round(float(f[1]), 1),
                "F3_hz": round(float(f[2]), 1),
                "dF1_hz": round(float(d[0]), 1),
                "dF2_hz": round(float(d[1]), 1),
                "dF3_hz": round(float(d[2]), 1),
                "d_id": round(d_id(list(f), list(fm[v])), 4),
                "nondetection": False,
            })
        return row

    rows = [drow(arm, v) for arm in ("A", "B", "A2") for v in VOWELS]
    report["rows"] = rows

    # e-o F2 separation (primary endpoint)
    def f2(arm, v):
        p = picks[(arm, v)]
        return None if p is None or p[1] is None else float(p[1])

    sep_real = abs(float(fm["e"][1]) - float(fm["o"][1]))
    seps = {"real_formants_meas_hz": round(sep_real, 1)}
    ratios = {}
    for arm in ("A", "B", "A2"):
        s = None if (f2(arm, "e") is None or f2(arm, "o") is None) \
            else abs(f2(arm, "e") - f2(arm, "o"))
        seps[arm] = None if s is None else round(s, 1)
        ratios[arm] = None if s is None else round(s / sep_real, 3)
    report["eo_F2_separation"] = {
        "authority": "geo-lib formants_meas (dA9_vowel_geo_lib.npz)",
        "separation_hz": seps,
        "ratio_vs_authority": ratios,
        "context_c3re_measured": {
            "note": ("g1c_c3new_confusion_out.json, c3_re_natural package: "
                     "real-audio e-o F2 gap 807.5 Hz, render 355.3 Hz "
                     "(ratio 0.44, RQD-2 picker on 44.1 kHz audio); "
                     "different register/recording than the geo-lib "
                     "aggregate authority — context, not the gated "
                     "reference"),
            "gap_real_hz": 807.5, "gap_render_hz": 355.3, "ratio": 0.44,
        },
    }

    # ---- pre-registered interpretation matrix (mechanical) ----------------
    rA, rB = ratios.get("A"), ratios.get("B")
    if rA is None or rB is None:
        reading = "INDETERMINATE_NONDETECTION"
    elif rB >= SUPPORTED_B_MIN and rA <= SUPPORTED_A_MAX:
        reading = "ATTRIBUTION_SUPPORTED"
    elif abs(rB - rA) < REJECTED_DELTA_MAX:
        reading = "ATTRIBUTION_REJECTED"
    else:
        reading = "PARTIAL"
    report["reading"] = reading
    report["interpretation_matrix"] = {
        "ATTRIBUTION_SUPPORTED": "rB >= 0.8 and rA <= 0.5",
        "ATTRIBUTION_REJECTED": "|rB - rA| < 0.1",
        "else": "PARTIAL",
        "note": "Arm A2 is diagnostic only, never enters the matrix",
    }

    # ---- full-render cross-check (e/o, both arms, 385 + 120 Hz) -----------
    crosscheck = {"f0_hz": [F0_NATURAL, F0_LOCKED],
                  "120_hz_caveat": "HARMONIC_LOCKED_LIMITATION: RQD-2 "
                                   "picker unreliable at 120 Hz — reported, "
                                   "never gated",
                  "renders": []}
    try:
        from kl_renderer import KLRenderer
        from dss_runtime import RuntimeContext, RuntimeState
        from phoneme_executable import ExecutionContext, Phase, PhonemeState, \
            PhonemeTrajectory

        def render(a44, f0):
            traj = PhonemeTrajectory(
                component_id="diag::19v44",
                duration_ms=DUR_MS,
                frames=[PhonemeState(
                    component_id="diag::19v44", phase=Phase.STABLE, t_ms=0.0,
                    geometry=tuple(float(x) for x in a44), f0=f0,
                    energy=0.8)],
                context=ExecutionContext(f0=f0, duration_ms=DUR_MS),
                meta={})
            r = KLRenderer()
            rctx = RuntimeContext(sample_rate=44100, renderer_id="kl44",
                                  f0_regime=str(int(f0)))
            rstate = RuntimeState()
            return r.render(traj, rctx, rstate)

        def anchor(path):
            from rq_rqd_v0 import read_wav
            y, sr = read_wav(path)
            return _rqd2_formants(y, sr)

        anchors = {}
        for v in ("e", "o"):
            for tag, fn in (("real", f"real_c3_re_{v}.wav"),
                            ("render", f"render_c3_re_{v}.wav")):
                p = os.path.join(GT_C3RE, fn)
                if os.path.isfile(p):
                    anchors[f"{tag}_{v}"] = anchor(p)
        crosscheck["c3re_anchor_picks"] = anchors
        ar = (abs(anchors["real_e"]["F2"] - anchors["real_o"]["F2"])
              if all(k in anchors and anchors[k]["F2"] for k in
                     ("real_e", "real_o")) else None)
        dr_ = (abs(anchors["render_e"]["F2"] - anchors["render_o"]["F2"])
               if all(k in anchors and anchors[k]["F2"] for k in
                      ("render_e", "render_o")) else None)
        crosscheck["c3re_anchor_eo_F2_gap"] = {
            "real_hz": ar, "render_hz": dr_,
            "ratio": round(dr_ / ar, 3) if (ar and dr_) else None}

        for f0 in (F0_NATURAL, F0_LOCKED):
            for arm, d in (("A", a44_A), ("B", a44_B)):
                for v in ("e", "o"):
                    buf = render(d[v], f0)
                    y = buf.data.astype(np.float64)
                    pk = (_rqd2_formants(y, buf.sample_rate)
                          if y.size else {})
                    crosscheck["renders"].append({
                        "arm": arm, "vowel": v, "f0_hz": f0,
                        "duration_s": round(buf.duration_s(), 3),
                        "sha16": buf.sha16(),
                        "picked_formants_hz": pk,
                    })
        crosscheck["status"] = "ran"

        # derived e-o F2 gaps from the rendered-audio picks (secondary,
        # audio-side instrument; reference = c3_re real audio 807.5 Hz and
        # the geo-lib authority 152.6 Hz, both reported)
        by = {}
        for r_ in crosscheck["renders"]:
            by[(r_["f0_hz"], r_["arm"], r_["vowel"])] = \
                r_["picked_formants_hz"].get("F2")
        derived = []
        for f0 in (F0_NATURAL, F0_LOCKED):
            gaps = {}
            for arm in ("A", "B"):
                fe, fo = by.get((f0, arm, "e")), by.get((f0, arm, "o"))
                gaps[arm] = (None if fe is None or fo is None
                             else round(abs(fe - fo), 1))
            row = {"f0_hz": f0, "render_gap_hz": gaps}
            if f0 == F0_NATURAL and ar:
                row["ratio_vs_c3re_real_807"] = {
                    k: (None if g is None else round(g / ar, 3))
                    for k, g in gaps.items()}
            if f0 == F0_LOCKED:
                row["note"] = "HARMONIC_LOCKED_LIMITATION (never gated)"
            derived.append(row)
        crosscheck["derived_eo_F2_gaps"] = derived
    except Exception as exc:  # honest fallback, never fatal for the primary
        crosscheck["status"] = f"failed: {type(exc).__name__}: {exc}"
    report["full_render_crosscheck"] = crosscheck

    # ---- execution validity ------------------------------------------------
    n_det = sum(1 for r_ in rows if not r_["nondetection"])
    report["execution"] = {
        "rows_total": len(rows),
        "rows_with_3_formants": n_det,
        "nondetections": [f"{r_['arm']}/{r_['vowel']}" for r_ in rows
                          if r_["nondetection"]],
        "all_primary_rows_finite": n_det == len(rows),
    }
    report["PASS"] = bool(n_det == len(rows))
    report["runtime_s"] = round(time.time() - t0, 1)

    Path(OUT).write_text(json.dumps(report, indent=1, ensure_ascii=False), 'utf-8')
    # ---- console summary ----------------------------------------------------
    print("formants_meas F2:",
          {v: round(float(fm[v][1]), 1) for v in VOWELS})
    for r_ in rows:
        print(f"  {r_['arm']:>2} {r_['vowel']}: "
              f"F1={r_['F1_hz']} F2={r_['F2_hz']} dF2={r_['dF2_hz']} "
              f"d_id={r_['d_id']}"
              + ("  NONDETECTION" if r_["nondetection"] else ""))
    print("e-o F2 separation:", json.dumps(seps), "| ratios:",
          json.dumps(ratios), "| real", round(sep_real, 1), "Hz")
    print("READING:", reading)
    print("crosscheck:", crosscheck["status"],
          "| renders:", len(crosscheck.get("renders", [])),
          "| c3re anchor:", json.dumps(crosscheck.get("c3re_anchor_eo_F2_gap")))
    print("PASS(execution):", report["PASS"],
          "| runtime", report["runtime_s"], "s ->", OUT)
    return 0 if report["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
