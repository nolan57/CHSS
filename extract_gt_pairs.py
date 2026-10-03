# -*- coding: utf-8 -*-
"""extract_gt_pairs: copy real phoneme-nucleus audio next to matched renders.

For each vowel a/i/u/e/o:
  1. pick highest-qg geo-library window closest to geo-lib formants_meas
  2. load source real wav + phone timing from data02_out/ann
  3. cut the final's mid-nucleus window (same anchor family as Stage-2)
  4. write real_<v>.wav beside recal_<v>_f0*.wav in rq_gt_pair/

Run:  python -X utf8 extract_gt_pairs.py
"""
from __future__ import annotations

import json
import os
import re
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
LIBS = [
    os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo", "geo_library.npz"),
    os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo_os", "geo_library.npz"),
]
ANN_DIR = os.path.join(BASE, "data_pipeline", "data02_out", "ann")
REAL_DIR = os.path.join(BASE, "data_pipeline", "data02_out", "real")
RECAL_DIR = os.path.join(BASE, "rq_recal_audio")
OUT = os.path.join(BASE, "rq_gt_pair")
OUT_JSON = os.path.join(BASE, "rq_gt_pair_out.json")

PILOT = ["a", "i", "u", "e", "o"]
# finals that carry the vowel nucleus (Stage-2 VOWEL_LIKE family)
FINAL_MAP = {
    "a": {"a", "ia", "ua", "ai", "ao", "an", "ang", "ua"},
    "i": {"i", "in", "ing", "ia", "ie", "ai", "ei"},
    "u": {"u", "un", "ong", "ua", "uo", "ou"},
    "e": {"e", "ei", "en", "eng", "ie"},
    "o": {"o", "ou", "ong", "uo", "ao"},
}


def load_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        n = w.getnframes()
        ch = w.getnchannels()
        raw = w.readframes(n)
        sw = w.getsampwidth()
    if sw == 2:
        x = np.frombuffer(raw, dtype=np.int16)
    else:
        raise ValueError(sw)
    if ch > 1:
        x = x.reshape(-1, ch).mean(1).astype(np.int16)
    return x, sr


def write_wav(path, x, sr):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes(np.clip(x, -32768, 32767).astype(np.int16).tobytes())


def parse_label(label: str):
    """'0.000 0.092 b 0.092 0.178 u ...' -> list[(t0,t1,phone)]"""
    toks = label.split()
    out = []
    i = 0
    while i + 2 < len(toks) + 1 and i + 2 <= len(toks):
        try:
            t0 = float(toks[i]); t1 = float(toks[i + 1]); ph = toks[i + 2]
        except Exception:
            break
        out.append((t0, t1, ph))
        i += 3
    return out


ann_cache = {}


def find_ann(utt_id: str):
    if utt_id in ann_cache:
        return ann_cache[utt_id]
    base = utt_id.replace("#", "_")
    path = os.path.join(ANN_DIR, base + ".json")
    if os.path.exists(path):
        ann_cache[utt_id] = (path, base)
        return ann_cache[utt_id]
    ann_cache[utt_id] = (None, None)
    return None, None


def main() -> int:
    os.makedirs(OUT, exist_ok=True)
    z = np.load(GEO_LIB, allow_pickle=True)
    fm_gt = z["formants_meas"].item()
    a44_gt = z["a44"].item()

    # merge window records (vectorized-ish, keep only needed)
    recs = []
    for lp in LIBS:
        if not os.path.exists(lp):
            print("skip", lp, flush=True)
            continue
        print("load", lp, flush=True)
        lib = np.load(lp, allow_pickle=True)
        finals = [str(x) for x in lib["rec_final"]]
        utts = [str(x) for x in lib["rec_utt"]]
        slots = lib["rec_slot"].tolist()
        qgs = lib["rec_qg"].tolist()
        fms = lib["rec_formants"]
        tag = os.path.basename(os.path.dirname(lp))
        for i in range(len(finals)):
            recs.append({
                "final": finals[i], "utt": utts[i],
                "slot": int(slots[i]), "qg": float(qgs[i]),
                "fm": np.asarray(fms[i], dtype=np.float64),
                "lib": tag,
            })
        print("  n", len(finals), flush=True)

    pairs = []
    ann_cache = {}
    for v in PILOT:
        print("vowel", v, flush=True)
        gt = np.asarray(fm_gt[v], dtype=np.float64)
        keys = FINAL_MAP[v]
        cands = [r for r in recs if r["final"] in keys and r["qg"] >= 0.5]
        if not cands:
            cands = [r for r in recs if r["final"] in keys]
        print("  cands", len(cands), flush=True)
        # closest formants among high-qg
        def score(r):
            return abs(r["fm"][0] - gt[0]) + abs(r["fm"][1] - gt[1]) - 50.0 * r["qg"]
        cands.sort(key=score)
        hit = None
        for r in cands[:12]:
            ann_path, wav_base = find_ann(r["utt"])
            wav_path = os.path.join(REAL_DIR, wav_base + ".wav") if wav_base else None
            if ann_path and wav_path and os.path.exists(wav_path):
                hit = (r, ann_path, wav_path)
                break
        if not hit:
            pairs.append({"vowel": v, "error": "no wav+ann for top windows"})
            continue
        r, ann_path, wav_path = hit
        ann = json.load(open(ann_path, encoding="utf-8"))
        label = ann.get("label", "")
        segs = parse_label(label)
        # find the span matching this final (phone token)
        span = None
        for t0, t1, ph in segs:
            if ph == r["final"] or ph in keys and abs((t1 - t0)) > 0.08:
                # prefer exact final token
                if ph == r["final"]:
                    span = (t0, t1, ph)
                    break
                if span is None and ph in keys:
                    span = (t0, t1, ph)
        if span is None:
            # fallback: longest vowel-like phone
            vv = [s for s in segs if s[2] in keys]
            if not vv:
                vv = [s for s in segs if s[2] not in ("AP", "SP") and (s[1] - s[0]) > 0.15]
            if not vv:
                pairs.append({"vowel": v, "error": "no phone span"})
                continue
            span = max(vv, key=lambda s: s[1] - s[0])

        t0, t1, ph = span
        # mid-nucleus window: 25%–70% of final span (skip onglide/coda)
        # if too short, use full span or expand to >= 0.25 s
        w0 = t0 + 0.25 * (t1 - t0)
        w1 = t0 + 0.70 * (t1 - t0)
        if w1 - w0 < 0.25:
            w0 = t0
            w1 = max(t1, t0 + 0.30)
        x, sr = load_wav(wav_path)
        i0 = int(w0 * sr); i1 = int(w1 * sr)
        seg = x[max(0, i0):max(i1, i0 + sr // 20)]
        real_out = os.path.join(OUT, f"real_{v}.wav")
        write_wav(real_out, seg, sr)

        # copy renders
        renders = []
        for f0 in (120, 385):
            src = os.path.join(RECAL_DIR, f"recal_{v}_f0{f0}.wav")
            if os.path.exists(src):
                dst = os.path.join(OUT, f"render_{v}_f0{f0}.wav")
                data = open(src, "rb").read()
                open(dst, "wb").write(data)
                renders.append(os.path.basename(dst))

        pairs.append({
            "vowel": v,
            "gt_formants_geo_lib": [float(t) for t in gt],
            "picked_window": {
                "utt": r["utt"], "final": r["final"], "slot": r["slot"],
                "qg": r["qg"], "formants": [float(t) for t in r["fm"]],
                "lib": r["lib"],
            },
            "real_span": {"phone": ph, "t0": t0, "t1": t1,
                          "nucleus_window": [w0, w1]},
            "real_wav": os.path.basename(real_out),
            "real_wav_seconds": round(len(seg) / sr, 3),
            "source_real_wav": os.path.relpath(wav_path, BASE),
            "renders": renders,
        })

    # index.html
    html = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>GT vs Render</title>",
        "<style>body{font-family:sans-serif;margin:24px;background:#0f1115;color:#eee}",
        ".c{background:#1a1d24;border-radius:10px;padding:14px;margin:12px 0}",
        "audio{width:100%;display:block;margin:6px 0}</style></head><body>",
        "<h1>Matched real phoneme nucleus vs render</h1>",
        "<p>Real = mid-nucleus window of the aligned final (Stage-2 family). "
        "Render = recalibrated KL from frozen Component a44.</p>",
    ]
    for p in pairs:
        if "error" in p:
            continue
        html.append("<div class='c'>")
        html.append(f"<h3>/{p['vowel']}/</h3>")
        html.append(f"<p>GT F1/F2/F3 {p['gt_formants_geo_lib']} · "
                    f"window {p['picked_window']['final']} qg={p['picked_window']['qg']:.2f} "
                    f"utt={p['picked_window']['utt']}</p>")
        html.append(f"<b>REAL</b> ({p['real_wav_seconds']}s) <audio controls src='{p['real_wav']}'></audio>")
        for r in p["renders"]:
            html.append(f"<b>{r}</b> <audio controls src='{r}'></audio>")
        html.append("</div>")
    html.append("</body></html>")
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write("\n".join(html))

    payload = {
        "gate": "GT real phoneme segments paired with renders",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "out_dir": "rq_gt_pair/",
        "pairs": pairs,
        "n_ok": sum(1 for p in pairs if "error" not in p),
    }
    json.dump(payload, open(OUT_JSON, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("pairs ok", payload["n_ok"], "in", OUT)
    for p in pairs:
        print(p.get("vowel"), p.get("real_wav"), p.get("renders"), p.get("error"))
    return 0 if payload["n_ok"] == len(PILOT) else 1


if __name__ == "__main__":
    raise SystemExit(main())
