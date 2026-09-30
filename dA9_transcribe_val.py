# -*- coding: utf-8 -*-
"""Transcribe the 3 D-A9 val clips with SoulX-Singer's LyricTranscriber
(Qwen3-ASR-1.7B + Qwen3-ForcedAligner-0.6B, language=Cantonese).
Run with the soulxsinger conda env python from D:/Docs/SoulX-Singer.
Writes D:/Docs/SS/DSS_project/dA9_val_text.json
"""
import json
import os
import sys
import time

os.chdir(r"D:\Docs\SoulX-Singer")
sys.path.insert(0, r"D:\Docs\SoulX-Singer")

import librosa  # noqa: E402
from preprocess.tools.lyric_transcription import LyricTranscriber  # noqa: E402

CLIPS = [r"D:\Docs\dataset-tools\datasets\clips\1986-11_024.wav",
         r"D:\Docs\dataset-tools\datasets\clips\1986-11_026.wav",
         r"D:\Docs\dataset-tools\datasets\clips\1986-11_027.wav"]
OUT = r"D:\Docs\SS\DSS_project\dA9_val_text.json"


class _CPUTranscriber(LyricTranscriber):
    pass


def main():
    tr = LyricTranscriber(
        asr_model_path=r"pretrained_models/SoulX-Singer-Preprocess/Qwen3-ASR-1.7B",
        aligner_model_path=r"pretrained_models/SoulX-Singer-Preprocess/Qwen3-ForcedAligner-0.6B",
        device="cpu", verbose=True)
    out = {}
    for wav in CLIPS:
        clip = os.path.splitext(os.path.basename(wav))[0]
        t0 = time.time()
        words, durs = tr.process(wav, language="Cantonese")
        out[clip] = {"words": list(words),
                     "durs": [round(float(d), 4) for d in durs],
                     "elapsed_s": round(time.time() - t0, 1)}
        print(f"[{clip}] {len(words)} words in {out[clip]['elapsed_s']}s: "
              f"{''.join(map(str, words))[:80]}", flush=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("saved", OUT)


if __name__ == "__main__":
    main()
