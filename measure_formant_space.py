# -*- coding: utf-8 -*-
"""measure_formant_space: the timbre-arm opening measurement (principal
ruling 2026-10-31 ③: the register mismatch resolves on the FILTER side —
calibrate the certified tract's formant space to the real singer).

Measures, per vowel token:
  A. the REAL singer: LPC formants on the nucleus span of the yueding/012
     real-singing clip (the constraint JSON's alignment)
  B. the CERTIFIED chain: LPC formants on steady waveguide renders of the
     certified final geometry at the same F0
and reports the per-vowel delta table (the calibration data).

Out: formant_space_comparison.json
"""
from __future__ import annotations

import json
import sys
import wave
from pathlib import Path

import librosa
import numpy as np
import torch

CONS = json.loads(Path("yueding_012_constraints.json").read_text(
    encoding="utf-8"))
REAL_WAV = "yueding_012_data/yueding_441_012.wav"
OUT = Path("formant_space_comparison.json")


def lpc_formants(seg, sr, order=None, fmin=250.0):
    """F1..F3 via LPC root picking (mirror of the envelope gate's method)."""
    seg = seg - seg.mean()
    if seg.size < int(0.02 * sr):
        return None
    if order is None:
        order = max(8, int(sr / 1000) + 4)          # ~2 poles per kHz + 4
    a = librosa.lpc(seg.astype(np.float64), order=order)
    roots = np.roots(a)
    roots = [r for r in roots if np.imag(r) > 0.001]
    freqs = sorted(np.angle(r) * sr / (2 * np.pi) for r in roots)
    return [f for f in freqs if fmin < f < 5200.0][:3]


def main() -> int:
    sr = 44100
    # ---- A. real singer ------------------------------------------------
    import soundfile as sf
    y_real, sr_real = librosa.load(REAL_WAV, sr=sr, mono=True)
    real_rows = []
    for s in CONS["syllables"]:
        hz = s.get("note_hz") or 0.0
        # nucleus span (skip initial) within the real clip's own timeline
        t0 = s["t0_s"] + (s["initial"]["dur_s"] if s.get("initial") else 0.0)
        t1 = t0 + s["nucleus"]["dur_s"]
        a, b = int(t0 * sr), int(t1 * sr)
        f = lpc_formants(y_real[a:b], sr)
        real_rows.append({"hanzi": s["hanzi"], "final": s["nucleus"]["final"],
                          "f0_note": round(hz, 1) if hz else None,
                          "formants": ([round(x, 1) for x in f] if f
                                       else None)})

    # ---- B. certified chain --------------------------------------------
    from tract.waveguide import TractWaveguide
    from tract.source_interface import lf_flow_f0t, GLOTTAL_FLOW_GAIN
    from render_sentence_runtime import a44_of, _with_posture
    wg = TractWaveguide(loss_alpha=0.15, r_lip=-0.95, a_glottis=8e-6)
    cert_rows = []
    for s in CONS["syllables"]:
        fin = s["nucleus"]["final"]
        f0 = s.get("note_hz") or 300.0
        place = (s["initial"]["place"] if s.get("initial")
                 and s["initial"].get("place") else None)
        geom = _with_posture(a44_of(fin), place)
        areas = np.asarray(geom, dtype=np.float32)
        dur = 0.35
        n_src = int(dur * sr)
        areas_t = np.tile(areas, (int(0.35 * wg.sample_rate), 1))
        u = lf_flow_f0t(np.full(int(dur / 0.005), f0), n_src, sample_rate=sr)
        n_lat = int(round(dur * wg.sample_rate))
        import torch.nn.functional as F
        u_lat = F.interpolate(u.unsqueeze(1), size=n_lat, mode="linear",
                              align_corners=False).squeeze(1)             * GLOTTAL_FLOW_GAIN
        with torch.no_grad():
            p = wg.forward_varying(torch.from_numpy(areas_t[:n_lat]),
                                   u_lat)
        y = p.squeeze().numpy()[int(0.08 * n_lat):int(0.28 * n_lat)]
        y44 = librosa.resample(y.astype(np.float64),
                               orig_sr=int(round(wg.sample_rate)),
                               target_sr=sr)
        f = lpc_formants(y44, sr)
        cert_rows.append({"hanzi": s["hanzi"], "final": fin,
                          "f0": round(f0, 1),
                          "formants": ([round(x, 1) for x in f] if f
                                       else None)})

    # ---- delta table ----------------------------------------------------
    deltas = []
    for r, c in zip(real_rows, cert_rows):
        if r["formants"] and c["formants"]:
            n = min(len(r["formants"]), len(c["formants"]))
            deltas.append({
                "hanzi": r["hanzi"], "final": r["final"],
                "real": r["formants"][:n], "certified": c["formants"][:n],
                "delta_hz": [round(c["formants"][i] - r["formants"][i], 1)
                             for i in range(n)],
            })
    out = {
        "stage": "timbre arm opening — singer vs certified formant space",
        "date": "2026-10-31",
        "real_rows": real_rows,
        "certified_rows": cert_rows,
        "deltas": deltas,
        "note": ("LPC order sr/1000+4; the singer's vowels carry the "
                 "singing formant drill (vibrato-adjacent); the certified "
                 "side uses steady phonation at the same note"),
    }
    Path(OUT).write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    for d in deltas:
        print(f"{d['hanzi']} {d['final']:4}: real {d['real']}  "
              f"cert {d['certified']}  delta {d['delta_hz']}")
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
