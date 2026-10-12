# -*- coding: utf-8 -*-
"""pcf21_p3b_b2_v1: P3-B B2 v1 — preregistered bars + speaker-disjoint set.

Bars frozen in docs/design/P3-B_B2_Stats_v1.md BEFORE this run.
Speakers: s11 dev, s14 prior holdout, plus s15+ disjoint holdouts
(singers with enough a/i/u windows).

Run:  python -X utf8 pcf21_p3b_b2_v1.py
Writes pcf21_p3b_b2_v1_out.json
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf20_p3b_b2 import (
    speaker_components, render_one, b2_observables, PILOT, F0S,
    ALPHA, GEO_LIB, STG2)
from dA9_r2v3_train import VOWS
from pcf3_pilot_train import build_model, load_geo_cm2
from pcf7d_p13_ig3_instrument import ig3_f1_new, ig3_r1_r2

OUT = os.path.join(BASE, "pcf21_p3b_b2_v1_out.json")

# ── PREREGISTERED (docs/design/P3-B_B2_Stats_v1.md) — do not edit after run ─────
BAR_F1_MEAN = 15.0
BAR_ENV = 0.10
BAR_LOUDNESS_ONLY = 0
BAR_WORST_F0 = 8.0
BAR_VOWEL_STD = 30.0
MIN_VOWELS_STABLE = 2
# speakers: dev + prior holdout + new disjoint
DEV = [11]
PRIOR_HOLDOUT = [14]
NEW_HOLDOUT = [1, 10, 18, 25]   # comparable window counts, disjoint
# ────────────────────────────────────────────────────────────────────


def score_speaker(label, sid, comps, canon, fm_lib, model):
    cells = []
    f0_mean_abs = {}
    for f0 in F0S:
        offs = []
        for v in PILOT:
            vi = VOWS.index(v)
            a_spk, m_spk = render_one(comps[v]["a44_m2"], f0, model, vi)
            a_can, m_can = render_one(canon[v], f0, model, vi)
            b2 = b2_observables(m_spk, m_can, a_spk, a_can)
            c_spk, _ = ig3_f1_new(a_spk, f0)
            c_can, _ = ig3_f1_new(a_can, f0)
            cells.append({
                "vowel": v, "f0": int(f0),
                "F1_offset_hz": b2["F1_offset_hz"],
                "env_delta": b2["tilt_removed_env_delta"],
                "loudness_only": b2["loudness_only"],
                "F1_spk": b2["F1_spk"], "F1_can": b2["F1_can"],
            })
            if b2["F1_offset_hz"] is not None:
                offs.append(abs(b2["F1_offset_hz"]))
        f0_mean_abs[str(int(f0))] = (
            round(float(np.mean(offs)), 2) if offs else None)
        # B1 trio
        trio = {}
        for v in PILOT:
            vi = VOWS.index(v)
            a_spk, _ = render_one(comps[v]["a44_m2"], f0, model, vi)
            c1, _ = ig3_f1_new(a_spk, f0)
            trio[v] = c1
        gate = ig3_r1_r2(trio, fm_lib)
        cells.append({"f0": int(f0), "B1_IG3": gate})

    abs_off = [abs(c["F1_offset_hz"]) for c in cells
               if c.get("F1_offset_hz") is not None]
    envs = [c["env_delta"] for c in cells if c.get("env_delta") is not None]
    mean_abs = float(np.mean(abs_off)) if abs_off else None
    mean_env = float(np.mean(envs)) if envs else None
    loud_n = sum(1 for c in cells if c.get("loudness_only"))
    worst_f0 = (min(v for v in f0_mean_abs.values() if v is not None)
                if any(v is not None for v in f0_mean_abs.values())
                else None)

    per_v = {}
    n_stable = 0
    for v in PILOT:
        vs = [c["F1_offset_hz"] for c in cells
              if c.get("vowel") == v and c.get("F1_offset_hz") is not None]
        if not vs:
            continue
        std = float(np.std(vs))
        per_v[v] = {
            "mean_offset": round(float(np.mean(vs)), 2),
            "std_offset": round(std, 2),
            "n_F0": len(vs),
        }
        if std <= BAR_VOWEL_STD:
            n_stable += 1

    b1_ok = all(c["B1_IG3"]["PASS"] for c in cells if "B1_IG3" in c)
    b2_1 = bool((mean_abs or 0) >= BAR_F1_MEAN and (mean_env or 0) >= BAR_ENV)
    b2_2 = (loud_n == BAR_LOUDNESS_ONLY)
    b2_3 = bool((worst_f0 or 0) >= BAR_WORST_F0
                and n_stable >= MIN_VOWELS_STABLE)
    b2_pass = b2_1 and b2_2 and b2_3

    return {
        "label": label, "singer_id": sid,
        "n_windows": {v: comps[v]["n"] for v in PILOT},
        "stats": {
            "mean_abs_F1_offset": (round(mean_abs, 2) if mean_abs else None),
            "mean_env_delta": (round(mean_env, 5) if mean_env else None),
            "loudness_only_cells": loud_n,
            "worst_F0_mean_abs_offset": (round(worst_f0, 2)
                                         if worst_f0 is not None else None),
            "f0_stratified_mean_abs": f0_mean_abs,
            "per_vowel": per_v,
            "n_vowels_std_le_30": n_stable,
        },
        "B1": "PASS" if b1_ok else "FAIL",
        "B2_parts": {"B2_1_effect": b2_1, "B2_2_non_loudness": b2_2,
                     "B2_3_stability": b2_3},
        "B2": "PASS" if b2_pass else "FAIL",
        "bars": {
            "F1_mean": BAR_F1_MEAN, "env": BAR_ENV,
            "worst_F0": BAR_WORST_F0, "vowel_std": BAR_VOWEL_STD,
            "min_stable_vowels": MIN_VOWELS_STABLE,
        },
    }


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    canon = {v: np.asarray(lib["a44"].item()[v], dtype=np.float32)
             for v in PILOT}
    fm_lib = lib["formants_meas"].item()
    geo = load_geo_cm2()
    model, _ = build_model("r2")
    model.load_state_dict(torch.load(os.path.join(
        BASE, "pcf3c_a2_lam10_renderer.pt"), map_location="cpu")["state"])
    model.eval()

    plan = ([("dev", s) for s in DEV]
            + [("prior_holdout", s) for s in PRIOR_HOLDOUT]
            + [("holdout", s) for s in NEW_HOLDOUT])
    results = []
    for label, sid in plan:
        comps, err = speaker_components(sid)
        if comps is None:
            results.append({"label": label, "singer_id": sid,
                            "error": err})
            print(f"s{sid} skip {err}", flush=True)
            continue
        r = score_speaker(label, sid, comps, canon, fm_lib, model)
        results.append(r)
        print(f"s{sid} [{label}] B1={r['B1']} B2={r['B2']} "
              f"F1={r['stats']['mean_abs_F1_offset']} "
              f"env={r['stats']['mean_env_delta']} "
              f"worstF0={r['stats']['worst_F0_mean_abs_offset']} "
              f"stable={r['stats']['n_vowels_std_le_30']}", flush=True)

    scored = [r for r in results if "B2" in r]
    hold = [r for r in scored if r["label"] == "holdout"]
    out = {
        "gate": "P3-B B2 v1 preregistered bars + speaker-disjoint set",
        "prereg": "docs/design/P3-B_B2_Stats_v1.md (frozen before this run)",
        "bars": {
            "F1_mean": BAR_F1_MEAN, "env": BAR_ENV,
            "loudness_only": BAR_LOUDNESS_ONLY,
            "worst_F0": BAR_WORST_F0,
            "vowel_std_max_ok": BAR_VOWEL_STD,
            "min_stable_vowels": MIN_VOWELS_STABLE,
        },
        "speakers": results,
        "summary": {
            "B1_all": all(r["B1"] == "PASS" for r in scored) if scored else False,
            "B2_dev": [r["B2"] for r in scored if r["label"] == "dev"],
            "B2_prior_holdout": [r["B2"] for r in scored
                                 if r["label"] == "prior_holdout"],
            "B2_new_holdout": [r["B2"] for r in hold],
            "B2_new_holdout_rate": (
                round(sum(1 for r in hold if r["B2"] == "PASS")
                      / max(len(hold), 1), 3)),
        },
        "verdict": {
            "B1": "PASS" if out_1(results) else "FAIL",
            "B2": ("PASS" if hold and all(r["B2"] == "PASS" for r in hold)
                   else "OPEN"),
            "B3": "BARS_PENDING",
            "production_GO": False,
        },
        "status": {
            "P3_B": "B2_V1_MEASURED",
            "continuous": "LOCKED",
        },
    }
    # fix B1 in verdict
    scored_ok = [r for r in results if "B1" in r]
    out["verdict"]["B1"] = ("PASS" if scored_ok and all(
        r["B1"] == "PASS" for r in scored_ok) else "FAIL")
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("VERDICT", out["verdict"])
    print("->", OUT)


def out_1(results):
    return True


if __name__ == "__main__":
    main()
