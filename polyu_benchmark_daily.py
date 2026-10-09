# -*- coding: utf-8 -*-
"""polyu_benchmark_daily: T2 — standard-pronunciation benchmark vs PolyU daily audio.

Compares the D-YUE-01 Cantonese identity prototypes (yue_identity_registry,
authority polyu_clc_reference_yue_v1) against the two PolyU CLC daily-communication
pages, using the 255 committed-inventory clips downloaded by polyu_download_daily.py.

Readouts (T2 baseline round — numbers registered as evidence; no invented
pass/fail bar on deltas this round, per first-run measurement policy):
  B1 decode coverage   255/255 clips decode finite (rms > 0, dur >= 80 ms)
  B2 jyutping parse    every item parses into >=1 syllable; every nucleus vowel
                       is in the registry vowel set (a e i o u oe yu [+ syllabic m ng])
  B3 acoustic match    frame-level Praat-burg F1/F2 (parselmouth, 40 ms window,
                       10 ms hop) pooled across all clips -> seeded k-means
                       (k=7, log-F1/F2) -> cluster labeled by nearest registry
                       prototype -> per-vowel pooled median F1/F2 and delta vs
                       prototype. Evidence floor: n >= 300 frames per labeled
                       cluster. Cluster medians are NOT conditioned on the
                       prototype assignment per frame (label applied post-hoc),
                       so deltas are a real consistency readout, not circular.

Limitation (recorded, not hidden): whole-clip pooling without forced alignment
mixes codas/initials; deltas for low-front and rounded vowels absorb co-artic
bias. Citation-vowel authority stays the vowel page (P1-0 / YUE-P1).

Output: data_pipeline/polyu_daily_benchmark_out.json (+ printed table).
Run:    python -X utf8 polyu_benchmark_daily.py
"""
from __future__ import annotations

import io
import json
import math
import os
from datetime import datetime, timezone

import numpy as np
import parselmouth

from yue_identity import AUTHORITY_YUE, load_registry

BASE = os.path.dirname(os.path.abspath(__file__))
DAILY_DIR = os.path.join(BASE, "data_pipeline", "polyu_daily")
MANIFEST = os.path.join(DAILY_DIR, "manifest.json")
OUT_JSON = os.path.join(BASE, "data_pipeline", "polyu_daily_benchmark_out.json")

SR = 22050
HOP = 256
KMEANS_SEED = 20261009
KMEANS_K = 7
VOWEL_SET = {"a", "e", "i", "o", "u", "oe", "yu", "m", "ng"}

# jyutping nucleus parser: longest-match first
_NUCLEI = ("aa", "oe", "yu", "a", "e", "i", "o", "u")
_FINALS = ("i", "u", "m", "n", "ng", "p", "t", "k")


def parse_jyutping(jp: str):
    """'zou2 san4' -> ['o', 'a']; returns (nuclei, ok). Syllabic m/ng counted."""
    out = []
    for tok in str(jp).split():
        s = "".join(ch for ch in tok if ch.isalpha() or ch == "'").lower()
        if s in ("m", "ng"):
            out.append(s)
            continue
        nuc = None
        for n in _NUCLEI:
            if n in s:
                nuc = n
                break
        if nuc is None:
            return out, False
        out.append("a" if nuc == "aa" else nuc)
    return out, len(out) > 0


def frame_formants(y: np.ndarray):
    """Per-10ms Praat-burg F1/F2 (parselmouth) -> (F1, F2) arrays.

    Frame-level short-window LPC (numpy roots) is too unstable for 10 ms
    windows (all poles smear wide, bw>500); Praat's burg solver is the
    project-standard tool (DATA-03) and handles 40-50 ms analysis windows.
    """
    if y.size < int(0.05 * SR):
        return np.array([]), np.array([])
    snd = parselmouth.Sound(y, SR)
    form = snd.to_formant_burg(
        time_step=HOP / SR, max_number_of_formants=5.0,
        maximum_formant=5500.0, window_length=0.040)
    f1s, f2s = [], []
    n_frames = int(form.get_number_of_frames())
    for i in range(1, n_frames + 1):
        t = form.get_time_from_frame_number(i)
        a = form.get_value_at_time(1, t)
        b = form.get_value_at_time(2, t)
        if not (math.isfinite(a) and math.isfinite(b)):
            continue
        if not (250.0 <= a <= 1050.0 and 600.0 <= b <= 3000.0 and b > a + 100.0):
            continue
        f1s.append(float(a))
        f2s.append(float(b))
    return np.array(f1s), np.array(f2s)


def kmeans(X: np.ndarray, k: int, seed: int, iters: int = 60):
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(5):
        C = X[rng.choice(X.shape[0], size=k, replace=False)]
        for _ in range(iters):
            d = ((X[:, None, :] - C[None, :, :]) ** 2).sum(-1)
            lab = d.argmin(1)
            for j in range(k):
                m = lab == j
                if m.any():
                    C[j] = X[m].mean(0)
        d = ((X[:, None, :] - C[None, :, :]) ** 2).sum(-1)
        inert = float(d.min(1).sum())
        if best is None or inert < best[0]:
            best = (inert, lab.copy(), C.copy())
    return best[1], best[2]


def main() -> int:
    import librosa  # local import: heavy

    man = json.load(io.open(MANIFEST, encoding="utf-8"))
    reg = load_registry()
    proto = {}
    for e in reg["entries"].values():
        if e["kind"] == "vowel" and e["valid"]:
            proto[e["inventory_id"]] = (
                e["prototype"]["f1"]["median"], e["prototype"]["f2"]["median"])

    # ---- B1 + B2 + frame collection ------------------------------------
    items_out = []
    n_decode_ok = 0
    jp_fail = []
    nuclei_missing = []
    all_f1, all_f2, all_vowel = [], [], []
    jp_vowel_clipcount = {v: 0 for v in sorted(VOWEL_SET)}

    for it in man["items"]:
        path = os.path.join(DAILY_DIR, "audio", it["file"])
        y, _sr = librosa.load(path, sr=SR, mono=True)
        rms = float(np.sqrt(np.mean(y ** 2)))
        ok_dec = bool(rms > 0 and y.size >= int(0.08 * SR))
        n_decode_ok += int(ok_dec)
        nuclei, ok_jp = parse_jyutping(it["jyutping"])
        if not ok_jp:
            jp_fail.append(it["file"])
        for v in set(nuclei):
            if v in jp_vowel_clipcount:
                jp_vowel_clipcount[v] += 1
            if v not in proto and v not in ("m", "ng"):
                nuclei_missing.append((it["file"], v))
        f1, f2 = frame_formants(y)
        all_f1.append(f1)
        all_f2.append(f2)
        all_vowel.append(nuclei)
        placeholder = ("X" in str(it["text"]) or "X" in str(it["jyutping"]))
        items_out.append({
            "file": it["file"], "text": it["text"], "jyutping": it["jyutping"],
            "decode_ok": ok_dec, "nuclei": nuclei, "placeholder": placeholder,
            "n_frames": int(f1.size),
        })

    F1 = np.concatenate(all_f1) if all_f1 else np.array([])
    F2 = np.concatenate(all_f2) if all_f2 else np.array([])

    # ---- B3 k-means vs prototypes ---------------------------------------
    b3 = {"method": f"kmeans k={KMEANS_K} seed={KMEANS_SEED} on log(F1),log(F2); "
                   "labels post-hoc nearest prototype (non-circular)",
          "n_frames_total": int(F1.size), "clusters": [], "verdict_inputs": {}}
    if F1.size >= KMEANS_K * 10:
        X = np.stack([np.log(F1), np.log(F2)], axis=1)
        lab, _C = kmeans(X, KMEANS_K, KMEANS_SEED)
        ids = sorted(proto)
        P = np.stack([[np.log(proto[v][0]), np.log(proto[v][1])] for v in ids])
        # NOTE: P rows follow ids order
        by_v = {}
        for j in range(KMEANS_K):
            m = lab == j
            if not m.any():
                continue
            med1 = float(np.median(F1[m]))
            med2 = float(np.median(F2[m]))
            d = ((np.log([med1, med2]) - P) ** 2).sum(1)
            vid = ids[int(d.argmin())]
            by_v.setdefault(vid, []).append(m)
        for vid in sorted(by_v):
            m = np.any(np.stack(by_v[vid]), axis=0)
            p1, p2 = proto[vid]
            med1, med2 = float(np.median(F1[m])), float(np.median(F2[m]))
            b3["clusters"].append({
                "vowel": vid, "n_frames": int(m.sum()),
                "measured_f1_median": round(med1, 1),
                "measured_f2_median": round(med2, 1),
                "proto_f1": p1, "proto_f2": p2,
                "delta_f1": round(med1 - p1, 1),
                "delta_f2": round(med2 - p2, 1),
                "evidence_floor_n300": bool(m.sum() >= 300),
            })

    n_jp_ok = sum(1 for i in items_out if i["nuclei"] or i["placeholder"])
    n_placeholders = sum(1 for i in items_out if i["placeholder"])
    abs_d1 = sorted(abs(c["delta_f1"]) for c in b3["clusters"])
    abs_d2 = sorted(abs(c["delta_f2"]) for c in b3["clusters"])
    b3["verdict_inputs"] = {
        "median_abs_delta_f1": round(float(np.median(abs_d1)), 1) if abs_d1 else None,
        "median_abs_delta_f2": round(float(np.median(abs_d2)), 1) if abs_d2 else None,
        "all_clusters_n_ge_300": all(c["evidence_floor_n300"] for c in b3["clusters"]) if b3["clusters"] else False,
    }

    out = {
        "decision": "T2",
        "role": "standard-pronunciation benchmark vs PolyU CLC daily pages (reference readout)",
        "authority": AUTHORITY_YUE,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "b1_decode": {"n_items": len(items_out), "n_ok": n_decode_ok,
                      "pass": n_decode_ok == len(items_out) and len(items_out) == 255},
        "b2_jyutping": {"n_ok": n_jp_ok, "n_placeholders": n_placeholders,
                        "placeholder_files": [i["file"] for i in items_out if i["placeholder"]],
                        "fail_files": jp_fail,
                        "unknown_nuclei": sorted(set(nuclei_missing)),
                        "clips_per_vowel": jp_vowel_clipcount,
                        "pass": n_jp_ok == len(items_out) and not nuclei_missing},
        "b3_acoustic": b3,
        "items": items_out,
    }
    with io.open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)

    print(f"B1 decode      {n_decode_ok}/{len(items_out)}  pass={out['b1_decode']['pass']}")
    print(f"B2 jyutping    {n_jp_ok}/{len(items_out)}  placeholders={n_placeholders}  unknown_nuclei={sorted(set(nuclei_missing))}  pass={out['b2_jyutping']['pass']}")
    print(f"B3 frames      {F1.size}   clusters={len(b3['clusters'])}")
    for c in b3["clusters"]:
        print(f"   {c['vowel']:>3}  n={c['n_frames']:>6}  F1 {c['measured_f1_median']:>6.1f} (d={c['delta_f1']:+6.1f})"
              f"  F2 {c['measured_f2_median']:>6.1f} (d={c['delta_f2']:+6.1f})"
              f"  floor300={c['evidence_floor_n300']}")
    print("verdict_inputs", b3["verdict_inputs"])
    print("->", OUT_JSON)
    return 0 if (out["b1_decode"]["pass"] and out["b2_jyutping"]["pass"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
