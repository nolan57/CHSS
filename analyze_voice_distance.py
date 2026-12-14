# -*- coding: utf-8 -*-
"""analyze_voice_distance: comprehensive acoustic distance between the
female-song render and the real singer (closed-loop tuning stage 1).

The R6 complaint ("声带发紧" — pressed/strained phonation) is a SOURCE-
character percept: LTAS band matching already equalizes the spectral
envelope, so the residual must live in what an EQ cannot fix:

  harmonicity/HNR   autocorrelation peak ratio on voiced frames
                    (pressed = too clean, breathy = too noisy)
  jitter            cycle-to-cycle F0 perturbation (render = machine-zero,
                    real ~0.5-2% -> razor-sharp harmonic comb reads "tight")
  shimmer           cycle-to-cycle amplitude perturbation
  comb prominence   harmonic peak-to-valley ratio in the voiced LTAS
                    (perfectly periodic + no vibrato smear = buzz)
  vibrato           rate/depth of the 4-8 Hz F0 modulation
  ltas_l1_db        mean |delta dB| over 1/3-octave bands 100-8000 Hz
  centroid/bands    coarse spectral shares (0-8 kHz)

Everything is oracle-relative (compare against real.wav) — the same
philosophy as the gate suites. Evidence JSON next to the outputs.

Run:  python -X utf8 analyze_voice_distance.py [render.wav real.wav out.json]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

SR = 44100
N_FFT = 4096
HOP = 1024


def load_wav_any(path: Path) -> np.ndarray:
    import struct
    data = path.read_bytes()
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE", path
    pos, fmt, raw = 12, None, None
    while pos + 8 <= len(data):
        cid = data[pos:pos + 4]
        sz = int(np.frombuffer(data[pos + 4:pos + 8], "<u4")[0])
        if cid == b"fmt ":
            fmt = struct.unpack("<HHIIHH", data[pos + 8:pos + 24])
        elif cid == b"data":
            raw = data[pos + 8:pos + 8 + sz]
        pos += 8 + sz + (sz & 1)
    tag, ch, sr, _, _, bits = fmt
    dt = {1: {16: "<i2", 32: "<i4"}, 3: {32: "<f4", 64: "<f8"}}[tag][bits]
    x = np.frombuffer(raw[:len(raw) // np.dtype(dt).itemsize
                          * np.dtype(dt).itemsize], dtype=dt).astype(np.float64)
    if tag == 1:
        x /= float(2 ** (bits - 1))
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x


# ------------------------------------------------------------------ frames
def frames_of(y: np.ndarray, n: int = 2048, hop: int = 512) -> np.ndarray:
    if len(y) < n:
        return np.zeros((1, n))
    idx = np.arange(n)[None, :] + (np.arange((len(y) - n) // hop + 1) * hop)[:, None]
    return y[idx] * np.hanning(n)


def f0_track(y: np.ndarray, sr: int, f_lo: float = 150.0, f_hi: float = 500.0):
    """Coarse per-frame F0 + harmonicity via normalized autocorrelation."""
    NF = 2048
    fr = frames_of(y, NF, 512)
    fr = fr - fr.mean(axis=1, keepdims=True)
    r0 = np.sum(fr ** 2, axis=1) + 1e-12
    ac = np.array([np.correlate(f, f, "full")[NF - 1:] / r0[i]
                   for i, f in enumerate(fr)])
    lags = np.arange(ac.shape[1])
    lo, hi = int(sr / f_hi), int(sr / f_lo)
    win = ac[:, lo:hi].copy()
    k = np.argmax(win, axis=1) + lo
    harm = ac[np.arange(len(k)), k]          # harmonicity 0..1 per frame
    f0 = sr / k
    voiced = harm > 0.55
    return f0, harm, voiced


def jitter_shimmer(f0: np.ndarray, harm: np.ndarray, voiced: np.ndarray,
                   y: np.ndarray) -> dict:
    """Cycle-to-cycle F0 (jitter) and amplitude (shimmer) perturbation on
    consecutive voiced frames (5.8 ms hop — adjacent-frame proxy for the
    classic period-based definitions; comparative, not absolute)."""
    v = voiced & (harm > 0.7)
    # jitter: |Δf0|/f0 between consecutive voiced frames (octave-jump guard)
    dj = np.abs(np.diff(f0)) / f0[1:]
    ok = v[1:] & v[:-1] & (dj < 0.25)
    jit = float(np.mean(dj[ok]) * 100) if ok.sum() > 20 else float("nan")
    # shimmer: |Δframe-RMS|/RMS on the same frame set
    n = 2048
    rms = np.sqrt(np.array([np.mean(fr ** 2) for fr in
                            frames_of(y, n, 512)]) + 1e-18)
    ds = np.abs(np.diff(rms)) / rms[1:]
    ok2 = v[1:] & v[:-1] & (ds < 0.6)
    shim = float(np.mean(ds[ok2]) * 100) if ok2.sum() > 20 else float("nan")
    return {"jitter_pct": round(jit, 3), "shimmer_pct": round(shim, 3)}


def vibrato(f0: np.ndarray, voiced: np.ndarray, sr: int = 22050) -> dict:
    """4-8 Hz F0 modulation depth over the longest voiced run (hop 512
    at 44.1k = 11.6 ms -> rate grid fine enough for 4-8 Hz)."""
    i = 0
    best = None
    f0s = f0.copy()
    f0s[~voiced] = np.nan
    while i < len(f0s):
        if voiced[i]:
            j = i
            while j < len(f0s) and voiced[j]:
                j += 1
            if best is None or (j - i) > (best[1] - best[0]):
                best = (i, j)
            i = j
        else:
            i += 1
    if best is None or best[1] - best[0] < 60:
        return {"vibrato_rate_hz": None, "vibrato_depth_cents": None}
    seg = f0s[best[0]:best[1]]
    seg = seg - np.nanmean(seg)
    ok = ~np.isnan(seg)
    seg = np.where(ok, seg, 0.0)
    hop_s = 512 / SR
    F = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    frq = np.fft.rfftfreq(len(seg), 1.0 / hop_s)
    m = (frq >= 3.5) & (frq <= 9.0)
    if not m.any() or F[~m].max() < 1e-9:
        return {"vibrato_rate_hz": None, "vibrato_depth_cents": None}
    kk = np.argmax(np.where(m, F, 0.0))
    rate = frq[kk]
    depth_cents = 1200 * np.log2(1 + float(np.nanstd(
        f0s[best[0]:best[1]]) / float(np.nanmean(f0s[best[0]:best[1]]))))
    return {"vibrato_rate_hz": round(float(rate), 2),
            "vibrato_depth_cents": round(float(depth_cents), 0)}


def ltas(y: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Power LTAS in dB on the 1/3-octave band grid 100-8000 Hz."""
    w = np.hanning(N_FFT)
    n = (len(y) - N_FFT) // HOP + 1
    idx = np.arange(N_FFT)[None, :] + (np.arange(n) * HOP)[:, None]
    S = np.abs(np.fft.rfft(y[idx] * w, axis=1))
    p = (S ** 2).mean(axis=0)
    ltu = 10 * np.log10(p + 1e-16)
    fr = np.fft.rfftfreq(N_FFT, 1.0 / sr)
    bands = []
    f = 100.0
    while f < 8000:
        lo, hi = f * 2 ** (-1 / 6), f * 2 ** (1 / 6)
        m = (fr >= lo) & (fr < hi)
        bands.append(ltu[m].mean() if m.any() else -120.0)
        f *= 2 ** (1 / 3)
    return np.array(bands), f * 2 ** (-1 / 3)


def comb_prominence(y: np.ndarray, sr: int, f0_med: float) -> float:
    """Harmonic peak-to-valley ratio (dB) of the voiced spectrum — the
    buzziness metric EQ cannot fix."""
    w = np.hanning(N_FFT)
    n = (len(y) - N_FFT) // HOP + 1
    idx = np.arange(N_FFT)[None, :] + (np.arange(n) * HOP)[:, None]
    S = np.abs(np.fft.rfft(y[idx] * w, axis=1))
    p = (S ** 2).mean(axis=0)
    lt = 10 * np.log10(p + 1e-16)
    fr = np.fft.rfftfreq(N_FFT, 1.0 / sr)
    peaks, valleys = [], []
    k = 1
    while k * f0_med < 6000:
        fp = k * f0_med
        fv = (k + 0.5) * f0_med
        mp = np.abs(fr - fp) < f0_med * 0.25
        mv = np.abs(fr - fv) < f0_med * 0.25
        if mp.any() and mv.any():
            peaks.append(lt[mp].max())
            valleys.append(lt[mv].min())
        k += 1
    if not peaks:
        return float("nan")
    return float(np.mean(np.array(peaks) - np.array(valleys)))


def h1_h2(y: np.ndarray, sr: int, f0: np.ndarray, voiced: np.ndarray) -> float:
    """H1-H2 (dB) — THE pressed/breathy axis in the voice-quality
    literature (Klatt & Klatt 1990; Hanson 1995/1997; Keating & Garellek
    2015): breathy ≈ +9 dB, modal ≈ 0, pressed/creaky strongly negative.
    Median over voiced frames of amplitude(f0) - amplitude(2·f0)."""
    NF = 4096
    vals = []
    fr_all = frames_of(y, NF, 1024)
    hop_f = 1024
    # f0 track is on 512-hop; align by index ratio
    ratio = 512 // (hop_f // 2)  # f0 index per frame index
    for i, fr in enumerate(fr_all):
        j = min(int(i * (512 / hop_f) * 2), len(f0) - 1)
        if not (voiced[j] and 150 < f0[j] < 500):
            continue
        S = np.abs(np.fft.rfft(fr * np.hanning(NF)))
        frq = np.fft.rfftfreq(NF, 1.0 / sr)
        h1 = S[np.abs(frq - f0[j]) < 0.04 * f0[j]].max()
        h2 = S[np.abs(frq - 2 * f0[j]) < 0.04 * f0[j]].max()
        if h1 > 1e-9 and h2 > 1e-9:
            vals.append(20 * np.log10(h1 / h2))
    return round(float(np.median(vals)), 2) if len(vals) > 10 else None


def cpps(y: np.ndarray, sr: int, voiced: np.ndarray) -> float:
    """Smoothed CPP (dB), Hillenbrand-style: per 40 ms frame, REAL
    cepstrum = |IFFT(log spectrum)|; cepstral peak in quefrency 2-12.5 ms
    (F0 80-500 Hz) minus the linear regression of the cepstrum over the
    1-20 ms span. Lower = more strained/dysphonic (Murton et al. 2020:
    running speech >= ~4 dB normal; analysis-parameter dependent — use
    oracle-RELATIVELY)."""
    NF = 2048
    vals = []
    fr_all = frames_of(y, NF, 512)
    q = np.arange(NF) / sr                        # quefrency (s)
    reg_span = (q >= 1.0 / 1000) & (q <= 1.0 / 50)
    pk_span = (q >= 1.0 / 500) & (q <= 1.0 / 80)
    for i, fr in enumerate(fr_all):
        if not voiced[min(i, len(voiced) - 1)]:
            continue
        spec = np.abs(np.fft.rfft(fr * np.hanning(NF))) + 1e-12
        c = np.abs(np.fft.irfft(np.log(spec)))
        if reg_span.sum() < 10 or not pk_span.any():
            continue
        A_all = np.vstack([q, np.ones(NF)]).T
        coef, *_ = np.linalg.lstsq(A_all[reg_span], c[reg_span],
                                   rcond=None)
        prom = float((c - A_all @ coef)[pk_span].max())
        vals.append(prom)
    return round(float(np.mean(vals)), 2) if len(vals) > 10 else None


def spectral_tilt(y: np.ndarray, sr: int) -> float:
    """Spectral tilt (dB/octave), linear fit of the 1/3-octave LTAS over
    500-4000 Hz. Pressed = flatter (stronger upper partials), breathy =
    steeper negative."""
    bands, _ = ltas(y, sr)
    f = 100.0 * 2 ** (np.arange(len(bands)) / 3.0)
    m = (f >= 500) & (f <= 4000)
    if m.sum() < 4:
        return float("nan")
    x = np.log2(f[m])
    return round(float(np.polyfit(x, bands[m], 1)[0]), 2)


def voice_metrics(y: np.ndarray, sr: int) -> dict:
    f0, harm, voiced = f0_track(y, sr)
    v = voiced & (f0 > 150) & (f0 < 500)
    m = {"voiced_frac": round(float(voiced.mean()), 3)}
    m.update(jitter_shimmer(f0, harm, voiced, y))
    m.update(vibrato(f0, voiced))
    m["hnr_proxy_db"] = round(float(
        10 * np.log10(np.maximum(harm[v], 1e-3) /
                      np.maximum(1 - harm[v], 1e-3)).mean()), 1) if v.sum() else None
    m["f0_median_hz"] = round(float(np.median(f0[v])), 1) if v.sum() else None
    m["comb_prominence_db"] = round(
        comb_prominence(y, sr, float(np.median(f0[v]))), 1) if v.sum() else None
    m["h1_h2_db"] = h1_h2(y, sr, f0, voiced)
    m["cpps_db"] = cpps(y, sr, voiced)
    m["tilt_db_per_oct"] = spectral_tilt(y, sr)
    bands, _ = ltas(y, sr)
    m["ltas_bands_db"] = [round(float(x), 1) for x in bands]
    fr8 = np.fft.rfftfreq(len(y), 1.0 / sr)
    S8 = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    m8 = fr8 <= 8000
    m["centroid_0_8k_hz"] = round(float((fr8[m8] * S8[m8]).sum()
                                        / (S8[m8].sum() + 1e-12)), 0)
    m["rms_dbfs"] = round(float(20 * np.log10(np.sqrt(np.mean(y ** 2))
                                              + 1e-12)), 2)
    return m


def distance(mr: dict, mm: dict) -> dict:
    """Oracle-relative distances (render vs real)."""
    a, b = np.array(mr["ltas_bands_db"]), np.array(mm["ltas_bands_db"])
    d = {}
    d["ltas_l1_db"] = round(float(np.abs(a - b).mean()), 2)
    for k in ("hnr_proxy_db", "jitter_pct", "shimmer_pct",
              "comb_prominence_db", "centroid_0_8k_hz"):
        if mr.get(k) is not None and mm.get(k) is not None:
            d[f"delta_{k}"] = round(float(mm[k] - mr[k]), 2)
    return d


def main() -> int:
    render = Path(sys.argv[1] if len(sys.argv) > 1
                  else "yueding_012_render/render_female_off.wav")
    real_p = Path(sys.argv[2] if len(sys.argv) > 2
                  else "yueding_012_render/real.wav")
    out_p = Path(sys.argv[3] if len(sys.argv) > 3
                 else "yueding_012_render/voice_distance_out.json")
    real = load_wav_any(real_p)
    rend = load_wav_any(render)
    mr = voice_metrics(real, SR)
    mm = voice_metrics(rend, SR)
    out = {"real": mr, "render": mm,
           "render_file": str(render), "distance": distance(mr, mm)}
    Path(out_p).write_text(json.dumps(out, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    print(json.dumps(out["distance"], ensure_ascii=False, indent=1))
    for side in ("real", "render"):
        m = out[side]
        print(side, {k: v for k, v in m.items() if k != "ltas_bands_db"})
    print("out ->", out_p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
