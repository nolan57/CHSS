# -*- coding: utf-8 -*-
"""rq_g1c_f0_strat_build: F0-stratified realism diagnostic (gate unchanged).

Strict A/B: same vowel, duration, RMS, pipeline; only F0 varies.

F0 grid:
  120 (anchor, known C3 PASS)
  B1 250, 270   (234–280)
  B2 300, 320   (280–330)
  B3 350, 370   (330–380)
  B4 390, 410   (380–412)

Per F0: 5 vowels, real pitch-shifted to F0 + render at F0, duration/RMS matched.

Writes:
  rq_gt_pair/c3_f0strat/
    real_{f0}_{v}.wav / render_{f0}_{v}.wav
    g1c_f0strat.html / g1c_f0strat_keys.json
  rq_g1c_f0_strat_out.json

Diagnostic only — production bars unchanged.

Run:  python -X utf8 rq_g1c_f0_strat_build.py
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
OUTDIR = os.path.join(GT, "c3_f0strat")
OUT = os.path.join(BASE, "rq_g1c_f0_strat_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
TARGET_SR = 44100
RMS_TARGET = 0.10
SEED = 20261010
# F0 stratification bands (Hz) + 120 anchor
F0_GRID = [
    (120, "anchor_120"),
    (250, "B1"), (270, "B1"),
    (300, "B2"), (320, "B2"),
    (350, "B3"), (370, "B3"),
    (390, "B4"), (410, "B4"),
]
LF = {"tension": 0.5, "airflow": 0.4, "omega": 0.5, "larynx_r": 0.5, "attack": 0.3}


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        y = y.astype(np.float64) / 32768.0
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
    return np.interp(x_new, x_old, y)


def pyin_f0(y, sr, fmin=70.0, fmax=800.0):
    import librosa
    f0, vf, vp = librosa.pyin(y.astype(np.float32), fmin=fmin, fmax=fmax, sr=sr)
    m = f0[np.isfinite(f0)]
    return float(np.median(m)) if m.size else float("nan")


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
    return y.copy() if r < 1e-9 else y * (rms_target / r)


def pitch_shift_to(y, sr, f0_src, f0_dst):
    import librosa
    if not math.isfinite(f0_src) or f0_src <= 0 or not math.isfinite(f0_dst):
        return y.copy()
    n_steps = 12.0 * math.log2(float(f0_dst) / float(f0_src))
    n_steps = float(np.clip(n_steps, -24.0, 24.0))
    ys = librosa.effects.pitch_shift(y.astype(np.float32), sr=sr, n_steps=n_steps)
    return np.asarray(ys, dtype=np.float64)


def render_at(vowel, f0, duration_s):
    pkg = json.load(open(PCF1, encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][vowel],
                               identity_contract=P13IdentityContract())
    exe = ExecutablePhoneme(comp)
    traj = exe.execute(ExecutionContext(
        f0=float(f0), duration_ms=float(duration_s) * 1000.0))
    rctx = RuntimeContext(sample_rate=TARGET_SR, renderer_id="kl44",
                          f0_regime=f"f0strat_{int(round(f0))}")
    rstate = RuntimeState()
    r = KLRenderer(params=dict(DEFAULT_PARAMS), lf_controls=dict(LF))
    r.prepare(rctx, rstate)
    buf = r.render(traj, rctx, rstate)
    r.finalize()
    return np.asarray(buf.data, dtype=np.float64)


def main() -> int:
    os.makedirs(OUTDIR, exist_ok=True)
    rng = random.Random(SEED)
    pairs = []

    # measure real true F0 once
    src_meta = {}
    for v in VOWELS:
        yr, sr_r = read_wav(os.path.join(GT, f"real_{v}.wav"))
        yr44 = resample_linear(yr, sr_r, TARGET_SR)
        src_meta[v] = {
            "y": yr44, "n": yr44.size,
            "dur": yr44.size / TARGET_SR,
            "f0_true": pyin_f0(yr44, TARGET_SR),
        }

    for f0_t, band in F0_GRID:
        for v in VOWELS:
            m = src_meta[v]
            yr_p = pitch_shift_to(m["y"], TARGET_SR, m["f0_true"], float(f0_t))
            yr_p = match_length(yr_p, m["n"])
            ys = render_at(v, float(f0_t), m["dur"])
            ys = match_length(ys, m["n"])
            yr_m = match_rms(yr_p, RMS_TARGET)
            ys_m = match_rms(ys, RMS_TARGET)

            real_out = os.path.join(OUTDIR, f"real_{f0_t}_{v}.wav")
            render_out = os.path.join(OUTDIR, f"render_{f0_t}_{v}.wav")
            write_wav(real_out, yr_m, TARGET_SR)
            write_wav(render_out, ys_m, TARGET_SR)

            f0_r = pyin_f0(yr_m, TARGET_SR)
            f0_s = pyin_f0(ys_m, TARGET_SR)
            pairs.append({
                "f0_target": f0_t, "band": band, "vowel": v,
                "real_f0_pyin": round(f0_r, 2) if math.isfinite(f0_r) else None,
                "render_f0_pyin": round(f0_s, 2) if math.isfinite(f0_s) else None,
                "duration_s": round(m["dur"], 4),
                "real_file": f"real_{f0_t}_{v}.wav",
                "render_file": f"render_{f0_t}_{v}.wav",
                "matched_ok": bool(
                    math.isfinite(f0_r) and math.isfinite(f0_s)
                    and abs(f0_s - f0_r) <= 0.10 * max(f0_r, 1.0)
                    and abs(f0_t - f0_r) <= 0.15 * max(f0_t, 1.0)
                ),
            })

    # trials: which is real, randomized A/B
    trials = []
    for p in pairs:
        order = [p["real_file"], p["render_file"]]
        if rng.random() < 0.5:
            order = [p["render_file"], p["real_file"]]
        key = "A" if order[0].startswith("real") else "B"
        trials.append({
            "trial_id": f"f0strat_{p['f0_target']}_{p['vowel']}",
            "type": "C3_f0strat",
            "f0": p["f0_target"], "band": p["band"], "phoneme": p["vowel"],
            "A": order[0], "B": order[1], "answer_key": key,
        })

    keys = {"seed": SEED, "layer": "C3_diagnostic", "production_bar_unchanged": True,
            "trials": trials}
    with open(os.path.join(OUTDIR, "g1c_f0strat_keys.json"), "w",
              encoding="utf-8") as f:
        json.dump(keys, f, indent=1, ensure_ascii=False)

    parts = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'>",
        "<title>G1-C F0-stratified realism diagnostic</title>",
        "<style>body{font-family:sans-serif;margin:24px;background:#0f1115;color:#eee}",
        ".t{background:#1a1d24;border:1px solid #2a2f3a;border-radius:8px;padding:12px;margin:10px 0}",
        "audio{width:100%;display:block;margin:4px 0}select{margin:8px 2px}",
        ".band{color:#8cf}</style></head><body>",
        "<h1>G1-C — F0-stratified Realism Diagnostic</h1>",
        "<p><b>Diagnostic only</b> (production bar unchanged). "
        "Pairs matched on duration + loudness; <b>only F0 changes</b> across blocks. "
        "Judge <b>timbre / naturalness</b>: which is the real recording?</p>",
    ]
    for i, t in enumerate(trials):
        parts.append(
            f"<div class='t'><span class='band'>[{t['band']} · {t['f0']} Hz]</span> "
            f"<b>{i+1}.</b> /{t['phoneme']}/ — which is real?<br/>"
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
        "a.download='g1c_f0strat_answers.json';a.click();}"
        "</script></body></html>" % len(trials)
    )
    with open(os.path.join(OUTDIR, "g1c_f0strat.html"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

    n_ok = sum(1 for p in pairs if p["matched_ok"])
    payload = {
        "gate": "G1-C F0-stratified realism diagnostic (build)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "production_bars_unchanged": True,
        "f0_grid": [{"f0": f, "band": b} for f, b in F0_GRID],
        "n_pairs": len(pairs),
        "n_matched_ok": n_ok,
        "pairs": pairs,
        "html": "rq_gt_pair/c3_f0strat/g1c_f0strat.html",
        "keys": "rq_gt_pair/c3_f0strat/g1c_f0strat_keys.json",
        "design": "strict F0 A/B — same vowel/duration/RMS/pipeline; only F0 changes",
        "PASS": n_ok == len(pairs),
        "note": (
            "Diagnostic for F0-dependent realism regime. "
            "Does not alter G1-C freeze (c3_re 0.4 FAIL / c3_120 0.8 PASS)."
        ),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("pairs", len(pairs), "matched", n_ok)
    return 0 if payload["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
