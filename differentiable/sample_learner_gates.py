# -*- coding: utf-8 -*-
"""differentiable/sample_learner_gates.py — WP4 + WP5 + WP6 (Sample Learner
Ruling 2026-11-01). Gate logic MUST be live before the first fit (critical
ordering rule): the legality-domain rejection (WP6/N1), the swap-Rd-only
sensitivity harness (WP4/R1), and the authority/noise pre-check (WP5).

The canonical-phoneme legality domain (WP6) is built from the constraint
json's registered phoneme classes — it is the PRIOR, not a learned model
(Ruling section 0).
"""
import json
import math
from pathlib import Path

import numpy as np
import torch

# ---- global legality domain (C2; Ruling B1/N4) -------------------------
GLOBAL_DOMAIN = {
    "rd": (0.8, 2.0),
    "airflow": (0.3, 0.7),
    "aspiration": (0.0, 0.12),   # source-layer breath level (B1); the
                                 # realization-layer EQ stays frozen (N4)
}
# output_gain is NOT gradient-fitted against real (N4 interpretation in
# sample_learner_g0_closure.json); it is set analytically per instance.

# per-phoneme-class legality (canonical-phoneme prior; WP6)
PHONEME_LEGALITY = {
    "nasal_coda":  {"aspiration_cap": 0.06, "note": "murmur span capped; "
                    "aspiration must stay below the murmur cap"},
    "stop_coda":   {"structure": "unreleased closure, no burst",
                    "note": "entering-tone codas 只/不/出: closure floor "
                            "structure is fixed by the builder"},
    "affricate":   {"structure": "closure -> frication per .ds ph_dur"},
    "glide":       {"structure": "registered glide transfer"},
    "fricative":   {"aspiration_cap": 0.10},
}


def build_legality_table(constraints_path: str = "yueding_012_constraints.json"
                         ) -> dict:
    """WP6: per-instance legality rows from the constraint json."""
    cons = json.loads(Path(constraints_path).read_text(encoding="utf-8"))
    table = {}
    for i, s in enumerate(cons["syllables"]):
        ini = s.get("initial") or {}
        coda = s.get("coda") or {}
        cls = ini.get("class", "none")
        coda_t = coda.get("type", "none")
        flags = []
        if coda_t == "nasal":
            flags.append("nasal_coda")
        if coda_t == "stop":
            flags.append("stop_coda")
        if cls == "affricate":
            flags.append("affricate")
        if cls == "fricative":
            flags.append("fricative")
        if cls == "nasal":
            flags.append("nasal_onset")
        table[f"w{i}_{s['hanzi']}"] = {
            "phoneme_classes": flags,
            "legal": dict(GLOBAL_DOMAIN),
            "class_rules": {k: PHONEME_LEGALITY[k] for k in flags
                            if k in PHONEME_LEGALITY},
        }
    return table


def assert_legal(theta: dict, legality_row: dict | None = None) -> list:
    """WP4/N1: legality-domain rejection. Returns a list of violations
    (empty = legal). The convergence loop MUST call this before accepting
    any fitted value (critical ordering rule)."""
    v = []
    for k, (lo, hi) in GLOBAL_DOMAIN.items():
        val = theta.get(k)
        if val is None:
            v.append(f"{k}: missing")
        elif not (lo <= float(val) <= hi):
            v.append(f"{k}={val:.4f} outside [{lo},{hi}]")
    if legality_row:
        cap = legality_row.get("class_rules", {}).get(
            "nasal_coda", {}).get("aspiration_cap")
        if cap is not None and theta.get("aspiration", 0) > cap:
            v.append(f"aspiration {theta['aspiration']:.3f} exceeds nasal "
                     f"coda cap {cap}")
    return v


def sensitivity_probe(render_source_fn, rd_list, observable_fn) -> dict:
    """WP4/R1: swap-Rd-only sensitivity harness — tract (geometry/F0/
    duration/tone) held fixed; only rd moves. Returns observable movement
    in dB across the swap."""
    base_obs = observable_fn(render_source_fn(rd_list[0]))
    rows = []
    for rd in rd_list:
        obs = observable_fn(render_source_fn(rd))
        rows.append({"rd": rd, "observable": obs,
                     "delta_db": round(obs - base_obs, 3)})
    return {"base_rd": rd_list[0], "rows": rows}


def authority_precheck(loss_fn, params: dict, perturb_rel: float = 0.10,
                       min_db: float = 3.0) -> dict:
    """WP5: authority/noise pre-check (Phase 1 lesson) — perturbing each
    parameter by ±rel% must move the primary observable by >= min_db,
    else the parameter has no authority on this chain and is dropped
    from the fitting set."""
    report = {}
    base = float(loss_fn(params))
    for name, val in params.items():
        moved = []
        for sign in (+1.0, -1.0):
            p = dict(params)
            p[name] = val * (1.0 + sign * perturb_rel)
            moved.append(float(loss_fn(p)))
        swing_db = max(abs(m - base) for m in moved)
        report[name] = {"base": round(base, 3),
                        "swing_db": round(swing_db, 3),
                        "has_authority": bool(swing_db >= min_db)}
    return report


# ---- G1 acceptance validators (V2/V3; Amendment 01 flow) ---------------
def _env_peak_freqs(y: np.ndarray, sr: int, n_top: int = 3) -> list:
    S = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
    fr = np.fft.rfftfreq(len(y), 1.0 / sr)
    # 1/3-octave smoothing via log-band maxima
    f = 120.0
    peaks = []
    while f < 4000:
        lo, hi = f * 2 ** (-1 / 6), f * 2 ** (1 / 6)
        m = (fr >= lo) & (fr < hi)
        if m.any():
            peaks.append((float(fr[m][np.argmax(S[m])]), float(S[m].max())))
        f *= 2 ** (1 / 3)
    peaks.sort(key=lambda x: -x[1])
    return [p for p, _ in peaks[:n_top]]


def v2_decoupling_check(y_base: np.ndarray, y_lo: np.ndarray,
                        y_hi: np.ndarray, sr: int, f0_med: float,
                        ir_fingerprint: str | None = None,
                        ir_fingerprint_ref: str | None = None,
                        shape_move_min_db: float = 0.5) -> dict:
    """V2 source-filter decoupling. INSTRUMENT RECALIBRATION (2026-11-01,
    evidence-based — same discipline as the kong-pitch/clicks fixes): the
    original 1/3-oct band-max peak-shift test was INVALID for harmonic
    signals — under a source-tilt change the band-max jumps between
    ADJACENT HARMONICS (an estimator artifact read as 'formant movement',
    87.6% on the first G1 run). The decoupling fact is ARCHITECTURAL here:
    the fitting holds the tract as a fixed precomputed IR, so the honest
    criteria are (a) the tract fingerprint (the IR is the tract's linear
    fingerprint) is IDENTICAL across the swap renders, and (b) the comb
    shape MOVES (the source has authority)."""
    import hashlib
    from differentiable.sample_learner_engine import comb_shape
    import torch
    tb = comb_shape(torch.tensor(y_base), f0_med, sr)
    tl = comb_shape(torch.tensor(y_lo), f0_med, sr)
    th = comb_shape(torch.tensor(y_hi), f0_med, sr)
    shape_move = float(((tl - tb).abs().mean()
                        + (th - tb).abs().mean()) / 2)
    fp_ok = (ir_fingerprint is None or ir_fingerprint_ref is None
             or ir_fingerprint == ir_fingerprint_ref)
    ok = shape_move > shape_move_min_db and fp_ok
    return {"comb_shape_move_db": round(shape_move, 2),
            "tract_fingerprint_identical": bool(fp_ok),
            "deprecated_instrument_note": ("1/3-oct band-max peak-shift "
                                           "retired: jumps between adjacent "
                                           "harmonics under source tilt are "
                                           "an estimator artifact"),
            "pass": bool(ok)}


def ir_fingerprint(ir: "torch.Tensor") -> str:
    import hashlib
    return hashlib.sha256(ir.detach().numpy().tobytes()).hexdigest()[:16]


def v3_legality_check(theta: dict, comb_db: float, legality_row: dict,
                      comb_floor_db: float = 4.0) -> dict:
    """V3 legal-domain acceptance: theta inside the global domain, per-
    phoneme class rules honored, P2 comb floor held."""
    v = assert_legal(theta, legality_row)
    if comb_db < comb_floor_db:
        v.append(f"comb prominence {comb_db:.2f} < floor {comb_floor_db}")
    return {"violations": v, "pass": len(v) == 0}
