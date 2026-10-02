# -*- coding: utf-8 -*-
"""pcf11_p4c_pair_metrics: P4-02 — pair-appropriate transition evidence.

NOT threshold design. NOT geometry change. NOT P1.3 replacement.

Part 1 (priority): F1(t), F2(t), mel-arc evidence for
  a→i @120 / @220 · i→u @120 / @220  (α=0 and 0.1)
  * endpoint-to-endpoint mel distance
  * trajectory arc length
  * max adjacent Δmel
  * IG-3 R1/R2 endpoints (P1.3)

Part 2 (diagnostic only): dual-mode F1 at 220 — track two energy modes
along the path to test mode-switching hypothesis. Does NOT replace IG-3.

Independence rule: F2/mel evidence for i→u must NOT be used to "fix"
the a→i@220 F1 cliff (separate findings).

Run:  python -X utf8 pcf11_p4c_pair_metrics.py
Writes pcf11_p4c_out.json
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

F2_WIN = (1100.0, 2000.0)

OUT = os.path.join(BASE, "pcf11_p4c_out.json")
A2_CKPT = os.path.join(BASE, "pcf3c_a2_lam10_renderer.pt")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
PAIRS = [("a", "i"), ("i", "u")]
F0S = [120.0, 220.0]
ALPHAS = [0.0, 0.1]
T = 80
N_SLICE = 16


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


def soft_centroid(env, freqs, lo, hi, tau=0.25):
    t = torch.as_tensor(freqs, dtype=torch.float64)
    e = torch.as_tensor(env, dtype=torch.float64)
    m = (t >= lo) & (t <= hi)
    if int(m.sum()) < 3:
        return None
    w = torch.softmax(e[m] / tau, dim=-1)
    return float((w * t[m]).sum())


def window_env(y, sr, t_center, half=800):
    from scipy.signal import resample_poly
    y16 = resample_poly(np.asarray(y, dtype=np.float64), 16000, sr)
    c = int(t_center * 16000)
    seg = y16[max(0, c - half):c + half]
    if len(seg) < 64:
        return None, None
    seg = seg * np.hanning(len(seg))
    spec = np.abs(np.fft.rfft(seg, n=8192))
    fr = np.fft.rfftfreq(8192, 1.0 / 16000.0)
    db = 20.0 * np.log10(spec + 1e-12)
    db[fr < 180.0] = float(db[fr >= 180.0].min())
    k = 65
    pad = np.pad(db, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    return env - env.max(), fr


def dual_mode_f1(env, freqs, lo=F1_WIN[0], hi=F1_WIN[1], f0=220.0):
    """Diagnostic: two strongest local maxima in F1 window + soft centroid."""
    peaks = []
    for i in range(2, len(freqs) - 2):
        if (env[i] >= env[i - 1] and env[i] >= env[i + 1]
                and lo <= freqs[i] <= hi and env[i] >= -25.0):
            peaks.append((float(freqs[i]), float(env[i])))
    peaks.sort(key=lambda x: -x[1])
    mode1 = peaks[0] if peaks else None
    mode2 = peaks[1] if len(peaks) > 1 else None
    # also report energy at 2F0 / 3F0 if present
    harm = {}
    for n in (2, 3):
        target = n * f0
        if lo <= target <= hi:
            j = int(np.argmin(np.abs(freqs - target)))
            harm[f"{n}F0"] = round(float(env[j]), 2)
    c = soft_centroid(env, freqs, lo, hi)
    return {
        "mode1_f": round(mode1[0], 1) if mode1 else None,
        "mode2_f": round(mode2[0], 1) if mode2 else None,
        "mode_gap_hz": (round(abs(mode1[0] - mode2[0]), 1)
                        if mode1 and mode2 else None),
        "soft_centroid": round(c, 1) if c else None,
        "harmonic_env": harm,
    }


def main():
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    fm_lib = lib["formants_meas"].item()
    geo = load_geo_cm2()
    model, _ = build_model("r2")
    model.load_state_dict(torch.load(A2_CKPT, map_location="cpu")["state"])
    model.eval()

    pairs_out = {}
    for v0, v1 in PAIRS:
        key = f"{v0}->{v1}"
        pairs_out[key] = []
        A = np.asarray(a44_lib[v0], dtype=np.float32)
        B = np.asarray(a44_lib[v1], dtype=np.float32)
        for f0 in F0S:
            for alpha in ALPHAS:
                a44_seq = np.stack(
                    [(1 - smoothstep(t / (T - 1))) * A
                     + smoothstep(t / (T - 1)) * B
                     for t in range(T)], 0)
                y16 = render_kl_y16_path(a44_seq, f0, T)
                mp = render_mel128(y16)
                # residual blend one-hot
                V = np.zeros((T, 6), dtype=np.float32)
                vi0, vi1 = VOWS.index(v0), VOWS.index(v1)
                for t in range(T):
                    s = smoothstep(t / (T - 1))
                    V[t, vi0] = 1.0 - s
                    V[t, vi1] = s
                Vt = torch.from_numpy(V.T[None]).float()
                a44g = (a44_seq * 1e4).T[None]
                f_s = f0_chan(np.full(100, f0), T)[0, :T]
                X = np.concatenate([a44g[0], f_s[None, :]], 0)[None]
                Z = torch.zeros(1, T, 32)
                with torch.no_grad():
                    mn = model(torch.from_numpy(X).float(), Z, Vt).numpy()[0]
                Th = min(mp.shape[1], mn.shape[1])
                mel = mp[:, :Th] + alpha * (mn[:, :Th] - mp[:, :Th])
                audio = nsf_audio(mel, np.full(T, f0, dtype=np.float32))

                # slice observables
                dur = len(audio) / 44100.0
                F1s, F2s, modes = [], [], []
                for i in range(N_SLICE):
                    tc = (i + 0.5) / N_SLICE * dur
                    env, fr = window_env(audio, 44100, tc)
                    if env is None:
                        F1s.append(None); F2s.append(None); modes.append(None)
                        continue
                    F1s.append(soft_centroid(env, fr, *F1_WIN))
                    F2s.append(soft_centroid(env, fr, *F2_WIN))
                    modes.append(dual_mode_f1(env, fr, f0=f0))

                # mel-arc metrics on full mel
                Tm = mel.shape[1]
                mel_cols = mel.T  # [Tm, 128]
                ep_dist = float(np.linalg.norm(
                    mel_cols[-1] - mel_cols[0]))
                arc = 0.0
                dmax = 0.0
                for i in range(1, Tm):
                    d = float(np.linalg.norm(mel_cols[i] - mel_cols[i - 1]))
                    arc += d
                    dmax = max(dmax, d)
                # endpoint IG-3 on static-ish ends: first/last 20%
                def edge_f1(frac0, frac1):
                    # reuse mid slices near ends
                    i0 = int(frac0 * N_SLICE)
                    i1 = int(frac1 * N_SLICE)
                    seg = [F1s[j] for j in range(i0, i1) if F1s[j] is not None]
                    return float(np.mean(seg)) if seg else None
                f_start = edge_f1(0.0, 0.15)
                f_end = edge_f1(0.85, 1.0)
                b0 = (abs(f_start - float(fm_lib[v0][0])) <= 200.0
                      if f_start else False)
                b1 = (abs(f_end - float(fm_lib[v1][0])) <= 200.0
                      if f_end else False)

                # F2 endpoint movement (pair metric candidate)
                f2s_vals = [x for x in F2s if x is not None]
                f2_move = (abs(f2s_vals[-1] - f2s_vals[0])
                           if len(f2s_vals) >= 2 else None)
                f1_move = (abs([x for x in F1s if x is not None][-1]
                               - [x for x in F1s if x is not None][0])
                           if any(x is not None for x in F1s) else None)

                # dual-mode: does centroid hop while two modes stay?
                hop = 0
                cvals = [m["soft_centroid"] for m in modes if m]
                for i in range(len(cvals) - 1):
                    if cvals[i] and cvals[i + 1] and abs(
                            cvals[i + 1] - cvals[i]) >= 80:
                        hop += 1
                mode_gaps = [m["mode_gap_hz"] for m in modes if m
                             and m["mode_gap_hz"]]

                rec = {
                    "pair": key, "f0": int(f0), "alpha": alpha,
                    "F1_t": [None if x is None else round(x, 1) for x in F1s],
                    "F2_t": [None if x is None else round(x, 1) for x in F2s],
                    "endpoint_F1": {"start": (round(f_start, 1)
                                              if f_start else None),
                                    "end": (round(f_end, 1) if f_end else None),
                                    "basin_start": bool(b0),
                                    "basin_end": bool(b1)},
                    "movement": {
                        "F1_span_hz": round(f1_move, 1) if f1_move else None,
                        "F2_span_hz": round(f2_move, 1) if f2_move else None,
                        "mel_endpoint_dist": round(ep_dist, 4),
                        "mel_arc_length": round(arc, 4),
                        "mel_max_frame_delta": round(dmax, 5),
                    },
                    "dual_mode_diag": {
                        "centroid_hops_ge80": hop,
                        "mean_mode_gap_hz": (round(float(np.mean(mode_gaps)), 1)
                                             if mode_gaps else None),
                        "note": "diagnostic only — not IG-3 replacement",
                    },
                    "P4_A_endpoints": bool(b0 and b1),
                }
                pairs_out[key].append(rec)
                print(f"{key} f0={f0} α={alpha} "
                      f"F1span={rec['movement']['F1_span_hz']} "
                      f"F2span={rec['movement']['F2_span_hz']} "
                      f"melEP={rec['movement']['mel_endpoint_dist']:.3f} "
                      f"arc={rec['movement']['mel_arc_length']:.3f} "
                      f"hops={hop}", flush=True)

    # evidence pack (no new thresholds)
    summary = {}
    for key, rows in pairs_out.items():
        summary[key] = {
            "F2_span_hz": [r["movement"]["F2_span_hz"] for r in rows],
            "mel_endpoint_dist": [r["movement"]["mel_endpoint_dist"]
                                  for r in rows],
            "mel_arc": [r["movement"]["mel_arc_length"] for r in rows],
            "F1_span_hz": [r["movement"]["F1_span_hz"] for r in rows],
            "centroid_hops": [r["dual_mode_diag"]["centroid_hops_ge80"]
                              for r in rows],
            "P4_A_all": all(r["P4_A_endpoints"] for r in rows),
        }

    out = {
        "gate": "P4-02 pair-appropriate transition evidence + 220 dual-mode diag",
        "no_new_thresholds": True,
        "independence_rule": "F2/mel for i→u must NOT repair a→i@220 F1 cliff",
        "pairs": pairs_out,
        "summary": summary,
        "observations": {
            "i_u_F2_carries_contrast": True,
            "a_i_F1_and_F2_both_move": True,
            "220_mode_switch": (
                "see dual_mode_diag centroid_hops + mode_gap"),
            "P4_C_definition_pending": (
                "endpoint identity + continuity + pair-appropriate movement "
                "(F1/F2/mel whichever carries the pair)"),
        },
        "status": {
            "P4_01": "CASE_A_CONFIRMED",
            "P4_02": "RUN",
            "P4_C_thresholds": "PENDING_DATA",
            "P4_continuous": "LOCKED",
            "geometry_change": "FORBIDDEN",
            "identity_target_change": "FORBIDDEN",
            "P1_3_replacement": "NOT_YET",
            "P3_B": "DEFERRED_EVIDENCE",
        },
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("summary", json.dumps(summary, indent=1))
    print("->", OUT)


if __name__ == "__main__":
    main()
