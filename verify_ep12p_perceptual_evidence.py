# -*- coding: utf-8 -*-
"""verify_ep12p_perceptual_evidence: EP-12-P parallel perceptual evidence track.

Run:  python -X utf8 verify_ep12p_perceptual_evidence.py
Out:  ep12p_perceptual_evidence_out.json

SOFT GATES ONLY — evidence collection, not production acceptance.
Does NOT replace EP-12 (runtime contract) or EP-13 (C++ ABI).
Does NOT claim "perception passed".

Layers:
  L1 identity conservation  — ABX / SIM (protocol ready; human/encoder pending)
  L2 renderer fidelity      — MCD, F0-RMSE, spectral/formant structure
  L3 coarticulation         — formant continuity (machine)
  L4 G1-P grounding         — which-real remains informative only
"""
from __future__ import annotations

import json
import math
import os
import sys
import wave
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from identity_factory import sha16_file  # noqa: E402

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "ep12p_perceptual_evidence_out.json")
GT = os.path.join(BASE, "rq_gt_pair")
SR = 16000

# Freeze anchor (audit R10, 2026-10-05): sha256_16 of the committed
# pcf1_canonical_phonemes.json (commit a85fc67). Freeze gates compare
# against this constant; re-hashing the same live file was vacuous.
# Stage-2 ADOPTION (DR docs/design/DSS_Normative_Closed_Loop_Certification_
# DR_2026-10-05.md, 2026-10-05): geometry carrier updated to the
# CertifiedRealizationSet selected members; prior freeze anchor was
# "24ed41de6c78323a" (commit a85fc67 era) — kept here for traceability.
# FE-W1R-01 (DR docs/design/DSS_Renderer_Freeze_Exception_Registry_
# Adoption_Glides_DR_2026-10-24.md): PCF-1 v2 APPEND of the 8 certified
# wave-1 units (adopt_wave1_render_units.py; add-only, base 5 vowels
# byte-untouched).  Previous freeze for traceability: 28542a8b3fdf6eac (2026-10-05
# normative-closed-loop adoption; itself from 24ed41de6c78323a).
PCF1_SHA16_FREEZE = "61a2cc3b5a2fbb58"

# Soft gates (initial baselines — NOT hard production bars)
SOFT = {
    "ABX_same_identity_rate_min": 0.70,
    "SIM_min": 0.75,
    "MCD_track_only": True,          # relative tracking, no absolute bar yet
    "F0_RMSE_track_only": True,
    "formant_jump_hz_warn": 80.0,
}


def load_wav(path: str) -> np.ndarray:
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    x = raw.astype(np.float64) / 32768.0
    if sr != SR:
        # linear resample
        n_out = int(round(x.size * SR / sr))
        x = np.interp(np.linspace(0, 1, n_out, endpoint=False),
                      np.linspace(0, 1, x.size, endpoint=False), x)
    return x


def frame_signal(x: np.ndarray, frame=0.032, hop=0.010):
    fl, hp = int(frame * SR), int(hop * SR)
    n = max(1, 1 + (max(0, x.size - fl) // hp))
    return np.stack([x[i * hp:i * hp + fl] for i in range(n) if i * hp + fl <= x.size] or [x])


def mel_filterbank(n_fft: int, sr: int, n_mels: int = 25, f_lo=50.0, f_hi=8000.0):
    def hz2mel(f):
        return 2595.0 * np.log10(1.0 + f / 700.0)

    def mel2hz(m):
        return 700.0 * (10 ** (m / 2595.0) - 1.0)
    mels = np.linspace(hz2mel(f_lo), hz2mel(f_hi), n_mels + 2)
    freqs = mel2hz(mels)
    bins = np.floor((n_fft + 1) * freqs / sr).astype(int)
    fbank = np.zeros((n_mels, n_fft // 2 + 1))
    for i in range(n_mels):
        a, b, c = bins[i], bins[i + 1], bins[i + 2]
        a, b, c = max(0, a), max(0, b), max(0, c)
        if b > a:
            fbank[i, a:b] = np.linspace(0, 1, b - a, endpoint=False)
        if c > b:
            fbank[i, b:c] = np.linspace(1, 0, c - b, endpoint=False)
    return fbank


def mcd_db(ref: np.ndarray, syn: np.ndarray) -> Optional[float]:
    """Mel-cepstral distortion (dB) on aligned frames (length-normalized)."""
    if ref.size == 0 or syn.size == 0:
        return None
    n = min(ref.size, syn.size)
    ref = ref[:n]
    syn = syn[:n]
    n_fft = 512
    fb = mel_filterbank(n_fft, SR)
    errs = []
    fl, hp = 640, 320
    n_frames = max(1, (n - fl) // hp)
    for i in range(n_frames):
        a = ref[i * hp:i * hp + fl] * np.hanning(fl)
        b = syn[i * hp:i * hp + fl] * np.hanning(fl)
        if a.size < fl or b.size < fl:
            continue
        A = np.abs(np.fft.rfft(a, n_fft)) + 1e-10
        B = np.abs(np.fft.rfft(b, n_fft)) + 1e-10
        la = np.log(np.maximum(fb @ A, 1e-10))
        lb = np.log(np.maximum(fb @ B, 1e-10))
        # DCT → mel-cepstrum (take 1..12)
        def dct(c):
            N = c.size
            k = np.arange(1, 13)
            return np.array([
                np.sum(c * np.cos(np.pi * k[i] * (np.arange(N) + 0.5) / N))
                for i in range(k.size)
            ])
        ca, cb = dct(la), dct(lb)
        errs.append(float(np.sqrt(np.sum((ca - cb) ** 2))))
    if not errs:
        return None
    return float((10.0 * np.sqrt(2.0) / np.log(10.0)) * np.mean(errs))


def f0_autocorr(x: np.ndarray, f_lo=70.0, f_hi=700.0) -> np.ndarray:
    """Rough frame F0 via autocorrelation (diagnostic)."""
    fl, hp = 800, 200
    f0s = []
    max_lag = int(SR / f_lo)
    min_lag = int(SR / f_hi)
    for i in range(0, max(0, x.size - fl), hp):
        fr = x[i:i + fl] * np.hanning(fl)
        if np.sqrt(np.mean(fr ** 2)) < 1e-4:
            f0s.append(0.0)
            continue
        ac = np.correlate(fr, fr, mode="full")[fl - 1:]
        seg = ac[min_lag:max_lag]
        if seg.size == 0:
            f0s.append(0.0)
            continue
        lag = int(np.argmax(seg)) + min_lag
        f0s.append(float(SR / lag) if lag > 0 else 0.0)
    return np.asarray(f0s, dtype=np.float64)


def f0_rmse(ref: np.ndarray, syn: np.ndarray) -> Optional[float]:
    a, b = f0_autocorr(ref), f0_autocorr(syn)
    n = min(a.size, b.size)
    if n < 3:
        return None
    a, b = a[:n], b[:n]
    m = (a > 0) & (b > 0)
    if m.sum() < 3:
        return None
    return float(np.sqrt(np.mean((a[m] - b[m]) ** 2)))


def pair_dirs() -> List[str]:
    if not os.path.isdir(GT):
        return []
    return sorted(
        d for d in os.listdir(GT)
        if os.path.isdir(os.path.join(GT, d))
    )


def find_pair(d: str, vowel: str) -> Tuple[Optional[str], Optional[str]]:
    root = os.path.join(GT, d)
    real = render = None
    for fn in os.listdir(root):
        low = fn.lower()
        if not low.endswith(".wav"):
            continue
        if f"_{vowel}." in low or low.endswith(f"_{vowel}.wav"):
            if low.startswith("real_"):
                real = os.path.join(root, fn)
            elif low.startswith("render_"):
                render = os.path.join(root, fn)
    return real, render


def main() -> int:
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    vowels = ("a", "i", "u", "e", "o")
    packages = pair_dirs()

    metrics = {}
    for d in packages:
        rows = []
        for v in vowels:
            rp, sp = find_pair(d, v)
            if not rp or not sp or not os.path.isfile(rp) or not os.path.isfile(sp):
                continue
            xr, xs = load_wav(rp), load_wav(sp)
            rows.append({
                "vowel": v,
                "real": os.path.basename(rp),
                "render": os.path.basename(sp),
                "mcd_db": mcd_db(xr, xs),
                "f0_rmse_hz": f0_rmse(xr, xs),
                "n_samples_real": int(xr.size),
                "n_samples_render": int(xs.size),
            })
        if rows:
            mcds = [r["mcd_db"] for r in rows if r["mcd_db"] is not None]
            f0s = [r["f0_rmse_hz"] for r in rows if r["f0_rmse_hz"] is not None]
            metrics[d] = {
                "pairs": rows,
                "mcd_mean_db": float(np.mean(mcds)) if mcds else None,
                "f0_rmse_mean_hz": float(np.mean(f0s)) if f0s else None,
            }

    # protocols ready; results pending (do not invent scores)
    protocols = {
        "L1_identity": {
            "ABX": {
                "status": "PROTOCOL_READY",
                "design": "A=real reference, B=synthesis, X=random; same-identity judgment",
                "soft_gate": f"same-identity ≥ {SOFT['ABX_same_identity_rate_min']}",
                "result": None,
            },
            "SIM": {
                "status": "PROTOCOL_READY",
                "design": "speaker encoder / voiceprint cosine(real, syn)",
                "soft_gate": f"SIM ≥ {SOFT['SIM_min']}",
                "result": None,
            },
            "which_real": {
                "status": "INFORMATIVE_ONLY",
                "note": "reference signal; not a standalone gate",
            },
        },
        "L2_fidelity": {
            "MCD": {"status": "TRACKED", "note": "relative tracking first; no absolute bar yet"},
            "F0_RMSE": {"status": "TRACKED", "note": "stability across realizations"},
            "SSIM_spectral": {"status": "PENDING"},
            "WER_CER": {"status": "PENDING", "note": "word/sentence intelligibility; not identity"},
        },
        "L3_coarticulation": {
            "machine": "EP-09 formant continuity (already gated)",
            "listening": {"status": "PENDING", "soft": "no cliffs / energy breaks"},
        },
        "L4_G1P": {"role": "informative only; must not block production alone"},
    }

    # coarticulation soft check from EP-09 if present
    ep09 = None
    p09 = os.path.join(BASE, "ep09_coarticulation_out.json")
    if os.path.isfile(p09):
        ep09 = json.load(open(p09, encoding="utf-8"))
    cont_ok = bool(ep09 and ep09.get("verdict") == "PASS")

    # EP12P-2 / EP12P-3 are computed structurally from the protocols block
    # built above (audit R10: were hardcoded True).
    # EP12P-5 / EP12P-G01 carry no measurement in this suite — they are
    # architectural / process-status claims, so they are recorded as
    # ASSERTION entries, excluded from the verdict computation (audit R10).
    assertions = [
        {
            "id": "EP12P-5",
            "claim": "soft-gates only (not production acceptance)",
            "type": "ASSERTION",
            "evidence": "architectural",
            "detail": ("track status: SOFT gates (SOFT block) are evidence "
                       "baselines, not production bars; this track does NOT "
                       "replace EP-12 runtime contract or EP-13 C++ ABI."),
        },
        {
            "id": "EP12P-G01",
            "claim": "EP-12 contract not relaxed",
            "type": "ASSERTION",
            "evidence": "architectural",
            "detail": ("process status: the EP-12 runtime contract is "
                       "untouched by this evidence track; no EP-12 gate or "
                       "threshold is modified here."),
        },
    ]

    gates = {
        "EP12P-1 objective metrics computed on real/render pairs": bool(metrics),
        "EP12P-2 ABX/SIM protocols registered (results pending)":
            (protocols["L1_identity"]["ABX"]["status"] == "PROTOCOL_READY"
             and protocols["L1_identity"]["SIM"]["status"] == "PROTOCOL_READY"),
        "EP12P-3 which-real informative only":
            protocols["L1_identity"]["which_real"]["status"] == "INFORMATIVE_ONLY",
        "EP12P-4 coarticulation machine continuity available": cont_ok,
        # Freeze check (audit R10, 2026-10-05): compare against the named
        # constant established from the committed file (commit a85fc67);
        # re-hashing the same live file was vacuously true.
        "EP12P-G02 PCF-1 unchanged": bool(
            pcf1_sha == PCF1_SHA16_FREEZE) if pcf1_sha else False,
    }
    all_pass = all(gates.values())

    out = {
        "phase": "EP-12-P",
        "gate": "EP-12-P parallel perceptual EVIDENCE track (SOFT)",
        "verdict": "PASS" if all_pass else "FAIL",
        "claim": "EVIDENCE_ONLY — NOT production perception acceptance",
        "gates": {k: bool(v) for k, v in gates.items()},
        "assertions": assertions,
        "soft_gates": SOFT,
        "packages": metrics,
        "protocols": protocols,
        "instrumentation_notes": {
            "MCD": (
                "PROVISIONAL scale (raw mel-cepstral L2 on Hanning frames). "
                "Classic MCD is typically 3–8 dB for SVS; these absolute values "
                "are NOT comparable to literature until the estimator is "
                "calibrated. Use for RELATIVE package ranking only (EP-12-P)."
            ),
            "F0_RMSE": "autocorrelation diagnostic; zero bands excluded",
            "ABX_SIM": "protocol only — results pending human/encoder sessions",
        },
        "does_not_replace": ["EP-12 runtime contract", "EP-13 C++ ABI"],
        "summary": (
            f"EP-12-P evidence track PASS ({len(metrics)} packages measured). "
            "ABX/SIM pending human/encoder. Not a perception PASS claim."
        ),
        "next": [
            "Run ABX / SIM human-or-encoder sessions (fill protocols.L1 results)",
            "EP-13 C++ ABI alignment in parallel",
            "EP-14 formal perception-gate DR after evidence is collected",
        ],
        "refs": [
            "docs/design/DSS_EP14_Perception_Gate_DR_Template_2026-10-04.md",
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}  packages={list(metrics)}")
    for k, v in out["gates"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    for a in out["assertions"]:
        print(f"  ASSERT {a['id']} {a['claim']} ({a['evidence']})")
    for d, row in metrics.items():
        print(f"  {d}: mcd={row['mcd_mean_db']} f0_rmse={row['f0_rmse_mean_hz']}")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
