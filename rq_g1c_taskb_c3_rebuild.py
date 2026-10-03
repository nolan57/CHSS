# -*- coding: utf-8 -*-
"""rq_g1c_taskb_c3_rebuild: correct F0 matching for C3 (fixes HPS octave bug).

Discovery: HPS estimator reported ~½ true F0. The first C3 package
(rq_gt_pair/c3/) therefore had render F0 = 0.5 × real F0 on all 5 pairs
(pyin: 412/206, 391/196, …). That package is INVALID for matched realism.

This script rebuilds:
  c3_re/     matched at real true F0 (pyin), for production_ready_385 re-test
  c3_120/    both sides at 120 Hz (real pitch-shifted from true F0)

Hard rule: do not modify P0/P1/formants_meas/PCA-R/5-D/KLRenderer.

Run:  python -X utf8 rq_g1c_taskb_c3_rebuild.py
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
OUT = os.path.join(BASE, "rq_g1c_taskb_c3_rebuild_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
TARGET_SR = 44100
RMS_TARGET = 0.10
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
                          f0_regime=f"c3fix_{int(round(f0))}")
    rstate = RuntimeState()
    r = KLRenderer(params=dict(DEFAULT_PARAMS), lf_controls=dict(LF))
    r.prepare(rctx, rstate)
    buf = r.render(traj, rctx, rstate)
    r.finalize()
    return np.asarray(buf.data, dtype=np.float64)


def confound_flags(f0_r, f0_s, dur_r, dur_s, rms_r, rms_s, f0_tol=0.08):
    return {
        "f0_mismatch": bool(
            math.isfinite(f0_r) and math.isfinite(f0_s)
            and abs(f0_s - f0_r) > f0_tol * max(f0_r, 1.0)),
        "duration_mismatch": bool(abs(dur_s - dur_r) > 0.02 * max(dur_r, 1e-3)),
        "intensity_mismatch": bool(abs(rms_s - rms_r) > 0.02),
    }


def build_package(tag, out_dir, f0_mode, seed):
    """f0_mode: 'real' = render at real true F0; '120' = both at 120 Hz."""
    os.makedirs(out_dir, exist_ok=True)
    rng = random.Random(seed)
    rows = []
    for v in VOWELS:
        yr, sr_r = read_wav(os.path.join(GT, f"real_{v}.wav"))
        yr44 = resample_linear(yr, sr_r, TARGET_SR)
        f0_true = pyin_f0(yr44, TARGET_SR)
        n_target = yr44.size
        dur_target = n_target / TARGET_SR

        if f0_mode == "real":
            f0_target = f0_true
            yr_p = yr44.copy()
        else:
            f0_target = 120.0
            yr_p = pitch_shift_to(yr44, TARGET_SR, f0_true, f0_target)
        yr_p = match_length(yr_p, n_target)

        ys = render_at(v, f0_target, dur_target)
        ys = match_length(ys, n_target)
        yr_m = match_rms(yr_p, RMS_TARGET)
        ys_m = match_rms(ys, RMS_TARGET)

        real_out = os.path.join(out_dir, f"real_{tag}_{v}.wav")
        render_out = os.path.join(out_dir, f"render_{tag}_{v}.wav")
        write_wav(real_out, yr_m, TARGET_SR)
        write_wav(render_out, ys_m, TARGET_SR)

        f0_r = pyin_f0(yr_m, TARGET_SR)
        f0_s = pyin_f0(ys_m, TARGET_SR)
        dur_r = yr_m.size / TARGET_SR
        dur_s = ys_m.size / TARGET_SR
        rms_r = float(np.sqrt(np.mean(yr_m ** 2)))
        rms_s = float(np.sqrt(np.mean(ys_m ** 2)))
        flags = confound_flags(f0_r, f0_s, dur_r, dur_s, rms_r, rms_s)
        rows.append({
            "vowel": v, "f0_mode": f0_mode, "f0_target": f0_target,
            "f0_true_src": round(f0_true, 2) if math.isfinite(f0_true) else None,
            "real": {"f0_hz": round(f0_r, 2), "dur_s": round(dur_r, 4),
                     "rms": round(rms_r, 5)},
            "render": {"f0_hz": round(f0_s, 2), "dur_s": round(dur_s, 4),
                       "rms": round(rms_s, 5)},
            "f0_ratio_render_over_real": (
                round(f0_s / f0_r, 4)
                if math.isfinite(f0_r) and math.isfinite(f0_s) and f0_r > 0
                else None),
            "confounds": flags,
            "matched_ok": not any(flags.values()),
            "files": [f"real_{tag}_{v}.wav", f"render_{tag}_{v}.wav"],
        })

    trials = []
    for v in VOWELS:
        order = [f"real_{tag}_{v}.wav", f"render_{tag}_{v}.wav"]
        if rng.random() < 0.5:
            order = [f"render_{tag}_{v}.wav", f"real_{tag}_{v}.wav"]
        key = "A" if order[0].startswith("real") else "B"
        trials.append({
            "trial_id": f"{tag}_which_real_{v}",
            "type": f"C3_realism_matched_{tag}",
            "phoneme": v, "A": order[0], "B": order[1],
            "answer_key": key, "matched": True,
        })
    with open(os.path.join(out_dir, f"g1c_{tag}_keys.json"), "w",
              encoding="utf-8") as f:
        json.dump({"seed": seed, "layer": "C3", "tag": tag, "trials": trials},
                  f, indent=1, ensure_ascii=False)

    parts = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'>",
        f"<title>G1-C C3 {tag} matched</title>",
        "<style>body{font-family:sans-serif;margin:24px;background:#0f1115;color:#eee}",
        ".t{background:#1a1d24;border:1px solid #2a2f3a;border-radius:8px;padding:12px;margin:10px 0}",
        "audio{width:100%;display:block;margin:4px 0}select{margin:8px 2px}</style></head><body>",
        f"<h1>G1-C C3 — {tag} (F0 matched, pyin-verified)</h1>",
        "<p>Pairs matched on <b>F0, duration, loudness</b>. "
        "Judge <b>timbre / naturalness</b> only.</p>",
    ]
    for i, t in enumerate(trials):
        parts.append(
            f"<div class='t'><b>{i+1}.</b> Which is the real /{t['phoneme']}/?<br/>"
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
        "a.download='g1c_%s_answers.json';a.click();}"
        "</script></body></html>" % (len(trials), tag)
    )
    with open(os.path.join(out_dir, f"g1c_{tag}.html"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

    return {
        "tag": tag, "f0_mode": f0_mode, "out_dir": os.path.relpath(out_dir, BASE),
        "pairs": rows,
        "all_matched_ok": all(r["matched_ok"] for r in rows),
        "n_trials": len(trials),
    }


def main() -> int:
    c3_re = build_package("c3_re", os.path.join(GT, "c3_re"), "real", 20261007)
    c3_120 = build_package("c3_120", os.path.join(GT, "c3_120"), "120", 20261008)

    # document the bug
    bug_rows = []
    for v in VOWELS:
        try:
            yr, _ = read_wav(os.path.join(GT, "c3", f"real_c3_{v}.wav"))
            ys, _ = read_wav(os.path.join(GT, "c3", f"render_c3_{v}.wav"))
            fr, fs = pyin_f0(yr, TARGET_SR), pyin_f0(ys, TARGET_SR)
            bug_rows.append({
                "vowel": v, "real_pyin": round(fr, 2), "render_pyin": round(fs, 2),
                "ratio": round(fs / fr, 4) if fr > 0 else None,
            })
        except Exception as e:  # noqa: BLE001
            bug_rows.append({"vowel": v, "error": repr(e)})

    payload = {
        "gate": "G1-C C3 rebuild — fix HPS octave-mismatch in first package",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "defect": {
            "what": "HPS est_f0 returned ~½ true F0; first C3 package rendered at that half",
            "evidence_pyin_on_old_c3": bug_rows,
            "effect": "old c3/ pairs were F0-mismatched (ratio ≈ 0.5) despite confounds flags false",
            "disposition": (
                "production_ready_385 from old C3 is INVALID_CONFOUNDED on F0; "
                "must re-test on c3_re"
            ),
        },
        "packages": {
            "c3_re": c3_re,
            "c3_120": c3_120,
        },
        "hard_rule": "P0/P1/formants_meas/PCA-R/5-D/KLRenderer untouched",
        "PASS": bool(c3_re["all_matched_ok"] and c3_120["all_matched_ok"]),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)

    print("OLD C3 F0 ratios (should be ~1.0, are ~0.5):")
    for r in bug_rows:
        print(" ", r)
    print("c3_re matched", c3_re["all_matched_ok"])
    for r in c3_re["pairs"]:
        print(" ", r["vowel"], r["f0_ratio_render_over_real"], r["confounds"])
    print("c3_120 matched", c3_120["all_matched_ok"])
    for r in c3_120["pairs"]:
        print(" ", r["vowel"], r["f0_ratio_render_over_real"], r["confounds"])
    return 0 if payload["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
