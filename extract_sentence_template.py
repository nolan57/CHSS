# -*- coding: utf-8 -*-
"""extract_sentence_template: derive sentence prosody templates from REAL
native Cantonese recordings (principal ruling 2026-10-30: 不要尝试凭想象去
提高句子的听感，而必须以某个样本作为模板).

For a polyu_daily sentence clip (native speaker, standard pronunciation):
  1. ForcedAligner (Qwen3-ForcedAligner-0.6B, the sanctioned instrument)
     aligns the sentence text -> per-SYLLABLE time spans
  2. librosa.pyin -> F0(t) on a 5 ms grid (unvoiced gaps filled by
     nearest-voiced carry; the synthesizer re-phonates)
  3. RMS envelope on the same grid, smoothed, normalized to max = 1

The template drives build_sentence(template=...): per-syllable DURATIONS,
the F0 CONTOUR and the AMPLITUDE ENVELOPE are measured from the sample;
the certified geometry (identity) stays ours. No learning, no imagined
parameters.

Usage:
  python -X utf8 extract_sentence_template.py   # both renderable sentences
Out:  sentence_templates.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

MANIFEST = os.path.join(BASE, "data_pipeline", "polyu_daily", "manifest.json")
AUDIO_DIR = os.path.join(BASE, "data_pipeline", "polyu_daily", "audio")
OUT = os.path.join(BASE, "sentence_templates.json")
FRAME_MS = 5.0
SR = 44100

QFA = ("D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
       "Qwen3-ForcedAligner-0.6B")

# the two corpus sentences fully renderable with certified finals +
# supported nasal codas (screened 2026-10-30)
TARGETS = ["你係邊個", "你喺邊度"]


def main() -> int:
    import librosa
    from qwen_asr import Qwen3ForcedAligner

    m = json.load(open(MANIFEST, encoding="utf-8"))
    entries = {it["text"].rstrip("？?。！"): it for it in m["items"]
               if it.get("role") == "sentence"}

    aligner = Qwen3ForcedAligner.from_pretrained(QFA, dtype="float32",
                                                 device_map="cpu")
    hop = int(FRAME_MS / 1000 * SR)

    templates = {}
    for text in TARGETS:
        it = entries[text]
        path = os.path.join(AUDIO_DIR, it["file"])
        y, _ = librosa.load(path, sr=SR, mono=True)
        dur_s = y.size / SR
        n_frames = int(round(dur_s / (FRAME_MS / 1000)))

        # 1. syllable alignment (strip punctuation for the aligner)
        toks = list(aligner.align(audio=(librosa.load(path, sr=16000,
                                                        mono=True)[0],
                                         16000),
                                  text=text, language="Cantonese")[0])
        spans = [{"char": t.text, "t0": float(t.start_time),
                  "t1": float(t.end_time)} for t in toks]

        # 2. F0(t)
        f0, vflag, _ = librosa.pyin(
            y, fmin=100.0, fmax=500.0, sr=SR, frame_length=2048,
            hop_length=hop, center=False)
        f0 = np.nan_to_num(np.asarray(f0, dtype=np.float64), nan=0.0)
        if f0.size < n_frames:      # pad by carry
            f0 = np.pad(f0, (0, n_frames - f0.size), mode="edge")
        f0 = f0[:n_frames]
        # carry last voiced value over unvoiced gaps (synth re-phonates)
        f0c = f0.copy()
        last = 0.0
        for i in range(n_frames):
            if f0c[i] > 0:
                last = f0c[i]
            elif last > 0:
                f0c[i] = last
        # 25 ms median filter: pyin octave/transitions artefacts produced
        # 95 Hz frame jumps; the LF phase-continuous source turns those into
        # audible sub-octave warble (2026-10-31 diagnosis, 35 frames < 130 Hz
        # in the render vs template min 177 Hz). Median filtering is
        # measurement hygiene, not prosody invention.
        from scipy.signal import medfilt
        nz = f0c > 0
        if nz.sum() > 5:
            f0c[nz] = medfilt(f0c[nz], kernel_size=5)

        # 3. RMS envelope (5 ms frames, hann, normalized)
        rms = librosa.feature.rms(y=y, frame_length=hop * 2, hop_length=hop,
                                  center=False)[0]
        rms = rms[:n_frames]
        if rms.size < n_frames:
            rms = np.pad(rms, (0, n_frames - rms.size), mode="edge")
        ns = max(3, int(0.020 * SR) | 1)
        kern = np.hanning(ns)
        kern = kern / kern.sum()
        env = np.convolve(rms, kern, mode="same")
        env = env / max(float(env.max()), 1e-12)

        templates[text] = {
            "source": "polyu_daily (native standard-pronunciation clip)",
            "file": it["file"], "text": text,
            "jyutping": it["jyutping"], "duration_s": round(dur_s, 4),
            "frame_ms": FRAME_MS, "n_frames": n_frames,
            "syllables": spans,
            "f0_t": [round(float(x), 2) for x in f0c],
            "energy_t": [round(float(x), 4) for x in env],
            "f0_median": round(float(np.median(f0c[f0c > 0])), 2),
        }
        print(f"{text}: {dur_s:.2f}s, {len(spans)} syllables "
              f"({[s['char'] for s in spans]}), F0 med "
              f"{templates[text]['f0_median']} Hz", flush=True)

    json.dump(templates, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
