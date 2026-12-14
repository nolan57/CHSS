# -*- coding: utf-8 -*-
"""render_dfts_full — full musical render with DFTS v1 vs DFTS+geometry.

Renders the yueding/012 phrase (real-singing constraints: measured
durations, measured f0 contour, tonal gestures) twice through the
certified sentence chain:

  A  DFTS off  (baseline: rd-keyed LF source only — the canonical
                G3 delivery path with the fitted per-word rd/asp)
  B  DFTS + D6/D7 geometry modulation (filter keeps bandwidth /
                singer's-formant / breathiness; geometry carries F1)

Outputs (yueding_012_render/):
  full_dfts_off.wav, full_dfts_geo_on.wav   (local-only listening)
  full_dfts_debug.csv                       (rd/asp/f0/q1/q2/F1-F4/B1-B4)
  full_dfts_geo_trace.csv, full_dfts_geo_k.csv  (A/k coefficient dumps)
  full_dfts_manifest.json                   (committed evidence)

The two renders share the SAME control signals (per-word fitted rd_t /
asp_t from the Sample Learner G2 store + the measured f0 contour), so
the only difference is the DFTS/geometry processing — an honest A/B.

Run:  python -X utf8 render_dfts_full.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch

from differentiable.sample_learner_gates import build_legality_table
from render_audition_runtime import render_traj
from render_yueding import build_yue_song

OUT = Path("yueding_012_render")


def build_song_controls(cons_path="yueding_012_constraints.json",
                        store_path=None):
    """Song trajectory + the shared per-word rd/asp control curves.

    Reuses the exact G3 control derivation (Sample Learner G2 store) so
    the render is the certified delivery path, not a fresh fit. Returns
    (traj, rd_t, asp_t, table) with the legality table for the assert.
    """
    cons = json.loads(Path(cons_path).read_text(encoding="utf-8"))
    table = build_legality_table(cons_path)
    built = build_yue_song(cons, female_variant=False)
    traj = built["traj"]
    n_frames = len(traj.meta["f0_t_hz"])
    rd_t = np.full(n_frames, 1.1)             # default = blind-promoted
    asp_t = np.full(n_frames, 0.05)
    spans = traj.meta["render_spans"]
    FRAME_MS = 5.0
    store = json.loads((OUT / store_path).read_text(encoding="utf-8")) \
        if store_path else None
    inst = {r["instance_id"]: r for r in store["instances"]} if store else {}
    for i, sp in enumerate(spans):
        key = f"w{i}_{sp['hanzi']}"
        if key not in inst or sp.get("s0_ms") is None:
            continue
        th = inst[key]["theta"]
        k0 = int(round(sp["s0_ms"] / FRAME_MS))
        k1 = int(round((sp.get("t1_ms") or sp["s0_ms"]) / FRAME_MS))
        rd_t[k0:max(k0 + 1, k1)] = th["rd"]
        asp_t[k0:max(k0 + 1, k1)] = th["aspiration"]
    return traj, rd_t, asp_t, table


def attach_controls(traj, rd_t, asp_t):
    """Stamp the shared control trajectories + the measured f0 contour on
    the trajectory meta (the DFTS filter and geometry seams both read
    these — one extraction, one semantics)."""
    meta = dict(traj.meta or {})
    n = len(traj.frames)
    meta["rd_t"] = [float(np.interp(k, np.arange(len(rd_t)), rd_t))
                    for k in range(n)]
    meta["asp_t"] = [float(np.interp(k, np.arange(len(asp_t)), asp_t))
                     for k in range(n)]
    # f0 contour already lives in meta["f0_t_hz"] from build_yue_song
    traj.meta = meta
    return traj


def main() -> int:
    import datetime as _dt
    import wave

    def w16(path, y, rate=44100):
        y = np.clip(np.asarray(y, float), -1, 1)
        pcm = (y * 32767).astype("<i2").tobytes()
        hdr = b"RIFF" + (36 + len(pcm)).to_bytes(4, "little") + b"WAVE"
        hdr += b"fmt " + (16).to_bytes(4, "little")
        hdr += __import__("struct").pack("<HHIIHH", 1, 1, rate, rate * 2, 2, 16)
        hdr += b"data" + len(pcm).to_bytes(4, "little")
        Path(path).write_bytes(hdr + pcm)

    OUT.mkdir(exist_ok=True)
    traj, rd_t, asp_t, table = build_song_controls(
        store_path="sample_learner_store.json")
    f0_contour = np.asarray(traj.meta["f0_t_hz"], dtype=np.float64)

    # ---- A: DFTS off baseline (canonical G3 delivery path) ---------------
    y_off, buf_off, _ = render_traj(
        attach_controls(traj, rd_t, asp_t), f0_regime="song",
        params_update={"lf_rd": 1.1})
    y_off = np.asarray(y_off, dtype=np.float64)
    pk_off = float(np.abs(y_off).max())
    if pk_off > 1e-9:
        y_off = y_off / pk_off * 0.85
    w16(OUT / "full_dfts_off.wav", y_off)

    # ---- B: DFTS + geometry on (F1 carried by the tract) -----------------
    geo_csv = str(OUT / "full_dfts_geo_trace.csv")
    geo_k = str(OUT / "full_dfts_geo_k.csv")
    y_geo, buf_geo, _ = render_traj(
        attach_controls(traj, rd_t, asp_t), f0_regime="song",
        params_update={
            "lf_rd": 1.1,
            "dfts": {"debug_csv": str(OUT / "full_dfts_debug.csv")},
            "dfts_geometry": {"debug_trace_csv": geo_csv,
                              "debug_k_csv": geo_k}})
    y_geo = np.asarray(y_geo, dtype=np.float64)
    pk_geo = float(np.abs(y_geo).max())
    if pk_geo > 1e-9:
        y_geo = y_geo / pk_geo * 0.85
    w16(OUT / "full_dfts_geo_on.wav", y_geo)

    # ---- legality + finiteness (V13-style) -------------------------------
    from differentiable.sample_learner_gates import assert_legal
    violations = []
    for i, sp in enumerate(traj.meta["render_spans"]):
        key = f"w{i}_{sp['hanzi']}"
        th = {"rd": float(rd_t[min(len(rd_t) - 1,
                                   int(round(sp["s0_ms"] / 5.0)))]),
              "aspiration": float(asp_t[min(len(asp_t) - 1,
                                            int(round(sp["s0_ms"] / 5.0)))]),
              "airflow": 0.4}
        v = assert_legal(th, table.get(key))
        if v:
            violations.append({key: v})
    finite = bool(np.isfinite(y_off).all() and np.isfinite(y_geo).all())

    manifest = {
        "date_utc": _dt.datetime.now(_dt.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"),
        "renders": {
            "off": {"file": "full_dfts_off.wav",
                    "sha16": buf_off.sha16(), "peak": round(pk_off, 3)},
            "geo_on": {"file": "full_dfts_geo_on.wav",
                       "sha16": buf_geo.sha16(), "peak": round(pk_geo, 3)},
        },
        "controls": {
            "rd_range": [round(float(rd_t.min()), 3),
                         round(float(rd_t.max()), 3)],
            "asp_range": [round(float(asp_t.min()), 4),
                          round(float(asp_t.max()), 4)],
            "f0_range_hz": [round(float(f0_contour[
                f0_contour > 0].min()), 1) if (f0_contour > 0).any() else None,
                round(float(f0_contour.max()), 1)],
        },
        "legal_violations": violations,
        "finite": finite,
        "note": ("A/B differs ONLY by the DFTS filter + D6/D7 geometry "
                 "seams (shared fitted rd/asp + measured f0); the fitted "
                 "theta legality is asserted per word (V13)"),
        "pass": bool(finite and not violations
                     and buf_off.sha16() != buf_geo.sha16()),
    }
    Path(OUT / "full_dfts_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print("manifest:", json.dumps(manifest["renders"], ensure_ascii=False))
    print("V13 legal:", "PASS" if not violations else violations,
          "| finite:", finite, "| pass:", manifest["pass"])
    return 0 if manifest["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

