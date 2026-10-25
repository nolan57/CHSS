# -*- coding: utf-8 -*-
"""DR-2 Path A — pre-trained model one-shot inference (v2.4 §5.11 parallel path).

Registered BEFORE measurement (study DR §16.1; change text §5.11 "Example
approved parallel paths"). Purpose: independent information gain during the
trained-v1 training period — does a pre-trained singing synthesis model
(DiffSinger Cantonese voicebank, ONNX chain: variance B rhythm/pitch ->
variance A breathiness/voicing -> acoustic (rectified flow, depth 0.6) ->
NSF-HiFiGAN) carry word-level identity on the SAME Phase-B sequences where
every DSS arm scores 0? Go/no-go (bounded scope per §5.11): any real-character
output at all.

Stimuli: the 7 registered Phase-B sequences (爸侶再 excluded — 再 not in the
certified set), one note G4 (392 Hz, flat — mirroring the Phase-B flat-F0
instrument), 0.45 s per syllable, durations PREDICTED by the variance model
(the same voicebank used by _tools/render_test_song.py; production bank,
frozen). No training, no weight changes, frozen list untouched.

Baseline for comparison: the §7.10.6 ablation arms (PROD re-anchor 0/7,
CAL-bank 0/7) and the Phase-B original instrument (0/8).

Run:  python -X utf8 dr2_path_a_inference.py   (CPU; ~5-10 min incl. ASR)
Out:  dr2_path_a_out.json; wavs sf_audit_dr2v0/pathA_seq*.wav (local)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

DIFFSINGER = Path(r"D:\Docs\DiffSinger")
BANK = DIFFSINGER / "artifacts" / "cantonese_voicebank"
OUT_JSON = os.path.join(BASE, "dr2_path_a_out.json")
WAV_DIR = os.path.join(BASE, "sf_audit_dr2v0")
QWEN_MODEL = ("D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
              "Qwen3-ASR-1.7B")
SR = 44100

# the 7 registered Phase-B sequences (§7.10.6; 爸侶再 excluded)
SEQS = ["回拋兆", "回拋侶", "得不拋", "回做侶", "兆不地", "回波不", "地拋做"]
SYL_S = 0.45
SP_S = 0.10
NOTE = "G4"          # 392 Hz, flat — mirrors the Phase-B flat-F0 instrument


def load_dict() -> dict:
    d = {}
    for line in (BANK / "dictionary-yue.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" in line:
            continue
        parts = line.split()
        if len(parts) >= 2:
            d[parts[0]] = parts[1:]
    return d


def build_param(seq: str, char2ph: dict) -> dict:
    words = ["SP"] + list(seq) + ["SP"]
    ph_list = []
    ph_num = []
    for w in words:
        if w == "SP":
            ph = ["SP"]
        else:
            ph = list(char2ph[w])
        ph_list.extend(ph)
        ph_num.append(len(ph))
    n_words = len(words)
    note_seq = "rest " + " ".join([NOTE] * (n_words - 2)) + " rest"
    note_dur = f"{SP_S:.3f} " + " ".join([f"{SYL_S:.3f}"] * (n_words - 2)) + f" {SP_S:.3f}"
    return {
        "ph_seq": " ".join(ph_list),
        "ph_num": " ".join(str(x) for x in ph_num),
        "word_seq": " ".join(words),
        "note_seq": note_seq,
        "note_dur": note_dur,
        "note_slur": " ".join(["0"] * n_words),
        "lang": "yue",
        "spk": "cantonese",
    }


def main() -> int:
    os.makedirs(WAV_DIR, exist_ok=True)
    import wave

    import numpy as np

    sys.path.insert(0, str(BANK))
    from runner import VoicebankRunner, save_wav  # noqa: E402

    char2ph = load_dict()
    missing = [c for s in SEQS for c in s if c not in char2ph]
    assert not missing, f"dictionary missing: {missing}"

    runner = VoicebankRunner(BANK / "dsconfig.yaml", device="cpu")
    rows = []
    for i, seq in enumerate(SEQS):
        param = build_param(seq, char2ph)
        wav, info = runner.synth_segment(param)
        wav = np.asarray(wav, dtype=np.float64)
        wav = wav / max(float(np.max(np.abs(wav))), 1e-9) * 0.85
        out = Path(WAV_DIR) / f"pathA_seq{i}.wav"
        save_wav(out, wav, SR)
        rows.append({"seq": seq, "truth": seq, "wav": out.name,
                     "seconds": info["seconds"], "frames": info["frames"]})
        print(f"[{seq}] rendered {info['seconds']}s")

    # Gate-1 instrument: Qwen3-ASR Cantonese (same as all DR-2 word-level reads)
    from gate1_asr_baseline import cer
    from qwen_asr import Qwen3ASRModel
    import librosa
    model = Qwen3ASRModel.from_pretrained(QWEN_MODEL, dtype="float32",
                                          device_map="cpu", max_new_tokens=64)
    for r in rows:
        y, sr = librosa.load(Path(WAV_DIR) / r["wav"], sr=16000, mono=True)
        res = model.transcribe(audio=(y, sr), language="Cantonese")
        hyp = res[0].text.strip() if res else ""
        e = int(cer(r["truth"], hyp))
        r["asr"] = hyp
        r["char_errors"] = e
        r["char_rate"] = round(1.0 - e / len(r["truth"]), 3)

    any_char = any(r["char_rate"] > 0 for r in rows)
    go_no_go = ("PATH_A_GO — real characters carried by the pre-trained chain"
                if any_char else
                "PATH_A_NO_GO — no real characters (instrument/chain defect?)")
    out = {
        "stage": "DR-2 Path A — pre-trained model one-shot inference "
                 "(v2.4 §5.11 parallel path)",
        "date": "2026-10-25",
        "authority": "docs/architecture/"
                     "DSS_Decision_Record_and_Complete_Experiment_Specification_"
                     "v2.4_20261025.md §5.11; study DR §16.1",
        "model": {
            "bank": str(BANK),
            "chain": "variance B (dur+pitch, rectified flow 40 steps) -> "
                     "variance A (breathiness+voicing) -> acoustic (depth 0.6, "
                     "20 steps) -> NSF-HiFiGAN; CPU inference",
            "stimuli": "7 Phase-B sequences, one note G4 (392 Hz) flat, "
                       "0.45 s/syllable, durations PREDICTED by the variance "
                       "model; no training, no weight changes",
            "asr": "Qwen3-ASR-1.7B language=Cantonese (the Gate-1 instrument)",
        },
        "go_no_go_rule": "any real-character output at all (§5.11 bounded scope)",
        "rows": rows,
        "any_char": bool(any_char),
        "go_no_go": go_no_go,
        "baselines": {
            "phaseB_original": "0/8 (word_gate1_phaseB_out.json)",
            "ablation_PROD_reanchor": "0/7 (dr2_v0_ablation_out.json)",
            "ablation_CAL_bank": "0/7 (dr2_v0_ablation_out.json)",
        },
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("Path A — summary")
    for r in rows:
        print(f"  {r['seq']}: asr={r['asr']!r} rate={r['char_rate']}")
    print("VERDICT:", go_no_go)
    print(f"evidence -> {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
