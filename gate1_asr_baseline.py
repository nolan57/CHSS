# -*- coding: utf-8 -*-
"""gate1_asr_baseline — Entry-Spec Gate 1 objective baseline for the FROZEN
render state (head pinned at commit time; renders already on disk).

Instrument (Entry Specification section 4):
  ASR  = speech_seaco_paraformer_large zh-cn (local:
         D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/
         speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch)
         via funasr — offline, model path/version recorded below.
  MCD = mel-cepstral distortion vs the per-vowel natural reference spans
         (the same sha-pinned sf_audit_a1 spans; cross-speaker caveat
         carried — MCD is recorded as a BASELINE ANCHOR for future A/B,
         never as an absolute quality verdict).

Stimulus set = the FROZEN listening state: the JUI base (5 units, natF0
renders) + JUI wave2 (9 units, 385 Hz renders) DSS stimuli; ground truth =
the unit characters. Per-character confusion detail answers: does the
e/i->a axis appear at the ASR layer too?

Gate 1 pass rule (Entry Spec): word/char recognition >= 0.85 to enter
Gate 2. NOTE: Paraformer is a MANDARIN model hearing CANTONESE syllables —
its absolute accuracy understates Cantonese correctness; the honest use is
(a) the frozen-state anchor for future A/B (same instrument both sides) and
(b) the CONFUSION STRUCTURE (which errors, not how many). Recorded as such.
"""
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
GT = "rq_gt_pair"
QWEN_MODEL = ("D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
             "Qwen3-ASR-1.7B")
ASR_MODEL = ("D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
             "speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch")  # secondary
NAT_DIR = "sf_audit_a1"
OUT = "gate1_asr_baseline_out.json"

# frozen stimulus inventory: (label, wav, truth_char, vowel/onset notes)
STIM = []
base_keys = json.load(open(os.path.join(GT, "l6_jui01_keys", "l6_jui01_keys.json"), encoding="utf-8"))
for name, st in base_keys["stimuli"].items():
    if st.get("kind") == "dss":
        STIM.append(("base", os.path.join(GT, "l6_jui01", name), st["character"], st["unit_id"]))
w2_keys = json.load(open(os.path.join(GT, "l6_jui01_wave2_keys", "l6_jui01_wave2_keys.json"), encoding="utf-8"))
for name, st in w2_keys["stimuli"].items():
    if st.get("kind") == "dss":
        STIM.append(("wave2", os.path.join(GT, "l6_jui01_wave2", name), st["character"], st["unit_id"]))


def cer(ref, hyp):
    """character-level error detail between truth char and hypothesis."""
    r, h = list(ref), list(hyp)
    d = np.zeros((len(r) + 1, len(h) + 1), dtype=int)
    for i in range(len(r) + 1):
        d[i][0] = i
    for j in range(len(h) + 1):
        d[0][j] = j
    for i in range(1, len(r) + 1):
        for j in range(1, len(h) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1,
                          d[i - 1][j - 1] + (r[i - 1] != h[j - 1]))
    return d[-1][-1]


def mcd(ref_y, hyp_y, sr=16000):
    """Standard MCD via pyworld mcep (alpha=0.41 @16k, dim 24, exclude c0)."""
    import pyworld as pw
    def mcep(y):
        f0, t = pw.harvest(y, sr)
        f0 = pw.stonemask(y, f0, t, sr)
        mc = pw.code_spectral_envelope(
            pw.cheaptrick(y, f0, t, sr), sr, 24)
        return mc[:, 1:]  # exclude c0
    a, b = mcep(ref_y), mcep(hyp_y)
    n = min(a.shape[0], b.shape[0])
    d = a[:n] - b[:n]
    return float((10.0 / np.log(10.0)) * np.sqrt(2.0 * np.sum(d ** 2, axis=1)).mean())


def main():
    # PRIMARY (principal ruling 2026-10-25): Qwen3-ASR-1.7B language=Cantonese
    # via the official qwen_asr package (loads the original thinker.* checkpoint
    # natively; language name "Cantonese" — "yue" is rejected by the API).
    import numpy as np
    import librosa
    from qwen_asr import Qwen3ASRModel
    model = Qwen3ASRModel.from_pretrained(QWEN_MODEL, dtype="float32",
                                          device_map="cpu", max_new_tokens=64)
    rows = []
    for src, wav, truth, unit in STIM:
        y, sr = librosa.load(wav, sr=16000, mono=True)
        res = model.transcribe(audio=(y, sr), language="Cantonese")
        hyp = res[0].text.strip() if res else ""
        e = int(cer(truth, hyp))
        rows.append({"src": src, "wav": os.path.basename(wav), "unit": unit,
                     "truth": truth, "asr": hyp, "char_errors": e,
                     "correct": e == 0 and len(hyp) > 0})
    correct = sum(1 for r in rows if r["correct"])
    # per-truth confusion table
    conf = {}
    for r in rows:
        conf.setdefault(r["truth"], []).append(r["asr"] or "(empty)")
    # MCD anchor vs natural spans (vowel units only; base package)
    import librosa
    from analyze_be385_slip import read_wav
    nat = {}
    import glob
    for v in "aiueo":
        for p in sorted(glob.glob(os.path.join(NAT_DIR, f"nat_{v}_*.wav"))):
            y, sr = read_wav(p)
            nat.setdefault(v, []).append(librosa.resample(np.asarray(y, dtype=np.float64),
                                                          orig_sr=sr, target_sr=16000))
    mcd_rows = []
    for r in rows:
        if r["src"] != "base":
            continue
        v = {"a": "a", "i": "i", "u": "u", "e": "e", "o": "o"}.get(r["truth"])
        # map unit->vowel via unit_id suffix (jui_ba->a ...)
        uid_v = {"jui_ba": "a", "jui_di": "i", "jui_bu": "u", "jui_de": "e", "jui_bo": "o"}.get(r["unit"])
        if uid_v and nat.get(uid_v):
            y, sr = read_wav(os.path.join(GT, "l6_jui01", r["wav"]))
            y16 = librosa.resample(np.asarray(y, dtype=np.float64), orig_sr=sr, target_sr=16000)
            vals = [mcd(n, y16) for n in nat[uid_v]]
            mcd_rows.append({"unit": r["unit"], "truth": r["truth"],
                             "mcd_db_mean": round(float(np.mean(vals)), 2)})
    out = {
        "gate": "Entry-Spec Gate 1 — frozen-state ASR/MCD baseline",
        "model": {"path": QWEN_MODEL, "type": "Qwen3-ASR-1.7B language=Cantonese (official qwen_asr pkg)",
                  "framework": f"qwen-asr {__import__('qwen_asr').__version__ if hasattr(__import__('qwen_asr'),'__version__') else '0.0.6'}",
                  "secondary": ASR_MODEL + " (paraformer zh-cn, kept for record)",
                  "caveat": "Mandarin model hearing Cantonese syllables — absolute "
                            "accuracy understates Cantonese correctness; honest use "
                            "= frozen A/B anchor + confusion STRUCTURE"},
        "n_stimuli": len(rows),
        "char_recognition_rate": round(correct / len(rows), 4),
        "gate1_threshold": 0.85,
        "gate1_pass": bool(correct / len(rows) >= 0.85),
        "rows": rows,
        "confusion_by_truth": {k: sorted(set(v)) for k, v in conf.items()},
        "mcd_baseline_anchor": mcd_rows,
        "mcd_note": "cross-speaker caveat carried; anchor for future A/B only",
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", OUT)
    print(f"char recognition: {correct}/{len(rows)} = {correct/len(rows):.3f} "
          f"(gate1 {'PASS' if out['gate1_pass'] else 'FAIL — expected for the frozen defective state'})")
    for r in rows:
        print(f"  {r['src']:5} {r['unit']:14} truth={r['truth']} asr={r['asr']!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
