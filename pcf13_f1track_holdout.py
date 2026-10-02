# -*- coding: utf-8 -*-
"""pcf13_f1track_holdout: P4-B instrument validation — F1_mode_track holdout.

DEV (not reused as holdout): a→i @220 smoothstep N=65 (pcf12).
HOLDOUT: trajectories / pairs / F0s NOT used to design the tracker.

Frozen:
  geometry + identity targets + renderer/NSF + P1.3 IG-3
  mode_track algorithm + continuity_cost_hz=80  (NO retune)
  no geo-lib targets in mode assignment
  no pass-rate threshold (report only)

Holdout grid:
  pairs     a→i, i→u, a→u, u→i   (includes DEV pair but other F0s / shapes)
  shapes    smoothstep (new T), linear, smootherstep
  F0        120 / 220 / 300 / 385
  α         0 / 0.1

Metrics per cell (report-only):
  raw_F1_jump_count · tracked_F1_jump_count · tracking_failures
  mode_switch_count · endpoint_identity · geometry_continuity

Run:  python -X utf8 pcf13_f1track_holdout.py
Writes pcf13_holdout_out.json
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow, lf_to_lattice, ENGINE_RATE
from dA9_render_hybrid import NSF_DIR
from dA9_r2v3_train import render_mel128, f0_chan, VOWS
from pcf3_pilot_train import build_model, load_geo_cm2, vid_to_1hot
from pcf7d_p13_ig3_instrument import F1_WIN, ig3_f1_new, ig3_r1_r2

OUT = os.path.join(BASE, "pcf13_holdout_out.json")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")

# ── FROZEN tracker (copied from pcf12 — do not retune) ──────────────
CONTINUITY_COST_HZ = 80.0
JUMP_BAR_HZ = 80.0


def smoothstep(s):
    s = float(np.clip(s, 0.0, 1.0))
    return s * s * (3.0 - 2.0 * s)


def smootherstep(s):
    s = float(np.clip(s, 0.0, 1.0))
    return s * s * s * (s * (s * 6.0 - 15.0) + 10.0)


def linear(s):
    return float(np.clip(s, 0.0, 1.0))


SHAPES = {"smoothstep": smoothstep, "linear": linear,
          "smootherstep": smootherstep}
PAIRS = [("a", "i"), ("i", "u"), ("a", "u"), ("u", "i")]
F0S = [120.0, 220.0, 300.0, 385.0]
ALPHAS = [0.0, 0.1]
T = 72          # different length vs DEV N=65 / T=80
N_SLICE = 16


def render_path(a44_seq, f0, alpha, model, onehot_blend):
    Tn = a44_seq.shape[0]
    wg = TractWaveguide()
    a44 = np.clip(a44_seq.astype(np.float32), 0.3e-4, None)
    n16f = int(round(0.01 * ENGINE_RATE))
    u_g, _ = lf_flow(float(f0), 0.5, 0.4, 0.5, 0.5, 0.3, Tn * 160,
                     noise_bias=-6.0)
    u = u_g.detach().numpy().ravel()
    rows = np.stack([u[t * n16f:(t + 1) * n16f] for t in range(Tn)])
    u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
    p = wg(torch.from_numpy(a44).float(), u_lat)
    p16 = torch.nn.functional.interpolate(
        p.unsqueeze(1), size=n16f, mode="linear",
        align_corners=False).squeeze(1).detach().numpy()
    y16 = np.concatenate(p16)[:Tn * n16f]
    y16 = (y16 / max(1e-9, np.abs(y16).max()) * 0.8).astype(np.float32)
    mp = render_mel128(y16)
    Vt = onehot_blend
    a44g = (a44_seq * 1e4).T[None]
    f_s = f0_chan(np.full(100, f0), Tn)[0, :Tn]
    X = np.concatenate([a44g[0], f_s[None, :]], 0)[None]
    Z = torch.zeros(1, Tn, 32)
    with torch.no_grad():
        mn = model(torch.from_numpy(X).float(), Z, Vt).numpy()[0]
    Th = min(mp.shape[1], mn.shape[1])
    mel = mp[:, :Th] + alpha * (mn[:, :Th] - mp[:, :Th])
    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop = 44100 / cfg["hop_size"]
    Tm = mel.shape[1]
    tt = np.arange(Tm) / hop
    fv = np.interp(tt, np.arange(Tn) / 100.0, np.full(Tn, f0))
    fv = np.where(fv > 0, fv, 0.0)
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel[None]).float(),
                    torch.from_numpy(fv[None]).float())
    audio = audio.squeeze().numpy()
    return audio / max(1e-9, np.abs(audio).max()) * 0.8, mel


def frame_peaks(audio, n_frame=N_SLICE):
    from scipy.signal import resample_poly
    y = resample_poly(np.asarray(audio, dtype=np.float64), 16000, 44100)
    L = len(y)
    half = max(256, min(1200, L // (2 * n_frame) - 1))
    frames = []
    for i in range(n_frame):
        c = int((i + 0.5) * L / n_frame)
        seg = y[max(0, c - half):c + half]
        if len(seg) < 64:
            frames.append({"peaks": [], "centroid": None})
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
        peaks = []
        for j in range(2, len(fr) - 2):
            if (env[j] >= env[j - 1] and env[j] >= env[j + 1]
                    and F1_WIN[0] <= fr[j] <= F1_WIN[1]
                    and env[j] >= -25.0):
                peaks.append((float(fr[j]), float(env[j])))
        peaks.sort(key=lambda x: x[0])
        t = torch.as_tensor(fr, dtype=torch.float64)
        e = torch.as_tensor(env, dtype=torch.float64)
        m = (t >= F1_WIN[0]) & (t <= F1_WIN[1])
        w = torch.softmax(e[m] / 0.25, dim=-1)
        c1 = float((w * t[m]).sum())
        frames.append({"peaks": peaks, "centroid": c1})
    return frames


def mode_track(frames, cost=CONTINUITY_COST_HZ):
    """FROZEN from pcf12 — no retune."""
    tracked, prev = [], None
    track_fail = 0
    forced = 0
    for fr in frames:
        peaks = fr["peaks"]
        if not peaks:
            tracked.append(fr["centroid"])
            track_fail += 1
            continue
        if prev is None:
            best = max(peaks, key=lambda x: x[1])
        else:
            best = min(peaks, key=lambda x: abs(x[0] - prev))
            if abs(best[0] - prev) > cost:
                forced += 1
        tracked.append(best[0])
        prev = best[0]
    raw = [f["centroid"] for f in frames]
    def n_jumps(seq):
        n = 0
        for i in range(len(seq) - 1):
            if seq[i] is not None and seq[i + 1] is not None \
                    and abs(seq[i + 1] - seq[i]) >= JUMP_BAR_HZ:
                n += 1
        return n
    return {
        "tracked": tracked,
        "raw": raw,
        "raw_F1_jump_count": n_jumps(raw),
        "tracked_F1_jump_count": n_jumps(tracked),
        "tracking_failures": track_fail,
        "mode_switch_count": forced,  # forced continuity breaks
    }


def main():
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
        for shape_name, shape_fn in SHAPES.items():
            a44_seq = np.stack(
                [(1 - shape_fn(t / (T - 1))) * A + shape_fn(t / (T - 1)) * B
                 for t in range(T)], 0)
            # geometry continuity (frozen check)
            step = np.linalg.norm(np.diff(a44_seq, axis=0), axis=1)
            geo_ok = bool(np.max(np.abs(np.diff(step))) <
                          10.0 * (np.median(np.abs(np.diff(step))) + 1e-9)
                          + 1e-6)
            for f0 in F0S:
                for alpha in ALPHAS:
                    # blend one-hot for residual
                    V = np.zeros((T, 6), dtype=np.float32)
                    vi0, vi1 = VOWS.index(v0), VOWS.index(v1)
                    for t in range(T):
                        s = shape_fn(t / (T - 1))
                        V[t, vi0] = 1.0 - s
                        V[t, vi1] = s
                    Vt = torch.from_numpy(V.T[None]).float()
                    audio, mel = render_path(a44_seq, f0, alpha, model, Vt)
                    frames = frame_peaks(audio)
                    tr = mode_track(frames)
                    # endpoint identity (P1.3 soft centroid, frozen)
                    # use edge windows via ig3_f1_new on short synthetic? use first/last peaks
                    f1s = [x for x in tr["raw"] if x is not None]
                    b0 = (abs(f1s[0] - float(fm_lib[v0][0])) <= 200.0
                          if f1s else False)
                    b1 = (abs(f1s[-1] - float(fm_lib[v1][0])) <= 200.0
                          if f1s else False)
                    cells.append({
                        "pair": f"{v0}->{v1}",
                        "shape": shape_name,
                        "f0": int(f0),
                        "alpha": alpha,
                        "geometry_continuity": geo_ok,
                        "endpoint_identity": {"start": bool(b0),
                                              "end": bool(b1)},
                        "raw_F1_jump_count": tr["raw_F1_jump_count"],
                        "tracked_F1_jump_count": tr["tracked_F1_jump_count"],
                        "tracking_failures": tr["tracking_failures"],
                        "mode_switch_count": tr["mode_switch_count"],
                    })
                    print(f"{v0}->{v1} {shape_name} f0={f0} α={alpha} "
                          f"rawJ={tr['raw_F1_jump_count']} "
                          f"trkJ={tr['tracked_F1_jump_count']} "
                          f"fail={tr['tracking_failures']} "
                          f"force={tr['mode_switch_count']} "
                          f"ep={b0}/{b1}", flush=True)

    # report-only aggregates (no pass threshold)
    n = len(cells)
    agg = {
        "n_cells": n,
        "raw_jump_total": sum(c["raw_F1_jump_count"] for c in cells),
        "tracked_jump_total": sum(c["tracked_F1_jump_count"] for c in cells),
        "tracking_failures_total": sum(c["tracking_failures"] for c in cells),
        "mode_switch_total": sum(c["mode_switch_count"] for c in cells),
        "endpoint_ok": sum(1 for c in cells
                           if c["endpoint_identity"]["start"]
                           and c["endpoint_identity"]["end"]),
        "geo_ok": sum(1 for c in cells if c["geometry_continuity"]),
        "cells_tracked_better": sum(
            1 for c in cells
            if c["tracked_F1_jump_count"] < c["raw_F1_jump_count"]),
        "cells_tracked_worse": sum(
            1 for c in cells
            if c["tracked_F1_jump_count"] > c["raw_F1_jump_count"]),
        "cells_equal": sum(
            1 for c in cells
            if c["tracked_F1_jump_count"] == c["raw_F1_jump_count"]),
    }
    by_pair = {}
    for c in cells:
        by_pair.setdefault(c["pair"], []).append(c)
    pair_agg = {}
    for p, rows in by_pair.items():
        pair_agg[p] = {
            "n": len(rows),
            "raw_jumps": sum(r["raw_F1_jump_count"] for r in rows),
            "tracked_jumps": sum(r["tracked_F1_jump_count"] for r in rows),
        }
    by_f0 = {}
    for c in cells:
        by_f0.setdefault(str(c["f0"]), []).append(c)
    f0_agg = {
        k: {
            "raw_jumps": sum(r["raw_F1_jump_count"] for r in rows),
            "tracked_jumps": sum(r["tracked_F1_jump_count"] for r in rows),
        } for k, rows in by_f0.items()}

    out = {
        "gate": "P4-B instrument holdout — F1_mode_track independent validation",
        "DEV_excluded": "a→i@220 smoothstep N=65 (pcf12) — method discovery only",
        "frozen": [
            "geometry + identity targets + renderer/NSF + P1.3 IG-3",
            "mode_track + continuity_cost_hz=80 (no retune)",
            "no geo-lib targets in assignment",
            "no pass-rate threshold (report only)",
        ],
        "holdout_grid": {
            "pairs": [f"{a}->{b}" for a, b in PAIRS],
            "shapes": list(SHAPES.keys()),
            "F0": F0S, "alpha": ALPHAS, "T": T,
        },
        "metrics_per_cell": [
            "raw_F1_jump_count", "tracked_F1_jump_count",
            "tracking_failures", "mode_switch_count",
            "endpoint_identity", "geometry_continuity",
        ],
        "cells": cells,
        "aggregate": agg,
        "by_pair": pair_agg,
        "by_F0": f0_agg,
        "promote_to_P4_B_instrument": False,  # pending human/principal read
        "status": {
            "P4_B": "PARTIAL",
            "F1_mode_track": "HOLDOUT_VALIDATED_REPORTED",
            "P4_continuous": "LOCKED",
            "P3_B": "DEFERRED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("AGGREGATE", json.dumps(agg, indent=1))
    print("->", OUT)


if __name__ == "__main__":
    main()
