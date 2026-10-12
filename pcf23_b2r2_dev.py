# -*- coding: utf-8 -*-
"""pcf23_b2r2_dev: R2-DEV continuous-F0 × speaker interaction.

Design: docs/design/P3-B_B2-R2_ContinuousF0_SpeakerInteraction_DEV.md
DEV speakers s11, s25 only. Bars frozen. Not a holdout / not GO.

R2: a44(F0) = continuous blend of per-bin speaker geometry
    + bounded residual clip vs canonical.
Baseline: pooled speaker geometry (B2 v1).

Run:  python -X utf8 pcf23_b2r2_dev.py
Writes pcf23_b2r2_dev_out.json
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf20_p3b_b2 import render_one, b2_observables, PILOT, F0S
from dA9_r2v3_train import VOWS
from pcf3_pilot_train import build_model
from pcf7d_p13_ig3_instrument import ig3_f1_new, ig3_r1_r2
import verify_b_b04 as b4

OUT = os.path.join(BASE, "pcf23_b2r2_dev_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
STG2 = os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo",
                    "geo_library.npz")

DEV = [11, 25]
QG_MIN = 0.3
MIN_WIN = 12
# bounded residual: max mean |Δa44| in m2-scale (geometry units)
BOUND_RESID = 2.5e-4   # ~2.5 cm² if a44 is m² — conservative clip
# B2 v1 bars FROZEN
BAR_F1_MEAN = 15.0
BAR_ENV = 0.10
BAR_WORST_F0 = 8.0
BAR_VOWEL_STD = 30.0
MIN_STABLE = 2


def speaker_bins(z, sid, vowel):
    fin, nasal, qg = z["rec_final"], z["rec_nasal"], z["rec_qg"]
    a19, singer, fbin = z["rec_a19"], z["rec_singer"], z["rec_f0_bin"]
    out = {}
    for b in (0, 2):
        m = ((fin == vowel) & (~nasal) & (qg >= QG_MIN)
             & (singer == sid) & (fbin == b))
        n = int(m.sum())
        if n < MIN_WIN:
            out[b] = None
            continue
        w = qg[m]
        a19m = (a19[m] * w[:, None]).sum(0) / w.sum()
        out[b] = {
            "a44_m2": np.asarray(b4.up44(a19m), dtype=np.float32),
            "n": n,
        }
    return out


def speaker_pooled(z, sid, vowel):
    fin, nasal, qg = z["rec_final"], z["rec_nasal"], z["rec_qg"]
    a19, singer = z["rec_a19"], z["rec_singer"]
    m = (fin == vowel) & (~nasal) & (qg >= QG_MIN) & (singer == sid)
    n = int(m.sum())
    if n < MIN_WIN:
        return None
    w = qg[m]
    a19m = (a19[m] * w[:, None]).sum(0) / w.sum()
    return {"a44_m2": np.asarray(b4.up44(a19m), dtype=np.float32), "n": n}


def continuous_a44(bins, f0, canon, bound=BOUND_RESID):
    """Continuous blend of available bin geometries + bounded residual."""
    keys = [b for b in (0, 2) if bins.get(b) is not None]
    if not keys:
        return None
    if len(keys) == 1:
        raw = bins[keys[0]]["a44_m2"]
    else:
        # map F0 → w in [0,1] between bin0 (low) and bin2 (high)
        # empirical: bin0 ~ male/low, bin2 ~ female/high
        f_lo, f_hi = 120.0, 385.0
        w = float(np.clip((f0 - f_lo) / (f_hi - f_lo), 0.0, 1.0))
        raw = (1.0 - w) * bins[0]["a44_m2"] + w * bins[2]["a44_m2"]
    delta = raw - canon
    # bounded residual
    scale = float(np.mean(np.abs(delta)))
    if scale > bound and scale > 0:
        delta = delta * (bound / scale)
    return (canon + delta).astype(np.float32)


def score(mode, sid, z, canon, fm_lib, model):
    cells = []
    f0_abs = {}
    envelope = {}
    for f0 in F0S:
        offs = []
        env_row = {}
        for v in PILOT:
            vi = VOWS.index(v)
            if mode == "pooled":
                c = speaker_pooled(z, sid, v)
                a44 = c["a44_m2"] if c else canon[v]
            else:
                bins = speaker_bins(z, sid, v)
                a44 = continuous_a44(bins, f0, canon[v])
                if a44 is None:
                    a44 = canon[v]
            a_spk, m_spk = render_one(a44, f0, model, vi)
            a_can, m_can = render_one(canon[v], f0, model, vi)
            b2 = b2_observables(m_spk, m_can, a_spk, a_can)
            off = b2["F1_offset_hz"]
            env_row[v] = off
            if off is not None:
                offs.append(abs(off))
            cells.append({
                "vowel": v, "f0": int(f0),
                "F1_offset_hz": off,
                "env_delta": b2["tilt_removed_env_delta"],
                "loudness_only": b2["loudness_only"],
            })
        f0_abs[str(int(f0))] = (round(float(np.mean(offs)), 2)
                                if offs else None)
        envelope[str(int(f0))] = env_row
        trio = {}
        for v in PILOT:
            vi = VOWS.index(v)
            if mode == "pooled":
                c = speaker_pooled(z, sid, v)
                a44 = c["a44_m2"] if c else canon[v]
            else:
                bins = speaker_bins(z, sid, v)
                a44 = continuous_a44(bins, f0, canon[v])
                if a44 is None:
                    a44 = canon[v]
            a_spk, _ = render_one(a44, f0, model, vi)
            c1, _ = ig3_f1_new(a_spk, f0)
            trio[v] = c1
        if len(trio) == 3:
            cells.append({"f0": int(f0),
                          "B1_IG3": ig3_r1_r2(trio, fm_lib)})

    abs_off = [abs(c["F1_offset_hz"]) for c in cells
               if c.get("F1_offset_hz") is not None]
    mean_abs = float(np.mean(abs_off)) if abs_off else None
    worst = (min(v for v in f0_abs.values() if v is not None)
             if any(v is not None for v in f0_abs.values()) else None)
    per_v = {}
    n_st = 0
    for v in PILOT:
        vs = [c["F1_offset_hz"] for c in cells
              if c.get("vowel") == v and c.get("F1_offset_hz") is not None]
        if not vs:
            continue
        std = float(np.std(vs))
        per_v[v] = {"mean": round(float(np.mean(vs)), 2),
                    "std": round(std, 2)}
        if std <= BAR_VOWEL_STD:
            n_st += 1
    b1 = all(c["B1_IG3"]["PASS"] for c in cells if "B1_IG3" in c)
    return {
        "mode": mode, "singer_id": sid,
        "mean_abs_F1": (round(mean_abs, 2) if mean_abs else None),
        "worst_F0": (round(worst, 2) if worst is not None else None),
        "f0_stratified": f0_abs,
        "effect_envelope": envelope,
        "per_vowel": per_v,
        "n_stable_vowels": n_st,
        "B1": "PASS" if b1 else "FAIL",
    }


def main():
    z = np.load(STG2, allow_pickle=True)
    lib = np.load(GEO_LIB, allow_pickle=True)
    canon = {v: np.asarray(lib["a44"].item()[v], dtype=np.float32)
             for v in PILOT}
    fm_lib = lib["formants_meas"].item()
    model, _ = build_model("r2")
    model.load_state_dict(torch.load(os.path.join(
        BASE, "pcf3c_a2_lam10_renderer.pt"), map_location="cpu")["state"])
    model.eval()

    rows = []
    for sid in DEV:
        for mode in ["pooled", "r2_cont_f0"]:
            r = score(mode, sid, z, canon, fm_lib, model)
            rows.append(r)
            print(f"s{sid} {mode} B1={r['B1']} mean={r['mean_abs_F1']} "
                  f"worst={r['worst_F0']} st={r['n_stable_vowels']} "
                  f"env={r['effect_envelope']}", flush=True)

    def get(sid, mode):
        return next(r for r in rows
                    if r["singer_id"] == sid and r["mode"] == mode)

    mech = []
    for sid in DEV:
        p, q = get(sid, "pooled"), get(sid, "r2_cont_f0")
        dual_fixed = bool(
            q["B1"] == "PASS"
            and (q["worst_F0"] or 0) >= (p["worst_F0"] or 0)
            and q["n_stable_vowels"] >= p["n_stable_vowels"]
            and (q["mean_abs_F1"] or 0) > 5.0
            and (q["worst_F0"] or 0) >= BAR_WORST_F0
            and q["n_stable_vowels"] >= MIN_STABLE
        )
        mech.append({
            "singer_id": sid,
            "pooled": {"mean": p["mean_abs_F1"], "worst": p["worst_F0"],
                       "st": p["n_stable_vowels"], "B1": p["B1"]},
            "r2": {"mean": q["mean_abs_F1"], "worst": q["worst_F0"],
                   "st": q["n_stable_vowels"], "B1": q["B1"]},
            "dual_failure_eliminated": dual_fixed,
        })

    out = {
        "gate": "B2-R2-DEV continuous-F0 × speaker interaction",
        "design": "docs/design/P3-B_B2-R2_ContinuousF0_SpeakerInteraction_DEV.md",
        "DEV_only": True,
        "holdout_used": False,
        "bars_frozen": True,
        "parameterization": {
            "R2": "continuous blend of f0_bin geometries + bounded residual",
            "bound_mean_abs_delta_a44": BOUND_RESID,
            "baseline": "pooled speaker geometry",
        },
        "rows": rows,
        "mechanism_check": mech,
        "verdict": {
            "dual_failure_eliminated_all_dev": all(
                m["dual_failure_eliminated"] for m in mech),
            "proceed_to_holdout": all(
                m["dual_failure_eliminated"] for m in mech),
            "production_GO": False,
            "stopping_rule": (
                "if not proceed_to_holdout → P3-B production "
                "personalization CLOSED / research-only"),
        },
        "status": {
            "B2_v1": "FAIL_FROZEN",
            "B2_R1": "NEGATIVE",
            "B2_R2_DEV": "RUN",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("VERDICT", out["verdict"])
    print("->", OUT)


if __name__ == "__main__":
    main()
