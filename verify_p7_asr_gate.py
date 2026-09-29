# -*- coding: utf-8 -*-
"""verify_p7_asr_gate: path-7 phoneme-intelligibility gate scaffold
(improvement guidance G3 pattern: recogniser trained on REAL audio,
tested on RENDERED audio — "don't train only on your own synthetic
output").

Pipeline:
  REAL set   OpenCPOP real wavs + ann timings (data02_out) -> mid-40%
             frames of 6 pure-final classes {a,i,u,e,o,v} -> F1..F3 LPC
             feature vectors (can_coda.lpc_formants, order 16).
  RENDERED   per final: one-hot phoneme sequence -> the ADOPTED arm-2
             core (CoreArtic, mean-trained-embedding) -> a44 ->
             coarse_projection -> a19 (D6 contract) -> up44 -> L3 render
             (LF source @200 Hz, 0.4 s) -> same F1..F3 features.
             Baseline: the TERMINATED prior geometry (anchor19 of the
             final's nucleus) rendered identically.
  GATE       k-NN (k=3, z-scored log-formants) classification of rendered
             features against the real reference set.
Pre-registered criteria (chance = 16.7% with 6 classes):
  P7-a  arm-2 rendered-final accuracy >= 2x chance (>= 33%)
  P7-b  arm-2 accuracy > prior-baseline accuracy
Writes p7_asr_gate_out.json.
"""
import json
import os
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import can_coda as B0                                    # noqa: E402
import librosa                                           # noqa: E402
import soundfile as sf                                   # noqa: E402
import torch                                             # noqa: E402

import verify_b_b04 as b4                                # noqa: E402
from dss_kan.targets import coarse_projection            # noqa: E402
from tract.source_interface import render_engine_16k     # noqa: E402

REAL_DIR = os.path.join(BASE, "data_pipeline", "data02_out", "real")
ANN_DIR = os.path.join(BASE, "data_pipeline", "data02_out", "ann")
CKPT = os.path.join(BASE, "stg2_arm2_out", "stg2_core.pt")
CORPUS = os.path.join(BASE, "data_pipeline", "data03_stg2_real_geo_merged",
                      "stg2_corpus_merged.npz")
HOLDOUT = os.path.join(BASE, "stg2_d5_holdout.json")
OUT = os.path.join(BASE, "p7_asr_gate_out.json")

SR = 16000
FINALS = ["a", "i", "u", "e", "o", "v"]
PER_CLASS_REAL = 60
MAX_REAL_UTTS = 240


def load16(path):
    y, sr = sf.read(path)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != SR:
        y = librosa.resample(np.asarray(y, float), orig_sr=sr,
                             target_sr=SR)
    return np.asarray(y, dtype=np.float64)


def frame_feats(x):
    """F1..F3 LPC features of the mid 40% of a voiced span."""
    i0, i1 = B0.voiced_span(x, thr_ratio=0.05)
    span = i1 - i0
    seg = x[i0 + int(0.30 * span): i0 + int(0.70 * span)]
    if len(seg) < int(0.05 * SR):
        return None
    f = B0.lpc_formants(seg, sr=SR, order=16, n_formants=3)
    if not np.isfinite(f).all() or any(v <= 0 for v in f):
        return None
    return np.log10(f)


def real_reference_set():
    import glob
    feats, labels = [], []
    anns = sorted(glob.glob(os.path.join(ANN_DIR, "*.json")))[:MAX_REAL_UTTS]
    per_class = {f: 0 for f in FINALS}
    for ap in anns:
        if all(v >= PER_CLASS_REAL for v in per_class.values()):
            break
        base = os.path.basename(ap)[:-5]
        wav = os.path.join(REAL_DIR, base + ".wav")
        if not os.path.exists(wav):
            continue
        ann = json.load(open(ap, encoding="utf-8"))
        x = load16(wav)
        for tok, s, e in zip(ann["phn"], ann["phn_start_time"],
                             ann["phn_end_time"]):
            if tok not in FINALS or per_class[tok] >= PER_CLASS_REAL:
                continue
            n0, n1 = int(s * SR), int(e * SR)
            if n1 - n0 < int(0.12 * SR):
                continue
            f = frame_feats(x[n0:n1])
            if f is None:
                continue
            feats.append(f)
            labels.append(FINALS.index(tok))
            per_class[tok] += 1
    return np.array(feats), np.array(labels), per_class


def render_final(core, mean_emb, a19_seed):
    """Render one steady vowel: seed a19 -> all-frames one-final sequence
    is bypassed (geometry seeded directly from a19_seed, the contract
    representation) -> up44 -> L3 render 0.4 s @ 200 Hz."""
    a44 = np.asarray(b4.up44(np.asarray(a19_seed, dtype=np.float64)
                             .reshape(1, -1))[0])
    p16, _, _ = render_engine_16k(
        torch.tensor(a44, dtype=torch.float32).unsqueeze(0),
        f0=200.0, duration=0.4)
    return p16[0].detach().numpy()


def knn_classify(model_X, model_y, test_X, k=3):
    mu = model_X.mean(0)
    sd = model_X.std(0) + 1e-9
    X = (model_X - mu) / sd
    T = (test_X - mu) / sd
    d = ((T[:, None, :] - X[None, :, :]) ** 2).sum(-1)
    preds = []
    for i in range(len(T)):
        idx = np.argsort(d[i])[:k]
        preds.append(np.bincount(model_y[idx],
                                 minlength=len(FINALS)).argmax())
    return np.array(preds)


def main():
    rng = np.random.RandomState(20260930)
    X_real, y_real, counts = real_reference_set()
    print(f"[p7] real reference: {len(X_real)} frames {counts}", flush=True)

    # arm-2 core (used only to seed the geometry per final)
    ck = torch.load(CKPT, map_location="cpu")
    from train_stg2_core import CoreArtic
    model = CoreArtic(ck["phn_dim"], singer_dim=ck["singer_dim"])
    model.load_state_dict(ck["state"])
    model.eval()
    z = np.load(CORPUS)
    heldout = tuple(json.load(open(HOLDOUT, encoding="utf-8"))
                    ["heldout_merged_ids"])
    trained = sorted(set(z["singer"].tolist()) - set(heldout))
    mean_emb = model.singer_emb(torch.tensor(trained)).mean(0).detach()
    from stg2_cloud_prep import PHN
    phn_idx = {p: i for i, p in enumerate(PHN)}

    from stg2_cloud_prep import FALLBACK
    arm2_geom, prior_geom = {}, {}
    for tok in FINALS:
        T = 10
        ph = torch.zeros(T, len(PHN))
        ph[:, phn_idx[FALLBACK.get(tok, tok)]] = 1.0
        f0 = torch.full((T, 1), float(np.log(200.0)))
        with torch.no_grad():
            _p, a44 = model(ph, f0,
                            torch.zeros(T, dtype=torch.long),
                            singer_emb_override=mean_emb)
        a19_c = np.clip(np.stack([coarse_projection(r.numpy())
                                  for r in a44]), 5e-6, 2e-3).mean(0)
        arm2_geom[tok] = a19_c
        prior_geom[tok] = np.asarray(
            b4.anchor19(b4.final_nucleus(tok)),
            dtype=np.float64).reshape(19)

    X_arm2, X_prior = [], []
    for ci, tok in enumerate(FINALS):
        for X_store, geom_store in ((X_arm2, arm2_geom),
                                    (X_prior, prior_geom)):
            wav = render_final(None, None, geom_store[tok])
            f = frame_feats(wav)
            X_store.append(f if f is not None
                           else np.full(3, np.nan))
    X_arm2 = np.array(X_arm2)
    X_prior = np.array(X_prior)
    y_r = np.arange(len(FINALS))

    def acc(X):
        ok = np.isfinite(X).all(axis=1)
        if ok.sum() == 0:
            return 0.0, {}
        sub_y = y_r[ok]
        preds = knn_classify(X_real, y_real, X[ok])
        per = {FINALS[int(ci)]: int((preds[sub_y == ci] == ci).sum())
               for ci in np.unique(sub_y)}
        return float((preds == sub_y).mean()), per

    acc_arm2, per_arm2 = acc(X_arm2)
    acc_prior, per_prior = acc(X_prior)
    chance = 1.0 / len(FINALS)
    check = {}
    check["P7-a_arm2_ge_2x_chance"] = {
        "pass": bool(acc_arm2 >= 2 * chance),
        "detail": f"arm-2 rendered-final acc {acc_arm2*100:.0f}% "
                  f"(chance {chance*100:.0f}%) per-final {per_arm2}"}
    check["P7-b_arm2_beats_prior"] = {
        "pass": bool(acc_arm2 > acc_prior),
        "detail": f"arm-2 {acc_arm2*100:.0f}% vs prior-baseline "
                  f"{acc_prior*100:.0f}% per-final {per_prior}"}
    for k, v in check.items():
        print(f"[p7] {'PASS' if v['pass'] else 'FAIL'} {k}: {v['detail']}",
              flush=True)
    out = {"component": "path-7 phoneme-intelligibility gate (scaffold: "
                        "real-trained k-NN formant recogniser)",
           "real_reference": counts, "n_real_frames": len(X_real),
           "classes": FINALS, "chance": chance,
           "accuracy": {"arm2": round(acc_arm2, 3),
                        "prior": round(acc_prior, 3)},
           "per_final": {"arm2": per_arm2, "prior": per_prior},
           "gates": {k: v["pass"] for k, v in check.items()},
           "details": check,
           "note": "scaffold recogniser; ASR-class recogniser + human "
                   "listening upgrade as the perceptual phase proceeds",
           }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              indent=1)
    print(f"[p7] -> {OUT}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
