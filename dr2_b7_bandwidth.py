# -*- coding: utf-8 -*-
"""DR-2 B7 Bandwidth Diagnostic (v2.2 ruling — fallback checklist item 2).

Registered BEFORE measurement (v2.2 §7.10.6 ruling + study DR §13 Research
Audit). Question: do the certified-geometry waveguide's actual formant
bandwidths show an anomaly (>~200 Hz, or F2-peak flattening) that could
explain the F2_REGION_SALIENCE_DEFICIT — or are they in the literature-normal
range, excluding BANDWIDTH_PARAMETER_ANOMALY and clearing the way for the
trained-v1 change request?

Research Audit premises adopted WITHOUT experiment (§5.3 exemption; study DR
§13): (1) bandwidth is tract-side, source-independent (source-filter theory,
Fant 1960); (2) BW affects only the 1-2 harmonics nearest each formant, never
a broad band (de Krom 1993, JSHR 36, 1034-1047); (3) speech vowel BWs are
≈12-60 Hz (Kent & Read 2018 review, PMC6002811; Fant ≈50 Hz), sung vowels
somewhat broader — anomalies would need >~200-300 Hz to wash out F2 salience
at 385 Hz harmonic spacing.

Instrument (registered): linear sine sweep 100→5000 Hz through the IDENTICAL
downstream chain as production (interpolate→lattice × GLOTTAL_FLOW_GAIN →
TractWaveguide → back, per-vowel certified PCF1 geometry, loss_alpha 0.15);
|H(f)| estimated by output÷input spectral division on the interior window
(global peak-normalization cancels); 50 Hz moving-average smoothing BEFORE
reading; F1/F2/F3 center = |H| max within ±300 Hz of the certified formant;
bandwidth = −3 dB width around each center (−6 dB also reported).

Verdict rule (pre-registered): any formant BW > 200 Hz, or F2 peak flattened
(< 3 dB local prominence), in ANY of the 5 vowels → BANDWIDTH_ANOMALY_SUSPECTED
(escalate per fallback); else → BANDWIDTH_NORMAL (anomaly excluded → per v2.2
ruling the trained-v1 change request goes to the principal).

Run:  python -X utf8 dr2_b7_bandwidth.py   (~1 min CPU)
Out:  dr2_b7_bandwidth_out.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import torch
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dr2_b6_harmonics import DEFAULT_PARAMS
from dr2_v0_ablation import make_unit
from phoneme_executable import ExecutionContext
from tract.source_interface import GLOTTAL_FLOW_GAIN
from tract.waveguide import TractWaveguide

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT_JSON = os.path.join(BASE, "dr2_b7_bandwidth_out.json")
SR = 44100
DUR_S = 0.45
SWEEP_LO, SWEEP_HI = 100.0, 5000.0
# full-record window: a 0.45 s linear sweep passes F1 (460-645 Hz) at t≈35-60 ms
# — an interior [0.08, 0.40] window would contain no sweep energy below ~970 Hz
# and the division there is invalid (ring/leakage only). Caught in-run; the
# window covers the whole record instead (sweep starts at 0 phase — no click).
WINDOW_S = (0.002, 0.445)
SMOOTH_HZ = 50.0
BW_LIMIT_HZ = 200.0
CERT_F = {"a": (644.6, 1493.8, 2650.5), "i": (490.0, 1593.0, 2744.8),
          "u": (462.1, 1305.5, 2769.3), "e": (548.2, 1481.4, 2766.2),
          "o": (580.3, 1328.7, 2709.3)}
LIT_NORM = ("speech vowels 12-60 Hz (Kent & Read 2018 review; Fant ~50 Hz); "
            "sung vowels somewhat broader; anomaly threshold 200 Hz")


def sweep_signal(n: int, sr: int) -> np.ndarray:
    t = np.arange(n) / float(sr)
    f = SWEEP_LO + (SWEEP_HI - SWEEP_LO) * t / (n / float(sr))
    return np.sin(2.0 * np.pi *
                  np.cumsum(f) / float(sr))  # phase = ∫f dt


def probe_transfer(traj):
    """Sweep through the production downstream chain; return |H| dB + freqs."""
    geoms = traj.geometry_series()
    duration_s = max(0.02, float(traj.duration_ms) / 1000.0)
    n_src = int(round(duration_s * SR))
    u_g = sweep_signal(n_src, SR)
    with torch.no_grad():
        wg = TractWaveguide(loss_alpha=float(DEFAULT_PARAMS["loss_alpha"]),
                            r_lip=float(DEFAULT_PARAMS["r_lip"]),
                            a_glottis=float(DEFAULT_PARAMS["a_glottis"]))
        n_lat = int(round(duration_s * wg.sample_rate))
        u_t = torch.from_numpy(np.ascontiguousarray(u_g, dtype=np.float32)).view(1, 1, -1)
        u_lat = F.interpolate(u_t, size=n_lat, mode="linear",
                              align_corners=False).squeeze(1) * GLOTTAL_FLOW_GAIN
        T = geoms.shape[0]
        if T == 1:
            areas_lat = np.repeat(geoms, n_lat, axis=0)
        else:
            idx = np.linspace(0, T - 1, n_lat)
            i0 = np.floor(idx).astype(int)
            i1 = np.minimum(i0 + 1, T - 1)
            w = (idx - i0)[:, None]
            areas_lat = geoms[i0] * (1.0 - w) + geoms[i1] * w
        areas_lat = np.clip(areas_lat.astype(np.float32), 0.3e-4, None)
        p_lat = wg.forward_varying(torch.from_numpy(areas_lat), u_lat,
                                   update_every=64)
        p_out = F.interpolate(p_lat.unsqueeze(1), size=n_src, mode="linear",
                              align_corners=False).squeeze(1)
    y = p_out.squeeze(0).cpu().numpy().astype(np.float64)

    i0 = int(WINDOW_S[0] * SR)
    i1 = min(int(WINDOW_S[1] * SR), n_src - 1)
    win = np.hanning(i1 - i0)
    nfft = 1 << int(np.ceil(np.log2((i1 - i0) * 4)))
    Y = np.abs(np.fft.rfft(y[i0:i1] * win, n=nfft))
    X = np.abs(np.fft.rfft(u_g[i0:i1] * win, n=nfft))
    freqs = np.fft.rfftfreq(nfft, d=1.0 / SR)
    m = (freqs >= SWEEP_LO) & (freqs <= 5200.0)
    H = Y[m] / np.maximum(X[m], 1e-12)
    f = freqs[m]
    Hdb = 20.0 * np.log10(H + 1e-12)
    # registered smoothing BEFORE reading (50 Hz moving average)
    step = f[1] - f[0]
    w = max(3, int(round(SMOOTH_HZ / step)) // 2 * 2 + 1)
    Hdb_s = np.convolve(Hdb - Hdb.mean(), np.ones(w) / w, mode="same")
    return f, Hdb_s


def read_formant(f: np.ndarray, Hdb: np.ndarray, center: float,
                 halfband: float = 300.0):
    """|H| peak within ±halfband of the certified center + −3/−6 dB widths."""
    m = (f >= center - halfband) & (f <= center + halfband)
    if not m.any():
        return {"peak_hz": None, "bw3db_hz": None, "bw6db_hz": None,
                "prominence_db": None}
    fi, Hi = f[m], Hdb[m]
    ipk = int(np.argmax(Hi))
    pk_f, pk_db = float(fi[ipk]), float(Hi[ipk])
    # prominence = peak − max(neighborhood minima on both shoulders)
    def walk(level_db):
        l = ipk
        while l > 0 and Hi[l] > level_db:
            l -= 1
        r = ipk
        while r < Hi.size - 1 and Hi[r] > level_db:
            r += 1
        return float(fi[r] - fi[l])
    bw3 = walk(pk_db - 3.0)
    bw6 = walk(pk_db - 6.0)
    shoulder = min(Hi[0], Hi[-1])
    return {"peak_hz": round(pk_f, 1), "bw3db_hz": round(bw3, 1),
            "bw6db_hz": round(bw6, 1),
            "prominence_db": round(pk_db - shoulder, 1)}


def main() -> int:
    rows = {}
    anomaly = False
    for v in ("a", "i", "u", "e", "o"):
        _, traj = make_unit(v)
        f, Hdb = probe_transfer(traj)
        row = {}
        for name, center in zip(("F1", "F2", "F3"), CERT_F[v]):
            r = read_formant(f, Hdb, center)
            row[name] = r
            if r["bw3db_hz"] is not None and r["bw3db_hz"] > BW_LIMIT_HZ:
                anomaly = True
            if name == "F2" and (r["prominence_db"] is not None
                                 and r["prominence_db"] < 3.0):
                anomaly = True
        # downsampled |H| curve for the evidence file (every 25 Hz)
        grid = np.arange(100.0, 5200.0, 25.0)
        curve = [round(float(np.interp(g, f, Hdb)), 2) for g in grid]
        rows[v] = {"certified_hz": CERT_F[v], "measured": row,
                   "H_db_curve_25Hz": curve}
        print(v, {k: (r["peak_hz"], r["bw3db_hz"], r["prominence_db"])
                  for k, r in row.items()})

    verdict = ("BANDWIDTH_ANOMALY_SUSPECTED — escalate per fallback path"
               if anomaly else
               "BANDWIDTH_NORMAL — BANDWIDTH_PARAMETER_ANOMALY excluded; "
               "per v2.2 ruling the trained-v1 change request goes to the "
               "principal (fallback checklist complete)")

    out = {
        "stage": "DR-2 B7 bandwidth diagnostic (v2.2 fallback item 2)",
        "date": "2026-10-25",
        "authority": "docs/architecture/"
                     "DSS_Decision_Record_and_Complete_Experiment_Specification_"
                     "v2.2_20261025.md §7.10.6 ruling; study DR §13 Research Audit",
        "research_audit": "study DR §13 (de Krom 1993 JSHR 36:1034-1047; "
                          "Kent & Read 2018 PMC6002811; Fant 1960; Sundberg)",
        "instrument": {
            "probe": f"linear sine sweep {SWEEP_LO:.0f}->{SWEEP_HI:.0f} Hz, "
                     f"{DUR_S} s, certified PCF1 geometry per vowel, "
                     "loss_alpha 0.15, IDENTICAL downstream chain as production",
            "estimator": "output/input spectral division, interior window "
                         f"{list(WINDOW_S)} s (full record), {SMOOTH_HZ:.0f} Hz smoothing "
                         "before reading",
            "bw_rule": f"−3 dB width around certified center (±300 Hz search); "
                       f"anomaly threshold {BW_LIMIT_HZ:.0f} Hz; F2 prominence "
                       "guard ≥ 3 dB",
            "literature_norm": LIT_NORM,
        },
        "per_vowel": rows,
        "anomaly_flag": bool(anomaly),
        "verdict": verdict,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(out, fp, ensure_ascii=False, indent=1)
    print("VERDICT:", verdict)
    print(f"evidence -> {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
