# -*- coding: utf-8 -*-
"""V4.2-B-b-04 Stage-2 ZERO-GPU PREP (no GPU, no gates, no training).

Scoped to MATCH the Stage-1 gate structure: corpus-wide SCHEDULE-level
determinism (the actual Stage-2 conditioning seam, cheap per-frame) + L3
16 kHz render determinism on an 18-singer stratified sample (one utterance
per corpus singer, Stage-1-identical stratification). CPU only.

Locks the three Stage-2 seams (decision-record next-action item 7):
  1. PHONEME VOCABULARY  -- fixed OpenCPOP inventory (23 initials + 35 finals
     + SP/AP, with the corpus-missing finals `iong`,`ue` registered via the
     decision-record fallbacks iong->ong, ue->e and NOT occupying vocab
     slots), locked as PHN_DIM = 58 before any Stage-2 GPU spend.
  2. CONDITIONING SEAM    -- the ONLY Stage-2 code edit in m6_flowmatch.py:
     cond := cat([zbio, controls])  ->  cat([zbio, controls, phn_onehot]);
     cond_dim := Z_DIM + CONTROL_DIM + PHN_DIM. Geometry (19->44, D6) and L3
     physics family UNCHANGED (L3 = closed-glottis contract, locked).
  3. DETERMINISM          -- every corpus schedule rebuilt twice must be
     bit-identical (schedule_19 -> A19), and every rendered utterance
     (stratified 18) must be bit-identical + finite (render_transition_16k).

Output: stg2_prep_out.json
"""
import glob
import hashlib
import json
import os
import time

import numpy as np

import verify_b_b02 as bb
import verify_b_b04 as b4

OUT = "stg2_prep_out.json"
ANN_DIR = os.path.join("data_pipeline", "data02_out", "ann")

FPS = 100
SP = "SP"
AP = "AP"

INITIALS = ["b", "p", "m", "f", "d", "t", "n", "l", "g", "k", "h",
            "j", "q", "x", "zh", "ch", "sh", "r", "z", "c", "s",
            "y", "w"]
FINALS = ["a", "o", "e", "i", "u", "v", "ai", "ei", "ui", "ao", "ou",
          "iu", "ie", "ve", "er", "an", "en", "in", "un", "vn",
          "ang", "eng", "ing", "ong", "ia", "ua", "uo", "ue",
          "iong", "ian", "iao", "iang", "uan", "uang", "uai"]
FALLBACK = {"iong": "ong", "ue": "e"}  # decision-record next-action item 5
# corpus-missing finals (fallback keys) are fallback-registered, NOT vocab
# slots: dedup exactly like stg2_cloud_prep.py so PHN_DIM = 58 (frozen
# Stage-2 seam contract; a pre-2026-10-05 duplicate `iong` here inflated
# this to 60).
_finals_fb = [f for f in FINALS if f not in FALLBACK]
_fb_vals = list(FALLBACK.values())
PHN = sorted(set(INITIALS) | set(_finals_fb) | set(_fb_vals)) + [SP, AP]
PHN_IDX = {p: i for i, p in enumerate(PHN)}
PHN_DIM = len(PHN_IDX)
assert len(set(PHN)) == len(PHN), "PHN must be duplicate-free"


def sha16(by):
    return hashlib.sha256(by).hexdigest()[:16]


def main():
    t0 = time.time()
    files = sorted(glob.glob(os.path.join(ANN_DIR, "*.json")))

    # stratify: one utterance per singer index (Stage-1 Q-stratification reuse)
    strat = {}
    for fp in files:
        singer = int(os.path.basename(fp).split("_")[1])
        strat.setdefault(singer, fp)
    strat_files = [strat[s] for s in sorted(strat)]  # 18

    n_corpus = 0
    schedule_det = True
    renders = []
    for fp in files:
        ir = b4.from_opencpop_ann(fp)
        T = int(np.ceil(ir.phn[-1][2] * FPS)) + 1
        ids, tokens, segs = b4.build_phn_timeline(ir, T, fps=FPS)
        a1, _ = b4.schedule_19(segs, T, fps=FPS)
        a2, _ = b4.schedule_19(segs, T, fps=FPS)
        schedule_det = schedule_det and bool(np.array_equal(a1, a2))
        n_corpus += 1
    sched_deterministic = bool(schedule_det)

    for fp in strat_files:
        ir = b4.from_opencpop_ann(fp)
        T = int(np.ceil(ir.phn[-1][2] * FPS)) + 1
        ids, tokens, segs = b4.build_phn_timeline(ir, T, fps=FPS)
        a19, _ = b4.schedule_19(segs, T, fps=FPS)
        up = np.asarray([b4.up44(a19[k]) for k in range(T)])
        p1 = bb.render_transition_16k(up)
        p2 = bb.render_transition_16k(up)
        renders.append({
            "file": os.path.basename(fp),
            "singer": int(os.path.basename(fp).split("_")[1]),
            "phonemes": tokens,
            "render_deterministic": bool(np.array_equal(p1, p2)),
            "render_finite": bool(np.isfinite(p1).all()),
            "rms": round(float(np.sqrt(np.mean(p1 ** 2))), 4),
        })

    report = {
        "component": "V4.2-B-b-04 Stage-2 ZERO-GPU PREP (no GPU/gates/train)",
        "chain": "ann -> phn timeline -> schedule_19 -> up44 -> "
                 "render_transition_16k",
        "vocabulary": {
            "PHN_DIM": PHN_DIM,
            "n_initials": len(INITIALS),
            "n_finals": len(FINALS),
            "missing_corpus_finals": sorted(set(FALLBACK)),  # fallback-registered
            "fallbacks": FALLBACK,
        },
        "conditioning_seam": {
            "current": "m6_flowmatch.py: cond := cat([zbio, controls]); "
                       "cond_dim := Z_DIM + CONTROL_DIM",
            "stage2": "cond := cat([zbio, controls, phn_onehot]); "
                      "cond_dim := Z_DIM + CONTROL_DIM + PHN_DIM(%d)" % PHN_DIM,
            "geometry_19_44": "UNCHANGED (D6 locked); L3 family UNCHANGED",
        },
        "corpus_schedule_deterministic": sched_deterministic,
        "n_corpus_ann": n_corpus,
        "stratified_render_deterministic": bool(all(
            r["render_deterministic"] for r in renders)),
        "stratified_all_finite": bool(all(
            r["render_finite"] for r in renders)),
        "renders": renders,
        "elapsed_s": round(time.time() - t0, 1),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("[stg2-prep] %d ann; schedule deterministic=%s; stratified "
          "render deterministic=%s finite=%s -> %s (%.1f s)" % (
              n_corpus, sched_deterministic,
              report["stratified_render_deterministic"],
              report["stratified_all_finite"], OUT, time.time() - t0))


if __name__ == "__main__":
    main()
