# -*- coding: utf-8 -*-
"""rq_track_a_contrast: raise /i/-/u/ close-pair contrast @ F0=120 via
KLRenderer realization knobs ONLY (identity FROZEN).

Runtime object model (mandatory):
  Component → ExecutionContext → PhonemeTrajectory → KLRenderer → AudioBuffer

Facts from rq_track_a_f1_120_out.json (do not re-litigate):
  * soft-F1@120 collapse = instrument harmonic-lock
  * harm-env F1 @120: a716 / i596 / u596 (P1.3 PASS; i-u F1 gap 0 Hz)
  * GT i-u F1 gap is only 28 Hz << F0=120 harmonic spacing → F1 cannot
    resolve the close pair at 120; identity contrast MUST live in F2 / tilt.
  * GD/transfer already compresses i-u F1 (FD gap ~8 Hz).

Objective (preregistered bars):
  B1  R1 F1(a) > F1(i,u) and R2 |F1-geo| ≤ 200 Hz on harm-env  (P1.3 unchanged)
  B2  i-u F2 gap (harm-env or soft-F2) ≥ 120 Hz                (was ~0–120)
  B3  a-i and a-u F2 gaps not collapsed (≥ 80 Hz)
  Score = B1*1000 + min(iu_F2_gap, 400) + 0.25 * (ai_F2 + au_F2)

Sweep space = implementation only:
  loss_alpha, r_lip, a_glottis, LF {tension, omega, attack, airflow}

Writes rq_track_a_contrast_out.json

Run:  python -X utf8 rq_track_a_contrast.py
"""
from __future__ import annotations
from pathlib import Path

import itertools
import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dss_runtime import RuntimeContext, RuntimeState
from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import ExecutionContext, ExecutablePhoneme
from kl_renderer import KLRenderer, DEFAULT_PARAMS

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "rq_track_a_contrast_out.json")
PILOT = ["a", "i", "u"]
F0 = 120.0
DUR_MS = 400.0
TARGET_SR = 44100
F1_BASIN_TOL = 200.0
IU_F2_BAR = 120.0
AI_F2_BAR = 80.0


# ---------------------------------------------------------------------------
# instruments (low-F0 safe)
# ---------------------------------------------------------------------------

def spectrum(y, sr):
    y = y[int(0.2 * y.size):]
    nfft = 65536
    win = np.hanning(max(y.size, 8))
    spec = np.abs(np.fft.rfft(y * win, n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    return freqs, spec


def soft_centroid(freqs, spec, lo, hi, tau=0.15):
    m = (freqs >= lo) & (freqs <= hi)
    if not m.any():
        return float("nan")
    p = spec[m] ** 2
    w = np.exp(np.log(p + 1e-18) / max(tau, 1e-3))
    return float((freqs[m] * w).sum() / max(w.sum(), 1e-18))


def harm_env_peaks(y, sr, f0, f_lo=200.0, f_hi=3500.0, n_peaks=3):
    """Harmonic-amplitude envelope → ordered peaks (F1..Fn)."""
    if f0 <= 0:
        return [float("nan")] * n_peaks, []
    seg = y[int(0.2 * y.size):]
    if seg.size < 512:
        return [float("nan")] * n_peaks, []
    win = np.hanning(seg.size)
    nfft = 1 << int(math.ceil(math.log2(max(seg.size, 8192))))
    spec = np.abs(np.fft.rfft(seg * win, n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    hs = []
    n = 1
    while n * f0 <= f_hi + f0:
        fr = n * f0
        if f_lo * 0.4 <= fr <= f_hi + 300:
            idx = int(round(fr / (freqs[1] - freqs[0])))
            idx = int(np.clip(idx, 1, len(spec) - 2))
            j = idx + int(np.argmax(spec[idx - 1:idx + 2])) - 1
            hs.append((float(freqs[j]), float(20 * np.log10(spec[j] + 1e-12))))
        n += 1
    if len(hs) < 6:
        return [float("nan")] * n_peaks, hs
    hf = np.array([p[0] for p in hs])
    hd = np.array([p[1] for p in hs])
    grid = np.arange(f_lo, f_hi, 2.0)
    env = np.interp(grid, hf, hd)
    k = 5
    pad = np.pad(env, (k // 2, k // 2), mode="edge")
    env = np.convolve(pad, np.ones(k) / k, mode="valid")
    env = env - env.max()
    peaks = []
    for i in range(1, len(grid) - 1):
        if env[i] >= env[i - 1] and env[i] >= env[i + 1] and env[i] >= -22.0:
            peaks.append((float(grid[i]), float(env[i])))
    merged = []
    for fr, lv in peaks:
        if merged and fr - merged[-1][0] < 80.0:
            if lv > merged[-1][1]:
                merged[-1] = (fr, lv)
        else:
            merged.append((fr, lv))
    merged.sort(key=lambda p: p[0])
    out = [fr for fr, _ in merged[:n_peaks]]
    while len(out) < n_peaks:
        out.append(float("nan"))
    return out, hs


def measure(y, sr, f0):
    freqs, spec = spectrum(y, sr)
    harm, hs = harm_env_peaks(y, sr, f0)
    s1 = soft_centroid(freqs, spec, 250, 800)
    s2 = soft_centroid(freqs, spec, 900, 2200)
    # band energies (identity-relevant tilt)
    def band(lo, hi):
        m = (freqs >= lo) & (freqs <= hi)
        return float(np.sqrt((spec[m] ** 2).mean() + 1e-18))
    return {
        "harm_F1": harm[0], "harm_F2": harm[1], "harm_F3": harm[2],
        "soft_F1": s1, "soft_F2": s2,
        "band_250_800": band(250, 800),
        "band_800_1500": band(800, 1500),
        "band_1500_2500": band(1500, 2500),
        "n_harmonics": len(hs),
    }


# ---------------------------------------------------------------------------
# Runtime-path render
# ---------------------------------------------------------------------------

def load_exe():
    pkg = json.load(open(PCF1, encoding="utf-8"))
    exe = {}
    for v in PILOT:
        comp = component_from_pcf1(pkg["components"][v],
                                   identity_contract=P13IdentityContract())
        exe[v] = ExecutablePhoneme(comp)
    return exe


def render_vowel(exe_v, params, lf_controls):
    traj = exe_v.execute(ExecutionContext(f0=F0, duration_ms=DUR_MS))
    rctx = RuntimeContext(sample_rate=TARGET_SR, renderer_id="kl44", f0_regime="120")
    rstate = RuntimeState()
    r = KLRenderer(params=params, lf_controls=lf_controls)
    r.prepare(rctx, rstate)
    buf = r.render(traj, rctx, rstate)
    r.finalize()
    y = np.asarray(buf.data, dtype=np.float64)
    if y.size and np.abs(y).max() > 1e-9:
        y = y / np.abs(y).max() * 0.8
    return y


def score_cell(meas, gt):
    f1 = {v: meas[v]["harm_F1"] for v in PILOT}
    # F2 prefer harm, else soft
    def f2_of(v):
        h = meas[v]["harm_F2"]
        if math.isfinite(h) and 700.0 <= h <= 2800.0:
            return h
        return meas[v]["soft_F2"]

    f2 = {v: f2_of(v) for v in PILOT}
    r1 = all(math.isfinite(f1[v]) for v in PILOT) and f1["a"] > f1["i"] and f1["a"] > f1["u"]
    basin = {v: abs(f1[v] - float(gt[v][0])) <= F1_BASIN_TOL for v in PILOT}
    b1 = bool(r1 and all(basin.values()))

    iu_f2 = abs(f2["i"] - f2["u"]) if all(math.isfinite(f2[v]) for v in ("i", "u")) else 0.0
    ai_f2 = abs(f2["a"] - f2["i"]) if all(math.isfinite(f2[v]) for v in ("a", "i")) else 0.0
    au_f2 = abs(f2["a"] - f2["u"]) if all(math.isfinite(f2[v]) for v in ("a", "u")) else 0.0
    iu_f1 = abs(f1["i"] - f1["u"]) if all(math.isfinite(f1[v]) for v in ("i", "u")) else 0.0

    b2 = iu_f2 >= IU_F2_BAR
    b3 = (ai_f2 >= AI_F2_BAR) and (au_f2 >= AI_F2_BAR)
    score = (1000.0 if b1 else 0.0) + min(iu_f2, 400.0) + 0.25 * (ai_f2 + au_f2)
    return {
        "B1_P1.3": b1, "B2_iu_F2": b2, "B3_pair_F2": b3,
        "F1": {v: (round(f1[v], 1) if math.isfinite(f1[v]) else None) for v in PILOT},
        "F2": {v: (round(f2[v], 1) if math.isfinite(f2[v]) else None) for v in PILOT},
        "iu_F1_gap": round(iu_f1, 1),
        "iu_F2_gap": round(iu_f2, 1),
        "ai_F2_gap": round(ai_f2, 1),
        "au_F2_gap": round(au_f2, 1),
        "score": round(score, 2),
    }


def main() -> int:
    lib = np.load(GEO_LIB, allow_pickle=True)
    gt = {v: np.asarray(lib["formants_meas"].item()[v], dtype=np.float64) for v in PILOT}
    exe = load_exe()

    # Focused grid (~12 cells × 3 vowels ≈ 2 min CPU). loss_alpha is the
    # primary formant-Q lever; r_lip / LF tilt are secondary.
    loss_alphas = [0.05, 0.10, 0.15, 0.25]
    r_lips = [-0.99, -0.95]
    a_glottis = [8e-6]
    lf_grid = [
        {"tension": 0.5, "airflow": 0.4, "omega": 0.5, "larynx_r": 0.5, "attack": 0.3},
        {"tension": 0.7, "airflow": 0.35, "omega": 0.65, "larynx_r": 0.5, "attack": 0.25},
    ]

    rows = []
    best = None
    for la, rl, ag, lf in itertools.product(loss_alphas, r_lips, a_glottis, lf_grid):
        params = {"loss_alpha": la, "r_lip": rl, "a_glottis": ag}
        meas = {}
        try:
            for v in PILOT:
                y = render_vowel(exe[v], params, lf)
                meas[v] = measure(y, TARGET_SR, F0)
            sc = score_cell(meas, gt)
        except Exception as e:  # noqa: BLE001 — record and continue
            rows.append({"params": params, "lf": lf, "error": str(e)})
            continue
        row = {"params": params, "lf": lf, "meas": meas, "score": sc}
        rows.append(row)
        if best is None or sc["score"] > best["score"]["score"]:
            best = row

    # Baseline for comparison (current calibrated)
    base_params = dict(DEFAULT_PARAMS)
    base_lf = {"tension": 0.5, "airflow": 0.4, "omega": 0.5, "larynx_r": 0.5, "attack": 0.3}
    base_meas = {v: measure(render_vowel(exe[v], base_params, base_lf), TARGET_SR, F0)
                 for v in PILOT}
    base_sc = score_cell(base_meas, gt)

    n_ok = sum(1 for r in rows if "score" in r)
    n_b1 = sum(1 for r in rows if r.get("score", {}).get("B1_P1.3"))
    n_b2 = sum(1 for r in rows if r.get("score", {}).get("B2_iu_F2"))

    payload = {
        "gate": "Track-A residual /i/-/u/ contrast @120 (KLRenderer knobs only)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "identity_frozen": True,
        "no_training": True,
        "runtime_object_model": (
            "Component→ExecutionContext→PhonemeTrajectory→KLRenderer→AudioBuffer"
        ),
        "objective": {
            "B1_P1.3": "R1 F1(a)max + R2 basin 200 on harm-env",
            "B2_iu_F2": f"i-u F2 gap ≥ {IU_F2_BAR} Hz",
            "B3_pair_F2": f"a-i and a-u F2 gaps ≥ {AI_F2_BAR} Hz",
            "note": (
                "GT i-u F1 gap is 28 Hz << F0=120 spacing; F1 cannot resolve "
                "the close pair — contrast target is F2/tilt (B2/B3)."
            ),
        },
        "baseline": {"params": base_params, "lf": base_lf, "score": base_sc},
        "best": None if best is None else {
            "params": best["params"], "lf": best["lf"], "score": best["score"],
        },
        "summary": {
            "n_cells_ok": n_ok, "n_B1_pass": n_b1, "n_B2_pass": n_b2,
            "baseline_iu_F2_gap": base_sc["iu_F2_gap"],
            "best_iu_F2_gap": None if best is None else best["score"]["iu_F2_gap"],
            "improved": bool(best and best["score"]["score"] > base_sc["score"]),
        },
        "bars": {
            "F1_BASIN_TOL_HZ": F1_BASIN_TOL,
            "IU_F2_BAR_HZ": IU_F2_BAR,
            "AI_F2_BAR_HZ": AI_F2_BAR,
        },
        "n_rows": len(rows),
        # keep evidence small: only baseline + best + top-5 by score
        "top": sorted(
            (r for r in rows if "score" in r),
            key=lambda r: -r["score"]["score"],
        )[:5],
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("baseline", base_sc)
    if best:
        print("best", best["params"], best["lf"])
        print("best_score", best["score"])
    print("summary", payload["summary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
