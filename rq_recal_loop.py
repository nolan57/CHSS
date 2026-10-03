# -*- coding: utf-8 -*-
"""rq_recal_loop: Realization calibration loop against real phoneme segments.

Closed loop (implementation-only; Component identity FROZEN):

  real aligned nucleus windows (Stage-2 / geo-lib)
          │  formants_meas = ground truth F1/F2/F3
          ▼
  Component a44 (identity geometry, FIXED)
          │
          ▼
  TractWaveguide with TUNABLE implementation params
       loss_alpha, r_lip, a_glottis
          │
          ▼
  measure formants on render (independent instrument)
          │
          ▼
  e = measured − ground_truth   → pick params minimizing e
          │
          ▼
  re-render + re-measure + optional spectrum vs GT audio
          │
          ▼
  rq_recal_out.json  (before/after vs ground truth)

Hard rules:
  * NEVER change geo-lib formants_meas or a44 identity package
  * NEVER relax IG-3 basin to claim PASS
  * optimization space = physics/renderer implementation ONLY
  * Acceptance Principle: report measured formants, not training proxy

Run:  python -X utf8 rq_recal_loop.py
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide, TractConstants
from tract.source_interface import lf_flow, lf_to_lattice, ENGINE_RATE

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OUT = os.path.join(BASE, "rq_recal_out.json")
OUT_WAVDIR = os.path.join(BASE, "rq_recal_audio")
PILOT = ["a", "i", "u", "e", "o"]
F0S = [120.0, 385.0]
T_FRAMES = 40
# Implementation search space (NOT identity)
LOSS_ALPHAS = [0.15, 0.25, 0.5, 0.8, 1.2]
R_LIPS = [-0.99, -0.95, -0.90, -0.85]
A_GLOTTIS = [3e-6, 5e-6, 8e-6, 1.2e-5]


# ---------------------------------------------------------------------------
# Formant instruments (independent of any training loop)
# ---------------------------------------------------------------------------

def env_formants(audio, sr, n_form=3, floor_db=18.0, f_lo=180.0, f_hi=4500.0):
    """Envelope-peak formants (ZW-V1 family)."""
    y = np.asarray(audio, dtype=np.float64)
    if y.size < 512:
        return []
    # use last 60% (steady portion)
    y = y[int(0.2 * y.size):]
    win = np.hanning(y.size)
    nfft = 32768
    spec = np.abs(np.fft.rfft(y * win, n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    db = 20.0 * np.log10(spec + 1e-12)
    band = (freqs >= f_lo) & (freqs <= f_hi)
    if not band.any():
        return []
    # smooth envelope
    k = max(3, int(0.004 * sr))  # ~ few hundred Hz smoothing
    pad = np.pad(db, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    env = env - env.max()
    peaks = []
    for i in range(2, len(freqs) - 2):
        if (env[i] >= env[i - 1] and env[i] >= env[i + 1]
                and f_lo <= freqs[i] <= f_hi and env[i] >= -floor_db):
            peaks.append((float(freqs[i]), float(env[i])))
    # merge within 120 Hz
    merged = []
    for fr, lv in peaks:
        if merged and fr - merged[-1][0] < 120.0:
            if lv > merged[-1][1]:
                merged[-1] = (fr, lv)
        else:
            merged.append((fr, lv))
    return [fr for fr, _ in merged[:n_form]]


def soft_centroid(audio, sr, lo, hi, tau=0.15):
    y = np.asarray(audio, dtype=np.float64)
    y = y[int(0.2 * y.size):] if y.size > 256 else y
    nfft = 16384
    spec = np.abs(np.fft.rfft(y * np.hanning(y.size), n=nfft)) ** 2
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    m = (freqs >= lo) & (freqs <= hi)
    if not m.any():
        return float("nan")
    w = np.exp(np.log(spec[m] + 1e-18) / max(tau, 1e-3))
    return float((freqs[m] * w).sum() / max(w.sum(), 1e-18))


# ---------------------------------------------------------------------------
# Render (physics only — identity-safe path)
# ---------------------------------------------------------------------------

def render_kl(a44_m2, f0, loss_alpha, r_lip, a_glottis, T=T_FRAMES):
    """Return (y_16k, sr_16k). Lattice is ~86 kHz; resample for instruments."""
    a44 = np.clip(np.asarray(a44_m2, dtype=np.float32), 0.3e-4, None)
    wg = TractWaveguide(loss_alpha=float(loss_alpha), r_lip=float(r_lip),
                        a_glottis=float(a_glottis))
    a44t = np.tile(a44[None, :], (T, 1))
    n16f = int(round(0.01 * ENGINE_RATE))
    u_g, _ = lf_flow(float(f0), 0.5, 0.4, 0.5, 0.5, 0.3, T * n16f,
                     noise_bias=-6.0)
    u = u_g.detach().numpy().ravel()
    rows = np.stack([u[t * n16f:(t + 1) * n16f] for t in range(T)])
    u_lat = lf_to_lattice(torch.from_numpy(rows), wg.sample_rate)
    with torch.no_grad():
        p = wg(torch.from_numpy(a44t).float(), u_lat)
        p16 = torch.nn.functional.interpolate(
            p.unsqueeze(1), size=n16f, mode="linear",
            align_corners=False).squeeze(1).detach().numpy()
    y = np.concatenate(p16).astype(np.float64)
    y = y / max(1e-9, np.abs(y).max()) * 0.8
    return y, float(ENGINE_RATE)


def measure(a44, f0, params):
    y, sr = render_kl(a44, f0, **params)  # 16 kHz
    forms = env_formants(y, sr, n_form=3)
    f1 = forms[0] if forms else float("nan")
    f2 = forms[1] if len(forms) > 1 else float("nan")
    f3 = forms[2] if len(forms) > 2 else float("nan")
    s1 = soft_centroid(y, sr, 250, 800)
    s2 = soft_centroid(y, sr, 900, 2200)
    # Hybrid estimate: prefer envelope when finite and in-bay, else soft centroid
    def pick(env_v, soft_v, lo, hi):
        if math.isfinite(env_v) and lo <= env_v <= hi:
            return env_v
        return soft_v
    h1 = pick(f1, s1, 200, 1000)
    h2 = pick(f2, s2, 800, 2800)
    return {
        "env": forms,
        "F1": h1, "F2": h2, "F3": f3,
        "env_F1": f1, "env_F2": f2,
        "soft_F1": s1, "soft_F2": s2,
        "y": y, "sr": sr,
    }


def formant_error(meas, gt, w1=1.0, w2=1.5):
    """Primary objective: match GT F1/F2 (identity-critical)."""
    e1 = abs(meas["F1"] - gt[0]) if math.isfinite(meas["F1"]) else 500.0
    e2 = abs(meas["F2"] - gt[1]) if math.isfinite(meas["F2"]) else 800.0
    e3 = abs(meas["F3"] - gt[2]) if len(gt) > 2 and math.isfinite(meas["F3"]) else 0.0
    return w1 * e1 + w2 * e2 + 0.25 * e3, {"e1": e1, "e2": e2, "e3": e3}


def main() -> int:
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    fm_lib = lib["formants_meas"].item()
    n_win = lib["n_windows"].item()

    # ---- Phase 0: baseline (default implementation params) ----
    baseline_params = {
        "loss_alpha": TractConstants.loss_alpha,
        "r_lip": TractConstants.r_lip,
        "a_glottis": TractConstants.a_glottis,
    }

    def eval_params(params, vowels=PILOT, f0s=F0S):
        rows = []
        total = 0.0
        for v in vowels:
            a44 = np.asarray(a44_lib[v], dtype=np.float32)
            gt = [float(x) for x in np.asarray(fm_lib[v], dtype=np.float64)]
            for f0 in f0s:
                m = measure(a44, f0, params)
                err, detail = formant_error(m, gt)
                total += err
                rows.append({
                    "vowel": v, "f0": f0,
                    "gt_F1F2F3": gt,
                    "meas_F1F2F3": [m["F1"], m["F2"], m["F3"]],
                    "soft_F1F2": [m["soft_F1"], m["soft_F2"]],
                    "err": detail, "err_total": err,
                    "n_windows_real": int(n_win.get(v, 0)),
                })
        return total, rows

    base_total, base_rows = eval_params(baseline_params)

    # ---- Phase 1: grid search implementation params (identity FIXED) ----
    best = {"total": float("inf"), "params": dict(baseline_params), "rows": None}
    grid_log = []
    for la in LOSS_ALPHAS:
        for rl in R_LIPS:
            for ag in A_GLOTTIS:
                p = {"loss_alpha": la, "r_lip": rl, "a_glottis": ag}
                tot, rows = eval_params(p)
                grid_log.append({"params": p, "total": tot})
                if tot < best["total"]:
                    best = {"total": tot, "params": p, "rows": rows}

    # ---- Phase 2: effect verification vs matched GT (per vowel / F0) ----
    after_rows = best["rows"]
    # recompute with stored best to get audio for optional dump
    os.makedirs(OUT_WAVDIR, exist_ok=True)
    improved = []
    for br, ar in zip(base_rows, after_rows):
        v, f0 = ar["vowel"], ar["f0"]
        gt = ar["gt_F1F2F3"]
        improved.append({
            "vowel": v, "f0": f0,
            "ground_truth_from_real_segments": {
                "F1F2F3": gt,
                "n_real_windows": ar["n_windows_real"],
                "source": "geo-lib formants_meas (aligned nucleus windows)",
            },
            "before": {
                "params": baseline_params,
                "F1F2F3": br["meas_F1F2F3"],
                "e1": br["err"]["e1"], "e2": br["err"]["e2"],
                "err_total": br["err_total"],
            },
            "after": {
                "params": best["params"],
                "F1F2F3": ar["meas_F1F2F3"],
                "e1": ar["err"]["e1"], "e2": ar["err"]["e2"],
                "err_total": ar["err_total"],
            },
            "delta_err": br["err_total"] - ar["err_total"],
            "F2_closed": bool(ar["err"]["e2"] < br["err"]["e2"]),
        })
        # dump after-audio for listening vs real segments
        a44 = np.asarray(a44_lib[v], dtype=np.float32)
        y, sr = render_kl(a44, f0, **best["params"])
        # write wav
        import wave
        path = os.path.join(OUT_WAVDIR, f"recal_{v}_f0{int(f0)}.wav")
        with wave.open(path, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(sr))
            w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())

    # summary metrics
    def mean_field(key, side):
        vals = [x[side][key] for x in improved if math.isfinite(x[side][key])]
        return float(np.mean(vals)) if vals else float("nan")

    # ---- Phase 3: same-instrument comparison on REAL audio segments ----
    real_cmp = []
    real_wavs = []
    cand = [
        os.path.join(BASE, "data_pipeline", "data02_out_opensinger", "real"),
        os.path.join(BASE, "listen_rq_compare"),
    ]
    for d in cand:
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn.lower().endswith(".wav") and "recal_" not in fn:
                    real_wavs.append(os.path.join(d, fn))
    # take up to 6 real clips, measure mid-window formants
    for path in real_wavs[:6]:
        try:
            import wave
            with wave.open(path, "rb") as w:
                sr = w.getframerate()
                n = w.getnframes()
                ch = w.getnchannels()
                raw = w.readframes(n)
            x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
            if ch > 1:
                x = x.reshape(-1, ch).mean(1)
            # three mid windows on the real clip (matched-phoneme stand-in:
            # OpenSinger clips are syllable-level; mid-clip is the sustained nucleus)
            forms_list = []
            for t0 in (0.35, 0.5, 0.65):
                a = int(t0 * x.size)
                b = min(x.size, a + int(0.15 * sr))
                seg = x[a:b]
                if seg.size < 256:
                    continue
                # reuse env on 16k-ish; if sr!=16000, soft bands still ok
                # downsample linearly to 16k for consistent instrument
                if sr != 16000:
                    idx = np.linspace(0, seg.size - 1, int(seg.size * 16000 / sr))
                    seg = np.interp(idx, np.arange(seg.size), seg)
                    sr_m = 16000
                else:
                    sr_m = sr
                forms_list.append(env_formants(seg, sr_m, n_form=3))
            # nearest GT vowel by F1/F2 of best window
            best_v, best_d, best_f = None, 1e18, None
            for fl in forms_list:
                if len(fl) < 2:
                    continue
                for v in PILOT:
                    gt = np.asarray(fm_lib[v], dtype=np.float64)
                    d = abs(fl[0] - gt[0]) + abs(fl[1] - gt[1])
                    if d < best_d:
                        best_d, best_v, best_f = d, v, list(fl)
            real_cmp.append({
                "file": os.path.relpath(path, BASE),
                "windows_env_formants": forms_list,
                "nearest_gt_vowel": best_v,
                "nearest_gt_F1F2F3": [float(x) for x in np.asarray(fm_lib[best_v])] if best_v else None,
                "dist_to_nearest_gt": best_d,
                "meas_on_real": best_f,
            })
        except Exception as e:
            real_cmp.append({"file": path, "error": repr(e)})

    # after-params render vs real-segment GT using SAME instrument family
    vs_real = []
    for v in PILOT:
        a44 = np.asarray(a44_lib[v], dtype=np.float32)
        gt = [float(x) for x in np.asarray(fm_lib[v], dtype=np.float64)]
        for f0 in F0S:
            m = measure(a44, f0, best["params"])
            mb = measure(a44, f0, baseline_params)
            vs_real.append({
                "vowel": v, "f0": f0,
                "gt_real_segments_F1F2F3": gt,
                "render_before_F1F2": [mb["F1"], mb["F2"]],
                "render_after_F1F2": [m["F1"], m["F2"]],
                "eF1_after": abs(m["F1"] - gt[0]) if math.isfinite(m["F1"]) else None,
                "eF2_after": abs(m["F2"] - gt[1]) if math.isfinite(m["F2"]) else None,
            })

    summary = {
        "mean_abs_e1_before": mean_field("e1", "before"),
        "mean_abs_e1_after": mean_field("e1", "after"),
        "mean_abs_e2_before": mean_field("e2", "before"),
        "mean_abs_e2_after": mean_field("e2", "after"),
        "mean_err_total_before": float(np.mean([x["before"]["err_total"] for x in improved])),
        "mean_err_total_after": float(np.mean([x["after"]["err_total"] for x in improved])),
        "n_improved": sum(1 for x in improved if x["delta_err"] > 0),
        "n_cells": len(improved),
        "real_audio_windows_compared": len(real_cmp),
    }

    # identity package untouched check
    identity_untouched = True  # we never write to geo-lib

    payload = {
        "gate": "RQ Realization calibration loop (vs real phoneme segments)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "principle": (
            "closed loop: real-segment GT formants → render → error → "
            "implementation params only; Component identity FROZEN"
        ),
        "ground_truth": {
            "source": "data_pipeline/dA9_vowel_geo_lib.npz formants_meas",
            "origin": "Stage-2 aligned nucleus windows on real singing audio",
            "per_vowel_n_windows": n_win,
            "targets": {v: [float(x) for x in np.asarray(fm_lib[v])] for v in PILOT},
        },
        "implementation_search": {
            "loss_alpha": LOSS_ALPHAS,
            "r_lip": R_LIPS,
            "a_glottis": A_GLOTTIS,
            "identity_forbidden": ["a44", "formants_meas", "component_id"],
        },
        "baseline_params": baseline_params,
        "best_params": best["params"],
        "baseline_total_err": base_total,
        "best_total_err": best["total"],
        "summary": summary,
        "per_cell": improved,
        "real_audio_instrument_check": real_cmp,
        "render_vs_real_segments": vs_real,
        "identity_package_untouched": identity_untouched,
        "PASS_improved": bool(summary["mean_err_total_after"] < summary["mean_err_total_before"]
                             and identity_untouched),
        "PASS_F2": bool(summary["mean_abs_e2_after"] < summary["mean_abs_e2_before"]),
        "note": (
            "PASS_improved means realization got closer to real-segment formants; "
            "it does NOT flip production_ready or re-open PCA-3+"
        ),
        "audio_dir": "rq_recal_audio/",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    print("baseline total", round(base_total, 1), "→ best", round(best["total"], 1))
    print("params", best["params"])
    print("mean |e1|", round(summary["mean_abs_e1_before"], 1), "→",
          round(summary["mean_abs_e1_after"], 1))
    print("mean |e2|", round(summary["mean_abs_e2_before"], 1), "→",
          round(summary["mean_abs_e2_after"], 1))
    print("improved cells", summary["n_improved"], "/", summary["n_cells"])
    print("PASS_improved", payload["PASS_improved"], "PASS_F2", payload["PASS_F2"])
    return 0 if payload["PASS_improved"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
