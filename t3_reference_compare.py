# -*- coding: utf-8 -*-
"""t3_reference_compare: T3 round 1 — lyrics reference vs D-YUE-01 yue identity.

Reference bundle (SoulX-Singer prompt, Cantonese singing):
  D:\\docs\\output\\prompt\\1988-2-04_000.{wav,npz,f0.npy,TextGrid,txt}
  lyrics 沉 寂 午 夜 沉 默 自 閉 空 想 似 無 謂 離 別 你 後
  tiers: words (23) + phones (46, IPA-style Cantonese); metadata.json carries
  per-token jyutping (yue_*), note MIDI, note f0 targets.

Readouts:
  R1 f0 fidelity     measured frame f0 (f0.npy) vs metadata note targets:
                     per-note median cents error; stats over voiced notes.
  R2 vowel identity  pure-vowel phone segments -> Praat-burg median F1/F2
                     (mid-60% of phone) vs yue registry prototype medians,
                     with an explicit phone->inventory mapping table
                     (diphthongs excluded this round; mapping bias recorded).
  R3 rhythm table    per-word durations from the TextGrid (reference material
                     for a future render driver).

Open item (recorded, NOT silently skipped): full lyric *render* through
PCF-1 is blocked — the canonical component set is a/e/i/o/u only (authority
geo-lib); Cantonese œ: (想) and y: have no component. Production Route-B
render for arbitrary Cantonese lyrics = T3 round 2 (component expansion +
trained M6 seam). Round 1 is the measurement side of the comparison.

Output: t3_reference_compare_out.json (+ printed tables).
Run:    python -X utf8 t3_reference_compare.py
"""
from __future__ import annotations

import io
import json
import math
import os
import re
from datetime import datetime, timezone

import numpy as np
import parselmouth

from yue_identity import AUTHORITY_YUE, load_registry

REF_DIR = r"D:\docs\output\prompt"
STEM = "1988-2-04_000"
OUT_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "t3_reference_compare_out.json")

# phone -> yue inventory vowel (pure vowels + chosen diphthong nuclei).
# None = excluded this round (diphthong trajectory / non-vowel).
PHONE_MAP = {
    "ɐ": "a",      # short a — registry 'a' is long aa: recorded bias
    "a:": "a",
    "ɛ:": "e",
    "e": "e",
    "i:": "i",
    "ɪ": "i",
    "ɔ:": "o",
    "o": "o",
    "ʊ": "u",
    "œ:": "oe",
    "y:": "yu",
    "y": "yu",
}
DIPH_PHONE = {  # measured separately at mid-point; map for coverage only
    "ɐi": "a", "ɐu": "a", "ei": "e", "ou": "o", "oi": "o",
    "au": "a", "ai": "a", "iu": "i", "ou2": "o",
}


def parse_textgrid(path: str):
    txt = io.open(path, encoding="utf-8").read()
    tiers = re.split(r'\tname = "', txt)[1:]
    out = []
    for t in tiers:
        name = t.split('"', 1)[0]
        ivs = re.findall(
            r'xmin = ([\d.eE+-]+)\s+xmax = ([\d.eE+-]+)\s+text = "(.*)"', t)
        out.append((name, [(float(a), float(b), c) for a, b, c in ivs]))
    return out


def phone_median_formants(y: np.ndarray, sr: float, a: float, b: float):
    seg = y[int(a * sr):int(b * sr)]
    if seg.size < int(0.04 * sr):
        return None
    lo = int(0.15 * seg.size)
    hi = int(0.85 * seg.size)
    seg = seg[lo:hi]
    dur = seg.size / sr
    w = min(0.040, max(0.018, dur * 0.5))  # short singing phones: shrink window
    snd = parselmouth.Sound(seg, sr)
    form = snd.to_formant_burg(time_step=w / 4.0,
                               maximum_formant=5500.0, window_length=w)
    f1s, f2s = [], []
    for i in range(1, form.get_number_of_frames() + 1):
        t = form.get_time_from_frame_number(i)
        f1 = form.get_value_at_time(1, t)
        f2 = form.get_value_at_time(2, t)
        if math.isfinite(f1) and math.isfinite(f2) and 200 <= f1 <= 1200 and 500 <= f2 <= 3500:
            f1s.append(f1)
            f2s.append(f2)
    if not f1s:
        return None
    return float(np.median(f1s)), float(np.median(f2s)), len(f1s)


def main() -> int:
    import soundfile as sf

    y_wav, sr = sf.read(os.path.join(REF_DIR, f"{STEM}.wav"), dtype="float64")
    if y_wav.ndim > 1:
        y_wav = y_wav.mean(1)
    f0 = np.load(os.path.join(REF_DIR, f"{STEM}.f0.npy"))
    meta = json.load(io.open(os.path.join(REF_DIR, "tg", "metadata.json"),
                             encoding="utf-8"))[0]
    reg = load_registry()
    proto = {e["inventory_id"]: (e["prototype"]["f1"]["median"],
                                 e["prototype"]["f2"]["median"])
             for e in reg["entries"].values()
             if e["kind"] == "vowel" and e["valid"]}

    hop = len(y_wav) / f0.size  # samples per f0 frame (512 @ 44.1k)
    frame_t = np.arange(f0.size) * hop / sr

    # ---- R1: measured f0 (f0.npy) vs metadata synthesis track -------------
    # metadata "f0" is a frame-level track (~521 values), not per-note targets;
    # per-note MIDI lives in "note_pitch". Compare signal-level, no token zip.
    meta_f0 = np.array([float(x) for x in str(meta["f0"]).split()])
    # metadata f0 track covers the vocal region only (meta["time"] = [ms, ms])
    t_lo, t_hi = [float(x) / 1000.0 for x in meta.get("time", [0, int(frame_t[-1] * 1000)])]
    meta_t = np.linspace(t_lo, t_hi, meta_f0.size)
    interp = np.interp(frame_t, meta_t, meta_f0)
    voiced = (interp > 0) & (f0 > 0)
    cents_arr = 1200.0 * np.log2(np.maximum(f0[voiced], 1e-3) /
                                 np.maximum(interp[voiced], 1e-3))
    r1 = {
        "n_meta_track_frames": int(meta_f0.size),
        "n_voiced_frames_compared": int(voiced.sum()),
        "median_abs_cents": round(float(np.median(np.abs(cents_arr))), 1) if cents_arr.size else None,
        "p90_abs_cents": round(float(np.percentile(np.abs(cents_arr), 90)), 1) if cents_arr.size else None,
        "note": ("f0.npy (bundle extraction) vs metadata synthesis track, "
                 "linear-interpolated onto the mel grid; signal-level "
                 "self-consistency of the reference, not a tone-rule check"),
    }

    # per-word measured median f0 (rhythm+tone table)
    tiers = parse_textgrid(os.path.join(REF_DIR, f"{STEM}.TextGrid"))
    words = next(iv for name, iv in tiers if name == "words")
    seg_iv = [(a, b, t) for a, b, t in words if t not in ("SP", "AP")]
    note_pitch = [int(x) for x in str(meta.get("note_pitch", "")).split()]
    r1_words = []
    for idx, (a, b, w) in enumerate(seg_iv):
        m = (frame_t >= a) & (frame_t <= b) & (f0 > 0)
        med = float(np.median(f0[m])) if m.sum() >= 3 else None
        r1_words.append({"word": w, "window": [round(a, 2), round(b, 2)],
                         "measured_median_f0": round(med, 1) if med else None})
    r1["words"] = r1_words

    # ---- R2: vowel-phone formants vs yue prototypes -----------------------
    phones = next(iv for name, iv in tiers if name.startswith("phones") or name == "phones")
    if len(phones) < 5:  # fallback: second tier
        phones = tiers[1][1]
    r2_rows, r2_skipped = [], []
    for a, b, ph in phones:
        if ph in ("SP", "AP") or not ph:
            continue
        inv = PHONE_MAP.get(ph)
        kind = "pure"
        if inv is None:
            inv = DIPH_PHONE.get(ph)
            kind = "diph_mid"
        if inv is None or inv not in proto:
            r2_skipped.append({"phone": ph, "reason": "unmapped"})
            continue
        got = phone_median_formants(y_wav, sr, a, b)
        if got is None:
            r2_skipped.append({"phone": ph, "reason": "too_short_or_unvoiced"})
            continue
        med1, med2, nfr = got
        p1, p2 = proto[inv]
        r2_rows.append({
            "phone": ph, "kind": kind, "inventory_vowel": inv,
            "window": [round(a, 2), round(b, 2)],
            "measured_f1": round(med1, 1), "measured_f2": round(med2, 1),
            "proto_f1": p1, "proto_f2": p2,
            "delta_f1": round(med1 - p1, 1), "delta_f2": round(med2 - p2, 1),
            "n_frames": nfr,
        })
    # per-vowel pooled medians
    by_v = {}
    for r in r2_rows:
        by_v.setdefault(r["inventory_vowel"], []).append(r)
    r2_summary = []
    for v in sorted(by_v):
        rs = by_v[v]
        p1, p2 = proto[v]
        mf1 = float(np.median([r["measured_f1"] for r in rs]))
        mf2 = float(np.median([r["measured_f2"] for r in rs]))
        r2_summary.append({
            "vowel": v, "n_segments": len(rs),
            "measured_f1_median": round(mf1, 1), "measured_f2_median": round(mf2, 1),
            "proto_f1": p1, "proto_f2": p2,
            "delta_f1": round(mf1 - p1, 1), "delta_f2": round(mf2 - p2, 1),
            "phones": sorted({r["phone"] for r in rs}),
        })
    r2 = {"authority": AUTHORITY_YUE,
          "mapping": {**PHONE_MAP, **{k + " (diph_mid)": v for k, v in DIPH_PHONE.items()}},
          "bias_notes": [
              "registry 'a' = long aa from the vowel page; reference ɐ is short a",
              "diphthongs measured at mid-60% only (trajectory not modelled round 1)",
              "singer F0 155-204 Hz raises formant estimates vs the citation corpus (F0 bias)",
          ],
          "per_vowel": r2_summary, "segments": r2_rows, "skipped": r2_skipped}

    # ---- R3: word durations -----------------------------------------------
    r3 = [{"word": t, "dur_s": round(b - a, 3)} for a, b, t in seg_iv]

    out = {
        "decision": "T3-round1",
        "role": "lyrics reference vs yue identity — measurement comparison",
        "reference": {"stem": STEM, "lyrics": meta.get("text"),
                      "sr": int(sr), "n_f0_frames": int(f0.size)},
        "authority": AUTHORITY_YUE,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "r1_f0": r1, "r2_vowels": r2, "r3_durations": r3,
        "open_item": (
            "full lyric RENDER blocked round 1: PCF-1 canonical set = a/e/i/o/u "
            "only (geo-lib authority); no oe/yu component for 想 [s œ:ŋ] etc. "
            "T3 round 2 = component expansion + Route-B render driver."
        ),
    }
    with io.open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)

    print(f"R1 f0   voiced_frames={r1['n_voiced_frames_compared']} "
          f"med|cents|={r1['median_abs_cents']} p90={r1['p90_abs_cents']}")
    for s in r2_summary:
        print(f"R2 {s['vowel']:>3}  n={s['n_segments']}  F1 {s['measured_f1_median']:>6.1f} (d={s['delta_f1']:+6.1f})"
              f"  F2 {s['measured_f2_median']:>6.1f} (d={s['delta_f2']:+6.1f})  phones={s['phones']}")
    print(f"R3 durations: {len(r3)} words, total {sum(d['dur_s'] for d in r3):.2f}s")
    print("open_item:", out["open_item"][:80], "...")
    print("->", OUT_JSON)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
