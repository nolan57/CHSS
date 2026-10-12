# -*- coding: utf-8 -*-
"""pcf16_itc_v2: ITC-v2 candidate (Viterbi sequence assignment) + fresh holdout.

ITC-v1 remains FROZEN and is NOT modified. v2 is CANDIDATE only — not
production acceptance, not P1.3 replacement, not a continuous unlock.

Protocol:
  1. Define v2 algorithm + FREEZE parameters (below, before holdout)
  2. Fresh holdout: NEW shapes/T not used in 220/120 discovery or pcf13
  3. One-shot compare v1 vs v2 (no retune on holdout results)

v2 core: per-frame candidate modes → sequence DP (Viterbi) with
observation + transition costs. Low-confidence paths are EXPOSED, not
silently fixed.

Guards: G1 endpoint identity · G2 geometry continuity · G3 assignment
validity · G4 sequence cost/confidence · G5 no silent low-conf accept.

Run:  python -X utf8 pcf16_itc_v2.py
Writes pcf16_itc_v2_out.json + docs/design/ITC-v2_candidate.md
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf13_f1track_holdout import (
    CONTINUITY_COST_HZ, JUMP_BAR_HZ, mode_track, frame_peaks, render_path)
from pcf7d_p13_ig3_instrument import F1_WIN

OUT = os.path.join(BASE, "pcf16_itc_v2_out.json")
OUT_MD = os.path.join(BASE, "..", "docs", "design", "ITC-v2_candidate.md")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")

# ── ITC-v2 FROZEN PARAMETERS (set before holdout; do not retune) ────
V2_TRANSITION_SCALE = 0.5    # cost += scale * |f_i - f_j|
V2_SWITCH_PENALTY = 25.0     # fixed cost when assigned mode changes
V2_EMIT_AMP_GAIN = 0.02      # prefer stronger peaks (small)
V2_LOW_CONF_MARGIN = 30.0    # best-vs-2nd path cost gap → low confidence
V2_MAX_PEAKS_PER_FRAME = 4
# ────────────────────────────────────────────────────────────────────

# Fresh holdout (NOT used in pcf12/13/14/15 discovery)
PAIRS = [("a", "i"), ("i", "u"), ("a", "u"), ("u", "i")]
F0S = [120.0, 220.0, 300.0, 385.0]
ALPHAS = [0.0, 0.1]
T = 96          # new length (prior: 72, 80)
N_SLICE = 16


def shape_cosine(s):
    s = float(np.clip(s, 0.0, 1.0))
    return 0.5 - 0.5 * np.cos(np.pi * s)


def shape_asym(s):
    s = float(np.clip(s, 0.0, 1.0))
    return s ** 1.5


def shape_plateau(s):
    s = float(np.clip(s, 0.0, 1.0))
    if s < 0.25:
        return 0.0
    if s > 0.75:
        return 1.0
    return (s - 0.25) / 0.5


SHAPES = {"cosine": shape_cosine, "asym_pow15": shape_asym,
          "plateau": shape_plateau}


def viterbi_track(frames):
    """Sequence assignment. Returns tracked F1 + confidence flags."""
    Tn = len(frames)
    # states per frame: list of (freq, amp) peaks capped
    states = []
    for fr in frames:
        peaks = sorted(fr["peaks"], key=lambda x: -x[1])
        peaks = peaks[:V2_MAX_PEAKS_PER_FRAME]
        if not peaks and fr["centroid"] is not None:
            peaks = [(fr["centroid"], 0.0)]
        states.append(peaks)

    # DP over peak indices; state k at t
    # dp[t][k] = best cost to assign peak k at t
    INF = 1e18
    dp = [[INF] * max(len(s), 1) for s in states]
    bk = [[-1] * max(len(s), 1) for s in states]
    # init
    for k, (f, a) in enumerate(states[0] or [(None, 0.0)]):
        if f is None:
            continue
        dp[0][k] = -V2_EMIT_AMP_GAIN * a
    for t in range(1, Tn):
        prev = states[t - 1] or [(None, 0.0)]
        cur = states[t] or [(None, 0.0)]
        for k, (fk, ak) in enumerate(cur):
            if fk is None:
                continue
            best, arg = INF, -1
            for j, (fj, aj) in enumerate(prev):
                if fj is None:
                    continue
                trans = (V2_TRANSITION_SCALE * abs(fk - fj)
                         + (V2_SWITCH_PENALTY if abs(fk - fj) > 1.0 else 0.0))
                # cap transition so path cannot be forced forever
                trans = min(trans, V2_SWITCH_PENALTY + 200.0)
                cost = dp[t - 1][j] + trans - V2_EMIT_AMP_GAIN * ak
                if cost < best:
                    best, arg = cost, j
            dp[t][k] = best
            bk[t][k] = arg

    # backtrack
    last = states[Tn - 1] or [(None, 0.0)]
    k = int(np.argmin(dp[Tn - 1][:len(last)])) if last else 0
    path = [k]
    for t in range(Tn - 1, 0, -1):
        k = bk[t][k]
        path.append(k)
    path.reverse()
    tracked = []
    low_conf = []
    for t in range(Tn):
        st = states[t]
        if not st or path[t] >= len(st):
            tracked.append(None)
            low_conf.append(True)
            continue
        tracked.append(st[path[t]][0])
        # confidence: margin between best and 2nd ending here
        if len(st) >= 2:
            # local: cost of assigned vs nearest alternative at t
            # use emission-only margin (cheap proxy) + assign gap
            gap = abs(st[path[t]][0] - st[1 - path[t] % 2][0]) \
                if len(st) >= 2 else 999.0
            # better: compare dp[t][path[t]] vs min other
            others = [dp[t][j] for j in range(len(st)) if j != path[t]]
            margin = (min(others) - dp[t][path[t]]) if others else 1e9
            low_conf.append(float(margin) < V2_LOW_CONF_MARGIN)
        else:
            low_conf.append(False)

    raw = [f["centroid"] for f in frames]

    def jumps(seq):
        out = []
        for i in range(len(seq) - 1):
            if seq[i] is not None and seq[i + 1] is not None \
                    and abs(seq[i + 1] - seq[i]) >= JUMP_BAR_HZ:
                out.append({"i": i,
                            "dF1": round(seq[i + 1] - seq[i], 1)})
        return out

    n_forced = sum(1 for t in range(1, Tn)
                   if tracked[t] and tracked[t - 1]
                   and abs(tracked[t] - tracked[t - 1]) >= JUMP_BAR_HZ)
    return {
        "tracked": tracked,
        "raw": raw,
        "raw_jumps": jumps(raw),
        "tracked_jumps": jumps(tracked),
        "low_confidence": low_conf,
        "n_low_conf": int(sum(low_conf)),
        "n_forced_switches": n_forced,
    }


def main():
    from pcf3_pilot_train import build_model, load_geo_cm2
    from dA9_r2v3_train import VOWS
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
        for sh_name, sh_fn in SHAPES.items():
            a44_seq = np.stack(
                [(1 - sh_fn(t / (T - 1))) * A + sh_fn(t / (T - 1)) * B
                 for t in range(T)], 0)
            step = np.linalg.norm(np.diff(a44_seq, axis=0), axis=1)
            geo_ok = bool(np.max(np.abs(np.diff(step))) <
                          10.0 * (np.median(np.abs(np.diff(step))) + 1e-9)
                          + 1e-6)
            for f0 in F0S:
                for alpha in ALPHAS:
                    V = np.zeros((T, 6), dtype=np.float32)
                    vi0, vi1 = VOWS.index(v0), VOWS.index(v1)
                    for t in range(T):
                        s = sh_fn(t / (T - 1))
                        V[t, vi0] = 1.0 - s
                        V[t, vi1] = s
                    Vt = torch.from_numpy(V.T[None]).float()
                    audio, mel = render_path(a44_seq, f0, alpha, model, Vt)
                    frames = frame_peaks(audio, n_frame=N_SLICE)
                    v1r = mode_track(frames)  # frozen v1
                    v2r = viterbi_track(frames)
                    f1s = [x for x in v1r["raw"] if x is not None]
                    b0 = (abs(f1s[0] - float(fm_lib[v0][0])) <= 200.0
                          if f1s else False)
                    b1 = (abs(f1s[-1] - float(fm_lib[v1][0])) <= 200.0
                          if f1s else False)
                    rec = {
                        "pair": f"{v0}->{v1}", "shape": sh_name,
                        "f0": int(f0), "alpha": alpha,
                        "G2_geometry": geo_ok,
                        "G1_endpoints": {"start": bool(b0), "end": bool(b1)},
                        "v1": {
                            "raw_jumps": v1r["raw_F1_jump_count"],
                            "tracked_jumps": v1r["tracked_F1_jump_count"],
                            "tracking_failures": v1r["tracking_failures"],
                        },
                        "v2": {
                            "raw_jumps": len(v2r["raw_jumps"]),
                            "tracked_jumps": len(v2r["tracked_jumps"]),
                            "n_low_conf": v2r["n_low_conf"],
                            "n_forced": v2r["n_forced_switches"],
                        },
                        "v2_worse": (len(v2r["tracked_jumps"])
                                     > v1r["tracked_F1_jump_count"]),
                    }
                    cells.append(rec)
                    print(f"{v0}->{v1} {sh_name} f0={f0} α={alpha} "
                          f"v1trk={rec['v1']['tracked_jumps']} "
                          f"v2trk={rec['v2']['tracked_jumps']} "
                          f"lowconf={rec['v2']['n_low_conf']} "
                          f"worse={rec['v2_worse']}", flush=True)

    n = len(cells)
    agg = {
        "n_cells": n,
        "v1_tracked_jumps": sum(c["v1"]["tracked_jumps"] for c in cells),
        "v2_tracked_jumps": sum(c["v2"]["tracked_jumps"] for c in cells),
        "v1_forced_like": sum(
            1 for c in cells if c["v1"]["tracked_jumps"] > 0),
        "v2_forced_cells": sum(1 for c in cells if c["v2"]["n_forced"] > 0),
        "v2_better": sum(1 for c in cells
                         if c["v2"]["tracked_jumps"]
                         < c["v1"]["tracked_jumps"]),
        "v2_worse": sum(1 for c in cells if c["v2_worse"]),
        "v2_equal": sum(1 for c in cells
                        if c["v2"]["tracked_jumps"]
                        == c["v1"]["tracked_jumps"]),
        "G1_endpoints_ok": sum(1 for c in cells
                               if c["G1_endpoints"]["start"]
                               and c["G1_endpoints"]["end"]),
        "G2_geometry_ok": sum(1 for c in cells if c["G2_geometry"]),
        "v2_low_conf_total": sum(c["v2"]["n_low_conf"] for c in cells),
    }

    out = {
        "contract": "ITC-v2 CANDIDATE (not acceptance)",
        "v1_status": "FROZEN_UNCHANGED",
        "v2_params_frozen": {
            "transition_scale": V2_TRANSITION_SCALE,
            "switch_penalty": V2_SWITCH_PENALTY,
            "emit_amp_gain": V2_EMIT_AMP_GAIN,
            "low_conf_margin": V2_LOW_CONF_MARGIN,
            "max_peaks_per_frame": V2_MAX_PEAKS_PER_FRAME,
        },
        "fresh_holdout": {
            "note": "shapes/T not used in 220/120 discovery or pcf13",
            "shapes": list(SHAPES.keys()),
            "T": T,
            "pairs": [f"{a}->{b}" for a, b in PAIRS],
            "F0": F0S, "alpha": ALPHAS,
        },
        "guards": {
            "G1": "endpoint identity",
            "G2": "geometry continuity",
            "G3": "candidate assignment validity",
            "G4": "sequence cost / confidence (low-conf exposed)",
            "G5": "no silent low-confidence accept",
        },
        "cells": cells,
        "aggregate": agg,
        "success_rules": {
            "no_universal_zero_bar": True,
            "must_not_hide_v2_worse": True,
            "must_keep_G1_G2": True,
        },
        "promote_to_ITC_v2_formal": False,
        "status": {
            "ITC_v1": "VALIDATED_FROZEN",
            "ITC_v2": "CANDIDATE_HOLDOUT_RUN",
            "P4_B": "OPEN",
            "continuous": "LOCKED",
            "P1_3": "UNCHANGED",
            "P3_B": "DEFERRED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    md = f"""# ITC-v2 Candidate — Viterbi sequence assignment

**Status:** CANDIDATE only. Not acceptance. v1 frozen.

## Parameters (frozen before holdout)

| Param | Value |
|:--|:--|
| transition_scale | {V2_TRANSITION_SCALE} |
| switch_penalty | {V2_SWITCH_PENALTY} |
| emit_amp_gain | {V2_EMIT_AMP_GAIN} |
| low_conf_margin | {V2_LOW_CONF_MARGIN} |
| max_peaks/frame | {V2_MAX_PEAKS_PER_FRAME} |

## Change vs v1

v1 = greedy nearest-peak per frame.  
v2 = full-sequence Viterbi over candidate modes (observation + transition).

## Guards

G1 endpoints · G2 geometry · G3 assignment validity · G4 sequence cost /
confidence · G5 no silent low-conf accept.

## Fresh holdout (one-shot)

shapes={list(SHAPES.keys())} · T={T} · pairs a→i/i→u/a→u/u→i ·
F0 120/220/300/385 · α 0/0.1 · **n={n}**

## v1 vs v2 aggregate

{json.dumps(agg, indent=1)}

## Non-claims

- Not P1.3 replacement
- Not continuous-speech unlock
- No universal tracked-jumps=0 bar
- v2_worse cases reported explicitly
"""
    open(OUT_MD, "w", encoding="utf-8").write(md)
    print("AGG", json.dumps(agg, indent=1))
    print("->", OUT, OUT_MD)


if __name__ == "__main__":
    main()
