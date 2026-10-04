# -*- coding: utf-8 -*-
"""EP-03 BW/Q / F4 measurement — DIAGNOSTIC first (checklist Phase 3).

Measures formant position + LPC-root bandwidth/Q + envelope -3dB width
(dual estimator) + F4 detectability. Does NOT rewrite formants_meas / PCF-1.

Hard rule: BW/Q/F4 are diagnostic until reliability bars pass; then a
separate decision may promote them to GeometryInversion constraints (A3
remains a challenger).
"""
from __future__ import annotations

import json
import wave
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

SR = 16000
LPC_ORDER = 18
PREEMPH = 0.97
FRAME_S, HOP_S = 0.024, 0.008
MIN_FRAME_S = 0.020
F_MIN, F_MAX = 180.0, 3600.0
BW_MIN, BW_MAX = 30.0, 500.0
VOWEL_NUCLEI = {
    "a": {"a"},
    "i": {"i"},
    "u": {"u"},
    "e": {"e"},
    "o": {"o"},
}


@dataclass(frozen=True)
class FrameBWQ:
    formants: Tuple[float, ...]
    bws: Tuple[float, ...]
    qs: Tuple[float, ...]
    f4: Optional[float]
    bw4: Optional[float]


@dataclass(frozen=True)
class WindowBWQ:
    sample_id: str
    window_id: str
    phoneme_id: str
    t0: float
    t1: float
    f1: float
    f2: float
    f3: float
    bw1: float
    bw2: float
    bw3: float
    q1: float
    q2: float
    q3: float
    f4: Optional[float]
    bw4: Optional[float]
    env_bw1: Optional[float]
    env_bw2: Optional[float]
    env_bw3: Optional[float]
    n_frames: int
    f4_rate: float

    def to_dict(self) -> dict:
        return asdict(self)


def _resample_to_16k(x: np.ndarray, sr: int) -> np.ndarray:
    if sr == SR:
        return x
    # linear resample (diagnostic only; not the identity authority path)
    n_out = int(round(x.size * SR / sr))
    t_in = np.linspace(0.0, 1.0, num=x.size, endpoint=False)
    t_out = np.linspace(0.0, 1.0, num=n_out, endpoint=False)
    return np.interp(t_out, t_in, x)


def load_wav_16k(path: str) -> np.ndarray:
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    x = raw.astype(np.float64) / 32768.0
    return _resample_to_16k(x, int(sr))


def _levinson(r: np.ndarray, order: int) -> Optional[np.ndarray]:
    """Levinson-Durbin → LPC a[0..order] with a[0]=1."""
    if r[0] <= 0:
        return None
    a = np.zeros(order + 1)
    a[0] = 1.0
    e = float(r[0])
    for i in range(1, order + 1):
        acc = float(r[i] + np.dot(a[1:i], r[i - 1:0:-1])) if i > 1 else float(r[1])
        k = -acc / e
        a_new = a.copy()
        a_new[1:i] = a[1:i] + k * a[i - 1:0:-1]
        a_new[i] = k
        a = a_new
        e *= (1.0 - k * k)
        if e <= 0:
            break
    return a


def lpc_a(fr: np.ndarray, order: int = LPC_ORDER, pre: float = PREEMPH):
    y = np.append(fr[0], fr[1:] - pre * fr[:-1])
    y = (y - y.mean()) * np.hanning(y.size)
    r = np.correlate(y, y, mode="full")[y.size - 1:]
    if r[0] <= 0:
        return None
    r = r / r[0]
    return _levinson(r[:order + 1], order)


def _lpc_env_mag(a: np.ndarray, freqs: np.ndarray, sr: int = SR) -> np.ndarray:
    """|H(f)| of LPC inverse filter without scipy.freqz."""
    f = np.asarray(freqs, dtype=np.float64)
    z = np.exp(-2j * np.pi * f / sr)
    # A(z) = sum a_k z^{-k}
    Az = np.zeros_like(z, dtype=np.complex128)
    for k, ak in enumerate(a):
        Az += ak * (z ** k)
    return 1.0 / (np.abs(Az) + 1e-12)


def frame_bwq(fr: np.ndarray, sr: int = SR) -> Optional[FrameBWQ]:
    """LPC-root formants + bandwidths + Q; F4 if present."""
    a = lpc_a(fr)
    if a is None:
        return None
    rr = np.roots(a)
    rr = rr[np.imag(rr) > 0]
    cand = []
    for z in rr:
        fq = float(np.angle(z) * sr / (2 * np.pi))
        bw = float(-np.log(np.abs(z) + 1e-12) * sr / np.pi)
        if F_MIN <= fq <= F_MAX and BW_MIN <= bw <= BW_MAX:
            cand.append((fq, bw))
    if len(cand) < 3:
        return None
    cand.sort(key=lambda t: t[0])
    fs = [c[0] for c in cand]
    bws = [c[1] for c in cand]
    qs = [f / max(b, 1e-9) for f, b in zip(fs, bws)]
    f4 = fs[3] if len(fs) >= 4 else None
    bw4 = bws[3] if len(bws) >= 4 else None
    return FrameBWQ(
        formants=tuple(fs[:4]),
        bws=tuple(bws[:4]),
        qs=tuple(qs[:4]),
        f4=f4,
        bw4=bw4,
    )


def envelope_bw_3db(fr: np.ndarray, freqs: Sequence[float],
                    peak_f: float) -> Optional[float]:
    """Independent estimator: LPC envelope width at -3 dB around peak_f."""
    a = lpc_a(fr)
    if a is None:
        return None
    f = np.asarray(freqs, dtype=np.float64)
    env = _lpc_env_mag(a, f)
    i0 = int(np.argmin(np.abs(f - peak_f)))
    if i0 <= 0 or i0 >= env.size - 1:
        return None
    peak = env[i0]
    if peak <= 0:
        return None
    thr = peak * (10 ** (-3 / 20))
    li = i0
    while li > 0 and env[li] > thr:
        li -= 1
    ri = i0
    while ri < env.size - 1 and env[ri] > thr:
        ri += 1
    if ri <= li:
        return None
    return float(f[ri] - f[li])


def measure_window(x: np.ndarray, t0: float, t1: float, phoneme_id: str,
                   sample_id: str, window_id: str) -> Optional[WindowBWQ]:
    n0, n1 = int(t0 * SR), int(t1 * SR)
    seg = x[n0:n1]
    fl = int(FRAME_S * SR)
    minfl = int(MIN_FRAME_S * SR)
    hp = int(HOP_S * SR)
    frames: List[FrameBWQ] = []
    for s in range(0, max(seg.size - minfl, 1), hp):
        fr = seg[s:min(s + fl, seg.size)]
        if fr.size < minfl or np.sqrt(np.mean(fr ** 2)) < 1e-4:
            continue
        fb = frame_bwq(fr)
        if fb is not None:
            frames.append(fb)
    if len(frames) < 3:
        return None

    def med_at(k: int) -> float:
        return float(np.median([f.formants[k] for f in frames if len(f.formants) > k]))

    def med_bw(k: int) -> float:
        vals = [f.bws[k] for f in frames if len(f.bws) > k]
        return float(np.median(vals)) if vals else float("nan")

    f1, f2, f3 = med_at(0), med_at(1), med_at(2)
    bw1, bw2, bw3 = med_bw(0), med_bw(1), med_bw(2)
    q1 = f1 / bw1 if bw1 > 0 else float("nan")
    q2 = f2 / bw2 if bw2 > 0 else float("nan")
    q3 = f3 / bw3 if bw3 > 0 else float("nan")
    f4s = [f.f4 for f in frames if f.f4 is not None]
    f4 = float(np.median(f4s)) if f4s else None
    bw4s = [f.bw4 for f in frames if f.bw4 is not None]
    bw4 = float(np.median(bw4s)) if bw4s else None
    f4_rate = len(f4s) / max(len(frames), 1)

    # dual-estimator envelope BW on the median formant picks
    freqs = np.arange(200.0, 3200.0, 20.0)
    mid = seg[seg.size // 4: max(seg.size // 4 + fl, seg.size // 4 + 1)]
    if mid.size < minfl:
        mid = seg
    env_bw = []
    for pf in (f1, f2, f3):
        bw = envelope_bw_3db(mid, freqs, pf)
        env_bw.append(bw)
    return WindowBWQ(
        sample_id=sample_id,
        window_id=window_id,
        phoneme_id=phoneme_id,
        t0=float(t0), t1=float(t1),
        f1=f1, f2=f2, f3=f3,
        bw1=bw1, bw2=bw2, bw3=bw3,
        q1=q1, q2=q2, q3=q3,
        f4=f4, bw4=bw4,
        env_bw1=env_bw[0], env_bw2=env_bw[1], env_bw3=env_bw[2],
        n_frames=len(frames),
        f4_rate=float(f4_rate),
    )


# ann-driven window planning (subset of data03, no heavy deps)
VOWEL_SET = {"a", "i", "u", "e", "o"}


def plan_vowel_windows(ann: dict) -> List[Dict[str, Any]]:
    out = []
    phn = ann.get("phn") or []
    ts = ann.get("phn_start_time") or []
    te = ann.get("phn_end_time") or []
    for p, t0, t1 in zip(phn, ts, te):
        if p not in VOWEL_SET:
            continue
        dur = float(t1) - float(t0)
        if dur < 0.08:
            continue
        # mid-nucleus window (25%–75%)
        w0 = t0 + 0.25 * dur
        w1 = t0 + 0.75 * dur
        out.append({"phoneme_id": p, "t0": w0, "t1": w1})
    return out


def median_iqr(xs: Sequence[float]) -> Dict[str, float]:
    a = np.asarray([x for x in xs if x is not None and np.isfinite(x)], dtype=np.float64)
    if a.size == 0:
        return {"n": 0, "median": float("nan"), "iqr": float("nan"), "mean": float("nan")}
    return {
        "n": int(a.size),
        "median": float(np.median(a)),
        "iqr": float(np.percentile(a, 75) - np.percentile(a, 25)),
        "mean": float(np.mean(a)),
    }
