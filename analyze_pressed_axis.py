# -*- coding: utf-8 -*-
"""analyze_pressed_axis: pressed/fry axis forensics (Hypopharynx DR §8).

The owner's blind sheets record 气泡音/压喉/夹嗓子 on the canonical
song render. Exploration found: (1) F0 never enters fry range
(187-491 Hz) and the repo has NO fry/subharmonic instrument; (2) the
LF three-phase flow has a per-period UPWARD STEP discontinuity at te
(hold decays to ~0.2, return RESTARTS at 1.0) — a code-level buzz
generator at every rd; (3) the render phonates through frames the real
singer decays/devoices (voiced_frac 0.90-0.93 vs 0.79).

This script produces the pre-repair evidence baseline:
  A  te-step quantification on the SOURCE (lf_flow_f0t_rd, direct
     waveform measurement — step magnitude per cycle, rd sweep)
  B  per-note word-tail decay profiles, render vs real (RMS/harm decay
     over the last 100-400 ms of each nucleus + the 200 ms after)
  C  subharmonic / period-doubling proxies (autocorrelation lock at
     T0/2 vs T0; sub-band energy at f0/2) — a fry/creak detector
  D  context: analyze_voice_distance.voice_metrics for both files

Writes pressed_axis_forensics_out.json.

Run:  python -X utf8 analyze_pressed_axis.py
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import render_female_ab as rf
from analyze_voice_distance import voice_metrics
from tract.source_interface import ENGINE_RATE, lf_flow_f0t_rd

SR = 44100
CONS = Path("yueding_012_constraints.json")


def wav_metrics(y: np.ndarray) -> dict:
    m = voice_metrics(y, SR)
    return {k: (round(float(v), 3) if isinstance(v, (int, float, np.floating))
                else v)
            for k, v in m.items() if not isinstance(v, (list, tuple))}


# ---------------------------------------------------------------------------
# A. te-step quantification on the SOURCE waveform
# ---------------------------------------------------------------------------
def te_step_stats(rd: float, f0: float = 220.0, dur_s: float = 1.0) -> dict:
    u = lf_flow_f0t_rd(f0, int(dur_s * ENGINE_RATE), rd=rd).squeeze(0).numpy()
    n = u.shape[0]
    # recompute the cycle phase exactly as the source does
    phase = np.cumsum(2.0 * np.pi * f0 / ENGINE_RATE * np.ones(n))
    t_cyc = (phase / (2.0 * np.pi) % 1.0)
    # te as fraction of cycle (the source's oq)
    fx = (3.0 - 2.0 * rd + np.sqrt(4.0 * rd * rd - 2.0 * rd + 5.0)) \
        / (6.0 * (1.0 + rd))
    oq = float(np.clip(1.0 - fx, 0.40, 0.85))
    # step = u[first sample of return] - u[last sample of hold]
    steps = []
    cyc_ids = np.floor(phase / (2.0 * np.pi)).astype(int)
    for c in range(1, int(cyc_ids.max())):
        m = cyc_ids == c
        if m.sum() < 4:
            continue
        u_c = u[m]
        x_c = t_cyc[m]
        i_ret = int(np.argmax(x_c >= oq))
        if i_ret <= 0:
            continue
        steps.append(float(u_c[i_ret] - u_c[i_ret - 1]))
    steps = np.asarray(steps)
    return {"rd": rd, "n_cycles": int(steps.size),
            "step_mean": round(float(steps.mean()), 4),
            "step_max": round(float(steps.max()), 4),
            "step_mean_over_peak": round(
                float(steps.mean() / (u.max() + 1e-12)), 4)}


# ---------------------------------------------------------------------------
# B. word-tail decay profiles (render vs real)
# ---------------------------------------------------------------------------
def _frame_rms_harm(y: np.ndarray, win: int = 2048, hop: int = 512):
    """Per-frame (rms_db, harm) — harm = normalized-autocorr peak
    (same estimator family as analyze_voice_distance.hnr_proxy)."""
    n_f = 1 + max(0, (y.shape[0] - win) // hop)
    out = []
    for i in range(n_f):
        seg = y[i * hop:i * hop + win]
        if seg.shape[0] < win:
            break
        rms = float(np.sqrt(np.mean(seg ** 2)) + 1e-12)
        s = seg - seg.mean()
        e = float(np.dot(s, s)) + 1e-12
        L = win
        sp = np.fft.rfft(s, n=2 * L)
        ac = np.fft.irfft(sp * np.conj(sp), n=2 * L)[:L] / e
        lo, hi = int(SR / 500), int(SR / 150)
        harm = float(ac[lo:hi].max()) if hi < L else 0.0
        out.append((20.0 * np.log10(rms), harm))
    return np.asarray(out)  # (n_frames, 2)


def tail_profiles(y: np.ndarray, cons: dict) -> dict:
    fr = _frame_rms_harm(y)
    hop_s = 512.0 / SR
    rows = []
    for s in cons["syllables"]:
        nuc0 = s["t0_s"] + s["initial"]["dur_s"]
        nuc1 = nuc0 + s["nucleus"]["dur_s"]
        # last 300 ms of the nucleus = the "tail" span
        a = int(max(0, (nuc1 - 0.30) / hop_s))
        b = int(nuc1 / hop_s)
        c = int(min(fr.shape[0], (nuc1 + 0.20) / hop_s))
        if b <= a or c <= b:
            continue
        tail = fr[a:b]
        after = fr[b:c]
        tail_rms = tail[:, 0] - tail[:, 0].min()
        slope = float(np.polyfit(np.arange(tail.shape[0]), tail_rms, 1)[0]
                      * (hop_s * 1000.0))          # dB per (hop·ms)
        rows.append({
            "hanzi": s["hanzi"],
            "tail_rms_slope_db_per_s": round(slope / hop_s, 1),
            "tail_harm_end": round(float(tail[-1, 1]), 3),
            "tail_harm_start": round(float(tail[0, 1]), 3),
            "after_rms_drop_db": round(float(after[:, 0].mean()
                                             - tail[:, 0].mean()), 1),
            "after_harm_mean": round(float(after[:, 1].mean()), 3),
        })
    return {"hop_s": hop_s, "notes": rows,
            "mean_tail_harm_end": round(float(np.mean(
                [r["tail_harm_end"] for r in rows])), 3),
            "mean_after_harm": round(float(np.mean(
                [r["after_harm_mean"] for r in rows])), 3)}


# ---------------------------------------------------------------------------
# C. subharmonic / period-doubling proxies
# ---------------------------------------------------------------------------
def subharmonic_proxy(y: np.ndarray, f0_lo=150.0, f0_hi=500.0,
                      win: int = 2048, hop: int = 512) -> dict:
    """Diplophonia proxy: fraction of voiced frames where the normalized
    autocorrelation locks at ~T0/2 (period doubling) with strength >= 0.9
    of the T0 lock; plus the energy ratio in a narrow band at f0/2."""
    n_f = 1 + max(0, (y.shape[0] - win) // hop)
    n_diplo = n_voiced = 0
    subband = []
    for i in range(n_f):
        seg = y[i * hop:i * hop + win]
        s = seg - seg.mean()
        e = float(np.dot(s, s)) + 1e-12
        L = win
        sp = np.fft.rfft(s, n=2 * L)
        ac = np.fft.irfft(sp * np.conj(sp), n=2 * L)[:L] / e
        lo, hi = int(SR / f0_hi), int(SR / f0_lo)
        if hi >= L:
            continue
        lag = int(lo + np.argmax(ac[lo:hi]))
        f0 = SR / lag
        if ac[lag] < 0.55:
            continue
        n_voiced += 1
        # T0/2 lock strength
        h = lag // 2
        sub_peak = float(ac[h - int(0.05 * lag):h + int(0.05 * lag)].max())
        if sub_peak >= 0.9 * float(ac[lag]):
            n_diplo += 1
        # energy at f0/2 vs f0 (narrow +-4%)
        spec = np.abs(sp[:L])
        fr = np.fft.rfftfreq(2 * L, d=1.0 / SR)[:L]
        e_half = spec[(fr > 0.46 * f0) & (fr < 0.54 * f0)].max() ** 2
        e_f0 = spec[(fr > 0.96 * f0) & (fr < 1.04 * f0)].max() ** 2
        subband.append(float(e_half / (e_f0 + 1e-20)))
    return {"frames_voiced": n_voiced,
            "diplophonia_rate": round(n_diplo / max(n_voiced, 1), 4),
            "subband_f0half_over_f0_med": round(
                float(np.median(subband)), 5) if subband else None}


# ---------------------------------------------------------------------------
def main() -> int:
    cons = json.loads(CONS.read_text(encoding="utf-8"))
    real, _ = rf.load_wav_any(rf.OUT_DIR / "real.wav")
    rend, _ = rf.load_wav_any(rf.OUT_DIR / "render.wav")
    real = np.asarray(real, dtype=np.float64)
    rend = np.asarray(rend, dtype=np.float64)
    n = min(real.shape[0], rend.shape[0])
    real, rend = real[:n], rend[:n]

    out = {
        "analysis": "analyze_pressed_axis (Hypopharynx DR §8 forensics)",
        "date": datetime.now(timezone.utc).isoformat(),
        "a_te_step_source": [te_step_stats(rd) for rd in
                             (0.8, 1.1, 1.5, 2.0)],
        "b_tail_profiles": {"real": tail_profiles(real, cons),
                            "render": tail_profiles(rend, cons)},
        "c_subharmonic": {"real": subharmonic_proxy(real),
                          "render": subharmonic_proxy(rend)},
        "d_voice_metrics": {"real": wav_metrics(real),
                            "render": wav_metrics(rend)},
    }
    Path("pressed_axis_forensics_out.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("te-step rd=1.1 mean/peak:",
          out["a_te_step_source"][1]["step_mean_over_peak"])
    print("tail harm_end real/render:",
          out["b_tail_profiles"]["real"]["mean_tail_harm_end"],
          out["b_tail_profiles"]["render"]["mean_tail_harm_end"])
    print("diplophonia real/render:",
          out["c_subharmonic"]["real"]["diplophonia_rate"],
          out["c_subharmonic"]["render"]["diplophonia_rate"])
    print("-> pressed_axis_forensics_out.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
