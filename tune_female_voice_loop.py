# -*- coding: utf-8 -*-
"""tune_female_voice_loop: closed-loop voice-quality tuning (R7 stage 2).

The loop the principal asked for (2026-10-31): 渲染 -> 与真人的声学距离
测量 -> 调参 -> 再渲染. Stage 1 (analyze_voice_distance.py) measured the
R6 residual: the spectral envelope is already matched (LTAS L1 2.6 dB)
but the SOURCE character is not —

  shimmer       6.6% vs real 11.9%  (flat amplitude = pressed delivery)
  voiced_frac   0.93 vs 0.79        (no natural decay between syllables)
  HNR           9.2 vs 11.2 dB      (render ALREADY noisier -> aspiration
                                    must go DOWN, not up)
  comb/LTAS     near-matched        (EQ did its job)

This tuner runs coordinate descent over the realization knobs that move
exactly those axes, evaluating each candidate through the FULL chain
(render -> LTAS match -> RMS match -> metrics), with an oracle-relative
objective against real.wav:

  J = ltas_l1 + 0.5|dShimmer| + 0.5|dHNR| + 5|dVoicedFrac| + 0.25|dComb|

All knobs are additive seams whose defaults are the shipped values
(byte-identical inert, verified); the tuner's chosen values land in
render_female_ab.PARAMS as the R7 realization. The listener's A/B
remains the accept/reject authority — this loop only proposes.

Knobs (all realization-level; geometry/source/waveguide untouched):
  lf_tn          Rosenberg closing phase — looser = warmer (the
                 plosive-DR BLOCK covers only tightening)
  lf_shimmer     cycle-to-cycle amplitude perturbation (lf_flow_f0t)
  f0t_aspiration breath-noise level on the F0(t) song path
  note_swell     nucleus tail decay (build_yue_song)

Run:  python -X utf8 tune_female_voice_loop.py
Out:  yueding_012_render/female_voice_tune_out.json (trace + best)
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

import render_female_ab as rf
from analyze_voice_distance import voice_metrics

SR = rf.SR
OUT_DIR = rf.OUT_DIR

# start = R7 values; grid re-centered by the 2026-10-31 literature audit
# (voice_quality_audit_out.json): the R7 objective was mis-specified — the
# listener's 费力/胸口压气 verdict maps to the PRESSED-BREATHY axis
# (H1-H2: real +10.75 dB vs render +18.7) and chest-heavy low-band share,
# NOT to cycle shimmer/HNR. New knobs: lf_tp (open quotient — the H1-H2
# lever), slow-mode shimmer (replaces the rough per-cycle white).
KNOBS = {
    "lf_tp": [0.40, 0.50, 0.55],
    "lf_tn": [0.15, 0.25],
    "lf_shimmer": [0.0, 0.05, 0.10],
    "f0t_aspiration": [0.02, 0.05],
    "note_swell": [0.0, 0.25, 0.45],
}
# literature-grounded objective (Klatt&Klatt/Hanson H1-H2 axis first)
WEIGHTS = {"h1h2": 1.0, "ltas": 1.0, "tilt": 0.5, "hnr": 0.5,
           "shimmer": 0.3, "voiced": 5.0, "comb": 0.25}


def objective(m_real: dict, m_rend: dict) -> tuple[float, dict]:
    d = {}
    a, b = np.array(m_real["ltas_bands_db"]), np.array(m_rend["ltas_bands_db"])
    d["ltas_l1_db"] = float(np.abs(a - b).mean())
    d["d_h1h2"] = abs(m_rend["h1_h2_db"] - m_real["h1_h2_db"])
    d["d_tilt"] = abs(m_rend["tilt_db_per_oct"] - m_real["tilt_db_per_oct"])
    d["d_hnr"] = abs(m_rend["hnr_proxy_db"] - m_real["hnr_proxy_db"])
    d["d_shimmer"] = abs(m_rend["shimmer_pct"] - m_real["shimmer_pct"])
    d["d_voiced"] = abs(m_rend["voiced_frac"] - m_real["voiced_frac"])
    d["d_comb"] = abs(m_rend["comb_prominence_db"]
                      - m_real["comb_prominence_db"])
    J = (WEIGHTS["h1h2"] * d["d_h1h2"]
         + WEIGHTS["ltas"] * d["ltas_l1_db"]
         + WEIGHTS["tilt"] * d["d_tilt"]
         + WEIGHTS["hnr"] * d["d_hnr"]
         + WEIGHTS["shimmer"] * d["d_shimmer"]
         + WEIGHTS["voiced"] * d["d_voiced"]
         + WEIGHTS["comb"] * d["d_comb"])
    return float(J), {k: round(v, 3) for k, v in d.items()}


def evaluate(cons: dict, real: np.ndarray, m_real: dict,
             p: dict) -> tuple[float, dict, dict]:
    params = {k: v for k, v in p.items() if k != "note_swell"}
    y = rf.render_off_matched(cons, params, p["note_swell"], real)
    if not np.isfinite(y).all() or np.abs(y).max() < 1e-6:
        return float("inf"), {}, {"metrics": None}
    m = voice_metrics(y, SR)
    J, d = objective(m_real, m)
    return J, d, {"metrics": {k: v for k, v in m.items()
                              if k != "ltas_bands_db"}}


def main() -> int:
    cons = json.loads(Path("yueding_012_constraints.json").read_text(
        encoding="utf-8"))
    real, _ = rf.load_wav_any(OUT_DIR / "real.wav")
    m_real = voice_metrics(real, SR)

    best = dict(rf.PARAMS, note_swell=rf.NOTE_SWELL)
    trace = []
    t0 = time.time()
    J, d, extra = evaluate(cons, real, m_real, best)
    print(f"baseline J={J:.2f} {d} params={best}")
    trace.append({"params": dict(best), "J": round(J, 3), "dist": d,
                  **extra})
    best_J = J

    for sweep in (1, 2):
        for knob, grid in KNOBS.items():
            cands = grid if sweep == 1 else \
                sorted({best[knob],
                        best[knob] + (grid[1] - grid[0]) / 2,
                        best[knob] - (grid[1] - grid[0]) / 2})
            cands = [c for c in cands
                     if min(grid) - 1e-9 <= c <= max(grid) + 1e-9]
            for c in cands:
                if abs(c - best[knob]) < 1e-9:
                    continue
                p = dict(best, **{knob: c})
                J, d, extra = evaluate(cons, real, m_real, p)
                tag = " *BEST*" if J < best_J else ""
                print(f"s{sweep} {knob}={c:.3f}  J={J:.2f} {d}{tag} "
                      f"[{time.time() - t0:.0f}s]")
                trace.append({"params": dict(p), "J": round(J, 3),
                              "dist": d, **extra})
                if J < best_J:
                    best_J, best = J, p

    out = {
        "objective": "1.0|dH1H2| + 1.0·ltas_l1 + 0.5|dTilt| + 0.5|dHNR| "
                     "+ 0.3|dShimmer| + 5|dVoiced| + 0.25|dComb| "
                     "(vs real.wav, matched OFF render; literature-grounded "
                     "after the R7 mis-specification)",
        "weights": WEIGHTS,
        "knob_grids": KNOBS,
        "n_evals": len(trace),
        "wall_s": round(time.time() - t0, 1),
        "best": {"params": best, "J": round(best_J, 3)},
        "trace": trace,
    }
    Path(OUT_DIR / "female_voice_tune_out.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"BEST J={best_J:.2f} params={best}")
    print("out ->", OUT_DIR / "female_voice_tune_out.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
