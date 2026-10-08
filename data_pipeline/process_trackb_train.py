# -*- coding: utf-8 -*-
"""process_trackb_train.py -- extract ace-opencpop-segments TRAIN rows into the
data02_out (OpenCPOP) ann/real schema and measure the frozen E2E-01 cells.

Context: E2E-01 build GATE_FAIL (G1 under-fill) -- known-residual word/phrase
cells have 0 eligible chunks in the TEST split (= data02_out, 3,240 segs).
This script processes the TRAIN split (espnet/ace-opencpop-segments) with the
SAME schema and the SAME frozen DR s3 selection rule, WITHOUT touching the
rule.  Two modes:

  count   -- scan downloaded train shards, chunk-classify, print cell counts
             (phoneme columns only; fast)
  extract -- write ann/real for a given set of segment_ids (or --cells to
             auto-pick the first N per (category,length) cell)

Run: python -X utf8 process_trackb_train.py count
     python -X utf8 process_trackb_train.py extract --cells known-residual:word=2,known-residual:phrase=2
"""
import glob
import hashlib
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(BASE))          # DSS_project root
sys.path.insert(0, BASE)

PQ_DIR = os.path.join(BASE, "trackb_opencpop")
OUT_ANN = os.path.join(BASE, "data02_out_ext", "ann")
OUT_REAL = os.path.join(BASE, "data02_out_ext", "real")

FINALS = {
    "a", "ai", "an", "ang", "ao", "e", "ei", "en", "eng", "er", "i", "ia",
    "ian", "iang", "iao", "ie", "in", "ing", "iong", "iu", "o", "ong", "ou",
    "u", "ua", "uai", "uan", "uang", "ue", "ui", "un", "uo", "v", "van",
    "ve", "vn",
}
DUR_MIN_S, DUR_MAX_S = 0.8, 8.0


def classify_chunk(toks, rule="r0"):
    n_nuclei = sum(1 for t in toks if t in FINALS)
    pure_i = sum(1 for t in toks if t == "i")
    di_adj = sum(1 for i in range(len(toks) - 1)
                 if toks[i] == "d" and toks[i + 1] == "i")
    if rule == "r1":
        # Amendment 1 (E2E-01 DR): known-residual = contains the literal /di/
        # residual syllable (>=1 d+i adjacency), evaluated FIRST (precedence
        # gives disjointness); everything else keeps the ORIGINAL definitions
        # (mixed = exactly 1 pure-i; normal = 0 pure-i; >=2 pure-i without
        # d+i adjacency remains outside the three categories, as under R0).
        if di_adj >= 1:
            cat = "known-residual"
        elif pure_i == 1:
            cat = "mixed"
        elif pure_i == 0:
            cat = "normal"
        else:
            cat = None
    else:
        # R0: the E2E-01 DR s3 frozen rule
        if pure_i >= 2 and di_adj >= 1:
            cat = "known-residual"
        elif pure_i == 1:
            cat = "mixed"
        elif pure_i == 0:
            cat = "normal"
        else:
            cat = None
    if n_nuclei in (2, 3):
        length = "word"
    elif 4 <= n_nuclei <= 6:
        length = "phrase"
    elif n_nuclei >= 7:
        length = "sentence"
    else:
        length = None
    return cat, length, n_nuclei, pure_i, di_adj


def iter_chunks(row, rule="r0"):
    """SP/AP-bounded chunks from one parquet row (DR s3 chunk rule)."""
    phn = list(row.phn)
    ps = list(row.phn_start_time)
    pe = list(row.phn_end_time)
    runs, cur = [], []
    for tok, s, e in zip(phn, ps, pe):
        tok = str(tok)
        if tok in ("SP", "AP"):
            if cur:
                runs.append(cur)
                cur = []
        else:
            cur.append((tok, float(s), float(e)))
    if cur:
        runs.append(cur)
    for ci, run in enumerate(runs):
        t0, t1 = run[0][1], run[-1][2]
        toks = [t for t, _, _ in run]
        cat, length, n_nuc, pure_i, di_adj = classify_chunk(toks, rule)
        dur = t1 - t0
        eligible = (cat is not None and length is not None
                    and DUR_MIN_S <= dur <= DUR_MAX_S)
        yield {
            "segment_id": str(row.segment_id),
            "chunk_index": ci,
            "chunk_start_s": t0,
            "chunk_end_s": t1,
            "duration_s": dur,
            "phones": toks,
            "n_nuclei": n_nuc,
            "pure_i_count": pure_i,
            "d_i_adjacencies": di_adj,
            "cat": cat,
            "length": length,
            "eligible": bool(eligible),
        }


def load_shards():
    import glob as _glob
    out = []
    for fp in sorted(_glob.glob(os.path.join(PQ_DIR, "train-*.parquet"))):
        try:
            if os.path.getsize(fp) < 128:
                continue
            with open(fp, "rb") as f:
                f.seek(-4, 2)
                if f.read(4) == b"PAR1":     # complete parquet only
                    out.append(fp)
        except OSError:
            continue
    return out


URL_FMT = ("https://huggingface.co/datasets/espnet/ace-opencpop-segments/"
           "resolve/main/data/train-%05d-of-00089.parquet")
PHN_COLS = ["segment_id", "phn", "phn_start_time", "phn_end_time"]


def count_mode(remote_n=0, rule="r0"):
    import pandas as pd
    from collections import Counter
    sources = [("local", fp) for fp in load_shards()]
    for i in range(remote_n):
        sources.append(("remote", URL_FMT % i))
    if not sources:
        print("NO train shards (local or remote requested)")
        return 1
    total = Counter()
    resid_word_examples = []
    fetched = 0
    for kind, src in sources:
        if kind == "local":
            df = pd.read_parquet(src, columns=PHN_COLS)
            name = os.path.basename(src)
        else:
            from range_parquet import open_remote_parquet
            pf = open_remote_parquet(src)
            df = pf.read(columns=PHN_COLS).to_pandas()
            try:
                fetched += sum(len(v) for v in pf.reader._cache.values())
            except Exception:
                fetched = -1
            name = src.split("/")[-1] + " (remote)"
        n_rows = 0
        for row in df.itertuples(index=False):
            n_rows += 1
            for c in iter_chunks(row, rule=rule):
                if c["eligible"]:
                    total[(c["cat"], c["length"])] += 1
                    if (c["cat"] == "known-residual" and c["length"] == "word"
                            and len(resid_word_examples) < 8):
                        resid_word_examples.append(
                            (str(row.segment_id), c["chunk_index"],
                             c["phones"]))
        print(name, "rows", n_rows)
    print("== eligible cell counts (frozen DR s3 rule) ==")
    for cat in ("known-residual", "mixed", "normal"):
        for ln in ("word", "phrase", "sentence"):
            print(f"  {cat}/{ln}: {total[(cat, ln)]}")
    print("known-residual word examples:", resid_word_examples)
    print("remote bytes fetched (range cache): %.1f MB" % (fetched / 1e6))
    return 0


def extract_mode(cell_spec, rule="r0"):
    import pandas as pd
    want = {}
    for part in cell_spec.split(","):
        cell, n = part.split("=")
        want[cell] = int(n)
    picked = {k: [] for k in want}
    for fp in load_shards():
        if all(len(v) >= want[k] for k, v in picked.items()):
            break
        df = pd.read_parquet(fp)
        for row in df.itertuples(index=False):
            if all(len(v) >= want[k] for k, v in picked.items()):
                break
            for c in iter_chunks(row, rule=rule):
                key = f"{c['cat']}/{c['length']}"
                if (c["eligible"] and key in want
                        and len(picked[key]) < want[key]):
                    picked[key].append((row, c))
    os.makedirs(OUT_ANN, exist_ok=True)
    os.makedirs(OUT_REAL, exist_ok=True)
    written = []
    for key, items in picked.items():
        for row, c in items:
            sid = str(row.segment_id)
            fn_base = sid.replace("#", "_")
            ann = {
                "segment_id": sid,
                "transcription": str(row.transcription),
                "singer": int(row.singer),
                "label": str(row.label),
                "tempo": (float(row.tempo) if row.tempo is not None else None),
                "note_midi": [float(x) for x in row.note_midi],
                "note_start_times": [float(x) for x in row.note_start_times],
                "note_end_times": [float(x) for x in row.note_end_times],
                "phn": [str(x) for x in row.phn],
                "phn_start_time": [float(x) for x in row.phn_start_time],
                "phn_end_time": [float(x) for x in row.phn_end_time],
                "note_phns": [str(x) for x in row.note_phns],
                "note_lyrics": [str(x) for x in row.note_lyrics],
                "source": {
                    "corpus": "espnet/ace-opencpop-segments (train split)",
                    "row_segment_id": sid,
                    "extracted_by": "process_trackb_train.py extract",
                },
            }
            with open(os.path.join(OUT_ANN, f"{fn_base}.json"), "w",
                      encoding="utf-8") as f:
                json.dump(ann, f, ensure_ascii=False, indent=1)
            audio = row.audio
            raw = audio["bytes"] if isinstance(audio, dict) else bytes(audio)
            with open(os.path.join(OUT_REAL, f"{fn_base}.wav"), "wb") as f:
                f.write(raw)
            written.append({"cell": key, "segment_id": sid,
                            "chunk": {k: c[k] for k in (
                                "chunk_index", "chunk_start_s",
                                "chunk_end_s", "duration_s", "phones",
                                "n_nuclei", "pure_i_count",
                                "d_i_adjacencies")},
                            "wav_sha16": hashlib.sha256(raw).hexdigest()[:16]})
            print("wrote", fn_base, key)
    out_json = os.path.join(os.path.dirname(OUT_ANN),
                            "trackb_ext_extract_out.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"cells_requested": want,
                   "cells_written": {k: len(v) for k, v in picked.items()},
                   "items": written}, f, ensure_ascii=False, indent=1)
    print("evidence:", out_json)
    return 0


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "count"
    if mode == "count":
        rn = 0
        rule = "r0"
        if "--remote" in sys.argv:
            rn = int(sys.argv[sys.argv.index("--remote") + 1])
        if "--rule" in sys.argv:
            rule = sys.argv[sys.argv.index("--rule") + 1]
        return count_mode(rn, rule)
    if mode == "extract":
        spec = "known-residual/word=2,known-residual/phrase=2"
        rule = "r0"
        if "--rule" in sys.argv:
            rule = sys.argv[sys.argv.index("--rule") + 1]
        if "--cells" in sys.argv:
            spec = sys.argv[sys.argv.index("--cells") + 1]
        return extract_mode(spec, rule)
    print("usage: count | extract [--cells cat/len=N,...]")
    return 2


if __name__ == "__main__":
    sys.exit(main())
