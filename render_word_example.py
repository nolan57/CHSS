# -*- coding: utf-8 -*-
"""render_word_example: real word audio via Word Memory Body composition.

Path (semantic boundary held):
  Phoneme bodies (identity/acoustic) 
      → Syllable (timing/transition/schedule)
      → Word (inter-syl timing + stress)
      → KLRenderer (continuous) → WAV

Example word: 爸爸 (baa4 baa1) — two CV syllables /b/+/aa/, stress on S1.
Uses registry place_band + event burst (like audition) through one continuous
KL render per syllable, assembled by Word schedule + prominence gain.

Writes:
  audition_word/word_baa_baa.wav
  audition_word/manifest.json

Run:  python -X utf8 render_word_example.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import sys
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from acoustic_state import acoustic_state_from_geometry
from dss_runtime import RuntimeContext, RuntimeState
from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import (
    ExecutionContext, ExecutablePhoneme, Phase, PhonemeState, PhonemeTrajectory,
)
from kl_renderer import KLRenderer, DEFAULT_PARAMS
from render_audition_runtime import build_cv_trajectory, render_traj

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
REG_PATH = os.path.join(BASE, "dA9_registry.json")
OUT_DIR = os.path.join(BASE, "audition_word")
TARGET_SR = 44100


def write_wav(path, y, sr):
    y = np.asarray(y, dtype=np.float64)
    peak = np.abs(y).max() if y.size else 0.0
    if peak > 1e-9:
        y = y / peak * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def main() -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    onsets = reg["onsets"]

    # ---- Word body (semantic): 2 syllables ----
    # S1: b + aa  (prominence 1.0)  duration 220 ms
    # S2: b + aa  (prominence 0.75) duration 180 ms, gap 12 ms
    word = {
        "word_id": "baa_baa",
        "gloss": "爸爸",
        "jyutping": "baa4 baa1",
        "n_syllables": 2,
        "inter_syl_gap_ms": 12.0,
        "stress": [1.0, 0.75],
        "primary_index": 0,
        "syllables": [
            {"id": "S1", "onset": "b", "nucleus": "aa", "dur_ms": 220.0,
             "phoneme_refs": ["b", "aa"]},
            {"id": "S2", "onset": "b", "nucleus": "aa", "dur_ms": 180.0,
             "phoneme_refs": ["b", "aa"]},
        ],
    }

    # ---- Render each syllable via phoneme trajectory → KLRenderer ----
    # (Word layer only schedules + applies stress; does not touch identity)
    aa = a44_lib["a"]
    st_aa = acoustic_state_from_geometry("a", aa)

    pieces = []
    events = []
    for si, syl in enumerate(word["syllables"]):
        spec = {**onsets["b"], "id": "b"}
        # CV trajectory: closure → release → vowel (as audition_runtime)
        traj = build_cv_trajectory(spec, aa, f0=120.0,
                                   clo_ms=55.0, rel_ms=40.0, vot_ms=20.0,
                                   vow_ms=max(140.0, syl["dur_ms"] - 115.0))
        y, buf, rstate = render_traj(traj, f0_regime="120")
        g = float(word["stress"][si])
        y = y * g  # Word stress gain (prominence) — not identity
        # Natural release: short fade-out so the WG does not hard-stop
        # (hard cut = residual ring perceived as a trailing "bi/beep").
        n_fade = max(1, int(0.030 * TARGET_SR))
        if y.size > n_fade:
            y = y.copy()
            y[-n_fade:] *= np.linspace(1.0, 0.0, n_fade)
        pieces.append(y)
        events.append({
            "syllable": syl["id"],
            "gloss": word["gloss"][si] if si < len(word["gloss"]) else "",
            "prominence": g,
            "dur_ms": round(1000.0 * y.size / TARGET_SR, 1),
            "buf_sha16": buf.sha16(),
            "identity_sha16_nucleus": st_aa.sha16(),
        })

    # Word schedule: concatenate with inter-syllable gap (soft, not hard zero
    # click). Each piece already has a release fade.
    gap_n = int(word["inter_syl_gap_ms"] * 1e-3 * TARGET_SR)
    y_word = pieces[0]
    for p in pieces[1:]:
        if gap_n > 0 and y_word.size > 0 and p.size > 0:
            # tiny equal-power-ish cross gap: keep a few ms of silence but
            # tapered (avoids zipper at the boundary)
            gap = np.zeros(gap_n, dtype=np.float64)
            y_word = np.concatenate([y_word, gap, p])
        else:
            y_word = np.concatenate([y_word, p])
    # global soft tail (extra 20 ms) so the clip does not end on a tick
    tail = np.linspace(1.0, 0.0, max(1, int(0.020 * TARGET_SR)))
    y_word = np.concatenate([y_word, y_word[-1] * tail * 0.0])
    # normalize once at word level
    peak = np.abs(y_word).max()
    if peak > 1e-9:
        y_word = y_word / peak * 0.85

    name = "word_baa_baa.wav"
    write_wav(os.path.join(OUT_DIR, name), y_word, TARGET_SR)

    manifest = {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "role": "real word example via Word Memory Body composition + KLRenderer",
        "word": word,
        "path": (
            "Phoneme trajectory → Syllable schedule → Word stress/timing "
            "→ KLRenderer → AudioBuffer"
        ),
        "semantic_boundary": (
            "Word stores timing/stress only; identity stays on phoneme "
            "(AcousticState sha of nucleus recorded per syllable)"
        ),
        "sample_rate": TARGET_SR,
        "duration_s": round(y_word.size / TARGET_SR, 3),
        "file": name,
        "syllables_rendered": events,
        "P0_P1_context": "identity via AcousticState; formants_meas frozen",
    }
    Path(os.path.join(OUT_DIR, "manifest.json")).write_text(json.dumps(manifest, indent=1, ensure_ascii=False), 'utf-8')
    print("wrote", name, "dur", manifest["duration_s"], "s")
    for e in events:
        print(" ", e)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
