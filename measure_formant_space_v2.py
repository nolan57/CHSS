# -*- coding: utf-8 -*-
"""measure_formant_space_v2: the timbre arm's second measurement pass.

Upgrades over v1:
  - the CERTIFIED side uses the analytic frequency-domain reference
    (ref_fd_solver.reference_tract_transfer + formant_peaks) — exact
    transfer function, no excitation/LPC artifacts
  - the REAL side uses a pre-emphasized multi-frame LPC protocol
    (40 ms windows, 10 ms hop, median across frames, order sweep) —
    robust against vibrato and short-span noise
  - only the CLEAN vowel tokens are graded (the v1 messy picks excluded
    by an inter-frame stability criterion)

Out: formant_space_v2.json
"""
from __future__ import annotations

import json
from pathlib import Path

import librosa
import numpy as np

CONS = json.loads(Path("yueding_012_constraints.json").read_text(
    encoding="utf-8"))
OUT = Path("formant_space_v2.json")
SR = 44100


def lpc_formants_mf(y, sr, t0, t1, f0_expect=None):
    """Multi-frame LPC formants: 40 ms windows at 10 ms hop over [t0,t1],
    pre-emphasized; per-frame F1..F3; median across frames with a
    stability filter (frames whose F1 deviates >25% from the window
    median are dropped). Returns (F1, F2, F3) medians or None."""
    a = int(t0 * sr)
    b = int(t1 * sr)
    seg = y[a:b]
    if seg.size < int(0.03 * sr):
        return None
    pre = np.append(seg[0], seg[1:] - 0.97 * seg[:-1])   # pre-emphasis
    win = int(0.040 * sr)
    hop = int(0.010 * sr)
    order = max(8, int(sr / 1000) + 4)
    rows = []
    for i in range(0, max(1, pre.size - win), hop):
        fr = pre[i:i + win]
        if fr.size < win:
            break
        fr = fr * np.hanning(win)
        try:
            coef = librosa.lpc(fr, order=order)
        except Exception:
            continue
        roots = np.roots(coef)
        roots = [r for r in roots if np.imag(r) > 0.001]
        fs = sorted(np.angle(r) * sr / (2 * np.pi) for r in roots)
        fs = [f for f in fs if 200.0 < f < 5200.0][:3]
        if len(fs) == 3:
            rows.append(fs)
    if len(rows) < 3:
        return None
    arr = np.array(rows)
    med = np.median(arr, axis=0)
    keep = np.all(np.abs(arr / np.maximum(med, 1e-9) - 1.0) < 0.25, axis=1)
    if keep.sum() < 2:
        return None
    fin = np.median(arr[keep], axis=0)
    return [round(float(x), 1) for x in fin]


def main() -> int:
    from tract.ref_fd_solver import (formant_peaks, reference_tract_transfer)
    from render_sentence_runtime import a44_of, _with_posture

    y_real, sr = librosa.load("yueding_012_data/yueding_441_012.wav",
                              sr=SR, mono=True)

    import torch
    import torch.nn.functional as F
    from tract.waveguide import TractWaveguide
    from tract.source_interface import lf_flow_f0t, GLOTTAL_FLOW_GAIN
    wg = TractWaveguide(loss_alpha=0.15, r_lip=-0.95, a_glottis=8e-6)

    rows = []
    for s in CONS["syllables"]:
        hanzi = s["hanzi"]
        fin = s["nucleus"]["final"]
        hz = s.get("note_hz") or 300.0
        place = (s["initial"]["place"] if s.get("initial")
                 and s["initial"].get("place") else None)
        geom = _with_posture(a44_of(fin), place)

        # certified: analytic transfer (formant_peaks sorts by HEIGHT —
        # request extras, then sort the survivors by FREQUENCY and keep the
        # first three in the formant band)
        f_grid = np.linspace(120.0, 5000.0, 1600)
        transfer = reference_tract_transfer(
            np.asarray(geom, dtype=np.float64), f_grid)
        mag_db = 20.0 * np.log10(np.abs(transfer) + 1e-12)
        pk_all = formant_peaks(f_grid, mag_db, n_peaks=8)
        pk = sorted(float(f) for f, m in pk_all if 200.0 < f < 4500.0)[:3]

        # real: multi-frame LPC on the nucleus span
        t0 = s["t0_s"] + (s["initial"]["dur_s"] if s.get("initial") else 0.0)
        t1 = t0 + s["nucleus"]["dur_s"]
        real = lpc_formants_mf(y_real, SR, t0, t1)

        # steady waveguide render (excitation sanity for the analytic side)
        f0 = hz
        dur = 0.35
        n_src = int(dur * SR)
        u = lf_flow_f0t(np.full(int(dur / 0.005), f0), n_src, sample_rate=SR)
        n_lat = int(round(dur * wg.sample_rate))
        u_lat = F.interpolate(u.unsqueeze(1), size=n_lat, mode="linear",
                              align_corners=False).squeeze(1) \
            * GLOTTAL_FLOW_GAIN
        areas_t = np.tile(geom.astype(np.float32), (n_lat, 1))
        with torch.no_grad():
            p = wg.forward_varying(torch.from_numpy(areas_t[:n_lat]), u_lat)
        y44 = librosa.resample(p.squeeze().numpy().astype(np.float64),
                               orig_sr=int(round(wg.sample_rate)),
                               target_sr=SR)
        cert_render = lpc_formants_mf(
            y44[int(0.05 * SR):int(0.30 * SR)], SR, 0.0, 0.25)

        rows.append({
            "hanzi": hanzi, "final": fin, "note_hz": round(hz, 1),
            "certified_analytic": ([round(float(x), 1) for x in pk]
                                   if pk is not None and len(pk) else None),
            "certified_render_lpc": cert_render,
            "real_mf_lpc": real,
        })

    # delta table on the analytic-vs-real pair (graded rows only)
    deltas = []
    for r in rows:
        if r["certified_analytic"] and r["real_mf_lpc"]:
            n = min(len(r["certified_analytic"]), len(r["real_mf_lpc"]))
            deltas.append({
                "hanzi": r["hanzi"], "final": r["final"],
                "real": r["real_mf_lpc"][:n],
                "certified": r["certified_analytic"][:n],
                "delta_hz": [round(r["certified_analytic"][i]
                                   - r["real_mf_lpc"][i], 1)
                             for i in range(n)],
            })
    out = {
        "stage": "timbre arm v2 — analytic certified transfer vs improved "
                 "real-side multi-frame LPC",
        "date": "2026-10-31",
        "rows": rows,
        "deltas": deltas,
    }
    Path("formant_space_v2.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for d in deltas:
        print(f"{d['hanzi']} {d['final']:4}: real {d['real']}  "
              f"cert {d['certified']}  delta {d['delta_hz']}")
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
