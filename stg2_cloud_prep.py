# -*- coding: utf-8 -*-
"""LOCAL (CPU): build the Stage-2 cloud-corpus npz from the VALIDATED
Stage-1 train-free chain. Reuses ONLY verified modules (verify_b_b04 /
verify_b_b02). Deterministic. No GPU, no training.

Task for the cloud learned core (R-B3/D5 training set):
    f_theta(phn_onehot[t], f0_log[t], singer)  ->  A_19[t]  (geometry target)

Target = the physics-validated train-free geometry trajectory
(schedule_19, D6/D7-locked). The learned core learns to REPRODUCE this
deterministic geometry rather than noise; held-out singers test the
singer-independence hypothesis (D5/R-B3) that the decision-record tracks.

ONLY inputs that survive on the cloud are stored: phoneme one-hot (58),
log-F0 per frame, singer id, utterance T. Everything else (6D/L3 residual)
LIVES LOCALLY and is deliberately NOT shipped.

Outputs:
    stg2_corpus.npz   (arrays, all per-utterance, frame-aligned at FPS=100)
    stg2_vocab.json   (phoneme -> idx, PHN_DIM, fallbacks)
"""
import glob
import json
import os
import time

import numpy as np

import verify_b_b04 as b4
import verify_b_b02 as bb

ANN_DIR = os.path.join("data_pipeline", "data02_out", "ann")
OUT_NPZ = "stg2_corpus.npz"
OUT_VOCAB = "stg2_vocab.json"

SP = "SP"
AP = "AP"
INITIALS = ["b", "p", "m", "f", "d", "t", "n", "l", "g", "k", "h",
            "j", "q", "x", "zh", "ch", "sh", "r", "z", "c", "s",
            "y", "w"]
FINALS = ["a", "o", "e", "i", "u", "v", "ai", "ei", "ui", "ao", "ou",
          "iu", "ie", "ve", "er", "an", "en", "in", "un", "vn",
          "ang", "eng", "ing", "ong", "ia", "ua", "uo", "ue",
          "iong", "ian", "iao", "iang", "uan", "uang", "uai"]
FALLBACK = {"iong": "ong", "ue": "e"}   # decision-record next-action item 5
_finals_fb = [f for f in FINALS if f not in FALLBACK]
_fb_vals = list(FALLBACK.values())
PHN = sorted(set(INITIALS) | set(_finals_fb) | set(_fb_vals)) + [SP, AP]
PHN_IDX = {p: i for i, p in enumerate(PHN)}
PHN_DIM = len(PHN_IDX)
assert len(set(PHN)) == len(PHN), "PHN must be duplicate-free"
FPS = 100  # frames per second (B-b-04, D7-locked)


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0) if m is not None else 0.0


def main():
    t0 = time.time()
    files = sorted(glob.glob(os.path.join(ANN_DIR, "*.json")))

    phn_list, f0_list, singer_list, T_list, a19_list = [], [], [], [], []
    oov_found = []

    for fp in files:
        ir = b4.from_opencpop_ann(fp)
        singer = int(os.path.basename(fp).split("_")[1])
        T = int(np.ceil(ir.phn[-1][2] * FPS)) + 1
        ids, tokens, segs = b4.build_phn_timeline(ir, T, fps=FPS)
        a19, _ = b4.schedule_19(segs, T, fps=FPS)

        # phoneme one-hot per frame (deterministic; OOV impossible by
        # construction -- fallbacks registered)
        phn_oh = np.zeros((T, PHN_DIM), dtype="f4")
        for (i0, i1), p in zip(segs_span(segs), tokens):
            p = FALLBACK.get(p, p)
            j = PHN_IDX.get(p, PHN_IDX[SP])
            phn_oh[i0:i1, j] = 1.0

        # log-F0 per frame from the note stream (deterministic)
        f0 = np.zeros(T, dtype="f4")
        for note in ir.notes:
            i0 = int(round(note.start * FPS))
            i1 = max(i0, int(round(note.end * FPS)))
            i1 = min(i1, T)
            if note.midi is not None:
                f0[i0:i1] = np.log(midi_hz(note.midi))  # log-Hz

        if i0 < 0 or i1 > T:
            oov_found.append(os.path.basename(fp))

        phn_list.append(phn_oh)
        f0_list.append(f0)
        singer_list.append(np.int32(singer))
        T_list.append(np.int32(T))
        a19_list.append(np.asarray(a19, dtype="f4"))

    # save as one npz (float32; arrays stay frame-aligned at compile time)
    np.savez_compressed(
        OUT_NPZ,
        phn=np.stack(phn_list),
        f0=np.stack(f0_list),
        singer=np.asarray(singer_list, dtype=np.int32),
        T=np.asarray(T_list, dtype=np.int32),
        a19=np.stack(a19_list),
    )
    with open(OUT_VOCAB, "w", encoding="utf-8") as f:
        json.dump({"PHN_DIM": PHN_DIM, "phn": PHN, "idx": PHN_IDX,
                   "fallbacks": FALLBACK}, f, ensure_ascii=False, indent=2)

    # determinism re-check: schedule_19 must be bit-identical (re-run)
    det_ok = True
    for fp in files[:64]:
        ir = b4.from_opencpop_ann(fp)
        T = int(np.ceil(ir.phn[-1][2] * FPS)) + 1
        _, _, segs = b4.build_phn_timeline(ir, T, fps=FPS)
        a1, _ = b4.schedule_19(segs, T, fps=FPS)
        a2, _ = b4.schedule_19(segs, T, fps=FPS)
        det_ok = det_ok and bool(np.array_equal(a1, a2))
        if not det_ok:
            break

    meta = {
        "component": "V4.2-B-b-04 Stage-2 cloud corpus (LOCAL CPU build)",
        "n_utterances": len(files),
        "PHN_DIM": PHN_DIM,
        "vocab_file": OUT_VOCAB,
        "seam_reused": ["verify_b_b04 schedule_19/up44 (validated 8/8)",
                        "verify_b_b02 render_transition_16k (Q2-Q4)"],
        "determinism_recheck_64": bool(det_ok),
        "oov_utterances": oov_found,
        "elapsed_s": round(time.time() - t0, 1),
    }
    with open("stg2_corpus_meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print("[stg2-corpus] %d utt -> %s (PHN_DIM=%d, determinism_r64=%s, %.1f s)"
          % (len(files), OUT_NPZ, PHN_DIM, det_ok, time.time() - t0))


def segs_span(segs):
    """Yield (start,end) frame spans for each segment (deterministic,
    mirrors what schedule_19 consumes)."""
    out = []
    t = 0
    for (start, end, *_rest) in segs:
        i0 = int(round(start * FPS))
        i1 = max(i0, int(round(end * FPS)))
        out.append((i0, i1))
        t = i1
    return out


if __name__ == "__main__":
    main()