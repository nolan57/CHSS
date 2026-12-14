# -*- coding: utf-8 -*-
"""rq_hf_attrib: HF-R0..R3 attribution gate (renderer path only).

Stages (KLRenderer / TractWaveguide):
  HF-R0  source glottal flow u_lat (LF)
  HF-R1  waveguide internal transfer (source → lip pressure, pre-radiation scale)
  HF-R2  lip radiation  p_out = (1+r_lip)*f_lip   (NOTE: constant scale in this WG)
  HF-R3  final peak-normalized y

Per stage: 1–3 / 3–5 / 5–8 kHz energy, centroid, tilt, integrated HF.

Hard rule: diagnostic only — do not modify formants_meas / P0 / P1 / C3 bars.

Run:  python -X utf8 rq_hf_attrib.py
"""
from __future__ import annotations
from pathlib import Path

import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np
import torch
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dss_runtime import RuntimeContext, RuntimeState
from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import ExecutionContext, ExecutablePhoneme
from kl_renderer import KLRenderer, DEFAULT_PARAMS
from tract.source_interface import lf_flow, GLOTTAL_FLOW_GAIN
from tract.waveguide import TractWaveguide

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "rq_hf_attrib_out.json")
VOWELS = ["a", "i", "u"]
F0S = [120.0, 250.0, 385.0]
TARGET_SR = 44100
LF = {"tension": 0.5, "airflow": 0.4, "omega": 0.5, "larynx_r": 0.5, "attack": 0.3}
BANDS = {"1_3k": (1000, 3000), "3_5k": (3000, 5000), "5_8k": (5000, 8000)}


def psd_db(y, sr, n_fft=4096, hop=1024):
    y = np.asarray(y, dtype=np.float64)
    if y.size < n_fft:
        y = np.pad(y, (0, n_fft - y.size))
    win = np.hanning(n_fft)
    acc = None
    n = 0
    for i in range(0, y.size - n_fft + 1, hop):
        seg = y[i:i + n_fft] * win
        p = np.abs(np.fft.rfft(seg)) ** 2
        acc = p if acc is None else acc + p
        n += 1
    if acc is None:
        acc = np.abs(np.fft.rfft(y[:n_fft] * win)) ** 2
        n = 1
    psd = acc / n
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    return freqs, psd


def band_db(freqs, psd, lo, hi):
    m = (freqs >= lo) & (freqs < hi)
    return float(10.0 * np.log10(psd[m].mean() + 1e-20)) if np.any(m) else float("nan")


def centroid(freqs, psd, fmax=8000.0):
    m = freqs <= fmax
    f, p = freqs[m], psd[m]
    s = p.sum()
    return float((f * p).sum() / s) if s > 0 else float("nan")


def tilt_db_oct(freqs, psd, f_lo=500.0, f_hi=4000.0):
    m = (freqs >= f_lo) & (freqs <= f_hi)
    f, p = freqs[m], psd[m]
    if f.size < 8:
        return float("nan")
    db = 10.0 * np.log10(p + 1e-20)
    x = np.log2(f)
    xm, dm = x.mean(), db.mean()
    num = ((x - xm) * (db - dm)).sum()
    den = ((x - xm) ** 2).sum()
    return float(num / den) if den > 0 else float("nan")


def stage_metrics(y, sr):
    y = np.asarray(y, dtype=np.float64).reshape(-1)
    r = float(np.sqrt(np.mean(y ** 2)))
    if r > 1e-12:
        y = y / r  # loudness-normalize for shape comparison
    freqs, psd = psd_db(y, sr)
    out = {
        "centroid_hz": round(centroid(freqs, psd), 1),
        "tilt_db_oct": round(tilt_db_oct(freqs, psd), 2),
    }
    for bn, (lo, hi) in BANDS.items():
        out[f"band_{bn}_db"] = round(band_db(freqs, psd, lo, hi), 2)
    out["hf_3_8k_db"] = round(band_db(freqs, psd, 3000, 8000), 2)
    return out


def capture_stages(vowel, f0, duration_s=0.4):
    """Replicate KLRenderer path with stage taps."""
    pkg = json.load(open(PCF1, encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][vowel],
                               identity_contract=P13IdentityContract())
    exe = ExecutablePhoneme(comp)
    traj = exe.execute(ExecutionContext(f0=f0, duration_ms=duration_s * 1000.0))
    geoms = traj.geometry_series()
    f0s = traj.f0_series()
    f0_med = float(np.median(f0s)) if f0s.size else float(f0)

    ctrl = LF
    n_src = int(round(duration_s * TARGET_SR))
    u_g, _ = lf_flow(
        f0_med, ctrl["tension"], ctrl["airflow"], ctrl["omega"],
        ctrl["larynx_r"], ctrl["attack"], n_src,
        sample_rate=TARGET_SR, noise_bias=-6.0,
    )
    n_lat = n_src  # same rate in this path
    u_lat = F.interpolate(
        u_g.unsqueeze(1), size=n_lat, mode="linear", align_corners=False
    ).squeeze(1) * GLOTTAL_FLOW_GAIN
    u_np = u_lat.detach().cpu().numpy().astype(np.float64)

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

    wg = TractWaveguide(
        loss_alpha=float(DEFAULT_PARAMS["loss_alpha"]),
        r_lip=float(DEFAULT_PARAMS["r_lip"]),
        a_glottis=float(DEFAULT_PARAMS["a_glottis"]),
    )
    with torch.no_grad():
        p_lat = wg.forward_varying(
            torch.from_numpy(areas_lat),
            u_lat,
            update_every=64,
        )
    p_np = p_lat.detach().cpu().numpy().astype(np.float64).reshape(-1)

    # HF-R2: radiation is (1+r_lip)*f_lip — constant scale in this WG.
    # Recover pre-radiation lip pressure as p / (1+r_lip) for completeness.
    r_lip = float(DEFAULT_PARAMS["r_lip"])
    rad_gain = 1.0 + r_lip
    f_lip = p_np / rad_gain if abs(rad_gain) > 1e-12 else p_np

    # HF-R3: peak-normalized output (as KLRenderer)
    y = p_np.copy()
    peak = float(np.abs(y).max()) if y.size else 0.0
    if peak > 1e-9:
        y = y / peak * 0.8

    return {
        "HF_R0_source_u_lat": stage_metrics(u_np, TARGET_SR),
        "HF_R1_pre_radiation_f_lip": stage_metrics(f_lip, TARGET_SR),
        "HF_R2_radiated_p_out": stage_metrics(p_np, TARGET_SR),
        "HF_R3_final_normalized": stage_metrics(y, TARGET_SR),
        "notes": {
            "radiation_model": "p_out = (1+r_lip)*f_lip with r_lip=-0.95 → constant 0.05 gain",
            "radiation_is_flat_gain": True,
        },
    }


def transfer_delta(src_m, out_m):
    return {
        "delta_centroid_hz": round(out_m["centroid_hz"] - src_m["centroid_hz"], 1),
        "delta_tilt_db_oct": round(out_m["tilt_db_oct"] - src_m["tilt_db_oct"], 2),
        "delta_hf_3_8k_db": round(out_m["hf_3_8k_db"] - src_m["hf_3_8k_db"], 2),
        "delta_3_5k_db": round(out_m["band_3_5k_db"] - src_m["band_3_5k_db"], 2),
        "delta_5_8k_db": round(out_m["band_5_8k_db"] - src_m["band_5_8k_db"], 2),
    }


def main() -> int:
    rows = []
    for v in VOWELS:
        for f0 in F0S:
            st = capture_stages(v, f0)
            rows.append({
                "vowel": v, "f0": f0,
                "stages": st,
                "transfer_R0_to_R3": transfer_delta(
                    st["HF_R0_source_u_lat"], st["HF_R3_final_normalized"]),
                "transfer_R1_to_R3": transfer_delta(
                    st["HF_R1_pre_radiation_f_lip"], st["HF_R3_final_normalized"]),
            })

    # where does HF drop first?
    first_drop = []
    for r in rows:
        s = r["stages"]
        deltas = {
            "R0_to_R1": round(
                s["HF_R1_pre_radiation_f_lip"]["hf_3_8k_db"]
                - s["HF_R0_source_u_lat"]["hf_3_8k_db"], 2),
            "R1_to_R2": round(
                s["HF_R2_radiated_p_out"]["hf_3_8k_db"]
                - s["HF_R1_pre_radiation_f_lip"]["hf_3_8k_db"], 2),
            "R2_to_R3": round(
                s["HF_R3_final_normalized"]["hf_3_8k_db"]
                - s["HF_R2_radiated_p_out"]["hf_3_8k_db"], 2),
        }
        # first stage where |delta| >= 3 dB
        first = None
        for k in ("R0_to_R1", "R1_to_R2", "R2_to_R3"):
            if abs(deltas[k]) >= 3.0:
                first = k
                break
        first_drop.append({
            "vowel": r["vowel"], "f0": r["f0"],
            "stage_hf_deltas_db": deltas,
            "first_major_HF_shift": first or "none_ge_3dB",
        })

    # computed status + finding (credibility-audit repair 2026-10-04):
    # PASS = execution validity; conclusions are computed from measurements.
    n_expected = len(VOWELS) * len(F0S)
    r1_r3_deltas = [r["transfer_R1_to_R3"]["delta_hf_3_8k_db"] for r in rows]
    execution_ok = bool(
        len(rows) == n_expected
        and all(math.isfinite(d) for d in r1_r3_deltas)
    )
    radiation_flat = bool(all(abs(d) <= 0.5 for d in r1_r3_deltas))
    shift_counts = {}
    for r in first_drop:
        k = r["first_major_HF_shift"]
        shift_counts[k] = shift_counts.get(k, 0) + 1

    payload = {
        "gate": "HF-R0..R3 renderer HF attribution",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope": "renderer path only (source → WG → radiation → output)",
        "hard_rule": "no formants_meas / P0 / P1 / C3 bar changes",
        "radiation_finding": (
            "WG lip radiation is (1+r_lip)*f_lip = constant 0.05 — "
            "flat gain, cannot create spectral tilt by itself."
        ),
        "rows": rows,
        "first_drop_summary": first_drop,
        "finding": {
            "radiation_flat_confirmed": radiation_flat,
            "criterion": "|HF 3-8k delta| <= 0.5 dB across R1→R3 in every cell",
            "first_major_HF_shift_counts": shift_counts,
            "darkness_source": (
                "source spectrum + tube transfer (R0→R1)"
                if shift_counts.get("R0_to_R1", 0) >= max(1, n_expected // 2)
                else "mixed — see first_drop_summary"
            ),
            "note": (
                "diagnostic, non-gating; PASS below = execution validity, "
                "not a quality verdict"
            ),
        },
        "PASS": execution_ok,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("finding: radiation_flat", radiation_flat,
          "| execution_ok", execution_ok, "| shifts", shift_counts)
    print("first HF shifts:")
    for r in first_drop:
        print(r)
    print("--- sample stage metrics a@385 ---")
    for r in rows:
        if r["vowel"] == "a" and r["f0"] == 385.0:
            for k, v in r["stages"].items():
                if k.startswith("HF"):
                    print(k, v)
            print("transfer", r["transfer_R0_to_R3"])
    return 0 if execution_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
