# -*- coding: utf-8 -*-
"""MEAS-2026-12 Step 1 — G_word calibration on real Cantonese singing.

Assessment-only instrument calibration (see
docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md). It scores a
*real* Cantonese song with word-level ground truth (transcriptions.csv)
through the same ASR that judged SRC-A/SRC-B, and measures:

  - real-vs-real CER  (the ceiling; if there is no headroom the
    instrument is INVALID and no DSS number may be issued)
  - permuted-same-line control (same characters, shuffled)
  - other-line control (lyrics of a different line)
  - determinism (two transcriptions per line)
  - optional noise control (floor)

No gate is set here. Gates are frozen in Step 2 from these numbers.

Usage:
  python -X utf8 measure_gword_calibration.py --dry-run
  python -X utf8 measure_gword_calibration.py --limit 12
  python -X utf8 measure_gword_calibration.py            # full song
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "measure_gword_calibration_out.json"
CORPUS = Path(r"D:\Docs\target\yueding")
WAV = CORPUS / "yueding_441.wav"
TSV = CORPUS / "transcriptions.csv"
QWEN_MODEL = (
    "D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
    "Qwen3-ASR-1.7B")
SR16 = 16000
SEED = 20261210
MIN_CHARS = 4          # shorter lines are not G_word material (DR s6)
GAP_BREAK_S = 0.25     # SP/AP longer than this starts a new line

CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


def sha16(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def model_manifest_sha16(path: Path) -> str:
    items = []
    for p in sorted(path.rglob("*")):
        if p.is_file():
            items.append(f"{p.relative_to(path).as_posix()}:{p.stat().st_size}")
    return sha16("\n".join(items).encode("utf-8"))


def norm_chars(text: str) -> str:
    """Traditional -> simplified, keep CJK only (CER domain)."""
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


def load_lines():
    """Split the annotated song into lines on SP/AP; keep >= MIN_CHARS."""
    rows = list(csv.DictReader(open(TSV, encoding="utf-8-sig")))
    rows = [r for r in rows if r.get("word_seq")]
    if not rows:
        raise SystemExit(f"no rows in {TSV}")
    out = []
    for r in rows:
        toks = r["word_seq"].split()
        durs = [float(x) for x in r["word_dur"].split()]
        if len(toks) != len(durs):
            raise SystemExit(
                f"{r['name']}: token/dur mismatch {len(toks)} != {len(durs)}")
        buf, t, start = [], 0.0, 0.0
        for tok, d in zip(toks, durs):
            if tok in ("SP", "AP"):
                if d >= GAP_BREAK_S:
                    if buf:
                        out.append(_line(buf, start, t))
                    buf, start = [], t + d
            else:
                if not buf:
                    start = t
                buf.append(tok)
            t += d
        if buf:
            out.append(_line(buf, start, t))
    return [x for x in out if len(x["chars"]) >= MIN_CHARS]


def _line(toks, t0, t1):
    return {"text": "".join(toks), "chars": norm_chars("".join(toks)),
            "t0": round(t0, 3), "t1": round(t1, 3)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--noise-probes", type=int, default=3)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    lines = load_lines()
    if args.limit:
        lines = lines[:args.limit]
    total_chars = sum(len(x["chars"]) for x in lines)

    print(f"lines={len(lines)} chars={total_chars} "
          f"dur={sum(x['t1'] - x['t0'] for x in lines):.1f}s")
    if args.dry_run:
        for i, x in enumerate(lines[:12]):
            print(f"  [{i:02d}] {x['t0']:7.2f}-{x['t1']:7.2f} "
                  f"{len(x['chars']):2d} {x['text']}")
        return 0

    import librosa
    from qwen_asr import Qwen3ASRModel

    t0 = time.perf_counter()
    asr = Qwen3ASRModel.from_pretrained(
        QWEN_MODEL, dtype="float32", device_map="cpu", max_new_tokens=128)
    load_s = time.perf_counter() - t0
    print(f"asr loaded in {load_s:.1f}s")

    y, _ = librosa.load(WAV, sr=SR16, mono=True)
    battery_sha = sha16(TSV.read_bytes())
    model_sha = model_manifest_sha16(Path(QWEN_MODEL))

    rng = random.Random(SEED)
    rows = []
    asr_total_s = 0.0
    for i, line in enumerate(lines):
        a = int(line["t0"] * SR16)
        b = min(len(y), int(line["t1"] * SR16))
        seg = y[a:b]
        hyps = []
        seg_s = []
        for _ in range(max(1, args.reps)):
            t = time.perf_counter()
            res = asr.transcribe(audio=(seg, SR16), language="Cantonese")
            seg_s.append(round(time.perf_counter() - t, 3))
            hyps.append(norm_chars(res[0].text) if res else "")
        asr_total_s += sum(seg_s)
        hyp = hyps[0]
        ref = line["chars"]

        perm = list(ref)
        rng.shuffle(perm)
        perm = "".join(perm)
        other = lines[(i + 1) % len(lines)]["chars"] if len(lines) > 1 else ""
        if other == ref:
            other = lines[(i + 2) % len(lines)]["chars"]

        rows.append({
            "i": i, "t0": line["t0"], "t1": line["t1"],
            "ref": ref, "hyp": hyp, "hyps": hyps,
            "n_ref": len(ref), "n_hyp": len(hyp),
            "cer_true": round(cer_chars(ref, hyp), 4),
            "cer_perm": round(cer_chars(perm, hyp), 4),
            "cer_other": round(cer_chars(other, hyp), 4),
            "det_ok": len(set(hyps)) == 1,
            "asr_s": seg_s,
        })
        print(f"[{i:02d}] cer={rows[-1]['cer_true']:.3f} "
              f"perm={rows[-1]['cer_perm']:.3f} {hyp[:24]}")

    # noise floor: white noise segments of the same lengths, first N lines
    noise_rows = []
    for line in lines[:max(0, args.noise_probes)]:
        n = int((line["t1"] - line["t0"]) * SR16)
        nz = (np.random.default_rng(SEED + len(noise_rows))
              .normal(0.0, 0.005, n).astype(np.float32))
        res = asr.transcribe(audio=(nz, SR16), language="Cantonese")
        hyp = norm_chars(res[0].text) if res else ""
        noise_rows.append({"i": len(noise_rows), "ref": line["chars"],
                           "hyp": hyp,
                           "cer": round(cer_chars(line["chars"], hyp), 4)})

    def micro(key):
        num = sum(round(r[key] * r["n_ref"]) for r in rows)
        den = sum(r["n_ref"] for r in rows)
        return round(num / max(1, den), 4)

    n = len(rows)
    det = sum(r["det_ok"] for r in rows)
    summary = {
        "n_lines": n,
        "n_chars": sum(r["n_ref"] for r in rows),
        "cer_true_micro": micro("cer_true"),
        "cer_perm_micro": micro("cer_perm"),
        "cer_other_micro": micro("cer_other"),
        "cer_true_mean": round(float(np.mean([r["cer_true"] for r in rows])), 4),
        "cer_perm_mean": round(float(np.mean([r["cer_perm"] for r in rows])), 4),
        "det_ok": det, "det_rate": round(det / max(1, n), 3),
        "asr_audio_s": round(asr_total_s, 1),
        "asr_load_s": round(load_s, 1),
    }

    payload = {
        "schema": "meas/gword-calibration/1",
        "experiment": "MEAS-2026-12 Step 1 (no gates)",
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "dr": "docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md",
        "corpus": {
            "wav": str(WAV), "transcriptions": str(TSV),
            "battery_sha256_16": battery_sha,
            "segmentation": {"min_chars": MIN_CHARS,
                             "gap_break_s": GAP_BREAK_S},
        },
        "asr": {"model": QWEN_MODEL, "manifest_sha256_16": model_sha,
                "language": "Cantonese", "dtype": "float32",
                "device": "cpu", "reps": args.reps},
        "summary": summary,
        "rows": rows,
        "noise_floor": noise_rows,
        "notes": [
            "Assessment only: no gate, no DSS verdict.",
            "CER domain = simplified CJK chars (OpenCC t2s).",
            "perm = same line's characters shuffled (seed %d)." % SEED,
            "other = next line's lyrics against this line's ASR output.",
        ],
    }
    out_path = Path(args.out)
    Path(out_path).write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
