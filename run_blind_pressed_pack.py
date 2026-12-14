# -*- coding: utf-8 -*-
"""run_blind_pressed_pack: pressed-axis FULL-SONG blind package (R12).

2x2 factorial on the two forensics-backed mechanisms (Hypopharynx DR §9,
forensics pressed_axis_forensics_out.json):

  te-step repair  — lf_flow_f0t_rd return phase continues downward from
                    the hold-end value (vs legacy restart-at-1.0 step,
                    ~0.64*peak per period at rd=1.1)
  tail release    — per-note source_gain_t cosine decay 1.0 -> 0.40 over
                    the last 250 ms of each nucleus (forensics §B: the
                    render swells into word-ends — 日 +1425 dB/s,
                    出 +1089 — where the real singer decays — 只 -600,
                    出 -905; the FE-AE-01 source_gain_t seam carries it,
                    trajectory meta only, no code change)

Arms: p1 legacy baseline / p2 te-fix / p3 legacy+tail / p4 te-fix+tail.
All renders share the certified delivery chain (G2 store rd/asp +
measured f0, DFTS off, canonical geometry). Blind-coded, seeded key
separate; epilarynx stays OFF (deferred decision).

Run:  python -X utf8 run_blind_pressed_pack.py
"""
from __future__ import annotations

import hashlib
import json
import random
import shutil
import struct
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from render_dfts_full import attach_controls, build_song_controls
from render_audition_runtime import render_traj

SEED = 20261104
CODES = "ABCD"
OUT = Path("blind_song")
WAVDIR = Path("yueding_012_render/blind_pressed_render")
TAIL_S = 0.250          # release span (s)
TAIL_GAIN = 0.40        # release end gain


def sha16(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def w16(path: Path, y: np.ndarray, rate: int = 44100) -> None:
    y = np.clip(np.asarray(y, float), -1, 1)
    pcm = (y * 32767).astype("<i2").tobytes()
    hdr = (b"RIFF" + (36 + len(pcm)).to_bytes(4, "little") + b"WAVE"
           + b"fmt " + (16).to_bytes(4, "little")
           + struct.pack("<HHIIHH", 1, 1, rate, rate * 2, 2, 16)
           + b"data" + len(pcm).to_bytes(4, "little"))
    path.write_bytes(hdr + pcm)


def tail_release_gain_t(traj, tail_s=TAIL_S, end_gain=TAIL_GAIN):
    """FE-AE-01 source_gain_t: cosine decay 1 -> end_gain over the last
    `tail_s` of each nucleus (frame grid = meta frames, 5 ms)."""
    cons = json.loads(
        Path("yueding_012_constraints.json").read_text(encoding="utf-8"))
    n = len(traj.frames)
    FRAME_MS = 5.0
    g = np.ones(n)
    for s in cons["syllables"]:
        nuc1_ms = (s["t0_s"] + s["initial"]["dur_s"]
                   + s["nucleus"]["dur_s"]) * 1000.0
        k1 = int(round(nuc1_ms / FRAME_MS))
        k0 = int(round((nuc1_ms - tail_s * 1000.0) / FRAME_MS))
        k0 = max(k0, 0)
        k1 = min(k1, n)
        if k1 - k0 < 2:
            continue
        x = np.linspace(0.0, 1.0, k1 - k0)
        g[k0:k1] = 1.0 - (1.0 - end_gain) * 0.5 * (1.0 - np.cos(np.pi * x))
    return [float(v) for v in g]


def render_variant(traj, name, params_update) -> dict:
    y, _buf, _st = render_traj(traj, f0_regime="song",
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


SHEET = """# 盲听表 — 压喉/气泡音轴（整曲：月定 012）

各条目唯一差异：{layer}。先逐项打分（1-5），再整体排序；填完才开 _key.json。

## 逐项评分（1=差 5=好）

| 代码 | 喉部放松度（不压不夹） | 气泡音/毛刺 | 自然度/像真人 | 生命力 | 干净度 | 备注 |
|:--|:--|:--|:--|:--|:--|:--|
{rows}

## 整体偏好排序（最偏好在前）

1.
2.
3.
4.

## 备注 / 伪影记录

（压喉、气泡音出现的位置、clicks、字音变形……逐条记代码）
"""


def package(items, rng) -> None:
    pkg = OUT / "pressed_axis"
    if pkg.exists():
        shutil.rmtree(pkg)
    pkg.mkdir(parents=True)
    rows = list(items)
    rng.shuffle(rows)
    key_rows, sheet_rows = [], []
    for code, it in zip(CODES, rows):
        dst = pkg / f"{code}.wav"
        shutil.copyfile(it["wav"], dst)
        assert sha16(dst) == it["sha16"]
        key_rows.append({"code": code, "config": it["name"],
                         "params": it["params"], "sha16": it["sha16"]})
        sheet_rows.append(f"| {code} |  |  |  |  |  |  |")
    Path(OUT / "pressed_axis_key.json").write_text(
        json.dumps({"package": "pressed_axis", "seed": SEED,
                    "note": "OWNER: judge first, open after the sheet "
                            "is complete", "key": key_rows},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    Path(pkg / "listening_sheet.md").write_text(
        SHEET.format(layer="声源 te 阶跃修复 ± 词尾释放（几何固定正典）",
                     rows="\n".join(sheet_rows)), encoding="utf-8")
    print("pressed_axis: 4 items ->", pkg)


def main() -> int:
    traj, rd_t, asp_t, _ = build_song_controls(
        store_path="sample_learner_store.json")
    # REQUIRED: stamp rd_t/asp_t onto meta — without it the renderer
    # never enters the LF-RD path (the Rosenberg fallback has no
    # te_step_legacy, silently equalizing the arms — caught by the
    # p1==p2 sha16 audit)
    traj = attach_controls(traj, rd_t, asp_t)
    n = len(traj.frames)
    meta = dict(traj.meta or {})
    # shared release envelope (arm switch multiplies it in)
    rel = tail_release_gain_t(traj)

    def with_gain(rel_on: bool):
        import copy
        t = copy.copy(traj)
        m = dict(meta)
        m["source_gain_t"] = (rel if rel_on else [1.0] * n)
        t.meta = m
        return t

    arms = {
        "p1_legacy_baseline": (with_gain(False),
                               {"lf_te_step_legacy": True}),
        "p2_tefix": (with_gain(False), {}),
        "p3_legacy_tail": (with_gain(True),
                           {"lf_te_step_legacy": True}),
        "p4_tefix_tail": (with_gain(True), {}),
    }
    renders = {k: render_variant(t, k, pu) for k, (t, pu) in arms.items()}
    Path(WAVDIR / "render_manifest.json").write_text(
        json.dumps({"date": datetime.now(timezone.utc).isoformat(),
                    "factorial": "te-repair x tail-release (2x2)",
                    "tail": {"span_s": TAIL_S, "end_gain": TAIL_GAIN},
                    "renders": renders}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    rng = random.Random(SEED)
    package([renders[k] for k in
             ("p1_legacy_baseline", "p2_tefix", "p3_legacy_tail",
              "p4_tefix_tail")], rng)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
