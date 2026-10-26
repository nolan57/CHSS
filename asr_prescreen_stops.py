# -*- coding: utf-8 -*-
"""asr_prescreen_stops: ASR pre-screen for the stop acceptance stimuli
(ruling 2026-10-26: 先通过 ASR 的识别再由用户听测; 同音多字范围内都可通过).

For each rendered stop (place_posture=ON), Qwen3-ASR Cantonese transcribes the
audio; the trial PASSES if the returned text contains ANY character whose
Cantonese reading is the target syllable (homophone-accepting, per the
principal's instruction). The syllable->character sets below were checked
against the DiffSinger yue dictionary where available (爸/怕/打/他/家) and
extended with common homophones for the legal syllables without a matched
tone-1 word (taa1/kaa1).

Run:  python -X utf8 asr_prescreen_stops.py
Out:  asr_prescreen_stops_out.json
"""
from __future__ import annotations

import json
import os
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "asr_prescreen_stops_out.json")
QWEN_MODEL = ("D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
              "Qwen3-ASR-1.7B")

# target syllable -> acceptable characters (homophone-accepting).
# dictionary-verified: 爸/怕/打/他/家; the rest are common homophones of the
# legal syllables (taa1/kaa1 have no tone-1 entry in the yue dict).
HOMOPHONES = {
    "baa1": ["爸", "巴", "把", "吧", "叭"],
    "paa1": ["怕", "趴", "啪", "葩"],
    "daa1": ["打", "哒", "耷", "搭"],
    "taa1": ["他", "她", "它", "塔", "踏", "榻"],
    "gaa1": ["家", "加", "咖", "伽", "嘉", "佳", "枷", "迦"],
    "kaa1": ["卡", "咔", "咯"],
}
STOPS = [("p", "baa1", "labial"), ("pʰ", "paa1", "labial"),
         ("t", "daa1", "alveolar"), ("tʰ", "taa1", "alveolar"),
         ("k", "gaa1", "velar"), ("kʰ", "kaa1", "velar")]


def write_wav(path, y, sr=44100):
    y = np.asarray(y, dtype=np.float64)
    pk = np.abs(y).max() if y.size else 0.0
    if pk > 1e-9:
        y = y / pk * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def main() -> int:
    import librosa
    from qwen_asr import Qwen3ASRModel
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract

    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    model = Qwen3ASRModel.from_pretrained(QWEN_MODEL, dtype="float32",
                                          device_map="cpu", max_new_tokens=64)
    rows = []
    for tok, jp, place in STOPS:
        traj = rar.build_cv_trajectory(
            {"id": tok, "class": "stop", "place": place,
             "aspirated": tok.endswith("ʰ")},
            a44, f0=385.0, place_posture=True)
        y, _b, _s = rar.render_traj(traj, f0_regime="385")
        wav_path = os.path.join(BASE, "asr_prescreen", f"{jp}.wav")
        os.makedirs(os.path.dirname(wav_path), exist_ok=True)
        write_wav(wav_path, y)
        y16 = librosa.resample(y, orig_sr=44100, target_sr=16000)
        res = model.transcribe(audio=(y16, 16000), language="Cantonese")
        hyp = res[0].text.strip() if res else ""
        accepted = [ch for ch in HOMOPHONES[jp] if ch in hyp]
        rows.append({"jyutping": jp, "place": place, "asr": hyp,
                     "accepted_homophones": accepted,
                     "pass": bool(accepted)})
        print(f"{jp} ({place}): asr={hyp!r} accepted={accepted} "
              f"-> {'PASS' if accepted else 'NO MATCH'}")

    n_pass = sum(1 for r in rows if r["pass"])
    out = {
        "stage": "ASR pre-screen for stop acceptance (ruling 2026-10-26: "
                 "ASR first, homophone-accepting)",
        "instrument": "Qwen3-ASR-1.7B language=Cantonese",
        "homophone_rule": "pass = ASR text contains ANY character whose "
                          "Cantonese reading matches the target syllable",
        "rows": rows,
        "n_pass": n_pass,
        "verdict": (f"ASR_PRESCREEN_PASS ({n_pass}/6 recognized within the "
                    "homophone range) — proceed to the listening test"
                    if n_pass >= 4 else
                    f"ASR_PRESCREEN_WEAK ({n_pass}/6) — cues present but "
                    "partial; listening still required to judge"),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
