# -*- coding: utf-8 -*-
"""listening_protocol: Perceptual-Gated listening-session instrument library.

Implements the executable half of the Perceptual-Gated Synthesis Loop spec
(docs/engineering/Perceptual-Gated Synthesis Loop Technical Specification.md):

  * BS.1770-4 gated integrated loudness (K-weighting, normative 48 kHz
    coefficients; input is resampled to 48 kHz for measurement only),
    momentary loudness, and true peak (4x oversampled) -- spec 4.1.
  * LUFS normalization for all stimuli before evaluation.
  * A session builder: loudness-normalize -> seeded shuffle -> hidden
    reference -> intra-session duplicate items -> blind codes -> session
    manifest (public) + session key (blind) + listener sheet + response
    template.  Judge first, unblind after (R12 convention).

Calibration status of every numeric default here is PENDING_CALIBRATION
(owner = DSS core); they produce evidence and recommendations but never
block promotion (advisory mode, spec 5.4).

Import as a library (run_perceptual_session.py / listening_collect.py);
no CLI of its own.
"""
from __future__ import annotations

import hashlib
import json
import random
import struct
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import lfilter, resample_poly

PROTOCOL_VERSION = "perceptual-gated-v0.1"
SCHEMA_VERSION = 1
# PENDING_CALIBRATION: LUFS target for singing material (spec 4.1 / 13).
LUFS_TARGET = -16.0
LUFS_TARGET_STATUS = "PENDING_CALIBRATION"
TRUE_PEAK_CEILING_DBTP = -1.0      # report-only guard reference
ABS_GATE_LUFS = -70.0              # BS.1770-4 absolute gate
REL_GATE_LU = -10.0                # BS.1770-4 relative gate
REF_OFFSET = -0.691                # 1 kHz 0 dBFS sine alignment constant
BLOCK_S = 0.4                      # 400 ms block (BS.1770)
HOP_S = 0.1                        # 75 % overlap step

# Normative 48 kHz K-weighting coefficients (BS.1770-4 annex).
_SHELF_B = [1.53512485958697, -2.69169618940638, 1.19839281085285]
_SHELF_A = [1.0, -1.69065929318241, 0.73248077421585]
_HPF_B = [1.0, -2.0, 1.0]
_HPF_A = [1.0, -1.99004745483398, 0.99007225036621]


# --------------------------------------------------------------------------
# loudness / level measurement
# --------------------------------------------------------------------------
def _to_48k(y: np.ndarray, sr: int) -> np.ndarray:
    if sr == 48000:
        return y
    g = np.gcd(int(sr), 48000)
    return resample_poly(y, 48000 // g, sr // g)


def _k_weight(y48: np.ndarray) -> np.ndarray:
    y = lfilter(_SHELF_B, _SHELF_A, y48)
    return lfilter(_HPF_B, _HPF_A, y)


def _block_meansquares(ykw: np.ndarray, sr48: int) -> np.ndarray:
    n_blk = int(round(BLOCK_S * sr48))
    n_hop = int(round(HOP_S * sr48))
    if len(ykw) < n_blk:
        return np.empty(0)
    # sum via cumulative sum for speed, then divide
    c = np.concatenate(([0.0], np.cumsum(ykw.astype(np.float64) ** 2)))
    idx = np.arange(0, len(ykw) - n_blk + 1, n_hop)
    sums = c[idx + n_blk] - c[idx]
    return sums / n_blk


def _block_lufs(z: np.ndarray) -> np.ndarray:
    return REF_OFFSET + 10.0 * np.log10(np.maximum(z, 1e-12))


def true_peak_dbtp(y: np.ndarray, sr: int) -> float:
    y4 = resample_poly(np.asarray(y, float), 4, 1)
    pk = float(np.abs(y4).max()) if len(y4) else 0.0
    return 20.0 * np.log10(max(pk, 1e-9))


def measure_loudness(y: np.ndarray, sr: int) -> dict | None:
    """Integrated + momentary loudness + true peak per BS.1770-4.

    Returns None when the clip is too short for even one 400 ms block
    (caller maps that to UNMEASURABLE).
    """
    y = np.asarray(y, float)
    if y.ndim > 1:
        y = y.mean(axis=1)
    sr48 = 48000
    ykw = _k_weight(_to_48k(y, sr))
    z = _block_meansquares(ykw, sr48)
    if z.size == 0:
        return None
    kl = _block_lufs(z)
    keep = z[kl > ABS_GATE_LUFS]          # energy domain (BS.1770 gating)
    if keep.size == 0:
        return {"integrated_lufs": None, "momentary_min_lufs": float(kl.min()),
                "momentary_max_lufs": float(kl.max()),
                "true_peak_dbtp": true_peak_dbtp(y, sr), "n_blocks": int(z.size),
                "too_quiet": True}
    rel_gate = (REF_OFFSET + 10.0 * np.log10(float(keep.mean()))
                + REL_GATE_LU)            # LUFS threshold for block selection
    use = kl[kl > rel_gate]
    if use.size == 0:
        use = kl[kl > ABS_GATE_LUFS]
    return {"integrated_lufs": float(REF_OFFSET + 10.0 * np.log10(float(z[kl > rel_gate].mean()))),
            "momentary_min_lufs": float(kl.min()),
            "momentary_max_lufs": float(kl.max()),
            "true_peak_dbtp": true_peak_dbtp(y, sr),
            "n_blocks": int(z.size), "too_quiet": False}


def lufs_normalize(y: np.ndarray, sr: int, target: float = LUFS_TARGET
                   ) -> tuple[np.ndarray, dict]:
    """Normalize to target integrated LUFS.

    Transparency first: no peak limiting.  If the required gain would clip
    on write (16-bit PCM), the peak is pulled back to 0.98 uniformly and the
    deviation is recorded (peak_guard_applied) so the report is honest.
    """
    m = measure_loudness(y, sr)
    rep = {"measurement": m, "target_lufs": target,
           "target_status": LUFS_TARGET_STATUS, "peak_guard_applied": False,
           "effective_lufs": None}
    if m is None or m["integrated_lufs"] is None:
        return np.asarray(y, float), rep
    gain = target - m["integrated_lufs"]
    out = np.asarray(y, float) * (10.0 ** (gain / 20.0))
    pk = float(np.abs(out).max()) if len(out) else 0.0
    if pk > 0.98:
        out = out / pk * 0.98
        rep["peak_guard_applied"] = True
    m2 = measure_loudness(out, sr)
    rep["effective_lufs"] = None if m2 is None else m2["integrated_lufs"]
    rep["measurement_after"] = m2
    return out, rep


# --------------------------------------------------------------------------
# small wav helpers (16-bit PCM, repo convention)
# --------------------------------------------------------------------------
def read_wav(path: Path) -> tuple[np.ndarray, int]:
    y, sr = sf.read(str(path), dtype="float64", always_2d=False)
    return np.asarray(y, float), int(sr)


def write_wav16(path: Path, y: np.ndarray, rate: int) -> str:
    y = np.clip(np.asarray(y, float), -1, 1)
    pcm = (y * 32767).astype("<i2").tobytes()
    hdr = (b"RIFF" + (36 + len(pcm)).to_bytes(4, "little") + b"WAVE"
           + b"fmt " + (16).to_bytes(4, "little")
           + struct.pack("<HHIIHH", 1, 1, rate, rate * 2, 2, 16)
           + b"data" + len(pcm).to_bytes(4, "little"))
    path.write_bytes(hdr + pcm)
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def sha16(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


# --------------------------------------------------------------------------
# session builder
# --------------------------------------------------------------------------
# item roles: candidate | hidden_reference | duplicate (dup_of = source name)
def build_session(out_dir: Path, session_id: str, title: str,
                  items: list[dict], dims: list[tuple[str, str]],
                  seed: int, sr_out: int = 44100,
                  lufs_target: float = LUFS_TARGET) -> dict:
    """Build a protocol-compliant blind listening session.

    items: [{name, wav, role, dup_of?}] -- hidden_reference items are judged
    like any other item; their role is only in the session key.  duplicate
    items re-present another item's audio (intra-session reliability, spec
    4.2) under their own code.

    dims: [(key, zh_label)] -- per-dimension 0-100 columns on the sheet.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    # re-run hygiene: drop artifacts of a previous build in THIS dir only
    import re as _re
    stale = _re.compile(
        r"^([A-Z]\.wav|session_.*\.json|listening_sheet\.md|"
        r"response_template\.json|listening_collect_out.*\.json)$")
    for old in out_dir.iterdir():
        if old.is_file() and stale.match(old.name):
            old.unlink()
    # Seeded shuffle is a protocol requirement (reproducible presentation
    # order, seed recorded in the manifest / key), NOT a security use --
    # Mimosa 2026-11-02: weak-RNG flag deliberately not applied.
    rng = random.Random(seed)

    prepared, reports = [], {}
    for it in items:
        y, sr = read_wav(Path(it["wav"]))
        yn, rep = lufs_normalize(y, sr, lufs_target)
        if sr != sr_out:
            g = np.gcd(int(sr), sr_out)
            yn = resample_poly(yn, sr_out // g, sr // g)
            rep["resampled_to"] = sr_out
        prepared.append({"item": it, "y": yn, "sr": sr_out, "rep": rep})

    # Session-wide fairness equalization: peak-guarded items land slightly
    # below target; bring EVERY item down to the lowest achievable level
    # (per-item gain <= 0 dB) so all end at the same effective LUFS --
    # relative loudness preserved, no limiting, peaks stay legal.
    eff = [p["rep"].get("effective_lufs") for p in prepared]
    eff_ok = [e for e in eff if e is not None]
    if eff_ok:
        level = min(eff_ok)
        for p in prepared:
            e = p["rep"].get("effective_lufs")
            if e is None:
                continue
            delta = level - e
            if delta < -0.05:
                p["y"] = p["y"] * (10.0 ** (delta / 20.0))
                p["rep"]["equalization_db"] = round(float(delta), 3)
            m3 = measure_loudness(p["y"], p["sr"])
            p["rep"]["effective_lufs"] = (None if m3 is None
                                          else m3["integrated_lufs"])
            p["rep"]["measurement_after"] = m3

    order = list(range(len(prepared)))
    rng.shuffle(order)
    codes = {}
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWX"
    for slot, idx in enumerate(order):
        prepared[idx]["code"] = alphabet[slot]

    for p in prepared:
        fp = out_dir / f"{p['code']}.wav"
        s16 = write_wav16(fp, p["y"], p["sr"])
        rep = dict(p["rep"])
        rep["source"] = p["item"]["wav"]
        rep["sha16"] = s16
        reports[p["code"]] = rep

    key_rows, sheet_rows = [], []
    for p in prepared:
        it, code = p["item"], p["code"]
        key_rows.append({"code": code, "name": it["name"],
                         "role": it.get("role", "candidate"),
                         "dup_of": it.get("dup_of"),
                         "source_wav": it["wav"],
                         "sha16": reports[code]["sha16"]})
        sheet_rows.append({"code": code})

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "protocol_version": PROTOCOL_VERSION,
        "session_id": session_id,
        "title": title,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "lufs_target": lufs_target,
        "lufs_target_status": LUFS_TARGET_STATUS,
        "playback": {"headphone_model": None, "approx_spl_db": None,
                     "note": "fill at session time (spec 4.1)"},
        "randomization": {"method": "seeded shuffle", "seed": seed},
        "reliability": {"intra_session_duplicates": sum(
                            1 for k in key_rows if k["role"] == "duplicate"),
                        "hidden_references": sum(
                            1 for k in key_rows if k["role"] == "hidden_reference"),
                        "test_retest_subset": None,
                        "status": "PENDING_CALIBRATION"},
        "scale": {"type": "continuous 0-100 per dimension",
                  "note": "single-listener protocol: test-retest is the "
                          "minimum reliability constraint (spec 4.2)"},
        "dimensions": [{"key": k, "label": zh} for k, zh in dims],
        "codes": [r["code"] for r in sheet_rows],
        "loudness_reports": reports,
        "unblinding_rule": "open session_key.json only after the response "
                           "file is complete",
    }
    Path(out_dir / "session_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    Path(out_dir / "session_key.json").write_text(
        json.dumps({"session_id": session_id, "seed": seed,
                    "note": "OWNER: judge first, open this file only after "
                            "the response file is complete",
                    "key": key_rows}, ensure_ascii=False, indent=1),
        encoding="utf-8")

    cols = "| 代码 | " + " | ".join(zh for _, zh in dims) + " | 备注 |"
    sep = "|:--|" + ":--:|" * (len(dims) + 1) + ":--|"
    rows = "\n".join(f"| {r['code']} | " + " | ".join([""] * len(dims))
                     + " |  |" for r in sheet_rows)
    sheet = f"""# 盲听表 — {title}

协议：perceptual-gated {PROTOCOL_VERSION}（LUFS 归一 {lufs_target:.0f}、乱序、隐藏参考、会话内重复项已混入）。
规则：每维度 0–100 连续评分（0=最差 100=最好，50=中性）。不要试图猜哪条是重复项或参考；
全部填完后才允许打开 session_key.json 对码。

## 逐项评分

{cols}
{sep}
{rows}

## 偏好排序（最偏好在前）

1.
2.

## 备注 / 伪影记录

（压喉、气泡音、clicks、字音变形、截尾……逐条记代码）
"""
    Path(out_dir / "listening_sheet.md").write_text(sheet, encoding="utf-8")

    template = {"session_id": session_id,
                "listener_id": None,
                "headphone_model": None,
                "approx_spl_db": None,
                "ratings": {r["code"]: {k: None for k, _ in dims}
                            for r in sheet_rows},
                "ranking": None,
                "notes": None}
    Path(out_dir / "response_template.json").write_text(
        json.dumps(template, ensure_ascii=False, indent=1), encoding="utf-8")

    return manifest
