# -*- coding: utf-8 -*-
"""rq_track_a_g1c_rerender: re-render G1-C stimuli @120/385 via KLRenderer.

Runtime object model (mandatory):
  Component → ExecutionContext → PhonemeTrajectory → KLRenderer → AudioBuffer → wav

Identity FROZEN (geo-lib / PCF-1). Realization params = calibrated defaults
(no knob retune — sweep showed knobs do not move formants).

Writes into rq_gt_pair/:
  render_{a,i,u,e,o}_f0{120,385}.wav   (continuous 44.1 kHz, no frame-concat)
and rq_track_a_g1c_rerender_out.json

Then rebuild listen HTML with:  python -X utf8 rq_g1c_v2.py

Run:  python -X utf8 rq_track_a_g1c_rerender.py
"""
from __future__ import annotations

import json
import os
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
OUT = os.path.join(BASE, "rq_track_a_g1c_rerender_out.json")
VOWELS = ["a", "i", "u", "e", "o"]
F0S = [120.0, 385.0]
DUR_MS = 800.0
TARGET_SR = 44100
LF = {"tension": 0.5, "airflow": 0.4, "omega": 0.5, "larynx_r": 0.5, "attack": 0.3}


def write_wav(path, y, sr):
    y = np.asarray(y, dtype=np.float64)
    peak = np.abs(y).max() if y.size else 0.0
    if peak > 1e-9:
        y = y / peak * 0.8
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def main() -> int:
    os.makedirs(GT, exist_ok=True)
    pkg = json.load(open(PCF1, encoding="utf-8"))
    exe = {
        v: ExecutablePhoneme(
            component_from_pcf1(pkg["components"][v],
                                identity_contract=P13IdentityContract())
        )
        for v in VOWELS
    }

    files = []
    for f0 in F0S:
        for v in VOWELS:
            traj = exe[v].execute(ExecutionContext(f0=f0, duration_ms=DUR_MS))
            rctx = RuntimeContext(sample_rate=TARGET_SR, renderer_id="kl44",
                                  f0_regime=str(int(f0)))
            rstate = RuntimeState()
            r = KLRenderer(params=dict(DEFAULT_PARAMS), lf_controls=dict(LF))
            r.prepare(rctx, rstate)
            buf = r.render(traj, rctx, rstate)
            r.finalize()
            name = f"render_{v}_f0{int(f0)}.wav"
            path = os.path.join(GT, name)
            write_wav(path, buf.data, buf.sample_rate)
            files.append({
                "file": name,
                "vowel": v, "f0": f0,
                "n_samples": int(buf.data.size),
                "duration_s": round(buf.duration_s(), 3),
                "sha16": buf.sha16(),
            })
            print("wrote", name, buf.data.size, buf.sha16())

    payload = {
        "gate": "Track-A G1-C stimulus re-render via KLRenderer",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "identity_frozen": True,
        "runtime_object_model": (
            "Component→ExecutionContext→PhonemeTrajectory→KLRenderer→AudioBuffer"
        ),
        "params": DEFAULT_PARAMS,
        "lf_controls": LF,
        "duration_ms": DUR_MS,
        "sample_rate": TARGET_SR,
        "continuous": True,
        "frame_concat": False,
        "files": files,
        "next": "python -X utf8 rq_g1c_v2.py  # rebuild listen HTML; human G1-C",
        "note": (
            "Same calibrated realization as G1-C v2 (knobs cannot fix mid-vowel "
            "F1 compression). Package is for human re-listen / multi-cue "
            "scoring, not a machine identity claim."
        ),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("n_files", len(files), "->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
