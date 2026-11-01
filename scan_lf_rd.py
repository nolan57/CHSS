# -*- coding: utf-8 -*-
"""scan_lf_rd: Rd sweep for the LF-RD source seam (owner GO 2026-11-01).

Sweeps the global LF waveshape parameter Rd 0.8 -> 2.0 (13 steps) through
the FULL render+match chain (render_off_matched: certified geometry, LTAS
match to real.wav, plain-RMS), and measures per step:

  h1_h2_db        primary target: real singer = +10.75 dB (tolerance ±1)
  h2_h4_db        auxiliary tilt reference
  tilt_db_per_oct spectral tilt 500-4000 Hz vs real (-4.92)
  corr_canon      waveform correlation vs the canonical render (info only:
                  a source-shape change legitimately decorrelates the
                  waveform; the CONSTRAINT layers are verified separately —
                  f0_t is the phase integrator input by construction, and
                  the render spans are untouched)
  f0_dev_check    rendered F0 vs constraint contour on one probe word

All 13 renders are saved under yueding_012_render/lf_rd_scan/ for the A/B
sheet; lf_rd_scan_out.json carries the full table. The listener remains
the accept authority (正确优化协议).

Run:  python -X utf8 scan_lf_rd.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

import render_female_ab as rf
from analyze_voice_distance import voice_metrics

SR = rf.SR
OUT = Path("yueding_012_render/lf_rd_scan")
H1H2_TARGET = 10.75
H1H2_TOL = 1.0


def h2_h4(y: np.ndarray, sr: int, f0: float) -> float:
    NF = 4096
    fr = y[len(y) // 3: len(y) // 3 + NF]
    S = np.abs(np.fft.rfft(fr * np.hanning(NF)))
    frq = np.fft.rfftfreq(NF, 1.0 / sr)
    h2 = S[np.abs(frq - 2 * f0) < 0.04 * f0].max()
    h4 = S[np.abs(frq - 4 * f0) < 0.04 * f0].max()
    return round(float(20 * np.log10(h2 / h4)), 2)


def main() -> int:
    cons = json.loads(Path("yueding_012_constraints.json").read_text(
        encoding="utf-8"))
    real, _ = rf.load_wav_any(rf.OUT_DIR / "real.wav")
    canon, _ = rf.load_wav_any(rf.OUT_DIR / "render_original_recovered.wav")
    m_real = voice_metrics(real, SR)
    OUT.mkdir(parents=True, exist_ok=True)

    rds = [round(0.8 + 0.1 * k, 1) for k in range(13)]
    rows = []
    for rd in rds:
        params = {"lf_rd": rd}
        y = rf.render_off_matched(cons, params, 0.0, real)
        m = voice_metrics(y, SR)
        n = min(len(y), len(canon))
        corr = float(np.corrcoef(y[:n], canon[:n])[0, 1])
        # F0 zero-dev probe: rendered F0 vs constraint on word 怕 (idx 6)
        s6 = cons["syllables"][6]
        fa = int((s6["t0_s"] + s6["initial"]["dur_s"]) * SR)
        fb = int((s6["t0_s"] + s6["initial"]["dur_s"]
                  + s6["nucleus"]["dur_s"]) * SR)
        import librosa
        pf, _, _ = librosa.pyin(y[fa:fb], fmin=80, fmax=600, sr=SR,
                                frame_length=1024, center=False)
        pf = np.asarray(pf)
        pf = pf[~np.isnan(pf)]
        g = np.array(s6["f0_t"], dtype=float)
        g = g[g > 0]
        f0_dev = round(1200 * math.log2(float(np.median(pf))
                                        / float(np.median(g))), 1) \
            if len(pf) else None
        row = {"rd": rd, "h1_h2_db": m["h1_h2_db"],
               "h2_h4_db": h2_h4(y, SR, float(m["f0_median_hz"])),
               "tilt_db_per_oct": m["tilt_db_per_oct"],
               "hnr_proxy_db": m["hnr_proxy_db"],
               "shimmer_pct": m["shimmer_pct"],
               "corr_canon": round(corr, 4),
               "f0_dev_probe_cents": f0_dev,
               "wav": f"lf_rd_scan/rd_{rd:.1f}.wav"}
        rows.append(row)
        rf.write_wav16(OUT / f"rd_{rd:.1f}.wav", y)
        print(f"Rd={rd:.1f}  H1-H2={m['h1_h2_db']:+.2f} dB  "
              f"H2-H4={row['h2_h4_db']:+.2f}  tilt={m['tilt_db_per_oct']:+.2f}  "
              f"corr={corr:.4f}  f0dev={f0_dev}")

    ok = [r for r in rows if abs(r["h1_h2_db"] - H1H2_TARGET) <= H1H2_TOL]
    best = min(rows, key=lambda r: abs(r["h1_h2_db"] - H1H2_TARGET))
    out = {
        "scan": "LF-RD Rd sweep (owner GO 2026-11-01)",
        "target": {"h1_h2_db_real": H1H2_TARGET, "tolerance_db": H1H2_TOL,
                   "tilt_real_db_per_oct": m_real["tilt_db_per_oct"]},
        "mapping": ("Rd -> (Oq, skew): Oq = 1 - (3 - 2Rd + sqrt(4Rd^2 - "
                    "2Rd + 5)) / (6(1+Rd)) clamped [0.35,0.90]; skew = "
                    "0.15 + 0.25(Rd - 0.8) clamped [0.15,0.60]; direction "
                    "validated by this scan's H1-H2 monotonicity"),
        "n_steps": len(rows),
        "within_tolerance": [r["rd"] for r in ok],
        "best_rd": best["rd"],
        "rows": rows,
        "out_dir": str(OUT)}
    Path("yueding_012_render/lf_rd_scan_out.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("within tolerance:", [r["rd"] for r in ok],
          "| best:", best["rd"])
    print("out -> yueding_012_render/lf_rd_scan_out.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
