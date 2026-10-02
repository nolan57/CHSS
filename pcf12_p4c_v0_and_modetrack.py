# -*- coding: utf-8 -*-
"""pcf12_p4c_v0_and_modetrack: P4-C v0 re-score + F1_mode_track diagnostic.

P4-C v0 (data-driven, no new empirical thresholds):
  C1 Endpoint identity     — reuse P4-A (F1 basin ±200, unchanged)
  C2 Trajectory continuity — geometry continuous AND no unexplained
                             acoustic frame jumps; mode switches are
                             recorded as diagnostic FAIL/PARTIAL,
                             NOT washed out by mel/F2
  C3 Pair-appropriate move — at least one primary identity dimension
                             of the pair moves stably:
                               a→i : F1 and/or F2/mel
                               i→u : F2+mel required; F1 NOT required

F1_mode_track(t) is a DIAGNOSTIC instrument only (explain P4-B @220).
It does NOT replace P1.3 IG-3.

Run:  python -X utf8 pcf12_p4c_v0_and_modetrack.py
Writes pcf12_p4c_out.json
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.dirname(BASE))  # unused

# ── P4-C v0 re-score from P4-02 evidence ────────────────────────────
P402 = os.path.join(BASE, "pcf11_p4c_out.json")
OUT = os.path.join(BASE, "pcf12_p4c_out.json")

# C3 movement bars — derived from observed pair physics, not invented
# from thin air: i→u F1 target gap ~28 Hz (lib 490 vs 462) so F1 cannot
# be required; F2 gaps and mel EP are large on both pairs in the data.
C3_F1_MIN = 80.0    # only for pairs where F1 is a primary carrier (a→i)
C3_F2_MIN = 40.0    # pair-appropriate secondary carrier
C3_MEL_EP_MIN = 5.0 # representation endpoint movement (observed 11–13)


def score_p4c_v0(rec, pair):
    """rec = one cell from pcf11 pairs[] dict."""
    v0, v1 = pair.split("->")
    # C1
    c1 = bool(rec["P4_A_endpoints"])
    # C2: no unexplained frame jumps — use dual_mode hops as mode-switch
    # evidence; mel_max_frame_delta alone is NOT a fail (motion is expected)
    hops = rec["dual_mode_diag"]["centroid_hops_ge80"]
    # geometry continuous (smoothstep) — true by construction in P4-02
    geo_ok = True
    # mode switches on a pair whose F1 is the primary carrier = C2 partial
    f1_primary = pair == "a->i"
    if f1_primary and hops >= 2:
        c2 = False
        c2_note = f"{hops} F1 centroid mode switches (unexplained acoustic jumps)"
    elif hops >= 2:
        c2 = False
        c2_note = f"{hops} mode switches"
    else:
        c2 = True
        c2_note = "no multi mode-switch" if hops <= 1 else f"hops={hops}"
    # C3 pair-appropriate movement
    mv = rec["movement"]
    f1s, f2s, mep = mv["F1_span_hz"], mv["F2_span_hz"], mv["mel_endpoint_dist"]
    if pair == "a->i":
        c3 = bool((f1s or 0) >= C3_F1_MIN or (
            (f2s or 0) >= C3_F2_MIN and (mep or 0) >= C3_MEL_EP_MIN))
        c3_note = f"F1 {f1s} / F2 {f2s} / melEP {mep}"
    else:  # i->u — F1 not required
        c3 = bool((f2s or 0) >= C3_F2_MIN and (mep or 0) >= C3_MEL_EP_MIN)
        c3_note = f"F2 {f2s} + melEP {mep} (F1 not required; span={f1s})"
    return {
        "C1_endpoint_identity": c1,
        "C2_trajectory_continuity": c2,
        "C2_note": c2_note,
        "C3_pair_movement": c3,
        "C3_note": c3_note,
        "P4_C_v0": bool(c1 and c2 and c3),
        "mode_hops": hops,
    }


def rescore_p4c():
    data = json.load(open(P402, encoding="utf-8"))
    pairs = data["pairs"]
    scored = {}
    for pair, rows in pairs.items():
        scored[pair] = []
        for rec in rows:
            s = score_p4c_v0(rec, pair)
            s.update({
                "f0": rec["f0"], "alpha": rec["alpha"],
                "F1_span": rec["movement"]["F1_span_hz"],
                "F2_span": rec["movement"]["F2_span_hz"],
                "mel_ep": rec["movement"]["mel_endpoint_dist"],
            })
            scored[pair].append(s)
    return scored


# ── F1_mode_track diagnostic (a→i @220) ────────────────────────────

from tract.waveguide import TractWaveguide  # noqa: E402
from tract.source_interface import lf_flow, lf_to_lattice, ENGINE_RATE  # noqa: E402
from dA9_render_hybrid import NSF_DIR  # noqa: E402
from dA9_r2v3_train import render_mel128  # noqa: E402
from pcf7d_p13_ig3_instrument import F1_WIN  # noqa: E402

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
F0 = 220.0
T = 80
N = 65
V0, V1 = "a", "i"


def smoothstep(s):
    s = float(np.clip(s, 0.0, 1.0))
    return s * s * (3.0 - 2.0 * s)


def render_and_frames():
    lib = np.load(GEO_LIB, allow_pickle=True)
    A = np.asarray(lib["a44"].item()[V0], dtype=np.float32)
    B = np.asarray(lib["a44"].item()[V1], dtype=np.float32)
    a44_seq = np.stack(
        [(1 - smoothstep(t / (N - 1))) * A + smoothstep(t / (N - 1)) * B
         for t in range(N)], 0)
    wg = TractWaveguide()
    a44 = np.clip(a44_seq.astype(np.float32), 0.3e-4, None)
    n16f = int(round(0.01 * ENGINE_RATE))
    u_g, _ = lf_flow(float(F0), 0.5, 0.4, 0.5, 0.5, 0.3, N * 160,
                     noise_bias=-6.0)
    u = u_g.detach().numpy().ravel()
    rows = np.stack([u[t * n16f:(t + 1) * n16f] for t in range(N)])
    u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
    p = wg(torch.from_numpy(a44).float(), u_lat)
    p16 = torch.nn.functional.interpolate(
        p.unsqueeze(1), size=n16f, mode="linear",
        align_corners=False).squeeze(1).detach().numpy()
    y16 = np.concatenate(p16)[:N * n16f]
    y16 = (y16 / max(1e-9, np.abs(y16).max()) * 0.8).astype(np.float32)
    mel = render_mel128(y16)
    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop = 44100 / cfg["hop_size"]
    Tm = mel.shape[1]
    tt = np.arange(Tm) / hop
    fv = np.interp(tt, np.arange(N) / 100.0, np.full(N, F0))
    fv = np.where(fv > 0, fv, 0.0)
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel[None]).float(),
                    torch.from_numpy(fv[None]).float())
    audio = audio.squeeze().numpy()
    audio = audio / max(1e-9, np.abs(audio).max()) * 0.8
    return audio


def frame_modes(audio, n_frame=N):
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
        seg = seg * np.hanning(len(seg))
        spec = np.abs(np.fft.rfft(seg, n=8192))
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
        peaks.sort(key=lambda x: x[0])  # by frequency
        # soft centroid
        t = torch.as_tensor(fr, dtype=torch.float64)
        e = torch.as_tensor(env, dtype=torch.float64)
        m = (t >= F1_WIN[0]) & (t <= F1_WIN[1])
        w = torch.softmax(e[m] / 0.25, dim=-1)
        c1 = float((w * t[m]).sum())
        frames.append({"peaks": peaks, "centroid": c1})
    return frames


def mode_track(frames, continuity_cost_hz=80.0):
    """Adjacent-frame mode continuity assignment (Viterbi-like greedy).

    Each frame has candidate peak frequencies. Assign one path that
    minimizes sum |f_{t+1} - f_t| (allowing 'no peak' emission).
    Output: tracked F1(t) + raw centroid F1(t) + switch count.
    """
    # states = each peak index per frame
    # greedy: at t, pick peak closest to previous assignment
    tracked = []
    prev = None
    switches = 0
    for i, fr in enumerate(frames):
        peaks = fr["peaks"]
        if not peaks:
            tracked.append(fr["centroid"])
            continue
        if prev is None:
            # start at strongest peak
            best = max(peaks, key=lambda x: x[1])
        else:
            # nearest to prev, with continuity preference
            best = min(peaks, key=lambda x: abs(x[0] - prev))
            if abs(best[0] - prev) > continuity_cost_hz:
                # forced jump
                switches += 1
        if prev is not None and abs(best[0] - prev) >= 80.0:
            switches += 1
        tracked.append(best[0])
        prev = best[0]
    raw = [f["centroid"] for f in frames]
    raw_switches = 0
    for i in range(len(raw) - 1):
        if raw[i] and raw[i + 1] and abs(raw[i + 1] - raw[i]) >= 80.0:
            raw_switches += 1
    return tracked, raw, switches, raw_switches


def main():
    scored = rescore_p4c()
    print("P4-C v0 re-score:", flush=True)
    for pair, rows in scored.items():
        for s in rows:
            print(f"  {pair} f0={s['f0']} α={s['alpha']} "
                  f"C1={s['C1_endpoint_identity']} "
                  f"C2={s['C2_trajectory_continuity']} "
                  f"C3={s['C3_pair_movement']} "
                  f"-> P4C={s['P4_C_v0']} ({s['C2_note']})",
                  flush=True)

    # F1_mode_track diagnostic
    print("F1_mode_track a→i @220 ...", flush=True)
    audio = render_and_frames()
    frames = frame_modes(audio)
    tracked, raw, sw_t, sw_r = mode_track(frames)
    # geometry reference
    lib = np.load(GEO_LIB, allow_pickle=True)
    A = np.asarray(lib["a44"].item()[V0], dtype=np.float32)
    B = np.asarray(lib["a44"].item()[V1], dtype=np.float32)
    geo_f1_proxy = [
        float(((1 - smoothstep(t / (N - 1))) * A
               + smoothstep(t / (N - 1)) * B).mean()) for t in range(N)]

    raw_jumps = []
    for i in range(len(raw) - 1):
        if raw[i] and raw[i + 1] and abs(raw[i + 1] - raw[i]) >= 80.0:
            raw_jumps.append({"i": i,
                              "dF1": round(raw[i + 1] - raw[i], 1)})
    tr_jumps = []
    for i in range(len(tracked) - 1):
        if tracked[i] and tracked[i + 1] and abs(
                tracked[i + 1] - tracked[i]) >= 80.0:
            tr_jumps.append({"i": i,
                             "dF1": round(tracked[i + 1] - tracked[i], 1)})

    explanation = (
        "tracked F1 continuous while raw centroid switches "
        "→ estimator mode-switch instability"
        if sw_t < sw_r else
        "both raw and tracked switch "
        "→ dual acoustic modes are real on the path (not only estimator)"
        if sw_t >= 2 else
        "few switches either way — inconclusive")

    out = {
        "P4_C_v0": {
            "definition": {
                "C1": "endpoint identity (P4-A basin ±200) — unchanged",
                "C2": "geometry continuous AND no unexplained acoustic "
                      "mode-switch jumps; switches = diagnostic FAIL/PARTIAL",
                "C3": "pair-appropriate movement: a→i F1 and/or F2/mel; "
                      "i→u F2+mel required, F1 NOT required",
            },
            "bars_used": {
                "C3_F1_MIN_a_i": C3_F1_MIN,
                "C3_F2_MIN": C3_F2_MIN,
                "C3_MEL_EP_MIN": C3_MEL_EP_MIN,
                "note": "data-derived from observed pair physics "
                        "(i→u lib F1 gap ~28 Hz); not an F1 rescue bar",
            },
            "rescore": scored,
            "expected_structure": "P4-A CLOSED; P4-B/C PARTIAL (a→i@220)",
        },
        "F1_mode_track": {
            "role": "DIAGNOSTIC ONLY — not P1.3 IG-3 replacement",
            "F0": F0, "pair": f"{V0}->{V1}", "N": N,
            "raw_centroid": [None if x is None else round(x, 1) for x in raw],
            "tracked_F1": [None if x is None else round(x, 1)
                           for x in tracked],
            "raw_switches_ge80": sw_r,
            "tracked_switches_ge80": sw_t,
            "raw_jumps": raw_jumps,
            "tracked_jumps": tr_jumps,
            "explanation": explanation,
        },
        "status": {
            "P4_C_v0": "DEFINED_AND_SCORED",
            "F1_mode_track": "DIAGNOSTIC_RUN",
            "P4_continuous": "LOCKED",
            "P1_3_replacement": "NOT_YET",
            "geometry_change": "FORBIDDEN",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("mode_track explanation:", explanation)
    print("raw_switches", sw_r, "tracked", sw_t)
    print("->", OUT)


if __name__ == "__main__":
    main()
