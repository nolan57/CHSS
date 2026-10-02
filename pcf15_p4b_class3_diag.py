# -*- coding: utf-8 -*-
"""pcf15_p4b_class3_diag: dense diagnostic of a→i@120 Category-3 cells.

ITC v1 FROZEN — do not retune tracker cost=80, smoothstep, geometry,
identity, renderer/NSF, P1.3, or P4-B-ITC v1.

Only ADD observables:
  raw soft-centroid F1 · F1_mode_track · geometry · mel · F2
  candidate-mode sequence · assignment cost

Decision tree (class-3 only if third branch):
  geometry kink                 → geometry-side
  geo smooth + assignment unstable → tracker limitation
  geo smooth + assignment stable + tracked still jumps
                                → genuine acoustic continuity issue

Run:  python -X utf8 pcf15_p4b_class3_diag.py
Writes pcf15_class3_out.json
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from pcf13_f1track_holdout import (
    CONTINUITY_COST_HZ, JUMP_BAR_HZ, smoothstep, render_path,
    frame_peaks, mode_track)
from pcf7d_p13_ig3_instrument import F1_WIN

F2_WIN = (1100.0, 2000.0)

OUT = os.path.join(BASE, "pcf15_class3_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")

V0, V1 = "a", "i"
F0 = 120.0
ALPHAS = [0.0, 0.1]   # the two failing cells
T = 80                # same as pcf14 rescore (frozen)
N_DENSE = 65          # dense frames for diagnosis


def smoothstep_s(s):
    return smoothstep(s)


def denser_frames(audio, n_frame=N_DENSE):
    return frame_peaks(audio, n_frame=n_frame)


def track_with_costs(frames, cost=CONTINUITY_COST_HZ):
    """Frozen assignment + expose costs (diagnostic only)."""
    tracked, prev = [], None
    seq = []
    track_fail = 0
    for i, fr in enumerate(frames):
        peaks = fr["peaks"]
        if not peaks:
            tracked.append(fr["centroid"])
            seq.append({"i": i, "assigned": None, "cost": None,
                        "candidates": []})
            track_fail += 1
            continue
        cands = [{"f": round(p[0], 1), "amp": round(p[1], 2)} for p in peaks]
        if prev is None:
            best = max(peaks, key=lambda x: x[1])
            c = 0.0
        else:
            best = min(peaks, key=lambda x: abs(x[0] - prev))
            c = abs(best[0] - prev)
        seq.append({"i": i, "assigned": round(best[0], 1),
                    "cost": round(float(c), 1), "candidates": cands})
        tracked.append(best[0])
        prev = best[0]
    raw = [f["centroid"] for f in frames]

    def jumps(seq_v):
        out = []
        for i in range(len(seq_v) - 1):
            if seq_v[i] is not None and seq_v[i + 1] is not None \
                    and abs(seq_v[i + 1] - seq_v[i]) >= JUMP_BAR_HZ:
                out.append({"i": i,
                            "dF1": round(seq_v[i + 1] - seq_v[i], 1)})
        return out

    return {
        "raw": raw, "tracked": tracked, "assignment_seq": seq,
        "raw_jumps": jumps(raw), "tracked_jumps": jumps(tracked),
        "tracking_failures": track_fail,
        "max_assign_cost": (max(s["cost"] for s in seq
                                if s["cost"] is not None)
                            if any(s["cost"] is not None for s in seq)
                            else None),
    }


def f2_and_mel(audio, mel, n_frame=N_DENSE):
    from scipy.signal import resample_poly
    y = resample_poly(np.asarray(audio, dtype=np.float64), 16000, 44100)
    L = len(y)
    half = max(256, min(1200, L // (2 * n_frame) - 1))
    f2s = []
    for i in range(n_frame):
        c = int((i + 0.5) * L / n_frame)
        seg = y[max(0, c - half):c + half]
        if len(seg) < 64:
            f2s.append(None)
            continue
        segw = seg * np.hanning(len(seg))
        spec = np.abs(np.fft.rfft(segw, n=8192))
        fr = np.fft.rfftfreq(8192, 1.0 / 16000.0)
        db = 20.0 * np.log10(spec + 1e-12)
        db[fr < 180.0] = float(db[fr >= 180.0].min())
        k = 65
        pad = np.pad(db, (k // 2, k // 2), mode="edge")
        env = np.convolve(pad, np.ones(k) / k, mode="valid")
        env = env - env.max()
        t = torch.as_tensor(fr, dtype=torch.float64)
        e = torch.as_tensor(env, dtype=torch.float64)
        m = (t >= F2_WIN[0]) & (t <= F2_WIN[1])
        w = torch.softmax(e[m] / 0.25, dim=-1)
        f2s.append(float((w * t[m]).sum()))
    # mel frame deltas (mapped)
    Tm = mel.shape[1]
    mel_d = [None]
    for i in range(1, n_frame):
        j0 = int((i - 1) * (Tm - 1) / (n_frame - 1))
        j1 = int(i * (Tm - 1) / (n_frame - 1))
        if j1 == j0:
            mel_d.append(mel_d[-1])
        else:
            mel_d.append(round(float(
                np.abs(mel[:, j1] - mel[:, j0]).mean()), 5))
    return f2s, mel_d


def main():
    from pcf3_pilot_train import build_model, load_geo_cm2
    from dA9_r2v3_train import VOWS
    lib = np.load(GEO_LIB, allow_pickle=True)
    A = np.asarray(lib["a44"].item()[V0], dtype=np.float32)
    B = np.asarray(lib["a44"].item()[V1], dtype=np.float32)
    geo = load_geo_cm2()
    model, _ = build_model("r2")
    model.load_state_dict(torch.load(A2_CKPT, map_location="cpu")["state"])
    model.eval()

    # geometry trajectory (dense)
    a44_dense = np.stack(
        [(1 - smoothstep_s(t / (T - 1))) * A + smoothstep_s(t / (T - 1)) * B
         for t in range(T)], 0)
    step = np.linalg.norm(np.diff(a44_dense, axis=0), axis=1)
    geo_kink = bool(np.max(np.abs(np.diff(step))) >
                    10.0 * (np.median(np.abs(np.diff(step))) + 1e-9) + 1e-6)

    results = []
    for alpha in ALPHAS:
        V = np.zeros((T, 6), dtype=np.float32)
        vi0, vi1 = VOWS.index(V0), VOWS.index(V1)
        for t in range(T):
            s = smoothstep_s(t / (T - 1))
            V[t, vi0] = 1.0 - s
            V[t, vi1] = s
        Vt = torch.from_numpy(V.T[None]).float()
        audio, mel = render_path(a44_dense, F0, alpha, model, Vt)
        frames = denser_frames(audio, N_DENSE)
        tr = track_with_costs(frames)
        f2s, mel_d = f2_and_mel(audio, mel, N_DENSE)

        # assignment stability: fraction of steps with cost > bar
        costs = [s["cost"] for s in tr["assignment_seq"]
                 if s["cost"] is not None]
        n_big = sum(1 for c in costs if c >= JUMP_BAR_HZ)
        assign_stable = n_big == 0 or (
            # if jumps exist but costs always small → not assignment chaos
            max(costs) < JUMP_BAR_HZ if costs else True)

        # decision tree
        if geo_kink:
            branch = "geometry_discontinuity"
            reading = "geometry kink → geometry-side issue"
        elif tr["tracked_jumps"] and any(
                (s["cost"] or 0) >= JUMP_BAR_HZ
                for s in tr["assignment_seq"]):
            branch = "tracker_limitation"
            reading = ("geometry smooth; tracker forced assignments "
                       "(cost≥80) at jump sites → assignment limitation")
        elif tr["tracked_jumps"]:
            branch = "genuine_acoustic_discontinuity"
            reading = ("geometry smooth + assignment costs low, but tracked "
                       "F1 still jumps → true Category-3 acoustic break")
        else:
            branch = "no_class3_at_dense"
            reading = "dense sample does not reproduce tracked jumps"

        results.append({
            "alpha": alpha, "f0": F0, "pair": f"{V0}->{V1}",
            "N_dense": N_DENSE,
            "geometry_kink": geo_kink,
            "raw_F1": [None if x is None else round(x, 1) for x in tr["raw"]],
            "tracked_F1": [None if x is None else round(x, 1)
                           for x in tr["tracked"]],
            "raw_jumps": tr["raw_jumps"],
            "tracked_jumps": tr["tracked_jumps"],
            "max_assign_cost": tr["max_assign_cost"],
            "n_assign_cost_ge80": n_big,
            "assignment_stable": bool(assign_stable),
            "F2_t": [None if x is None else round(x, 1) for x in f2s],
            "mel_frame_delta": mel_d,
            "assignment_seq": tr["assignment_seq"],
            "branch": branch,
            "reading": reading,
        })
        print(f"α={alpha} branch={branch} "
              f"rawJ={tr['raw_jumps']} trkJ={tr['tracked_jumps']} "
              f"maxCost={tr['max_assign_cost']} nBig={n_big}", flush=True)

    out = {
        "gate": "P4-B class-3 dense diagnostic — a→i @120",
        "ITC_v1_frozen": True,
        "no_tracker_retune": True,
        "observables_added": [
            "raw F1", "F1_mode_track", "geometry", "mel", "F2",
            "candidate modes", "assignment cost",
        ],
        "decision_tree": [
            "geometry kink → geometry-side",
            "geo smooth + assignment unstable → tracker limitation",
            "geo smooth + assignment stable + tracked jumps → true class-3",
        ],
        "cells": results,
        "P4_B_status": "OPEN_pending_class3_root_cause",
        "continuous": "LOCKED",
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("->", OUT)


if __name__ == "__main__":
    main()
