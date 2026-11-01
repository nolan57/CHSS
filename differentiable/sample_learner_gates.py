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
