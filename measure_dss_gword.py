# -*- coding: utf-8 -*-
"""MEAS-2026-12 diagnosis — full-syllable Cantonese battery through the
current shipping renderer, scored with the validated content instrument.

The SRC-2026-12 battery was final-vowel nuclei only (constant F0, no
onset/coda), so it could not test sequence intelligibility (see
`measure_gword_sequence_diag_out.json`). This script builds the battery the
question actually needs: real Cantonese syllables **with onsets, codas and
real durations** taken from `yueding_441.ds`, restricted to the phone
inventory `render_sentence_runtime.build_sentence` supports.

Three arms per line, same intended text:
  real   — the real singing segment (the reference ceiling: 0.053 CER)
  dss    — the shipping renderer on the same syllable spec
  perm   — the same syllables in shuffled order (control: if `dss` and
           `perm` score alike, the render carries no text information)

Read-only w.r.t. the engine: no source/tract/geometry change, no gate.

Usage:
  python -X utf8 measure_dss_gword.py --lines 8
  python -X utf8 measure_dss_gword.py --lines 8 --dry-run
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
DS = Path(r"D:\Docs\target\yueding\yueding_441.ds")
WAV = Path(r"D:\Docs\target\yueding\yueding_441.wav")
GATE = ROOT / "verify_gword_gsyllable_out.json"
OUT = ROOT / "measure_dss_gword_out.json"
QWEN_MODEL = (
    "D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
    "Qwen3-ASR-1.7B")
SR16 = 16000
SEED = 20261210
GAP_BREAK_S = 0.25
MIN_SYL = 4
CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")

# IPA (dataset) -> build_sentence spec, limited to the supported inventory.
# NOTE: /ŋ/ onsets are listed by tools/jyutping.py as "?" but
# render_sentence_runtime.build_sentence raises `unsupported onset: '?'`
# (NASAL_PLACE has only m/n/ŋ), so ng-initials are excluded here.
ONSET = {"b": "b", "p": "p", "pʰ": "p", "d": "d", "t": "t", "tʰ": "t",
         "g": "g", "k": "k", "kʰ": "k", "m": "m", "n": "n",
         "h": "h", "w": "w", "j": "j"}
ASPIRATED = {"p", "t", "k"}
FINAL = {"a:": "a", "ɐ": "a", "a:i": "ai", "a:u": "aau", "ɐu": "au",
         "ei": "ei", "ɛ:": "e", "e": "e", "i:": "i", "ɪ": "i", "ɔ:": "o",
         "o": "o", "ou": "ou", "u:": "u", "ʊ": "u", "u:i": "ui",
         "ɵy": "eoi", "i:u": "iu", "ɛ:u": "e"}
CODA = {"m": "m", "n": "n", "ŋ": "ŋ"}
CLS_DIR = Path(r"D:\Docs\CLS")
LEXICON = Path(r"D:\Docs\SOFA\dictionary\cv19_val_lexicon_v3_sofa.dict")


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


def map_syllable(phones):
    """['k','ei'] -> {'onset':'k','final':'ei'} ; None if unsupported."""
    core = list(phones)
    if not core:
        return None
    onset = None
    if core[0] in ONSET:
        onset = ONSET[core[0]]
        core = core[1:]
    if not core:
        return None
    coda = None
    if len(core) == 2 and core[1] in CODA:
        coda = CODA[core[1]]
        core = core[:1]
    if len(core) != 1 or core[0] not in FINAL:
        return None
    spec = {"onset": onset, "final": FINAL[core[0]], "tone": 1}
    if onset in ASPIRATED:
        spec["aspirated"] = True
    if coda is not None:
        spec["coda"] = coda
    return spec


def load_cls_lines():
    """Lyric-corpus battery (no real audio): maximal supported runs of >=4
    syllables from the CLS lyric lines, phonemised by the local SOFA
    Cantonese lexicon (single-character entries)."""
    lexicon = {}
    try:
        for raw in LEXICON.read_text(encoding="utf-8").splitlines():
            if not raw.strip():
                continue
            parts = raw.split("\t")
            if len(parts) != 2:
                parts = raw.split(None, 1)
            if len(parts) != 2:
                continue
            word, phones = parts[0].strip(), parts[1].strip()
            if len(word) == 1 and word not in lexicon:
                lexicon[word] = phones.split()
    except FileNotFoundError:
        raise SystemExit(f"missing lexicon {LEXICON}")

    out, skipped, coverage = [], [], {"syllables": 0, "supported": 0}
    seen = set()
    for path in sorted(CLS_DIR.rglob("*.txt")):
        chars = [c for c in path.read_text(encoding="utf-8",
                                           errors="replace").split() if c]
        if not chars:
            continue
        run = []
        for ch in chars + [None]:
            phones = lexicon.get(ch) if ch else None
            if phones is not None:
                coverage["syllables"] += 1
                spec = map_syllable(phones)
                if spec is not None:
                    coverage["supported"] += 1
                    run.append({"ch": ch, "ph": phones, "spec": spec})
                    continue
            if len(run) >= MIN_SYL:
                text = "".join(r["ch"] for r in run)
                if text not in seen:
                    seen.add(text)
                    out.append({"text": text, "t0": None, "t1": None,
                                "specs": [r["spec"] for r in run],
                                "phones": [r["ph"] for r in run],
                                "file": str(path)})
            elif run:
                skipped.append({"text": "".join(r["ch"] for r in run),
                                "why": "run shorter than %d syllables" % MIN_SYL})
            run = []
    coverage["rate"] = round(coverage["supported"] /
                             max(1, coverage["syllables"]), 4)
    return out, skipped, coverage


def load_lines():
    payload = json.loads(DS.read_text(encoding="utf-8"))
    rec = payload[0] if isinstance(payload, list) else payload
    phones = rec["ph_seq"].split()
    nums = [int(x) for x in rec["ph_num"].split()]
    words = rec["word_seq"].split()
    durs = [float(x) for x in rec["word_dur"].split()]
    if not (len(nums) == len(words) == len(durs)):
        raise SystemExit("ph_num/word_seq/word_dur length mismatch")

    toks, i = [], 0
    for n in nums:
        toks.append(sorted(set(phones[i:i + n]) - {"SP", "AP"}) and
                    [p for p in phones[i:i + n] if p not in ("SP", "AP")])
        i += n

    lines, buf, t, start = [], [], 0.0, 0.0
    for ch, ph, d in zip(words, toks, durs):
        if ch in ("SP", "AP"):
            if d >= GAP_BREAK_S and buf:
                lines.append({"chars": buf, "t0": start, "t1": t})
                buf = []
            t += d
            if not buf:
                start = t
            continue
        if not buf:
            start = t
        buf.append({"ch": ch, "ph": ph, "t0": t, "t1": t + d})
        t += d
    if buf:
        lines.append({"chars": buf, "t0": start, "t1": t})

    # The renderer only covers part of the Cantonese inventory, so most
    # lyric lines contain at least one unsupported syllable. Rather than
    # discard them, take the **maximal runs of supported syllables** inside
    # each line: those are still real, contiguous lyric fragments with real
    # singing audio behind them.
    out, skipped, coverage = [], [], {"syllables": 0, "supported": 0}
    for line in lines:
        coverage["syllables"] += len(line["chars"])
        run = []
        for ch in line["chars"] + [None]:
            spec = map_syllable(ch["ph"]) if ch else None
            if spec is not None:
                coverage["supported"] += 1
                run.append({"ch": ch["ch"], "ph": ch["ph"], "t0": ch["t0"],
                            "t1": ch["t1"], "spec": spec})
                continue
            if len(run) >= MIN_SYL:
                out.append({"text": "".join(r["ch"] for r in run),
                            "t0": run[0]["t0"], "t1": run[-1]["t1"],
                            "specs": [r["spec"] for r in run],
                            "phones": [r["ph"] for r in run],
                            "line": "".join(c["ch"] for c in line["chars"])})
            elif run:
                skipped.append({"text": "".join(r["ch"] for r in run),
                                "line": "".join(c["ch"] for c in line["chars"]),
                                "why": "run shorter than %d syllables" % MIN_SYL})
            run = []
    coverage["rate"] = round(coverage["supported"] /
                             max(1, coverage["syllables"]), 4)
    return out, skipped, coverage


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines", type=int, default=8)
    ap.add_argument("--source", choices=("yueding", "cls"), default="yueding")
    ap.add_argument("--base-f0", type=float, default=220.0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    gate = json.loads(GATE.read_text(encoding="utf-8"))
    if gate.get("verdict") != "VALID":
        raise SystemExit("instrument not VALID — no DSS number may be issued")
    real_baseline = float(gate["measured"]["cer_real_micro"])

    has_real = args.source == "yueding"
    feasible, skipped, coverage = (load_lines() if has_real
                                   else load_cls_lines())
    if not feasible:
        raise SystemExit("no feasible line in the supported inventory")
    # spread the picks over the song instead of taking the first N
    if args.lines < len(feasible):
        idx = np.linspace(0, len(feasible) - 1, args.lines).round().astype(int)
        pick = [feasible[i] for i in sorted(set(idx.tolist()))]
    else:
        pick = feasible

    print(f"feasible lines={len(feasible)} picked={len(pick)} "
          f"skipped={len(skipped)} "
          f"inventory_coverage={coverage['supported']}/{coverage['syllables']} "
          f"= {coverage['rate']:.1%}")
    if args.dry_run:
        for p in pick:
            span = (f"{p['t0']:7.2f}-{p['t1']:7.2f} " if p["t0"] is not None
                    else " " * 16)
            print(f"  {span}n={len(p['specs'])} "
                  f"{p['text']}  "
                  f"{[(s['onset'], s['final'], s.get('coda')) for s in p['specs']]}")
        return 0

    import librosa
    from render_sentence_runtime import build_sentence, render_sentence
    from qwen_asr import Qwen3ASRModel

    y_song = None
    if has_real:
        y_song, _ = librosa.load(WAV, sr=SR16, mono=True)
    asr = Qwen3ASRModel.from_pretrained(
        QWEN_MODEL, dtype="float32", device_map="cpu", max_new_tokens=64)

    def transcribe(y, sr):
        res = asr.transcribe(audio=(np.asarray(y, dtype=np.float32), int(sr)),
                             language="Cantonese")
        return norm_chars(res[0].text) if res else ""

    def norm_peak(y, peak=0.8):
        y = np.asarray(y, dtype=np.float64).reshape(-1)
        m = float(np.abs(y).max())
        return y if m <= 0 else y * (peak / m)

    rng = np.random.default_rng(SEED)
    rows = []
    for k, item in enumerate(pick):
        ref = norm_chars(item["text"])
        seg = None
        if has_real:
            a, b = int(item["t0"] * SR16), int(item["t1"] * SR16)
            seg = y_song[a:b]
            # real-singing F0 as the render register (content, not prosody)
            f0, _vflag, _ = librosa.pyin(seg.astype(np.float32), fmin=80,
                                         fmax=600, sr=SR16)
            base = float(np.nanmedian(f0)) if np.isfinite(f0).any() else 200.0
        else:
            base = float(args.base_f0)

        traj = build_sentence(item["specs"], base_f0=base, sentence_id=f"L{k}")
        y_dss, buf_dss, _ = render_sentence(traj)

        perm_specs = list(item["specs"])
        order = rng.permutation(len(perm_specs))
        perm_specs = [perm_specs[i] for i in order]
        traj_p = build_sentence(perm_specs, base_f0=base,
                                sentence_id=f"L{k}P")
        y_perm, buf_perm, _ = render_sentence(traj_p)

        hyps = {"dss": transcribe(norm_peak(y_dss), buf_dss.sample_rate),
                "perm": transcribe(norm_peak(y_perm), buf_perm.sample_rate)}
        if seg is not None:
            hyps["real"] = transcribe(norm_peak(seg), SR16)
        row = {"i": k, "text": item["text"], "ref": ref,
               "n_syl": len(item["specs"]), "base_f0": round(base, 1),
               "dur_dss_s": round(float(np.size(y_dss)) / float(buf_dss.sample_rate), 3),
               "specs": item["specs"], "phones": item["phones"]}
        if seg is not None:
            row["t0"] = round(item["t0"], 3)
            row["t1"] = round(item["t1"], 3)
            row["dur_real_s"] = round(item["t1"] - item["t0"], 3)
        for arm in hyps:
            h = hyps[arm]
            row[arm] = {"hyp": h, "n_hyp": len(h),
                        "len_ratio": round(len(h) / max(1, len(ref)), 3),
                        "cer": round(cer_chars(ref, h), 4),
                        "collapsed": len(h) <= 1}
        row["text_info_gain"] = round(row["perm"]["cer"] - row["dss"]["cer"], 4)
        rows.append(row)
        print(f"[{k}] {row['text'][:9]:<9} "
              + (f"real={hyps['real'][:5]:<6} " if "real" in hyps else "")
              + f"dss={hyps['dss'][:5]:<6} perm={hyps['perm'][:5]:<6} "
              f"cer dss={row['dss']['cer']:.2f} perm={row['perm']['cer']:.2f}")

    def agg(arm):
        rs = [r for r in rows if arm in r]
        if not rs:
            return None
        cers = [r[arm]["cer"] for r in rs]
        return {
            "n": len(cers),
            "cer_micro": round(
                sum(round(c * len(r["ref"])) for c, r in zip(cers, rs)) /
                max(1, sum(len(r["ref"]) for r in rs)), 4),
            "cer_mean": round(float(np.mean(cers)), 4),
            "collapsed": f"{sum(r[arm]['collapsed'] for r in rs)}/{len(rs)}",
            "len_ratio_mean": round(float(np.mean(
                [r[arm]["len_ratio"] for r in rs])), 3),
        }

    summary = {
        "real_reference": agg("real"),
        "dss": agg("dss"),
        "dss_permuted": agg("perm"),
        "text_information_gain_mean": round(float(np.mean(
            [r["text_info_gain"] for r in rows])), 4),
        "real_singing_baseline_cer": real_baseline,
        "inventory_coverage": {
            "feasible_fragments": len(feasible),
            "skipped_fragments": len(skipped),
            "syllables": coverage["syllables"],
            "renderable_syllables": coverage["supported"],
            "rate": coverage["rate"],
            "skipped_examples": [s["text"] for s in skipped[:6]],
        },
    }

    payload = {
        "schema": "meas/dss-gword/1",
        "experiment": ("MEAS-2026-12 diagnosis — full-syllable battery vs real"
                       if args.source == "yueding" else
                       "MEAS-2026-12 diagnosis — lyric-corpus battery (no real audio)"),
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "dr": "docs/design/DSS_Word_Syllable_Instrument_DR_2026-12-10.md",
        "instrument": {
            "gate_verdict": gate["verdict"],
            "gate_real_singing_cer": real_baseline,
            "asr_model": QWEN_MODEL,
        },
        "battery": {
            "source": args.source,
            "source_ref": (str(DS) if has_real else
                           str(CLS_DIR / "**" / "*.txt")),
            "lexicon": (None if has_real else str(LEXICON)),
            "wav": (str(WAV) if has_real else None),
            "ds_sha256_16": (hashlib.sha256(DS.read_bytes()).hexdigest()[:16]
                             if has_real else None),
            "min_syllables": MIN_SYL, "gap_break_s": GAP_BREAK_S,
            "seed": SEED, "n_lines": len(rows),
            "tone": "all syllables rendered with tone=1 (dataset has no tone "
                    "labels here): this battery tests articulation/content, "
                    "not tone",
            "register": ("base_f0 = median F0 of the real segment (pyin)"
                         if has_real else
                         f"base_f0 = {args.base_f0} Hz (fixed; no real audio)"),
            "inventory": "render_sentence_runtime.build_sentence only "
                         "(onsets b p d t g k m n ng h w j; finals a aau ai au "
                         "e ei eoi i iu o ou u ui; codas m n ng)",
        },
        "summary": summary,
        "rows": rows,
        "caveats": [
            "Diagnostic only; not an acceptance gate and not a substitute for "
            "the owner's ear (2026-10-30 ASR retirement, PERCEPTUAL AUTHORITY).",
            "Restricted to the renderer's supported inventory: affricates "
            "(z/c), fricatives (s/f), lateral l, final stops (p/t/k) and the "
            "finals yu/oe are excluded, so this is a floor-friendly subset.",
            "Tone is held at 1 for every syllable; melody and tone are not "
            "being measured here.",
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
