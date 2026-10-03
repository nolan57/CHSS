# -*- coding: utf-8 -*-
"""rq_g1c_taskb_c3_120_build: matched C3 realism @120 Hz (low-F0 regime).

Hard rule: do NOT modify P0/P1, formants_meas, PCA-R, 5-D, or KLRenderer.
Only stimulus construction for G1-C C3@120.

Match policy:
  F0         both sides at 120 Hz (real via librosa pitch_shift; render at 120)
  duration   both = real token duration (center crop/pad)
  intensity  both RMS = 0.10
  sr         44100

Writes:
  rq_gt_pair/c3_120/real_c3_120_{v}.wav
  rq_gt_pair/c3_120/render_c3_120_{v}.wav
  rq_gt_pair/c3_120/g1c_c3_120.html
  rq_gt_pair/c3_120/g1c_c3_120_keys.json
  rq_g1c_taskb_c3_120_out.json

Run:  python -X utf8 rq_g1c_taskb_c3_120_build.py
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dss_runtime import RuntimeContext, RuntimeState
from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import ExecutionContext, ExecutablePhoneme
from kl_renderer import KLRenderer, DEFAULT_PARAMS

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
GT = os.path.join(BASE, "rq_gt_pair")
C3 = os.path.join(GT, "c3_120")
OUT = os.path.join(BASE, "rq_g1c_taskb_c3_120_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
TARGET_SR = 44100
F0_TARGET = 120.0
RMS_TARGET = 0.10
SEED = 20261006
LF = {"tension": 0.5, "airflow": 0.4, "omega": 0.5, "larynx_r": 0.5, "attack": 0.3}


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        n = w.getnframes()
        raw = w.readframes(n)
        y = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    return y, sr


def write_wav(path, y, sr):
    y = np.asarray(y, dtype=np.float64)
    peak = np.abs(y).max() if y.size else 0.0
    if peak > 0.999:
        y = y / peak * 0.99
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def resample_linear(y, sr_from, sr_to):
    if sr_from == sr_to:
        return y.copy()
    n_out = int(round(y.size * sr_to / sr_from))
    x_old = np.linspace(0.0, 1.0, y.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, n_out, endpoint=False)
    return np.interp(x_new, x_old, y).astype(np.float64)


def est_f0(y, sr):
    n = min(y.size, int(0.25 * sr))
    if n < 256:
        return float("nan")
    seg = y[:n] * np.hanning(n)
    nfft = 1 << int(math.ceil(math.log2(n)))
    spec = np.abs(np.fft.rfft(seg, n=nfft)) + 1e-12
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    m = (freqs >= 60) & (freqs <= 900)
    f, s = freqs[m], spec[m]
    if f.size < 8:
        return float("nan")
    logf = np.linspace(np.log(f[0]), np.log(f[-1]), 500)
    log_grid = np.exp(logf)
    interp = np.interp(log_grid, f, s)
    hps = interp.copy()
    for h in (2, 3, 4):
        hps *= np.interp(log_grid * h, f, s, left=1e-12, right=1e-12)
    return float(log_grid[int(np.argmax(hps))])


def match_length(y, n):
    if y.size >= n:
        s = (y.size - n) // 2
        return y[s:s + n].copy()
    out = np.zeros(n, dtype=np.float64)
    s = (n - y.size) // 2
    out[s:s + y.size] = y
    return out


def match_rms(y, rms_target):
    r = float(np.sqrt(np.mean(y ** 2))) if y.size else 0.0
    if r < 1e-9:
        return y.copy()
    return y * (rms_target / r)


def pitch_shift_to(y, sr, f0_src, f0_dst):
    """Shift pitch by n_steps semitones; keep duration."""
    import librosa
    if not math.isfinite(f0_src) or f0_src <= 0:
        return y.copy()
    n_steps = 12.0 * math.log2(float(f0_dst) / float(f0_src))
    # clip extreme shifts to avoid artifacts
    n_steps = float(np.clip(n_steps, -12.0, 12.0))
    ys = librosa.effects.pitch_shift(y.astype(np.float32), sr=sr, n_steps=n_steps)
    return np.asarray(ys, dtype=np.float64)


def render_matched(vowel, f0, duration_s):
    pkg = json.load(open(PCF1, encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][vowel],
                               identity_contract=P13IdentityContract())
    exe = ExecutablePhoneme(comp)
    traj = exe.execute(ExecutionContext(
        f0=float(f0), duration_ms=float(duration_s) * 1000.0))
    rctx = RuntimeContext(sample_rate=TARGET_SR, renderer_id="kl44",
                          f0_regime=f"c3_{int(round(f0))}")
    rstate = RuntimeState()
    r = KLRenderer(params=dict(DEFAULT_PARAMS), lf_controls=dict(LF))
    r.prepare(rctx, rstate)
    buf = r.render(traj, rctx, rstate)
    r.finalize()
    return np.asarray(buf.data, dtype=np.float64)


def confound_flags(f0_r, f0_s, dur_r, dur_s, rms_r, rms_s):
    # F0 tolerance: 10% at 120 Hz (estimator + pitch-shift residual)
    return {
        "f0_mismatch": bool(
            math.isfinite(f0_r) and math.isfinite(f0_s)
            and abs(f0_s - f0_r) > 0.10 * max(f0_r, 1.0)),
        "duration_mismatch": bool(abs(dur_s - dur_r) > 0.02 * max(dur_r, 1e-3)),
        "intensity_mismatch": bool(abs(rms_s - rms_r) > 0.02),
    }


def main() -> int:
    os.makedirs(C3, exist_ok=True)
    rng = random.Random(SEED)
    pair_rows = []

    for v in VOWELS:
        real_src = os.path.join(GT, f"real_{v}.wav")
        yr, sr_r = read_wav(real_src)
        yr44 = resample_linear(yr, sr_r, TARGET_SR)
        f0_real = est_f0(yr44, TARGET_SR)
        dur_target = yr44.size / TARGET_SR
        n_target = int(round(dur_target * TARGET_SR))

        # pitch-normalize real toward 120 Hz (duration preserved by librosa)
        yr_p = pitch_shift_to(yr44, TARGET_SR, f0_real, F0_TARGET)
        yr_p = match_length(yr_p, n_target)

        # render at 120 Hz + real duration
        ys = render_matched(v, F0_TARGET, dur_target)
        ys = match_length(ys, n_target)

        yr_m = match_rms(yr_p, RMS_TARGET)
        ys_m = match_rms(ys, RMS_TARGET)

        real_out = os.path.join(C3, f"real_c3_120_{v}.wav")
        render_out = os.path.join(C3, f"render_c3_120_{v}.wav")
        write_wav(real_out, yr_m, TARGET_SR)
        write_wav(render_out, ys_m, TARGET_SR)

        f0_r2 = est_f0(yr_m, TARGET_SR)
        f0_s2 = est_f0(ys_m, TARGET_SR)
        dur_r2 = yr_m.size / TARGET_SR
        dur_s2 = ys_m.size / TARGET_SR
        rms_r2 = float(np.sqrt(np.mean(yr_m ** 2)))
        rms_s2 = float(np.sqrt(np.mean(ys_m ** 2)))
        flags = confound_flags(f0_r2, f0_s2, dur_r2, dur_s2, rms_r2, rms_s2)
        pair_rows.append({
            "vowel": v,
            "f0_target_hz": F0_TARGET,
            "f0_real_src_hz": round(f0_real, 2) if math.isfinite(f0_real) else None,
            "duration_s": round(dur_target, 4),
            "n_samples": n_target,
            "real": {"f0_hz": round(f0_r2, 2), "dur_s": round(dur_r2, 4),
                     "rms": round(rms_r2, 5), "file": f"real_c3_120_{v}.wav"},
            "render": {"f0_hz": round(f0_s2, 2), "dur_s": round(dur_s2, 4),
                       "rms": round(rms_s2, 5), "file": f"render_c3_120_{v}.wav"},
            "confounds": flags,
            "matched_ok": not any(flags.values()),
        })

    trials = []
    for v in VOWELS:
        order = [f"real_c3_120_{v}.wav", f"render_c3_120_{v}.wav"]
        if rng.random() < 0.5:
            order = [f"render_c3_120_{v}.wav", f"real_c3_120_{v}.wav"]
        key = "A" if order[0].startswith("real") else "B"
        trials.append({
            "trial_id": f"c3_120_which_real_{v}",
            "type": "C3_realism_matched_120",
            "question": (
                f"Matched pair /{v}/ @120 Hz (same F0, duration, loudness). "
                f"Which is the real recording?"
            ),
            "A": order[0], "B": order[1], "answer_key": key,
            "phoneme": v, "matched": True, "f0": 120,
        })

    keys = {"seed": SEED, "layer": "C3", "f0": 120, "matched": True,
            "trials": trials}
    with open(os.path.join(C3, "g1c_c3_120_keys.json"), "w", encoding="utf-8") as f:
        json.dump(keys, f, indent=1, ensure_ascii=False)

    parts = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'>",
        "<title>G1-C C3 @120 matched realism</title>",
        "<style>body{font-family:sans-serif;margin:24px;background:#0f1115;color:#eee}",
        ".t{background:#1a1d24;border:1px solid #2a2f3a;border-radius:8px;padding:12px;margin:10px 0}",
        "audio{width:100%;display:block;margin:4px 0}select{margin:8px 2px}</style></head><body>",
        "<h1>G1-C C3 — Matched Realism @120 Hz</h1>",
        "<p>Low-F0 / multi-cue regime. Pairs matched on <b>F0=120 Hz, duration, loudness</b>. "
        "Judge <b>timbre / naturalness</b> only.</p>",
    ]
    for i, t in enumerate(trials):
        parts.append(
            f"<div class='t'><b>{i+1}.</b> {t['question']}<br/>"
            f"A: <audio controls preload=\"metadata\" src=\"{t['A']}\"></audio>"
            f"B: <audio controls preload=\"metadata\" src=\"{t['B']}\"></audio>"
            f"<select id='a{i}'><option value=''>—</option>"
            f"<option>A</option><option>B</option>"
            f"<option value='unsure'>unsure</option></select></div>"
        )
    parts.append(
        "<button onclick=\"save()\">Export answers</button><script>"
        "function save(){const n=%d;const rows=[];"
        "for(let i=0;i<n;i++)rows.push({trial_index:i,"
        "answer:(document.getElementById('a'+i)||{}).value||''});"
        "const blob=new Blob([JSON.stringify({answers:rows,"
        "ts:new Date().toISOString()},null,1)],{type:'application/json'});"
        "const a=document.createElement('a');a.href=URL.createObjectURL(blob);"
        "a.download='g1c_c3_120_answers.json';a.click();}"
        "</script></body></html>" % len(trials)
    )
    with open(os.path.join(C3, "g1c_c3_120.html"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

    all_matched = all(r["matched_ok"] for r in pair_rows)
    payload = {
        "gate": "G1-C Task B — C3 matched realism @120 Hz",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "layer": "C3",
        "f0_hz": F0_TARGET,
        "regime": "low-F0 / multi-cue",
        "match_policy": {
            "f0": "both sides at 120 Hz (real via librosa pitch_shift)",
            "duration": "both = real duration",
            "intensity": f"both RMS {RMS_TARGET}",
            "sr": TARGET_SR,
            "hard_rule": "no change to P0/P1/formants_meas/PCA-R/5-D/KLRenderer",
        },
        "pairs": pair_rows,
        "all_matched_ok": all_matched,
        "n_trials": len(trials),
        "html": "rq_gt_pair/c3_120/g1c_c3_120.html",
        "keys": "rq_gt_pair/c3_120/g1c_c3_120_keys.json",
        "production_gate_role": "valid_real_render_discrimination_120",
        "PASS": bool(all_matched),
        "note": (
            "Only remaining G1-C item after @385 close. "
            "If PASS → anchors 385/120 closed; if FAIL → low-F0 perceptual "
            "robustness only (do not reopen identity/geometry/renderer)."
        ),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    print("all_matched_ok", all_matched)
    for r in pair_rows:
        print(r["vowel"], "src_f0", r["f0_real_src_hz"],
              "real", r["real"], "render", r["render"],
              "ok", r["matched_ok"], r["confounds"])
    return 0 if all_matched else 1


if __name__ == "__main__":
    raise SystemExit(main())
