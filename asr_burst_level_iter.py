# -*- coding: utf-8 -*-
"""asr_burst_level_iter: ASR-judged burst level iteration.

Under the ASR-agent mandate (ruling 2026-10-26: ASR results ARE the gate
standard until 09:00), this sweeps the burst level on doubled-syllable stimuli
and lets the ASR decide which level makes the stops recognizable.

Levels: 0 / +6 / +12 dB on top of the registered EVENT_GAIN delivery.
Also probes: closure gap 30 ms vs 60 ms.

Run:  python -X utf8 asr_burst_level_iter.py
Out:  asr_burst_level_iter_out.json
"""
from __future__ import annotations

import itertools
import json
import os
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "asr_burst_level_iter_out.json")
STIM = os.path.join(BASE, "asr_burst_level_iter", "stim")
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

    os.makedirs(STIM, exist_ok=True)
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    def render_double(tok, place, asp, gain_db, gap_ms):
        traj = rar.build_cv_trajectory(
            {"id": tok, "class": "stop", "place": place, "aspirated": asp},
            a44, f0=385.0, place_posture=True, burst_gain_db=gain_db)
        y1, _b, _s = rar.render_traj(traj, f0_regime="385")
        y2, _b2, _s2 = rar.render_traj(traj, f0_regime="385")
        gap = np.zeros(int(gap_ms / 1000 * 44100))
        return np.concatenate([y1, gap, y2])

    model = Qwen3ASRModel.from_pretrained(QWEN_MODEL, dtype="float32",
                                          device_map="cpu", max_new_tokens=64)
    conditions = list(itertools.product([0, 6, 12], [30, 60]))
    rows = []
    for gain, gap_ms in conditions:
        for tok, jp, place, asp in STOPS:
            y = render_double(tok, place, asp, float(gain), gap_ms)
            name = f"itr_g{gain}_g{gap_ms}_{jp}.wav"
            write_wav(os.path.join(STIM, name), y)
            y16 = librosa.resample(y, orig_sr=44100, target_sr=16000)
            res = model.transcribe(audio=(y16, 16000), language="Cantonese")
            hyp = res[0].text.strip() if res else ""
            matched = [ch for ch in HOMOPHONES[jp] if ch in hyp]
            rows.append({"gain_db": gain, "gap_ms": gap_ms, "truth": jp,
                         "stim": name, "asr": hyp, "matched": matched,
                         "pass": bool(matched)})
            print(f"g{gain:+d} gap{gap_ms}: {jp} asr={hyp!r} "
                  f"-> {'PASS' if matched else 'NO MATCH'}", flush=True)

    # per-condition aggregation
    agg = {}
    for gain, gap_ms in conditions:
        sub = [r for r in rows
               if r["gain_db"] == gain and r["gap_ms"] == gap_ms]
        k = sum(1 for r in sub if r["pass"])
        agg[f"{gain:+d}dB/{gap_ms}ms"] = {
            "n": len(sub), "pass": k,
            "recognized": [r["truth"] for r in sub if r["pass"]],
            "transcriptions": [r["asr"] for r in sub]}
    best = max(agg.items(), key=lambda kv: kv[1]["pass"])
    out = {
        "stage": "ASR-judged burst level x closure-gap iteration",
        "date": "2026-10-27 (ASR-agent mandate until 09:00)",
        "conditions": agg,
        "best_condition": {"condition": best[0], **best[1]},
        "verdict": (f"BEST: {best[0]} with {best[1]['pass']}/{best[1]['n']} "
                    "recognized"
                    if best[1]["pass"] > 0 else
                    "NO CONDITION RECOGNIZED — the deficit is not level: "
                    "next hypothesis = the burst's spectral mapping into the "
                    "vowel (protocol §5)"),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\nper condition:")
    for c, st in agg.items():
        print(f"  {c}: {st['pass']}/{st['n']} -> {st['recognized']}")
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
