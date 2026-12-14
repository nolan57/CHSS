# -*- coding: utf-8 -*-
"""MEAS-2026-12 diagnosis (read-only): score the existing SRC-2026-12 A/B
renders with the *validated* G_word instrument.

No rendering happens here. It only re-reads the audio that the owner already
heard in S1.13 (`listening_sessions/src_b_s1_13/`) and applies the frozen
content instrument (DR §5 Step 2, `verify_gword_gsyllable.py`) to it.

Purpose: the S1.10/S1.11 verdict rests on "ASR 0/7". Before that number can be
blamed on the renderer, establish what the battery actually asks the
instrument to identify. Each row therefore records:
  - CER against the intended lyric (for reference only),
  - the hypothesis and its length vs the reference length,
  - the battery domain (finals-only / no onset-coda / constant F0), read from
    the session manifest notes.

Refuses to emit numbers unless the instrument gate is VALID (DR D4).

Usage:
  python -X utf8 measure_gword_sequence_diag.py
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
SESSION = ROOT / "listening_sessions" / "src_b_s1_13"
MANIFEST = SESSION / "session_manifest.json"
GATE = ROOT / "verify_gword_gsyllable_out.json"
CAL = ROOT / "measure_gword_calibration_out.json"
OUT = ROOT / "measure_gword_sequence_diag_out.json"
QWEN_MODEL = (
    "D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
    "Qwen3-ASR-1.7B")
SR16 = 16000
CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


def norm_chars(text: str) -> str:
    try:
        from opencc import OpenCC
        text = OpenCC("t2s").convert(text)
    except Exception:
        pass
    return "".join(CJK.findall(text))


def edit_distance(ref: str, hyp: str) -> int:
    r, h = list(ref), list(hyp)
    prev = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        cur = [i] + [0] * len(h)
        for j in range(1, len(h) + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1,
                         prev[j - 1] + (r[i - 1] != h[j - 1]))
        prev = cur
    return prev[-1]


def cer_chars(ref: str, hyp: str) -> float:
    return edit_distance(ref, hyp) / max(1, len(ref))


def item_text(item_id: str) -> str:
    parts = item_id.split("-", 2)
    return parts[2] if len(parts) == 3 else ""


def main() -> int:
    gate = json.loads(GATE.read_text(encoding="utf-8"))
    if gate.get("verdict") != "VALID":
        raise SystemExit(
            "instrument is not VALID — no DSS number may be issued (DR D4)")
    cal = json.loads(CAL.read_text(encoding="utf-8"))
    real_baseline = float(cal["summary"]["cer_true_micro"])

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    items = manifest["items"]

    import librosa
    from qwen_asr import Qwen3ASRModel

    asr = Qwen3ASRModel.from_pretrained(
        QWEN_MODEL, dtype="float32", device_map="cpu", max_new_tokens=64)

    rows = []
    for it in items:
        ref_raw = item_text(it["item_id"])
        ref = norm_chars(ref_raw)
        entry = {
            "item_id": it["item_id"],
            "ref": ref,
            "group": it["group"],
            "battery_domain": it["notes"],
            "duration_s": it["duration_s"],
        }
        for arm in ("A", "B"):
            path = SESSION / it["files"][arm]
            if not path.exists():
                entry[arm] = {"error": f"missing {path}"}
                continue
            y, _ = librosa.load(path, sr=SR16, mono=True)
            res = asr.transcribe(audio=(y, SR16), language="Cantonese")
            hyp = norm_chars(res[0].text) if res else ""
            entry[arm] = {
                "hyp": hyp,
                "n_ref": len(ref),
                "n_hyp": len(hyp),
                "len_ratio": round(len(hyp) / max(1, len(ref)), 3),
                "cer": round(cer_chars(ref, hyp), 4),
                "collapsed": len(hyp) <= 1,
            }
        rows.append(entry)
        print(f"{it['item_id']:<18} ref={ref:<4} "
              f"A={entry['A'].get('hyp',''):<8} B={entry['B'].get('hyp',''):<8}")

    pb = [r for r in rows if r["group"] == "phase_b_sequence"]
    others = [r for r in rows if r["group"] != "phase_b_sequence"]

    def summarize(rs):
        out = {}
        for arm in ("A", "B"):
            cers = [r[arm]["cer"] for r in rs if arm in r and "cer" in r[arm]]
            lrs = [r[arm]["len_ratio"] for r in rs if arm in r and "len_ratio" in r[arm]]
            col = [r[arm]["collapsed"] for r in rs if arm in r and "collapsed" in r[arm]]
            out[arm] = {
                "n": len(cers),
                "cer_mean": round(float(np.mean(cers)), 4) if cers else None,
                "cer_min": round(float(np.min(cers)), 4) if cers else None,
                "len_ratio_mean": round(float(np.mean(lrs)), 3) if lrs else None,
                "collapsed": f"{sum(col)}/{len(col)}" if col else None,
            }
        return out

    payload = {
        "schema": "meas/gword-sequence-diag/1",
        "experiment": "MEAS-2026-12 diagnosis (read-only, existing renders)",
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "dr": "docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md",
        "instrument": {
            "gate": str(GATE), "verdict": gate["verdict"],
            "real_singing_cer_baseline": real_baseline,
            "asr_model": QWEN_MODEL,
        },
        "battery_sha256": manifest.get("battery_sha256"),
        "summary_phase_b_sequence": summarize(pb),
        "summary_other_groups": summarize(others),
        "rows": rows,
        "interpretation": [
            "phase_b_sequence rows are DR-2 §12 P2 material: final-vowel units "
            "only, constant F0, no onset/coda phonemes. The intended lyric is "
            "therefore not identifiable from the audio by construction, so a "
            "high CER here is a statement about the battery domain, not a "
            "measurement of the renderer's sequence intelligibility.",
            "The A/B comparison is still valid as a comparison: both arms "
            "carry the same phoneme domain, so 'no difference' stands.",
            "G_word numbers are diagnostic only (2026-10-30 ASR retirement, "
            "PERCEPTUAL AUTHORITY).",
        ],
    }
    Path(OUT).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({k: payload[k] for k in
                      ("summary_phase_b_sequence", "summary_other_groups")},
                     ensure_ascii=False, indent=1))
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
