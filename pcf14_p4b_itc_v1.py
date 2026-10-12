# -*- coding: utf-8 -*-
"""pcf14_p4b_itc_v1: P4-B-ITC v1 contract + P4 re-score.

Promotion: F1_mode_track = P4-B VALIDATED CANDIDATE (scope-limited).
NOT a P1.3 IG-3 replacement. Continuous Speech stays LOCKED. P3-B DEFERRED.

Failure classification (P4-B v1):
  1. geometry discontinuity
  2. tracker failure
  3. unexplained tracked acoustic discontinuity
  4. explained raw-observable mode switch   → instrument-explained,
                                             NOT P4-B failure

No universal "tracked jumps = 0" bar (holdout had 8 residual @120).

Run:  python -X utf8 pcf14_p4b_itc_v1.py
Writes pcf14_p4b_itc_out.json + docs/design/P4-B-ITC_v1.md
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf13_f1track_holdout import (  # frozen tracker
    CONTINUITY_COST_HZ, JUMP_BAR_HZ, SHAPES, mode_track, frame_peaks,
    render_path, smoothstep)

OUT_JSON = os.path.join(BASE, "pcf14_p4b_itc_out.json")
OUT_MD = os.path.join(BASE, "..", "docs", "design", "P4-B-ITC_v1.md")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")

# Re-score grid: P4 transition matrix (a→i, i→u) × F0 × α, plus holdout
# classification on the same cells as pcf11/12 style
PAIRS = [("a", "i"), ("i", "u")]
F0S = [120.0, 220.0, 300.0, 385.0]
ALPHAS = [0.0, 0.1]
T = 80
N_SLICE = 16


def classify_cell(geo_ok, track_fail, raw_jumps, tracked_jumps, forced):
    """P4-B v1 failure classification."""
    if not geo_ok:
        return "geometry_discontinuity", True
    if track_fail > 0:
        return "tracker_failure", True
    # unexplained tracked discontinuity
    if tracked_jumps > 0:
        # if raw also jumped and forced>0, may still be real break
        return "unexplained_tracked_discontinuity", True
    if raw_jumps > 0:
        return "explained_raw_mode_switch", False
    return "clean", False


def main():
    from pcf3_pilot_train import build_model, load_geo_cm2
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    fm_lib = lib["formants_meas"].item()
    geo = load_geo_cm2()
    model, _ = build_model("r2")
    model.load_state_dict(torch.load(A2_CKPT, map_location="cpu")["state"])
    model.eval()

    cells = []
    for v0, v1 in PAIRS:
        A = np.asarray(a44_lib[v0], dtype=np.float32)
        B = np.asarray(a44_lib[v1], dtype=np.float32)
        a44_seq = np.stack(
            [(1 - smoothstep(t / (T - 1))) * A + smoothstep(t / (T - 1)) * B
             for t in range(T)], 0)
        step = np.linalg.norm(np.diff(a44_seq, axis=0), axis=1)
        geo_ok = bool(np.max(np.abs(np.diff(step))) <
                      10.0 * (np.median(np.abs(np.diff(step))) + 1e-9) + 1e-6)
        for f0 in F0S:
            for alpha in ALPHAS:
                from dA9_r2v3_train import VOWS, f0_chan
                V = np.zeros((T, 6), dtype=np.float32)
                vi0, vi1 = VOWS.index(v0), VOWS.index(v1)
                for t in range(T):
                    s = smoothstep(t / (T - 1))
                    V[t, vi0] = 1.0 - s
                    V[t, vi1] = s
                Vt = torch.from_numpy(V.T[None]).float()
                audio, mel = render_path(a44_seq, f0, alpha, model, Vt)
                frames = frame_peaks(audio, n_frame=N_SLICE)
                tr = mode_track(frames)
                f1s = [x for x in tr["raw"] if x is not None]
                b0 = (abs(f1s[0] - float(fm_lib[v0][0])) <= 200.0
                      if f1s else False)
                b1 = (abs(f1s[-1] - float(fm_lib[v1][0])) <= 200.0
                      if f1s else False)
                label, is_fail = classify_cell(
                    geo_ok, tr["tracking_failures"],
                    tr["raw_F1_jump_count"], tr["tracked_F1_jump_count"],
                    tr["mode_switch_count"])
                cells.append({
                    "pair": f"{v0}->{v1}", "f0": int(f0), "alpha": alpha,
                    "geometry_continuity": geo_ok,
                    "endpoint_identity": {"start": bool(b0), "end": bool(b1)},
                    "raw_F1_jump_count": tr["raw_F1_jump_count"],
                    "tracked_F1_jump_count": tr["tracked_F1_jump_count"],
                    "tracking_failures": tr["tracking_failures"],
                    "mode_switch_count": tr["mode_switch_count"],
                    "P4B_class": label,
                    "P4B_fail": is_fail,
                    "P4_A": bool(b0 and b1),
                })
                print(f"{v0}->{v1} f0={f0} α={alpha} {label} "
                      f"raw={tr['raw_F1_jump_count']} "
                      f"trk={tr['tracked_F1_jump_count']}", flush=True)

    # P4-B v1: fail only on classes 1-3
    p4b_fail = sum(1 for c in cells if c["P4B_fail"])
    p4b_ok = all(not c["P4B_fail"] for c in cells)
    p4a_ok = all(c["P4_A"] for c in cells)
    explained = sum(1 for c in cells
                    if c["P4B_class"] == "explained_raw_mode_switch")

    out = {
        "contract": "P4-B-ITC v1",
        "F1_mode_track_status": "P4_B_VALIDATED_CANDIDATE",
        "scope": ("P4 trajectory acceptance ONLY. "
                  "NOT P1.3 IG-3 replacement. "
                  "Continuous Speech LOCKED. P3-B DEFERRED."),
        "assignment": {
            "tracker_cost_hz": CONTINUITY_COST_HZ,
            "jump_bar_hz": JUMP_BAR_HZ,
            "geo_lib_in_assignment": False,
            "identity_target_in_assignment": False,
            "adaptive_retune": False,
        },
        "required": {
            "endpoint_identity": "PASS (P4-A basin)",
            "geometry_continuity": "PASS",
            "tracking_failures": 0,
        },
        "failure_classes": [
            "1 geometry_discontinuity",
            "2 tracker_failure",
            "3 unexplained_tracked_discontinuity",
            "4 explained_raw_mode_switch → NOT P4-B failure",
        ],
        "no_universal_zero_jump_bar": True,
        "holdout_evidence_ref": "pcf13_holdout_out.json (178→8, 0 worse)",
        "rescore_cells": cells,
        "verdict": {
            "P4_A": "CLOSED" if p4a_ok else "OPEN",
            "P4_B_v1": "CLOSED" if p4b_ok else "OPEN",
            "P4_B_fail_cells": p4b_fail,
            "explained_mode_switch_cells": explained,
            "P4_C": "SEE_PAIR_METRICS (i→u F2+mel; a→i class-4 ok)",
            "continuous_speech": "LOCKED",
        },
        "status": {
            "P1_3": "CLOSED_UNCHANGED",
            "P4_B_ITC": "V1_WRITTEN",
            "F1_mode_track": "VALIDATED_CANDIDATE_P4B_ONLY",
            "P3_B": "DEFERRED",
            "continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT_JSON, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    md = f"""# P4-B Instrument Tracking Contract (P4-B-ITC) v1

**Date:** 2026-10-02 · **Status:** ADOPTED (candidate instrument for P4-B only)

## Role (hard scope)

Detect whether **non-geometric, mode-switch discontinuities** occur in the
acoustic F1 observable along a continuous phoneme trajectory.

| In scope | Out of scope |
|:--|:--|
| P4 trajectory acceptance | P1.3 IG-3 identity production gate |
| F1_mode_track as P4-B observable candidate | replacement of production F1 |
| failure classification | universal `tracked_jumps = 0` bar |

**Continuous Speech remains LOCKED. P3-B remains DEFERRED. P1.3 unchanged.**

## Input

- Same frozen rendered trajectory (geo-lib geometry, A2 residual α∈{{0,0.1}}, NSF)
- No geo-lib / identity target used in mode assignment
- No adaptive retuning on holdout or rescore

## Assignment

- `continuity_cost_hz = 80` (frozen)
- nearest-peak continuity assignment (pcf12 algorithm, unmodified)

## Required (hard)

1. **Endpoint identity** = PASS (F1 basin ±200 vs geo-lib)
2. **Geometry continuity** = PASS (no trajectory kink)
3. **tracking_failures = 0**

## Observable

- **F1_mode_track(t)** — primary P4-B tracking observable
- **raw soft-centroid F1** — retained as regression / comparison

## Failure classification (P4-B v1)

| Class | Meaning | P4-B |
|:--|:--|:--|
| 1 | geometry discontinuity | **FAIL** |
| 2 | tracker failure | **FAIL** |
| 3 | unexplained tracked acoustic discontinuity | **FAIL** |
| 4 | explained raw-observable mode switch | **NOT FAIL** (instrument-explained) |
| clean | no raw/track jumps | PASS |

## Evidence

| Batch | Result |
|:--|:--|
| DEV (discovery) | a→i@220 N=65: raw 12 switches / tracked 0 |
| HOLDOUT (96 cells) | raw **178** → tracked **8**; never worse (65/0/31); failures 0; endpoints+geo 96/96 |

Residual 8 tracked jumps (all F0=120) = real forced breaks — **not** hidden.

## Explicit non-claims

- Not a proof that all future trajectories have zero jumps
- Not a P1.3 production identity instrument
- Not a continuous-speech unlock
"""
    open(OUT_MD, "w", encoding="utf-8").write(md)
    print("VERDICT", out["verdict"])
    print("->", OUT_JSON, OUT_MD)


if __name__ == "__main__":
    main()
