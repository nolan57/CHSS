# -*- coding: utf-8 -*-
"""verify_c3syl_stimulus_f0: rendered-output F0 verification for 字辨 stimuli.

Credibility-audit gap R4(a): the 字辨 (c3syl) stimuli never had a pyin
verification of the RENDERED files, unlike the c3_re/c3_120 rebuild
(rq_g1c_taskb_c3_rebuild.py: pyin ratio 1.0 evidence). This script measures
rendered F0 of all 10 c3syl stimuli (rq_gt_pair/c3syl/syl_{v}_{reg}.wav),
computes measured/target ratio per stimulus, and gates on the SAME tolerance
the c3_rebuild used: |measured − target| ≤ 0.08 × target
(confound_flags f0_tol=0.08, rq_g1c_taskb_c3_rebuild.py:123).

Method = the rebuild's pyin pattern (librosa.pyin, fmin=70, fmax=800,
median over voiced frames).

Diagnostic only — no gate verdict, C3_new bar 0.8 unmoved.
PASS = execution validity + all ratios in tolerance.
A failing stimulus is a FINDING (stimulus-validity caveat for 字辨), not
something to fix here.

Writes verify_c3syl_stimulus_f0_out.json.
Run:  python -X utf8 verify_c3syl_stimulus_f0.py
"""
from __future__ import annotations
from pathlib import Path

import json
import math
import os
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
GT = os.path.join(BASE, "rq_gt_pair")
SYL_DIR = os.path.join(GT, "c3syl")
KEYS = os.path.join(SYL_DIR, "g1c_c3syl_keys.json")
OUT = os.path.join(BASE, "verify_c3syl_stimulus_f0_out.json")
SR = 44100
F0_TOL = 0.08  # same relative tolerance as confound_flags in the c3_rebuild


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        y = y.astype(np.float64) / 32768.0
    return y, sr


def pyin_f0(y, sr, fmin=70.0, fmax=800.0):
    import librosa
    f0, vf, vp = librosa.pyin(y.astype(np.float32), fmin=fmin, fmax=fmax, sr=sr)
    m = f0[np.isfinite(f0)]
    return float(np.median(m)) if m.size else float("nan")


def main() -> int:
    keys = json.load(open(KEYS, encoding="utf-8"))["trials"]
    rows, n_ok = [], 0
    for t in sorted(keys, key=lambda t: t["trial_id"]):
        wav = os.path.join(SYL_DIR, t["audio"])
        target = float(t["f0_hz"])
        y, sr = read_wav(wav)
        if sr != SR:
            y = np.interp(
                np.linspace(0.0, 1.0, int(round(y.size * SR / sr)),
                            endpoint=False),
                np.linspace(0.0, 1.0, y.size, endpoint=False), y)
        f0_meas = pyin_f0(y, SR)
        ratio = (f0_meas / target) if (math.isfinite(f0_meas) and target > 0) \
            else float("nan")
        in_tol = bool(math.isfinite(f0_meas) and abs(ratio - 1.0) <= F0_TOL)
        n_ok += int(in_tol)
        rows.append({
            "trial_id": t["trial_id"],
            "file": f"rq_gt_pair/c3syl/{t['audio']}",
            "f0_target_hz": target,
            "f0_measured_hz": round(f0_meas, 2) if math.isfinite(f0_meas)
                              else None,
            "ratio_measured_over_target": round(ratio, 4)
                                          if math.isfinite(ratio) else None,
            "in_tolerance": in_tol,
            "register": t["register"],
        })

    all_ok = n_ok == len(rows) == 10
    payload = {
        "gate": "C3-syllable (字辨) stimulus rendered-F0 verification",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "method": "librosa.pyin median over voiced frames (fmin=70, fmax=800) "
                  "— same pattern as rq_g1c_taskb_c3_rebuild.py:74-78",
        "tolerance": {
            "rule": "|f0_measured/f0_target − 1| ≤ f0_tol",
            "f0_tol": F0_TOL,
            "source": "confound_flags f0_tol=0.08, "
                      "rq_g1c_taskb_c3_rebuild.py:123 (the c3_re/c3_120 "
                      "rebuild gate)",
        },
        "n_stimuli": len(rows),
        "n_in_tolerance": n_ok,
        "rows": rows,
        "note": "diagnostic only; a failing stimulus is a FINDING "
                "(stimulus-validity caveat for the 字辨 result), not a fix "
                "here; single-listener/directional conventions unchanged",
        "PASS": all_ok,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    for r in rows:
        print(" ", r["trial_id"], "target", r["f0_target_hz"],
              "measured", r["f0_measured_hz"],
              "ratio", r["ratio_measured_over_target"],
              "ok" if r["in_tolerance"] else "OUT_OF_TOLERANCE")
    print(f"in_tolerance {n_ok}/{len(rows)}  PASS={all_ok}")
    print(f"wrote {OUT}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
