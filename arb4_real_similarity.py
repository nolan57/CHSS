# -*- coding: utf-8 -*-
"""arb4_real_similarity: pre-listening REAL-sample similarity screen for the
4-way arbitration. For each arm's envelope: nearest-real-sample similarity
(cosine, log-domain, band-normed) against a pool of same-final real
envelopes from TRAIN singers; the REAL target's own nearest-OTHER-real
similarity is the reference ceiling. An arm is LISTENABLE only if its
similarity approaches the real-vs-real ceiling.
Writes arb4_real_similarity_out.json.
"""
import json
import os
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import librosa                                       # noqa: E402
import torch                                         # noqa: E402

import data_pipeline.data03_stg2_real_geo as G      # noqa: E402
import verify_b_b04 as b4                           # noqa: E402
import verify_stg2_physics as V                     # noqa: E402
from train_stg2_core import CoreArtic               # noqa: E402
from dss_kan.targets import coarse_projection       # noqa: E402
from stg2_cloud_prep import PHN, FALLBACK           # noqa: E402

SR = 16000
FT = np.arange(100.0, 4001.0, 25.0)
MB = (FT >= 200.0) & (FT <= 3300.0)


def audio_env(path, t0, t1):
    y, sr = sf.read(path)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != SR:
        y = librosa.resample(np.asarray(y, float), orig_sr=sr, target_sr=SR)
    seg = y[int(t0 * SR):int(t1 * SR)]
    if len(seg) < int(0.05 * SR):
        return None
    w = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    f = np.fft.rfftfreq(len(seg), 1 / SR)
    e = 20 * np.log10(np.interp(FT, f, w) + 1e-12)
    k = np.hanning(9); k /= k.sum()
    e = np.convolve(e, k, mode="same")
    return e - e[MB].mean()


def geom_env(a19row):
    e0 = G.chain_env(np.asarray(b4.up44(a19row.reshape(1, -1))[0],
                                dtype=np.float64))
    e = np.interp(FT, G.FT_FINE, e0)
    return e - e[MB].mean()


def cos_sim(a, b):
    a, b = a[MB], b[MB]
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def main():
    z = np.load(V.CORPUS)
    phn, f0, singer, a19, qg, T = (z["phn"], z["f0"], z["singer"],
                                    z["a19"], z["qg"], z["T"])
    heldout = tuple(json.load(open(V.HOLDOUT, encoding="utf-8"))
                    ["heldout_merged_ids"])
    ann_files = sorted(os.listdir(os.path.join(
        "data_pipeline", "data02_out", "ann")))
    real_dir = os.path.join("data_pipeline", "data02_out", "real")
    trained = sorted(set(singer.tolist()) - set(heldout))

    # ── frames (same rule) ──
    frames = []
    for s in heldout[:2]:                            # OpenCPOP 16,17 only
        utts = sorted([i for i in range(len(singer)) if singer[i] == s])
        take = utts[::max(1, len(utts) // V.PER_SINGER_UTTS)][:V.PER_SINGER_UTTS]
        for ui in take:
            t = int(T[ui])
            elig = [k for k in range(t) if qg[ui, k] >= V.QG_MIN]
            if not elig:
                continue
            pick = np.linspace(0, len(elig) - 1,
                               min(V.PER_UTT_FRAMES, len(elig))).astype(int)
            for p in pick:
                k = elig[p]
                act = np.where(phn[ui, k] > 0.5)[0]
                fin = next((PHN[i] for i in act
                            if PHN[i] in G.VOWEL_LIKE), None)
                if fin:
                    frames.append((ui, k, FALLBACK.get(fin, fin)))

    # ── real reference POOLS per final (train singers, audio envelopes) ──
    rng = np.random.RandomState(20260930)
    cand_ui = [i for i in range(3240) if singer[i] in set(trained)]
    rng.shuffle(cand_ui)
    pools = {}
    need = {f for _, _, f in frames}
    for ti in cand_ui:
        if all(len(v) >= 12 for v in pools.values()) and len(pools) >= len(need):
            break
        t2 = int(T[ti])
        kk = t2 // 2
        act = np.where(phn[ti, kk] > 0.5)[0]
        f2 = next((PHN[i] for i in act if PHN[i] in G.VOWEL_LIKE), None)
        if not f2:
            continue
        f2 = FALLBACK.get(f2, f2)
        if len(pools.get(f2, [])) >= 12:
            continue
        wav = os.path.join(real_dir, ann_files[ti][:-5] + ".wav")
        if not os.path.exists(wav):
            continue
        e = audio_env(wav, kk / 100.0 - 0.09, kk / 100.0 + 0.09)
        if e is not None:
            pools.setdefault(f2, []).append(e)

    # ── arm outputs per frame ──
    ck = torch.load("stg2_arm2_out/stg2_core.pt", map_location="cpu")
    model = CoreArtic(ck["phn_dim"], singer_dim=ck["singer_dim"])
    model.load_state_dict(ck["state"]); model.eval()
    mean_emb = model.singer_emb(torch.tensor(trained)).mean(0).detach()
    preds = {}
    for ui in sorted({u for u, _, _ in frames}):
        t = int(T[ui])
        with torch.no_grad():
            _p, a44 = model(torch.from_numpy(phn[ui, :t]).float(),
                            torch.from_numpy(f0[ui, :t]).float()
                            .reshape(-1, 1),
                            torch.zeros(t, dtype=torch.long),
                            singer_emb_override=mean_emb)
        preds[ui] = np.clip(np.stack([coarse_projection(r.numpy())
                                      for r in a44]), 5e-6, 2e-3)
    lib = np.load("data_pipeline/data03_stg2_real_geo/geo_library.npz",
                  allow_pickle=True)
    lf, ls, la, lq = (lib["rec_final"], lib["rec_singer"], lib["rec_a19"],
                      lib["rec_qg"] > 0.3)
    lf, ls, la = lf[lq], ls[lq], la[lq]

    sims = {a: [] for a in ("A", "B", "C", "D", "REAL")}
    for ui, k, fin in frames:
        wav = os.path.join(real_dir, ann_files[ui][:-5] + ".wav")
        if not os.path.exists(wav) or fin not in pools or len(pools[fin]) < 6:
            continue
        pool = pools[fin]
        tc = k / 100.0
        e_t = audio_env(wav, tc - 0.09, tc + 0.09)
        if e_t is None:
            continue
        eA = geom_env(preds[ui][k])
        cand = [la[i] for i in range(len(lf))
                if lf[i] == fin and int(ls[i]) != int(singer[ui])][:20]
        envs = [geom_env(c) for c in cand]
        eB = min(envs, key=lambda e: float(np.sqrt(np.mean(
            (e[MB] - e_t[MB]) ** 2))))
        # C: nearest real pool member BY envelope distance (no physics)
        eC = min(pool, key=lambda e: float(np.sqrt(np.mean(
            (e[MB] - e_t[MB]) ** 2))))
        # D: B + band correction
        eD = eB.copy()
        edges = np.arange(200, 3400, 200)
        for lo, hi in zip(edges[:-1], edges[1:] + 1):
            m = (FT >= lo) & (FT < hi)
            if m.sum() >= 3:
                eD[m] += 0.8 * np.mean(e_t[m] - eB[m])
        # similarity = cosine to the NEAREST OTHER real pool member
        # (pool members are other singers' real takes of the same final)
        others = pool
        sims["REAL"].append(max(cos_sim(e_t, e) for e in others))
        for arm, e in (("A", eA), ("B", eB), ("C", eC), ("D", eD)):
            sims[arm].append(max(cos_sim(e, eo) for eo in others))

    out = {"component": "arb4 pre-listening REAL-similarity screen",
           "metric": "cosine (log-envelope, band-normed) to the nearest "
                     "OTHER-singer real sample of the same final",
           "ceiling": "REAL = the real target's own similarity to the pool",
           "n_frames": len(sims["REAL"]),
           "similarity_median": {a: round(float(np.median(v)), 4)
                                 for a, v in sims.items()}}
    listenable = {}
    ceil = float(np.median(sims["REAL"]))
    for a in "ABCD":
        m = float(np.median(sims[a]))
        listenable[a] = {"sim": round(m, 4),
                         "gap_to_ceiling": round(ceil - m, 4),
                         "verdict": "LISTENABLE" if m >= 0.90 * ceil
                         else "hold"}
    out["listenable"] = listenable
    json.dump(out, open("arb4_real_similarity_out.json", "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)
    for a in ("REAL", "A", "B", "C", "D"):
        print(f"arm {a}: nearest-real cosine median "
              f"{np.median(sims[a]):.4f} (n={len(sims[a])})", flush=True)


if __name__ == "__main__":
    main()
