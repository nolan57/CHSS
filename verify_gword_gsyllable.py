# -*- coding: utf-8 -*-
"""MEAS-2026-12 Step 2 — freeze the G_word instrument gates from Step 1.

Reads `measure_gword_calibration_out.json` (Step 1, real Cantonese singing)
and decides whether the content instrument is VALID. Thresholds are taken
from the DR §5 Step 2 and are *frozen here* before any DSS render is scored
(DR D4). No renderer/source/geometry code is touched.

V1 discriminability : CER(real) must beat the shuffled-lyric control by
                      >= 3x relative AND >= 0.15 absolute
V2 headroom         : CER(real) <= 0.20 (else the instrument cannot show a
                      DSS degradation before saturating at random=1.0)
V3 determinism      : >= 95% of lines give an identical transcription on rep 2
V4 alignment tier   : DEGRADED to event/syllable level unless a Cantonese
                      aligner is available AND an independent boundary
                      reference exists (DR §5 V4). Recorded, not gated.

INVALID is a first-class result: if V1 or V2 fails, no DSS G_word number may
be issued (DR D4).

Usage:
  python -X utf8 verify_gword_gsyllable.py
  python -X utf8 verify_gword_gsyllable.py --calibration <path> --out <path>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CAL = ROOT / "measure_gword_calibration_out.json"
OUT = ROOT / "verify_gword_gsyllable_out.json"

# --- frozen thresholds (DR MEAS-2026-12 §5 Step 2) -------------------------
V1_MIN_REL = 3.0       # CER(perm) / CER(real)
V1_MIN_ABS = 0.15      # CER(perm) - CER(real)
V2_MAX_REAL_CER = 0.20
V3_MIN_DET = 0.95


def sha16_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def evaluate(cal: dict) -> dict:
    s = cal["summary"]
    real = float(s["cer_true_micro"])
    perm = float(s["cer_perm_micro"])
    other = float(s["cer_other_micro"])

    rel = perm / real if real > 0 else float("inf")
    absd = perm - real
    v1_ratio = rel >= V1_MIN_REL
    v1_abs = absd >= V1_MIN_ABS
    v1 = v1_ratio and v1_abs

    v2 = real <= V2_MAX_REAL_CER
    v3 = float(s["det_rate"]) >= V3_MIN_DET

    noise = cal.get("noise_floor", [])
    noise_cer = [float(r["cer"]) for r in noise] or [None]
    v_floor = bool(noise) and min(noise_cer) >= 0.90

    valid = v1 and v2 and v3

    return {
        "verdict": "VALID" if valid else "INVALID",
        "G_word_instrument": "PASS" if valid else "FAIL",
        "measured": {
            "cer_real_micro": real,
            "cer_perm_micro": perm,
            "cer_other_micro": other,
            "n_lines": s["n_lines"],
            "n_chars": s["n_chars"],
            "det_rate": s["det_rate"],
        },
        "frozen_thresholds": {
            "V1_min_relative_improvement": V1_MIN_REL,
            "V1_min_absolute_improvement": V1_MIN_ABS,
            "V2_max_real_cer": V2_MAX_REAL_CER,
            "V3_min_determinism": V3_MIN_DET,
        },
        "checks": {
            "V1_discriminability": {
                "pass": v1,
                "relative_improvement": round(rel, 2),
                "absolute_improvement": round(absd, 4),
                "detail": f"perm/real={rel:.1f}x (need >={V1_MIN_REL}x), "
                          f"perm-real={absd:.3f} (need >={V1_MIN_ABS})",
            },
            "V2_headroom": {
                "pass": v2,
                "detail": f"real CER={real:.3f} (need <={V2_MAX_REAL_CER}); "
                          f"distance to random=1.0 is {1.0 - real:.3f}",
            },
            "V3_determinism": {
                "pass": v3,
                "detail": f"det_rate={s['det_rate']} (need >={V3_MIN_DET})",
            },
            "V4_alignment_tier": {
                "pass": None,
                "tier": "DEGRADED_EVENT_LEVEL",
                "detail": (
                    "No independent boundary reference for Cantonese singing is "
                    "available locally: MFA ships no Cantonese acoustic model "
                    "(mfa model download acoustic cantonese fails, MFA 3.3.9); "
                    "the only Cantonese aligner present is the local SOFA "
                    "checkpoint (ckpt/cantonese), and the existing yueding "
                    "TextGrid/transcriptions.csv is SOFA-derived, so it cannot "
                    "serve as a reference for itself. Per DR §5 V4 the "
                    "instrument degrades to event/syllable level: use CER + "
                    "syllable-count/error-type analysis, not boundary MAE."),
            },
            "V0_noise_floor": {
                "pass": v_floor,
                "detail": "white noise must not be transcribed as the lyrics; "
                          f"min noise CER={min(x for x in noise_cer if x is not None) if noise else None}",
            },
        },
        "permission": (
            "DSS G_word numbers MAY be issued as diagnostics (not acceptance)."
            if valid else
            "No DSS G_word number may be issued (DR D4): instrument INVALID."),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibration", default=str(CAL))
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    cal_path = Path(args.calibration)
    cal = json.loads(cal_path.read_text(encoding="utf-8"))
    res = evaluate(cal)

    payload = {
        "schema": "meas/gword-gate/1",
        "experiment": "MEAS-2026-12 Step 2 (frozen gate)",
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "dr": "docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md",
        "calibration_source": {
            "path": str(cal_path),
            "file_sha256_16": sha16_bytes(cal_path.read_bytes()),
            "battery_sha256_16": cal["corpus"]["battery_sha256_16"],
            "asr_model": cal["asr"]["model"],
            "asr_manifest_sha256_16": cal["asr"]["manifest_sha256_16"],
        },
        "authority": (
            "diagnostic only — not an acceptance gate; does not override the "
            "owner's ear (2026-10-30 ASR retirement, PERCEPTUAL AUTHORITY)"),
        **res,
    }
    out_path = Path(args.out)
    Path(out_path).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(json.dumps({k: payload[k] for k in
                      ("verdict", "G_word_instrument", "measured")},
                     ensure_ascii=False, indent=1))
    for k, v in payload["checks"].items():
        print(f"  {k}: {v.get('pass')}  {v.get('detail', v.get('tier', ''))}")
    print(f"wrote {out_path}")
    return 0 if payload["verdict"] == "VALID" else 1


if __name__ == "__main__":
    raise SystemExit(main())
