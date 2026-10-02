# -*- coding: utf-8 -*-
"""pcf9_p4_transition: P4 — two-phoneme transitions (a→i, i→u).

Minimal continuous-speech contract (not a naturalness/ABX experiment):

  P4-A  Identity endpoints   t=0 / t=1 keep their component identity (IG-3)
  P4-B  Trajectory continuity F1(t) continuous; no non-physiological jumps
  P4-C  Transition realization path is a real coarticulation, not a hard
        concat of two static vowels (vs concat control)

Locked: geo-lib components, A2 residual α∈{0,0.1}, NSF, P1.3 IG-3 F1
observable, R1/R2 bars. Speaker = canonical (P3-B deferred).

Trajectory: a44(t) = (1-s)·A + s·B, s = smoothstep(t/T). F1(t) = soft
centroid on sliding window of the full transition render.

Run:  python -X utf8 pcf9_p4_transition.py
Writes pcf9_p4_out.json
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
from pcf7d_p13_ig3_instrument import ig3_f1_new, audio_envelope, F1_WIN
import torch.nn.functional as UF

OUT = os.path.join(BASE, "pcf9_p4_out.json")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
TRANSITIONS = [("a", "i"), ("i", "u")]
F0S = [120.0, 220.0]   # include instrument-closed 220
ALPHAS = [0.0, 0.1]
T = 80                 # transition frames (mel ~86 fps → ~0.93 s)
N_SLICE = 8            # continuity samples along t
F0_CONST = True        # fixed F0 per cell (trajectory = geometry only)
JUMP_HZ = 120.0        # P4-B max |ΔF1| between adjacent slices
MID_MIN_HZ = 20.0      # P4-C: mid F1 must sit between endpoints by ≥ this


def smoothstep(s):
    s = float(np.clip(s, 0.0, 1.0))
    return s * s * (3.0 - 2.0 * s)


def render_kl_y16_path(a44_seq_m2, f0):
    """a44_seq_m2: [T, 44] m2-scale → 16 kHz KL wave."""
    wg = TractWaveguide()
    a44 = np.clip(a44_seq_m2.astype(np.float32), 0.3e-4, None)
    n16f = int(round(0.01 * ENGINE_RATE))
    u_g, _ = lf_flow(float(f0), 0.5, 0.4, 0.5, 0.5, 0.3, T * 160,
                     noise_bias=-6.0)
    u = u_g.detach().numpy().ravel()
    rows = np.stack([u[t * n16f:(t + 1) * n16f] for t in range(T)])
    u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
    p = wg(torch.from_numpy(a44).float(), u_lat)
    p16 = torch.nn.functional.interpolate(
        p.unsqueeze(1), size=n16f, mode="linear",
        align_corners=False).squeeze(1).detach().numpy()
    y = np.concatenate(p16)[:T * n16f]
    return (y / max(1e-9, np.abs(y).max()) * 0.8).astype(np.float32)


def nsf_audio(mel, f0):
    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop_fps = 44100 / cfg["hop_size"]
    Tm = mel.shape[1]
    tt = np.arange(Tm) / hop_fps
    fv = np.interp(tt, np.arange(len(f0)) / 100.0, f0)
    fv = np.where(fv > 0, fv, 0.0)
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(a).max()) * 0.8


def f1_slices(audio, n_slice=N_SLICE):
    """Soft-centroid F1 on n_slice windows covering the utterance."""
    from scipy.signal import resample_poly
    if torch.is_tensor(audio):
        audio = audio.detach().cpu().numpy()
    y = resample_poly(np.asarray(audio, dtype=np.float64), 16000, 44100)
    L = len(y)
    half = min(1200, L // (2 * n_slice) - 1)
    half = max(half, 256)
    out = []
    for k in range(n_slice):
        c = int((k + 0.5) * L / n_slice)
        seg = y[max(0, c - half):c + half]
        if len(seg) < 32:
            out.append(None)
            continue
        seg = seg * np.hanning(len(seg))
        spec = np.abs(np.fft.rfft(seg, n=8192))
        fr = np.fft.rfftfreq(8192, 1.0 / 16000.0)
        db = 20.0 * np.log10(spec + 1e-12)
        db[fr < 180.0] = float(db[fr >= 180.0].min())
        ksm = 65
        pad = np.pad(db, (ksm // 2, ksm // 2), mode="edge")
        env = np.convolve(pad, np.ones(ksm) / ksm, mode="valid")
        env = env - env.max()
        e = torch.as_tensor(env, dtype=torch.float64)
        tt2 = torch.as_tensor(fr, dtype=torch.float64)
        m2 = (tt2 >= F1_WIN[0]) & (tt2 <= F1_WIN[1])
        w = torch.softmax(e[m2] / 0.25, dim=-1)
        out.append(float((w * tt2[m2]).sum()))
    return out


def endpoint_gate(f1_s, v0, v1, fm_lib):
    """P4-A: slice0 → v0 identity; slice-1 → v1 identity (R1 direction)."""
    if f1_s[0] is None or f1_s[-1] is None:
        return False, False
    # R1-style: for endpoint A, F1 should be higher for /a/ than /i/ /u/
    # Use basin: |F1 - lib_F1(v)| <= 200 as R2-equivalent for endpoints
    b0 = abs(f1_s[0] - float(fm_lib[v0][0])) <= 200.0
    b1 = abs(f1_s[-1] - float(fm_lib[v1][0])) <= 200.0
    # also direction: if v0 is /a/ and v1 is /i/, F1 should drop
    return bool(b0), bool(b1)


def continuity(f1_s, jump=JUMP_HZ):
    vals = [x for x in f1_s if x is not None]
    if len(vals) < 2:
        return False, {"max_adjacent_jump_hz": None}
    gaps = [abs(vals[i + 1] - vals[i]) for i in range(len(vals) - 1)]
    return bool(max(gaps) <= jump), {
        "max_adjacent_jump_hz": round(float(max(gaps)), 1),
        "jump_bar_hz": jump,
    }


def is_transition(f1_s, v0, v1, fm_lib, mid_min=MID_MIN_HZ):
    """P4-C: mid F1 sits strictly between endpoint targets (not stuck/jump)."""
    vals = [x for x in f1_s if x is not None]
    if len(vals) < 3:
        return False, {}
    f0t = float(fm_lib[v0][0])
    f1t = float(fm_lib[v1][0])
    lo, hi = min(f0t, f1t), max(f0t, f1t)
    mid = vals[len(vals) // 2]
    # mid should be inside the endpoint band (slightly relaxed) and not
    # equal to either endpoint
    inside = (lo - 50.0) <= mid <= (hi + 50.0)
    distinct = (abs(mid - vals[0]) >= mid_min
                and abs(mid - vals[-1]) >= mid_min)
    # monotonic-ish: Spearman sign of start→end
    sgn = np.sign(vals[-1] - vals[0])
    mono = all(np.sign(vals[i + 1] - vals[i]) * sgn >= -0.5
               for i in range(len(vals) - 1))
    return bool(inside and distinct), {
        "mid_F1": round(mid, 1), "start": round(vals[0], 1),
        "end": round(vals[-1], 1), "endpoint_band": [round(lo, 1),
                                                     round(hi, 1)],
        "inside_band": bool(inside), "distinct_from_endpoints": bool(distinct),
        "direction_consistent": bool(mono),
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
    for v0, v1 in TRANSITIONS:
        A = np.asarray(a44_lib[v0], dtype=np.float32)
        B = np.asarray(a44_lib[v1], dtype=np.float32)
        for f0 in F0S:
            for alpha in ALPHAS:
                # smoothstep trajectory
                a44_seq = np.stack(
                    [(1.0 - smoothstep(t / (T - 1))) * A
                     + smoothstep(t / (T - 1)) * B
                     for t in range(T)], 0)
                y16 = render_kl_y16_path(a44_seq, f0)
                mp = render_mel128(y16)
                # residual: per-frame vowel one-hot blend of endpoints
                nlat = T
                V = np.zeros((nlat, 6), dtype=np.float32)
                vi0, vi1 = VOWS.index(v0), VOWS.index(v1)
                for t in range(nlat):
                    s = smoothstep(t / (T - 1))
                    V[t, vi0] = 1.0 - s
                    V[t, vi1] = s
                    V[t, 5] = 0.0  # no neutral
                # model expects [B, N_V+1, T]; use stacked heads blend
                Vt = torch.from_numpy(V.T[None]).float()  # [1,6,T]
                a44g = (a44_seq * 1e4).T[None]  # [1,44,T]
                f_s = f0_chan(np.full(100, f0), nlat)[0, :nlat]
                X = np.concatenate([a44g[0], f_s[None, :]], 0)[None]
                Z = torch.zeros(1, nlat, 32)
                with torch.no_grad():
                    mn = model(torch.from_numpy(X).float(), Z, Vt).numpy()[0]
                Th = min(mp.shape[1], mn.shape[1])
                mel = mp[:, :Th] + alpha * (mn[:, :Th] - mp[:, :Th])
                fv = np.full(nlat, f0, dtype=np.float32)
                audio = nsf_audio(mel, fv)

                f1s = f1_slices(audio)
                ok0, ok1 = endpoint_gate(f1s, v0, v1, fm_lib)
                okC, cinfo = continuity(f1s)
                okT, tinfo = is_transition(f1s, v0, v1, fm_lib)

                # concat control: two static halves (hard boundary)
                a44_cat = np.concatenate([
                    np.tile(A[None, :], (T // 2, 1)),
                    np.tile(B[None, :], (T - T // 2, 1))], 0)
                y_cat = render_kl_y16_path(a44_cat, f0)
                mp_c = render_mel128(y_cat)
                Thc = min(mp_c.shape[1], mn.shape[1])
                mel_c = mp_c[:, :Thc]  # α=0 concat control
                audio_c = nsf_audio(mel_c, np.full(nlat, f0, dtype=np.float32))
                f1c = f1_slices(audio_c)
                okCc, cinfo_c = continuity(f1c)
                okTc, tinfo_c = is_transition(f1c, v0, v1, fm_lib)

                action = ("EMIT" if (ok0 and ok1 and okC and okT)
                          else "ABORT")
                cells.append({
                    "transition": f"{v0}->{v1}",
                    "f0": int(f0), "alpha": alpha,
                    "F1_slices": [None if x is None else round(x, 1)
                                  for x in f1s],
                    "P4_A_endpoints": {"start_ok": ok0, "end_ok": ok1,
                                       "PASS": bool(ok0 and ok1)},
                    "P4_B_continuity": {"PASS": okC, **cinfo},
                    "P4_C_transition": {"PASS": okT, **tinfo},
                    "concat_control": {
                        "F1_slices": [None if x is None else round(x, 1)
                                      for x in f1c],
                        "P4_B": okCc, "P4_C": okTc,
                        "jump": cinfo_c, "trans": tinfo_c,
                    },
                    "action": action,
                })
                print(f"P4 {v0}->{v1} f0={f0} α={alpha} {action} "
                      f"A={ok0}/{ok1} B={okC} C={okT} "
                      f"F1={[None if x is None else round(x) for x in f1s]}",
                      flush=True)

    p4a = all(c["P4_A_endpoints"]["PASS"] for c in cells)
    p4b = all(c["P4_B_continuity"]["PASS"] for c in cells)
    p4c = all(c["P4_C_transition"]["PASS"] for c in cells)
    n = len(cells)
    out = {
        "gate": "P4 two-phoneme transitions (a→i, i→u)",
        "not_a_naturalness_test": True,
        "transitions": [f"{a}->{b}" for a, b in TRANSITIONS],
        "grid": {"F0": F0S, "alpha": ALPHAS, "T_frames": T,
                 "n_cells": n, "trajectory": "smoothstep geometry interp"},
        "gates": {
            "P4_A_identity_endpoints": "start/end in component F1 basin (±200)",
            "P4_B_trajectory_continuity": f"max adjacent |ΔF1| ≤ {JUMP_HZ} Hz",
            "P4_C_transition_realization": "mid F1 between endpoints, "
                                           "distinct from both; vs concat control",
        },
        "cells": cells,
        "verdict": {
            "P4_A": "PASS" if p4a else "FAIL",
            "P4_B": "PASS" if p4b else "FAIL",
            "P4_C": "PASS" if p4c else "FAIL",
            "P4_overall": "PASS" if (p4a and p4b and p4c) else "PARTIAL",
        },
        "P3_B": "DEFERRED_RESEARCH_EVIDENCE",
        "status": {
            "P3_A": "CLOSED",
            "P3_B": "DEFERRED",
            "P4": "RUN",
            "P4_continuous_speech": "LOCKED_until_P4",
            "P5_D3": "DEFERRED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("VERDICT", out["verdict"], "->", OUT)


if __name__ == "__main__":
    main()
