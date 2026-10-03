# -*- coding: utf-8 -*-
"""measure_g1c_match: F0/duration/RMS mismatch between real vs render pairs.

Documents the which_real confound (not a re-score). Writes
g1c_match_confounds_out.json.

Run:  python -X utf8 measure_g1c_match.py
"""
from __future__ import annotations

import json
import math
import os
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
OUT = os.path.join(BASE, "g1c_match_confounds_out.json")
VOWELS = ["a", "i", "u", "e", "o"]


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        n = w.getnframes()
        raw = w.readframes(n)
        y = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    return y, sr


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


def main() -> int:
    rows = []
    for v in VOWELS:
        for f0_tag in (120, 385):
            rp = os.path.join(GT, f"real_{v}.wav")
            sp = os.path.join(GT, f"render_{v}_f0{f0_tag}.wav")
            if not (os.path.exists(rp) and os.path.exists(sp)):
                rows.append({"vowel": v, "f0_tag": f0_tag, "missing": True})
                continue
            yr, sr_r = read_wav(rp)
            ys, sr_s = read_wav(sp)
            f0_r = est_f0(yr, sr_r)
            f0_s = est_f0(ys, sr_s)
            dur_r = yr.size / sr_r
            dur_s = ys.size / sr_s
            rms_r = float(np.sqrt(np.mean(yr ** 2))) if yr.size else 0.0
            rms_s = float(np.sqrt(np.mean(ys ** 2))) if ys.size else 0.0
            rows.append({
                "vowel": v,
                "f0_tag": f0_tag,
                "real": {"sr": sr_r, "dur_s": round(dur_r, 4),
                         "f0_hz": round(f0_r, 1) if math.isfinite(f0_r) else None,
                         "rms": round(rms_r, 5)},
                "render": {"sr": sr_s, "dur_s": round(dur_s, 4),
                           "f0_hz": round(f0_s, 1) if math.isfinite(f0_s) else None,
                           "rms": round(rms_s, 5)},
                "delta": {
                    "f0_hz": (round(f0_s - f0_r, 1)
                              if math.isfinite(f0_r) and math.isfinite(f0_s) else None),
                    "dur_s": round(dur_s - dur_r, 4),
                    "rms": round(rms_s - rms_r, 5),
                },
                "confounds": {
                    "f0_mismatch": bool(
                        math.isfinite(f0_r) and math.isfinite(f0_s)
                        and abs(f0_s - f0_r) > 0.05 * max(f0_r, 1.0)),
                    "duration_mismatch": bool(abs(dur_s - dur_r) > 0.05 * max(dur_r, 1e-3)),
                    "intensity_mismatch": bool(abs(rms_s - rms_r) > 0.05),
                },
            })

    n_f0 = sum(1 for r in rows if r.get("confounds", {}).get("f0_mismatch"))
    n_dur = sum(1 for r in rows if r.get("confounds", {}).get("duration_mismatch"))
    n_rms = sum(1 for r in rows if r.get("confounds", {}).get("intensity_mismatch"))
    payload = {
        "gate": "G1-C which_real confound measurement (not a re-score)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "purpose": (
            "Document F0/duration/intensity mismatch between real and render "
            "stimuli used in which_real. Scores in rq_g1c_v2_answers2_out.json "
            "are NOT modified."
        ),
        "rows": rows,
        "summary": {
            "n_pairs": len(rows),
            "n_f0_mismatch": n_f0,
            "n_duration_mismatch": n_dur,
            "n_intensity_mismatch": n_rms,
            "which_real_validity": "INVALID_CONFOUNDED",
        },
        "PASS": True,
        "note": "Measurement only. Realism inference requires matched Task B (C3).",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("f0_mismatch", n_f0, "/", len(rows),
          "dur", n_dur, "rms", n_rms)
    for r in rows:
        if r.get("missing"):
            continue
        print(r["vowel"], r["f0_tag"],
              "f0", r["real"]["f0_hz"], "->", r["render"]["f0_hz"],
              "dur", r["real"]["dur_s"], "->", r["render"]["dur_s"],
              r["confounds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
