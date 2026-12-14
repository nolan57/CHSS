# -*- coding: utf-8 -*-
"""SRC-B S1.13 owner listening package (Phase 1, SRC-2026-12).

Builds a blinded A/B package for the owner's PERCEPTUAL AUTHORITY verdict.
- A/B per item, randomized per-pair (seed recorded), key sealed separately.
- Renders via the S1.5-9 harness chain (render_item) with src_b_temporal
  activated ONLY inside this process. kl_renderer.py is NOT imported/touched.
- No loudness manipulation beyond the shared 0.8 peak normalisation already
  in render_with_source (both arms identical) -- we preserve the arm's own
  level difference (G-SRC-2 / strength evidence) because it is part of the
  percept under test.
- Writes: listening_sessions/src_b_s1_13/<item_id>/A.wav, B.wav, manifest,
  key (do-not-peek), sheet, response_template.json.

Re-blind note (2026-12-09): the first build used SEED=20261209; the key mapping
was printed in the build transcript before listening, so the live session was
re-blinded to seed 20262510 (see session_manifest.json "rebind"). The committed
manifest/key are authoritative; re-running this script with the SEED below
reproduces the *initial* build, not the live re-blinded session.

Run:  python -X utf8 run_src_b_listening.py
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import random
import struct
from pathlib import Path

import numpy as np

import tract.source_model as sm
from differentiable.source_arms_temporal import register as register_arm
from src_b_measure import HELDOUT, SR, trajectory_for, render_item

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "listening_sessions" / "src_b_s1_13"
SESSION_ID = "src_b_s1_13"
SEED = 20261209

# Focus: all 7 Phase-B sequences (the G-SRC-10 material; 1.47 s, full effort
# envelope) + 4 single-syllable anchors (0.31 s; weaker effect, see note).
PICK_IDS = [
    "PB-0-回拋兆", "PB-1-回拋侶", "PB-2-得不拋", "PB-3-回做侶",
    "PB-4-兆不地", "PB-5-回波不", "PB-6-地拋做",
    "RV-220-a", "RV-340-i", "T3-i", "C-ŋ",
]

DIMS = [
    ("intelligibility", "字音可懂度 (0=完全听不出 100=清楚可懂)"),
    ("naturalness", "整体自然度 (0=明显合成/坏 100=自然)"),
    ("pleasantness", "整体好听度 (0=难听 100=好听)"),
    ("preference", "相对偏好: A更好写A / B更好写B / same写same (填在备注)"),
]


def write_wav16(path: Path, y: np.ndarray, rate: int = SR) -> str:
    y = np.clip(np.asarray(y, float), -1, 1)
    pcm = (y * 32767).astype("<i2").tobytes()
    path.parent.mkdir(parents=True, exist_ok=True)
    hdr = (b"RIFF" + (36 + len(pcm)).to_bytes(4, "little") + b"WAVE"
           + b"fmt " + (16).to_bytes(4, "little")
           + struct.pack("<HHIIHH", 1, 1, rate, rate * 2, 2, 16)
           + b"data" + len(pcm).to_bytes(4, "little"))
    path.write_bytes(hdr + pcm)
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def main() -> int:
    register_arm()
    sm.activate_source("src_b_temporal")
    assert "src_b_temporal" in sm.active_sources()

    payload = json.loads(HELDOUT.read_text(encoding="utf-8"))
    battery = {it["id"]: it for it in payload["battery"]}
    missing = [i for i in PICK_IDS if i not in battery]
    if missing:
        raise SystemExit(f"missing battery ids: {missing}")
    items = [battery[i] for i in PICK_IDS]

    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    manifest_items = []
    key_rows = []
    for it in items:
        traj = trajectory_for(it)
        y_a = render_item(traj, arm=False)[0]   # SRC-A if_rd
        y_b = render_item(traj, arm=True)[0]    # SRC-B src_b_temporal
        # per-pair blind assignment
        a_is = "SRC-A" if rng.random() < 0.5 else "SRC-B"
        b_is = "SRC-B" if a_is == "SRC-A" else "SRC-A"
        wav_a = y_a if a_is == "SRC-A" else y_b
        wav_b = y_b if a_is == "SRC-A" else y_a
        item_dir = OUT / it["id"]
        sha_a = write_wav16(item_dir / "A.wav", wav_a)
        sha_b = write_wav16(item_dir / "B.wav", wav_b)
        dur_s = len(y_a) / SR
        row = {
            "item_id": it["id"],
            "group": it["group"],
            "kind": it["kind"],
            "duration_s": round(dur_s, 4),
            "notes": it.get("notes", ""),
            "files": {"A": f"{it['id']}/A.wav", "B": f"{it['id']}/B.wav"},
            "sha16": {"A": sha_a, "B": sha_b},
        }
        manifest_items.append(row)
        key_rows.append({"item_id": it["id"], "A_is": a_is, "B_is": b_is})

    manifest = {
        "schema_version": 1,
        "session_id": SESSION_ID,
        "title": "SRC-B S1.13 owner A/B listening (Phase 1, SRC-2026-12)",
        "created_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "purpose": (
            "Owner PERCEPTUAL AUTHORITY verdict for SRC-B (single mechanism: "
            "cycle-wise closure timing/steepness + energy envelope) vs SRC-A "
            "(if_rd). Decides whether LF_TEMPORAL_STRUCTURE_DEFICIT remains "
            "falsified-by-ear or is overturned by a clear perceptual improvement."
        ),
        "decision_rule": {
            "verdict": "ACCEPT | REJECT | UNDECIDED (owner)",
            "level": "matched | not matched (owner, required)",
            "record_inverted_signal_gates": [
                "G-SRC-2: PASS (A 9.305 / B 9.919 dB, both inside 10.75 +/- 1.5; delta +0.614 dB) -- no inversion",
                "G-SRC-10: FAIL (ASR 0/7 on both arms; non-discriminable) -- aligned with a REJECT verdict",
                "G-SRC-11: FAIL (Entry Spec Gate 1, char_acc 0.0) -- aligned with a REJECT verdict"],
            "note": "A verdict of ACCEPT with level=matched despite the above "
                    "is a documented SIGNAL inversion per G-SRC-12 (proxy may "
                    "not be cited as 'no difference'). REJECT/UNDECIDED with "
                    "level=not matched confirms the negative result.",
        },
        "caveats": [
            "Single-syllable anchors are 0.31 s (effort envelope reaches ~11% of "
            "the 0.35 Hz drift cycle; EffMax ~0.30, level delta p95 ~0.36 dB) -- "
            "expect subtle/no audible difference on anchors.",
            "Phase-B sequences are 1.47 s (full drift cycle; EffMax ~0.55, level "
            "delta p95 ~1.2 dB) -- these are the primary diagnostic material "
            "(same material as G-SRC-10).",
            "No loudness normalization was applied across arms (shared 0.8 peak "
            "norm only) so the arm's own level envelope is audible; this is "
            "intentional.",
            "Mechanism is single: closure timing/steepness + energy envelope only. "
            "No rd refit, no jitter/shimmer, no noise-law change.",
            "ASR (Qwen3-ASR-1.7B) could not discriminate the two arms (0/7 both) "
            "-- that is a machine non-discriminability result, not a listening verdict.",
        ],
        "seed": SEED,
        "battery_sha256": payload["battery_sha256"],
        "n_items": len(manifest_items),
        "dimensions": [{"key": k, "label": zh} for k, zh in DIMS],
        "items": manifest_items,
    }
    Path(OUT / "session_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(OUT / "session_key_DO_NOT_PEEK.json").write_text(
        json.dumps({"session_id": SESSION_ID, "seed": SEED,
                    "note": "OWNER: listen and fill response.json BEFORE opening this key.",
                    "key": key_rows}, ensure_ascii=False, indent=2),
        encoding="utf-8")

    # response template
    resp = {
        "session_id": SESSION_ID,
        "listener_id": "owner",
        "date_utc": None,
        "playback": {"device": None, "volume_note": None},
        "per_item": {
            it["item_id"]: {
                "intelligibility_A": None, "intelligibility_B": None,
                "naturalness_A": None, "naturalness_B": None,
                "pleasantness_A": None, "pleasantness_B": None,
                "preference": None,  # "A" | "B" | "same" | "unclear"
                "note": None,
            } for it in manifest_items
        },
        "overall_verdict": None,   # ACCEPT | REJECT | UNDECIDED
        "overall_level": None,     # matched | not matched
        "inverted_signal_gates_ack": [],
        "overall_note": None,
    }
    Path(OUT / "response_template.json").write_text(
        json.dumps(resp, ensure_ascii=False, indent=2), encoding="utf-8")

    # human-readable sheet
    lines = []
    lines += [f"# SRC-B S1.13 听测表（owner）", ""]
    lines += ["- 目的：对 SRC-B（逐周期闭合时序/陡度 + 能量包络）vs SRC-A（if_rd 基线）给出 owner 裁决。"]
    lines += ["- 规则：先听再看 key。每个条目有 A/B 两个文件（盲化，随机）。可反复听。"]
    lines += ["- 重点：7 条 Phase-B 序列（1.47 s，有完整力度包络）；4 条单音节锚点仅作参考（0.31 s，差异预期很小）。"]
    lines += ["- 判决写入 `response.json`（复制 `response_template.json` 填写）：`overall_verdict` = ACCEPT/REJECT/UNDECIDED，`overall_level` = matched/not matched，并列出你认为被推翻的 SIGNAL 门。", ""]
    lines += ["## 条目", ""]
    for row in manifest_items:
        lines += [f"### {row['item_id']} ({row['group']}, {row['duration_s']} s)"]
        lines += [f"- A: {row['files']['A']}"]
        lines += [f"- B: {row['files']['B']}"]
        if row["notes"]:
            lines += [f"- note: {row['notes']}"]
        lines += ["- 听感：可懂度(A/B)= __ / __  自然度(A/B)= __ / __  好听(A/B)= __ / __  偏好(A/B/same)= __"]
        lines += ["- 备注：", ""]
    lines += ["## 总裁决（owner）", ""]
    lines += ["- overall_verdict: ACCEPT / REJECT / UNDECIDED"]
    lines += ["- overall_level: matched / not matched"]
    lines += ["- inverted_signal_gates_ack（通常为空；仅当 ACCEPT 且与 G-SRC-10 / G-SRC-11 冲突时列出）:"]
    lines += ["- overall_note:", ""]
    Path(OUT / "listening_sheet.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"session: {SESSION_ID}")
    print(f"items: {len(manifest_items)} (pairs={len(manifest_items)}) -> {OUT}")
    print(f"battery_sha256: {payload['battery_sha256']}")
    print(f"seed: {SEED}")
    print("key: session_key_DO_NOT_PEEK.json (do not open before verdict)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
