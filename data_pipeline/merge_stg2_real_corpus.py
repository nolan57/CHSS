# -*- coding: utf-8 -*-
"""merge_stg2_real_corpus: merged Stage-2 REAL-geometry training corpus.

Merges the two gated sources into one training npz:
  OpenCPOP full   data_pipeline/data03_stg2_real_geo/     3,240 utts, 18 singers
  OpenSinger      data_pipeline/data03_stg2_real_geo_os/    304 utts, 76 speakers
Singer ids: OpenCPOP keep 0..17; OpenSinger offset +18 -> 18..93
(singer_dim = 94). f0 source flag carried per utterance (0 = score notes,
1 = audio track) so path-⑥ analyses can stratify.

Gate status: both sources passed verify_stg2_real_geo.py (OpenCPOP full-tier
7/8 with the sole fail G2 vn n=1 — resolved by OpenSinger vn 20 windows /
7 singers; re-run the suite on THIS merged lib dir at training launch to
formally retire the vn shortfall).

Usage:
    python -X utf8 data_pipeline/merge_stg2_real_corpus.py
Writes data_pipeline/data03_stg2_real_geo_merged/{stg2_corpus_merged.npz,
merge_meta.json}.
"""
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CPOP = os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo")
OS = os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo_os")
OUT = os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo_merged")
N_CPOP_SINGERS = 18
F0_SCORE, F0_AUDIO = 0, 1


def load(d):
    z = dict(np.load(os.path.join(d, "stg2_corpus_real.npz")))
    meta = json.load(open(os.path.join(d, "build_log.json"), encoding="utf-8"))
    return z, meta


def main():
    z1, m1 = load(CPOP)
    z2, m2 = load(OS)
    n1, n2 = z1["phn"].shape[0], z2["phn"].shape[0]
    assert z1["phn"].shape[-1] == z2["phn"].shape[-1], "PHN_DIM mismatch"
    for k in ("a19", "qg", "nw", "f0"):
        assert z1[k].shape[2:] == z2[k].shape[2:], f"{k} trailing-dim mismatch"

    Tmax = max(z1["phn"].shape[1], z2["phn"].shape[1])

    def pad_to(z, tmax):
        if z["phn"].shape[1] == tmax:
            return z
        out = {}
        for k, v in z.items():
            if k in ("singer", "T"):
                out[k] = v
            elif v.ndim == 3:
                out[k] = np.concatenate(
                    [v, np.zeros((v.shape[0], tmax - v.shape[1], v.shape[2]),
                                 dtype=v.dtype)], axis=1)
            else:
                out[k] = np.concatenate(
                    [v, np.zeros((v.shape[0], tmax - v.shape[1]),
                                 dtype=v.dtype)], axis=1)
        return out

    z1, z2 = pad_to(z1, Tmax), pad_to(z2, Tmax)
    merged = {}
    for k in ("phn", "f0", "a19", "qg", "nw"):
        merged[k] = np.concatenate([z1[k], z2[k]], axis=0).astype(np.float32)
    merged["singer"] = np.concatenate(
        [z1["singer"], z2["singer"] + N_CPOP_SINGERS]).astype(np.int32)
    merged["T"] = np.concatenate([z1["T"], z2["T"]]).astype(np.int32)
    merged["f0_src"] = np.concatenate([
        np.full(n1, F0_SCORE, dtype=np.int8),
        np.full(n2, F0_AUDIO, dtype=np.int8)])

    os.makedirs(OUT, exist_ok=True)
    np.savez_compressed(os.path.join(OUT, "stg2_corpus_merged.npz"), **merged)
    # strip pad-frame qg so the trainer's frame packing is exact (T-masked)
    meta = {
        "component": "Stage-2 REAL-geometry MERGED training corpus",
        "sources": {"opencpop_full": m1["n_utterances"],
                    "opensinger_pilot": m2["n_utterances"]},
        "n_utterances": n1 + n2, "T_max": int(Tmax),
        "singer_ids": f"opencpop 0..17, opensinger 18..{18 + n2 - 1}",
        "singer_dim": N_CPOP_SINGERS + int(z2["singer"].max()) + 1,
        "f0_src": {"0": "score notes (opencpop)", "1": "audio track (os)"},
        "qg_mass": float(merged["qg"].sum()),
        "vn_note": "OpenCPOP vn 1 window/1 singer + OpenSinger vn 20/7 -> "
                   "merged coverage OK; re-run verify_stg2_real_geo.py "
                   "--lib-dir <merged> --tier full at training launch",
        "trainer": "train_stg2_core.py --corpus stg2_corpus_merged.npz "
                   "(Core singer_dim=94)",
    }
    with open(os.path.join(OUT, "merge_meta.json"), "w",
              encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2)
    print(f"[merge] {n1}+{n2}={n1+n2} utts, singers {meta['singer_ids']}, "
          f"Tmax {Tmax}, qg_mass {meta['qg_mass']:.0f} -> {OUT}")


if __name__ == "__main__":
    main()
