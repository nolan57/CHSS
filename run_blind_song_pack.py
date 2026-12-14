# -*- coding: utf-8 -*-
"""run_blind_song_pack: FULL-SONG blind listening packages (R12 convention).

Replaces the sustained-vowel blind packages (owner ruling: an isolated
vowel is "一串没意义的波动" — judgment needs real lyrics/real melody).
Renders the yueding/012 phrase (the certified delivery path:
per-word fitted rd/asp from the G2 store + the measured f0 contour)
once per configuration, through the SAME chain, and blind-codes the
results. Source-layer and geometry-layer packages stay SEPARATE
(2026-10-31 closed-loop methodology: split review by layer).

  blind_song/phase_a_source/    5 items: baseline + 4 source-knob variants
  blind_song/phase_b_geometry/  4 items: baseline + 3 geometry variants

Both packages share the SAME baseline render (canonical G3 path, rd=1.1,
DFTS off) — copied into each package so every sheet is self-contained.
Codes are assigned by a seeded shuffle; the key (code -> config -> sha16)
lives in a separate _key.json — judge first, unblind after.

Run:  python -X utf8 run_blind_song_pack.py
"""
from __future__ import annotations

import hashlib
import json
import random
import shutil
import wave
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from render_dfts_full import attach_controls, build_song_controls
from render_audition_runtime import render_traj

SEED = 20261103
CODES = "ABCDE"
OUT = Path("blind_song")
WAVDIR = Path("yueding_012_render/blind_song_render")

# ---- Phase A variants (source layer ONLY; geometry untouched) ----------
PHASE_A = [
    ("baseline", {}),
    ("asp_closure", {"lf_asp_oq_mod": 1.0, "lf_asp_gate_peak": 1.0,
                     "lf_asp_gate_width": 0.15}),
    ("asp_open", {"lf_asp_oq_mod": 1.0, "lf_asp_gate_peak": 0.5,
                  "lf_asp_gate_width": 0.35}),
    ("jitter_shimmer", {"lf_jitter": 0.015, "lf_shimmer": 0.08}),
    ("closure_js", {"lf_asp_oq_mod": 1.0, "lf_asp_gate_peak": 1.0,
                    "lf_asp_gate_width": 0.15, "lf_jitter": 0.015,
                    "lf_shimmer": 0.08}),
]
# ---- Phase B variants (geometry layer ONLY; source knobs default) ------
PHASE_B = [
    ("baseline", {}),
    ("epilarynx", {"epilarynx_gain": 1.0}),
    ("piriform", {"piriform_port_cm2": 0.30}),
    ("both", {"epilarynx_gain": 1.0, "piriform_port_cm2": 0.30}),
]

SHEET = """# 盲听表 — {title}（整曲：月定 012）

规则：整曲真实歌词渲染，各条目唯一差异是{layer}。先逐项打分（1-5），再给整体偏好排序。
全部填完后才允许打开 _key.json 对码。

## 逐项评分（1=差 5=好）

| 代码 | 发声干净度 | 空气感/呼吸感 | 自然度/像真人 | 生命力（不机械） | 高频鸣响 | 备注 |
|:--|:--|:--|:--|:--|:--|:--|
{rows}

## 整体偏好排序（最偏好在前）

1.
2.
3.
4.
5.

## 备注 / 伪影记录

（clicks、金属声、压喉、发闷、字音变形……逐条记代码）
"""


def sha16(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def w16(path: Path, y: np.ndarray, rate: int = 44100) -> None:
    y = np.clip(np.asarray(y, float), -1, 1)
    pcm = (y * 32767).astype("<i2").tobytes()
    hdr = (b"RIFF" + (36 + len(pcm)).to_bytes(4, "little") + b"WAVE"
           + b"fmt " + (16).to_bytes(4, "little"))
    import struct
    hdr += struct.pack("<HHIIHH", 1, 1, rate, rate * 2, 2, 16)
    hdr += b"data" + len(pcm).to_bytes(4, "little")
    path.write_bytes(hdr + pcm)


def render_variant(traj, name: str, params_update: dict) -> dict:
    y, buf, _ = render_traj(traj, f0_regime="song",
                            params_update=dict(params_update or {}))
    y = np.asarray(y, dtype=np.float64)
    pk = float(np.abs(y).max())
    if pk > 1e-9:
        y = y / pk * 0.85
    WAVDIR.mkdir(parents=True, exist_ok=True)
    fp = WAVDIR / f"{name}.wav"
    w16(fp, y)
    return {"name": name, "wav": fp.as_posix(), "sha16": sha16(fp),
            "params": params_update}


def package(pkg_name: str, title: str, layer: str, items, rng) -> None:
    pkg = OUT / pkg_name
    if pkg.exists():
        shutil.rmtree(pkg)
    pkg.mkdir(parents=True)
    rows = list(items)
    rng.shuffle(rows)
    codes = CODES[: len(rows)]
    key_rows, sheet_rows = [], []
    for code, it in zip(codes, rows):
        src = Path(it["wav"])
        dst = pkg / f"{code}.wav"
        shutil.copyfile(src, dst)
        assert sha16(dst) == it["sha16"], f"sha mismatch {src}"
        key_rows.append({"code": code, "config": it["name"],
                         "params": it["params"], "sha16": it["sha16"],
                         "source_wav": it["wav"]})
        sheet_rows.append(f"| {code} |  |  |  |  |  |  |")
    Path(OUT / f"{pkg_name}_key.json").write_text(
        json.dumps({"package": pkg_name, "title": title, "seed": SEED,
                    "note": "OWNER: judge first, open this file only "
                            "after the sheet is complete",
                    "key": key_rows}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    Path(pkg / "listening_sheet.md").write_text(
        SHEET.format(title=title, layer=layer,
                     rows="\n".join(sheet_rows)), encoding="utf-8")
    print(f"{pkg_name}: {len(rows)} items -> {pkg}")


def main() -> int:
    traj, rd_t, asp_t, _table = build_song_controls(
        store_path="sample_learner_store.json")
    traj = attach_controls(traj, rd_t, asp_t)

    renders = {}
    for name, params in PHASE_A:
        renders[f"a_{name}"] = render_variant(traj, f"blind_a_{name}",
                                              params)
    for name, params in PHASE_B:
        renders[f"b_{name}"] = render_variant(traj, f"blind_b_{name}",
                                              params)
    Path(WAVDIR / "render_manifest.json").write_text(
        json.dumps({"date": datetime.now(timezone.utc).isoformat(),
                    "chain": "render_dfts_full.build_song_controls "
                             "(G2 store rd/asp) + render_traj song path",
                    "renders": renders}, ensure_ascii=False, indent=1),
        encoding="utf-8")

    rng = random.Random(SEED)
    a_items = [renders[f"a_{n}"] for n, _ in PHASE_A]
    b_items = [renders[f"b_{n}"] for n, _ in PHASE_B]
    b_base = dict(b_items[0])
    b_base["wav"] = a_items[0]["wav"]     # shared baseline byte-copy
    b_base["sha16"] = a_items[0]["sha16"]
    b_items[0] = b_base
    package("phase_a_source",
            "Phase A 声源非周期层", "声源（几何固定正典）", a_items, rng)
    package("phase_b_geometry",
            "Phase B 喉下几何层", "几何（声源固定正典）", b_items, rng)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
