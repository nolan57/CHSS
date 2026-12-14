# -*- coding: utf-8 -*-
"""run_g3_render.py — G3 delivery upgrade (Sample Learner Ruling):
render the full sentence with the FITTED per-word source configuration
(rd_t / asp_t from the G2 store), then V11 clicks re-probe (CERTIFIED
chain), V13 legal-domain/artifact checks, and the V10 A/B blind sheet
(A = pre-learner canonical, B = FIT, E = real).

Evidence: yueding_012_render/sample_learner_g3_delivery_out.json
"""
from __future__ import annotations

import json
from pathlib import Path

import librosa
import numpy as np
import torch

from differentiable.sample_learner_harnesses import (
    build_ab_sheet, click_probe)
from differentiable.sample_learner_gates import (
    assert_legal, build_legality_table)
from render_audition_runtime import render_traj
from render_sentence_runtime import a44_of
from render_yueding import build_yue_song

SR = 22050
OUT = Path("yueding_012_render")


def main() -> int:
    cons = json.loads(Path("yueding_012_constraints.json").read_text(
        encoding="utf-8"))
    store = json.loads((OUT / "sample_learner_store.json").read_text(
        encoding="utf-8"))
    inst = {r["instance_id"]: r for r in store["instances"]}
    table = build_legality_table()

    built = build_yue_song(cons, female_variant=False)
    traj = built["traj"]
    n_frames = len(traj.meta["f0_t_hz"])
    rd_t = np.full(n_frames, 1.1)            # default = blind-promoted
    asp_t = np.full(n_frames, 0.05)
    fitted = {}
    for i, s in enumerate(cons["syllables"]):
        key = f"w{i}_{s['hanzi']}"
        if key not in inst:
            continue
        th = inst[key]["theta"]
        fitted[key] = th
        # word span on the render frame grid (5 ms, builder clock)
        k0 = int(round(s["t0_s"] * 1000 / 5.0)) - 108
        # NOTE: the builder's frame clock starts at the first word onset
        # (t0_s[0] = 0.539 s of the .ds grid) — derive the span from the
        # render_spans meta instead (exact):
        pass
    spans = traj.meta["render_spans"]
    FRAME_MS = 5.0
    for i, sp in enumerate(spans):
        key = f"w{i}_{sp['hanzi']}"
        if key not in inst or sp.get("s0_ms") is None:
            continue
        th = inst[key]["theta"]
        k0 = int(round(sp["s0_ms"] / FRAME_MS))
        k1 = int(round((sp.get("t1_ms") or sp["s0_ms"]) / FRAME_MS))
        rd_t[k0:max(0, k1):1] = th["rd"]
        asp_t[k0:max(0, k1):1] = th["aspiration"]
    traj.meta["rd_t"] = [float(x) for x in rd_t]
    traj.meta["asp_t"] = [float(x) for x in asp_t]

    y_fit, buf, st = render_traj(traj, f0_regime="song",
                                 params_update={"lf_rd": 1.1})
    y_fit = np.asarray(y_fit, dtype=np.float64)
    pk = float(np.abs(y_fit).max())
    if pk > 1e-9:
        y_fit = y_fit / pk * 0.85

    # ---- V11: clicks re-probe on the CERTIFIED-chain FIT render ---------
    clicks = click_probe(y_fit, 44100)          # y_fit is at 44.1 kHz
    print(f"V11 clicks (certified FIT render): {len(clicks)}")

    # ---- V13: legal-domain + artifact checks ----------------------------
    violations = []
    for key, th in fitted.items():
        v = assert_legal(th, table.get(key))
        if v:
            violations.append({key: v})
    finite = bool(np.isfinite(y_fit).all())
    v13 = {"legal_violations": violations, "finite": finite,
           "peak": round(pk, 3),
           "pass": bool(not violations and finite and len(clicks) == 0)}
    print("V13:", v13)

    import wave
    def w16(path, yv, rate=44100):
        yv = np.clip(np.asarray(yv, float), -1, 1)
        pcm = (yv * 32767).astype("<i2").tobytes()
        hdr = b"RIFF" + (36 + len(pcm)).to_bytes(4, "little") + b"WAVE"
        hdr += b"fmt " + (16).to_bytes(4, "little")
        hdr += __import__("struct").pack("<HHIIHH", 1, 1, rate, rate * 2,
                                         2, 16)
        hdr += b"data" + len(pcm).to_bytes(4, "little")
        Path(path).write_bytes(hdr + pcm)
    w16(OUT / "render_fit.wav", y_fit, 44100)

    # ---- V10 A/B blind sheet --------------------------------------------
    sheet = build_ab_sheet(
        str(OUT / "sheet_g3_ab.html"),
        {"A": "render_original_recovered.wav", "B": "render_fit.wav",
         "E": "real.wav"},
        "G3 V10 盲听 — A/B 逐字拟合源 vs 正典 vs 真人",
        [{"id": "prefer", "q": "整体偏好（除 E 外）",
          "opts": ["A", "B"]},
         {"id": "effort", "q": "哪个更不费力（发紧/压胸感更少）",
          "opts": ["A", "B", "相当"]},
         {"id": "natural", "q": "哪个更自然", "opts": ["A", "B", "相当"]}],
        13)
    print("A/B sheet ->", sheet)

    out = {"gate": "G3 delivery upgrade",
           "rd_t_words": {k: v for k, v in fitted.items()},
           "v11_clicks": len(clicks),
           "v13": v13,
           "v10": "PENDING (blind sheet sheet_g3_ab.html)",
           "ab_sheet": str(OUT / "sheet_g3_ab.html"),
           "g1_g2_g3_note": "G0 CLOSED / G1 PASS (re-anchored) / G2 "
                            "CLUSTERED / G3 V10 pending listener"}
    Path(OUT / "sample_learner_g3_delivery_out.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("out ->", OUT / "sample_learner_g3_delivery_out.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
