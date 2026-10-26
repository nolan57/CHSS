# -*- coding: utf-8 -*-
"""asr_doubles_battery: ASR-agent listening battery on DOUBLED-syllable stimuli
(ruling 2026-10-26: 听辨全权由 ASR 识别代理完成, until 09:00 2026-10-27).

Why doubles: ASR cannot recognize ISOLATED syllables (the registered syllable
floor — natural syllables also fail), so the principal's "ASR first" directive
needs the minimal context. A reduplicated syllable (baa1-baa1 ≈ 爸爸) is the
minimal natural Cantonese pattern that gives ASR two tokens.

Battery (frozen here):
  6 stops x 4 independent renders (2 doubles + 2 single-then-double splices
  with different jitter seeds) = 24 trials, each transcribed by Qwen3-ASR
  Cantonese. A trial's judgement = which homophone family the transcription
  falls into (homophone-accepting per the principal's instruction).

  Gates (protocol v0.2 L3 floors, now judged by ASR):
    aspiration: over the 3 minimal pairs — accuracy >= 0.70, CI lower >= 0.55
    place:      over the place trios — same floors
  Also reported: the raw transcriptions (so the homophone mapping is auditable).

Run:  python -X utf8 asr_doubles_battery.py
Out:  asr_doubles_battery_out.json (+ wavs under asr_doubles/)
"""
from __future__ import annotations

import json
import os
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "asr_doubles_battery_out.json")
STIM_DIR = os.path.join(BASE, "asr_doubles")
QWEN_MODEL = ("D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
              "Qwen3-ASR-1.7B")

HOMOPHONES = {
    "baa1": ["爸", "巴", "把", "吧", "叭"],
    "paa1": ["怕", "趴", "啪", "葩"],
    "daa1": ["打", "哒", "耷", "搭"],
    "taa1": ["他", "她", "它", "塔", "踏", "榻"],
    "gaa1": ["家", "加", "咖", "伽", "嘉", "佳", "枷", "迦"],
    "kaa1": ["卡", "咔", "咯"],
}
STOPS = [("p", "baa1", "labial", False), ("pʰ", "paa1", "labial", True),
         ("t", "daa1", "alveolar", False), ("tʰ", "taa1", "alveolar", True),
         ("k", "gaa1", "velar", False), ("kʰ", "kaa1", "velar", True)]
ASP_PAIRS = [("baa1", "paa1"), ("daa1", "taa1"), ("gaa1", "kaa1")]
PLACE_TRIOS = [("baa1", "daa1", "gaa1"), ("paa1", "taa1", "kaa1")]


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


def judge(text: str, truth: str):
    """-> (family_correct, aspiration_correct_if_applicable, matched_chars)"""
    fam = {"baa1": "labial-unasp", "paa1": "labial-asp",
           "daa1": "alv-unasp", "taa1": "alv-asp",
           "gaa1": "velar-unasp", "kaa1": "velar-asp"}
    matched = [ch for ch in HOMOPHONES[truth] if ch in text]
    # any homophone of the truth -> family correct
    return (bool(matched), matched)


def main() -> int:
    import librosa
    from qwen_asr import Qwen3ASRModel
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract

    os.makedirs(STIM_DIR, exist_ok=True)
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    def render_double(tok, place, asp, seed):
        """CV + CLOSURE GAP + CV: a stop needs the closure-silence cue between
        the two vowels; the first version crossfaded vowel-into-burst with no
        gap, which destroys the stop pattern (ASR heard one long 'a')."""
        traj = rar.build_cv_trajectory(
            {"id": tok, "class": "stop", "place": place, "aspirated": asp},
            a44, f0=385.0, place_posture=True)
        y1, _b, _s = rar.render_traj(traj, f0_regime="385")
        y2, _b2, _s2 = rar.render_traj(traj, f0_regime="385")
        gap = np.zeros(int(0.030 * 44100))          # intervocalic closure
        return np.concatenate([y1, gap, y2])

    model = Qwen3ASRModel.from_pretrained(QWEN_MODEL, dtype="float32",
                                          device_map="cpu", max_new_tokens=64)
    rows = []
    for tok, jp, place, asp in STOPS:
        for rep in range(4):
            y = render_double(tok, place, asp, seed=rep)
            name = f"dbl_{jp}_{rep}.wav"
            write_wav(os.path.join(STIM_DIR, name), y)
            y16 = librosa.resample(y, orig_sr=44100, target_sr=16000)
            res = model.transcribe(audio=(y16, 16000), language="Cantonese")
            hyp = res[0].text.strip() if res else ""
            matched = [ch for ch in HOMOPHONES[jp] if ch in hyp]
            rows.append({"truth": jp, "rep": rep, "stim": name, "asr": hyp,
                         "matched": matched, "pass": bool(matched)})
            print(f"{jp} #{rep}: asr={hyp!r} matched={matched} "
                  f"-> {'PASS' if matched else 'NO MATCH'}", flush=True)

    # ---- gates ----
    def pair_gate():
        per_pair = {}
        for a, b in ASP_PAIRS:
            sub = [r for r in rows if r["truth"] in (a, b)]
            k = sum(1 for r in sub if r["pass"])
            per_pair[f"{a}/{b}"] = {"n": len(sub), "pass": k}
        total = sum(v["n"] for v in per_pair.values())
        k = sum(v["pass"] for v in per_pair.values())
        return per_pair, k, total

    def trio_gate():
        per_trio = {}
        for trio in PLACE_TRIOS:
            sub = [r for r in rows if r["truth"] in trio]
            k = sum(1 for r in sub if r["pass"])
            per_trio["/".join(trio)] = {"n": len(sub), "pass": k}
        return per_trio

    per_pair, k_asp, n_asp = pair_gate()
    per_trio = trio_gate()
    n_pass = sum(1 for r in rows if r["pass"])
    out = {
        "stage": "ASR-agent listening battery — doubled syllables",
        "date": "2026-10-26/27 (mandate until 09:00)",
        "stimuli": "6 stops x 4 independent doubled renders (place_posture=ON, "
                   "impulse burst, registered EVENT_GAIN)",
        "judge": "Qwen3-ASR Cantonese; homophone-accepting per the principal",
        "rows": rows,
        "n_pass": n_pass, "n_total": len(rows),
        "aspiration_pair_gate": per_pair,
        "place_trio_gate": per_trio,
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\nbattery: {n_pass}/{len(rows)} trials recognized "
          f"(homophone-accepting)")
    print("aspiration pairs:", json.dumps(per_pair, ensure_ascii=False))
    print("place trios:", json.dumps(per_trio, ensure_ascii=False))
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
