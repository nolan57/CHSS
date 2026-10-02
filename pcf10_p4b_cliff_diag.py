# -*- coding: utf-8 -*-
"""pcf10_p4b_cliff_diag: P4-01 — localize the a→i @220 mid-path F1 cliff.

Not a smoothing pass. Fixed: same a19 endpoints, same /a/→/i/, F0=220,
α, smoothstep, IG-3 P1.3 instrument. Dense sample N=65.

Records per t: geometry a44, IG-3 soft-centroid F1, old env_formants,
mel frame, ΔF1/Δt, geometry Δ.

Decision:
  A  geometry smooth, F1 jumps  → acoustic mapping / 220 observable cliff
  B  geometry kinks, F1 jumps   → trajectory parameterization problem

Run:  python -X utf8 pcf10_p4b_cliff_diag.py
Writes pcf10_p4b_out.json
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
from dA9_r2v3_train import render_mel128, f0_chan
from pcf4_a2_zwv1_indep import env_formants
from pcf7d_p13_ig3_instrument import F1_WIN

OUT = os.path.join(BASE, "pcf10_p4b_out.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
V0, V1 = "a", "i"
F0 = 220.0
ALPHA = 0.0          # isolate physical path first (P4 cliff seen at α=0)
N = 65               # dense trajectory samples
T = N


def smoothstep(s):
    s = float(np.clip(s, 0.0, 1.0))
    return s * s * (3.0 - 2.0 * s)


def render_kl_y16_path(a44_seq_m2, f0, Tn):
    wg = TractWaveguide()
    a44 = np.clip(a44_seq_m2.astype(np.float32), 0.3e-4, None)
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
    y = np.concatenate(p16)[:Tn * n16f]
    return (y / max(1e-9, np.abs(y).max()) * 0.8).astype(np.float32)


def nsf_audio(mel, f0_track):
    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    hop_fps = 44100 / cfg["hop_size"]
    Tm = mel.shape[1]
    tt = np.arange(Tm) / hop_fps
    fv = np.interp(tt, np.arange(len(f0_track)) / 100.0, f0_track)
    fv = np.where(fv > 0, fv, 0.0)
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(a).max()) * 0.8


def soft_f1_window(y, sr, t_center, half=800):
    from scipy.signal import resample_poly
    y16 = resample_poly(np.asarray(y, dtype=np.float64), 16000, sr)
    c = int(t_center * 16000)
    seg = y16[max(0, c - half):c + half]
    if len(seg) < 64:
        return None
    seg = seg * np.hanning(len(seg))
    spec = np.abs(np.fft.rfft(seg, n=8192))
    fr = np.fft.rfftfreq(8192, 1.0 / 16000.0)
    db = 20.0 * np.log10(spec + 1e-12)
    db[fr < 180.0] = float(db[fr >= 180.0].min())
    k = 65
    pad = np.pad(db, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    env = env - env.max()
    t = torch.as_tensor(fr, dtype=torch.float64)
    e = torch.as_tensor(env, dtype=torch.float64)
    m = (t >= F1_WIN[0]) & (t <= F1_WIN[1])
    w = torch.softmax(e[m] / 0.25, dim=-1)
    return float((w * t[m]).sum())


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    A = np.asarray(lib["a44"].item()[V0], dtype=np.float32)
    B = np.asarray(lib["a44"].item()[V1], dtype=np.float32)
    fm = lib["formants_meas"].item()

    # geometry path (dense)
    s_list = [smoothstep(t / (N - 1)) for t in range(N)]
    a44_seq = np.stack([(1 - s) * A + s * B for s in s_list], 0)

    # geometry smoothness
    geo_step = np.linalg.norm(np.diff(a44_seq, axis=0), axis=1)
    geo_acc = np.diff(geo_step)  # second difference of step size
    geo_smooth = bool(np.max(np.abs(geo_acc)) <
                      10.0 * (np.median(np.abs(geo_acc)) + 1e-9) + 1e-6)

    y16 = render_kl_y16_path(a44_seq, F0, N)
    mp = render_mel128(y16)
    # α=0: physical only (cliff already present in P4 at α=0)
    audio = nsf_audio(mp, np.full(N, F0, dtype=np.float32))

    # per-t F1 (soft centroid) + old env_formants on local windows
    dur = len(audio) / 44100.0
    f1_new, f1_old, t_s = [], [], []
    for i in range(N):
        tc = (i + 0.5) / N * dur
        t_s.append(round(tc, 4))
        f1_new.append(soft_f1_window(audio, 44100, tc))
        # old instrument on a short slice — diagnostic only
        # reuse full-audio env_formants is wrong; use same window family
        f1_old.append(None)  # filled below via env_formants on slices

    # old-style peak picker on the same window spectrum (diagnostic only)
    from scipy.signal import resample_poly
    y16a = resample_poly(np.asarray(audio, dtype=np.float64), 16000, 44100)
    for i in range(N):
        c = int((i + 0.5) / N * len(y16a))
        half = min(1200, len(y16a) // (2 * N) - 1)
        half = max(half, 256)
        seg = y16a[max(0, c - half):c + half]
        if len(seg) < 32:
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
                    and fr[j] >= 180.0 and env[j] >= -20.0):
                peaks.append(float(fr[j]))
        merged = []
        for pfr in peaks:
            if merged and pfr - merged[-1] < 150.0:
                continue
            merged.append(pfr)
        f1_old[i] = merged[0] if merged else None

    # derivatives
    dF1 = []
    for i in range(N - 1):
        if f1_new[i] is None or f1_new[i + 1] is None:
            dF1.append(None)
        else:
            dF1.append(round(f1_new[i + 1] - f1_new[i], 2))

    # mel per-frame distance to previous (representation jump)
    # mel hop ≠ KL frame count — map N trajectory steps onto mel columns
    Tm = mp.shape[1]
    mel_d = [None]
    for i in range(1, N):
        j0 = int((i - 1) * (Tm - 1) / (N - 1))
        j1 = int(i * (Tm - 1) / (N - 1))
        if j1 == j0:
            mel_d.append(mel_d[-1])
        else:
            mel_d.append(round(float(
                np.abs(mp[:, j1] - mp[:, j0]).mean()), 5))

    # cliff detection on new instrument
    vals = [x for x in f1_new if x is not None]
    jumps = [(i, dF1[i]) for i in range(len(dF1))
             if dF1[i] is not None and abs(dF1[i]) >= 80.0]
    max_jump = max((abs(d) for _, d in jumps), default=0.0)

    # Case A vs B
    if geo_smooth and max_jump >= 80.0:
        case = "A_acoustic_mapping_cliff"
        reading = ("geometry path is smooth (smoothstep, no kink); F1 jumps "
                   f"max {max_jump:.0f} Hz → 220-Hz geometry→acoustic "
                   "observable / resonance interaction, not trajectory math")
    elif (not geo_smooth) and max_jump >= 80.0:
        case = "B_geometry_kink"
        reading = "geometry second-difference abnormal AND F1 jumps → fix trajectory"
    elif max_jump < 80.0:
        case = "NO_CLIFF"
        reading = "dense sample does not reproduce ≥80 Hz cliff"
    else:
        case = "OTHER"
        reading = "see arrays"

    rows = []
    for i in range(N):
        rows.append({
            "i": i, "s": round(s_list[i], 4), "t_s": t_s[i],
            "F1_new": None if f1_new[i] is None else round(f1_new[i], 1),
            "F1_old_env": (None if f1_old[i] is None
                           else round(f1_old[i], 1)),
            "dF1": dF1[i] if i < N - 1 else None,
            "mel_d": mel_d[i],
            "geo_step_norm": (round(float(geo_step[i]), 6)
                              if i < N - 1 else None),
            "a44_mean": round(float(a44_seq[i].mean()), 6),
        })

    out = {
        "gate": "P4-01 — dense-sample a→i @220 cliff localization",
        "fixed": ["a19 endpoints", "smoothstep", f"F0={F0}", f"α={ALPHA}",
                  "IG-3 P1.3 soft centroid", "NSF", "no trajectory redesign"],
        "N_samples": N,
        "endpoint_lib_F1": {V0: float(fm[V0][0]), V1: float(fm[V1][0])},
        "geometry": {
            "smoothstep": True,
            "max_step_norm": round(float(geo_step.max()), 6),
            "step_norm_cv": round(float(geo_step.std() / geo_step.mean()), 6),
            "second_diff_max": round(float(np.max(np.abs(geo_acc))), 8),
            "smooth_no_kink": geo_smooth,
        },
        "F1_new_soft_centroid": [None if x is None else round(x, 1)
                                 for x in f1_new],
        "F1_old_env_formants": [None if x is None else round(x, 1)
                                for x in f1_old],
        "dF1": dF1,
        "mel_frame_delta": mel_d,
        "cliff_jumps_ge80Hz": [{"i": i, "dF1": d} for i, d in jumps],
        "max_abs_jump_hz": round(float(max_jump), 1),
        "case": case,
        "reading": reading,
        "rows": rows,
        "P3_B": "DEFERRED_RESEARCH_EVIDENCE",
        "status": {
            "P4_A": "CLOSED",
            "P4_B": "PARTIAL",
            "P4_01_diag": "RUN",
            "P4_02_pair_metric": "NOT_RUN",
            "P4_continuous": "LOCKED",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("case", case)
    print("geo_smooth", geo_smooth, "max_jump", max_jump)
    print("F1_new", out["F1_new_soft_centroid"])
    print("jumps", out["cliff_jumps_ge80Hz"])
    print("->", OUT)


if __name__ == "__main__":
    main()
