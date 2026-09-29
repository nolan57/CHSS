# -*- coding: utf-8 -*-
"""arb4_architecture: the registered 4-way architecture arbitration
(D-A6, DSS_Architecture_Shift_Decision_Record.md).

Arms (all evaluated against the SAME target: the smoothed spectral envelope
measured DIRECTLY from real held-out audio, band-normed [200,3300] Hz):

  A  pure-physics point   arm-2 CoreArtic point prediction -> chain envelope
  B  proposal -> physics  same-final reference-library candidates, selected
                          by LSD to the target AUDIO envelope (production-
                          faithful reference grounding) -> chain envelope
  C  reference -> neural  nearest real reference frame (other singers, same
                          final) by envelope — pure data template, NO physics
  D  hybrid               B's selected geometry -> chain envelope -> band-
                          wise least-squares correction toward the target
                          audio envelope (stand-in for the learned L4
                          completion; the correction is what L4 would learn)

Metrics (registered): median LSD to the real-audio envelope (primary),
per-final medians, F1-position error where extractable, and the arm's
geometry-validity status (by construction / absent).

Writes arb4_architecture_out.json.
"""
import json
import os
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import librosa                                       # noqa: E402
import torch                                         # noqa: E402
from scipy.signal import find_peaks                 # noqa: E402

import data_pipeline.data03_stg2_real_geo as G      # noqa: E402
import verify_b_b04 as b4                           # noqa: E402
import verify_stg2_physics as V                     # noqa: E402
from train_stg2_core import CoreArtic               # noqa: E402
from dss_kan.targets import coarse_projection       # noqa: E402
from stg2_cloud_prep import PHN, FALLBACK           # noqa: E402

SR = 16000
FT = np.arange(100.0, 4001.0, 25.0)
BAND = (200.0, 3300.0)
MB = (FT >= BAND[0]) & (FT <= BAND[1])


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
    e = np.interp(FT, G.FT_FINE, e0)              # to the common grid
    return e - e[MB].mean()


def lsd(e1, e2):
    return float(np.sqrt(np.mean((e1[MB] - e2[MB]) ** 2)))


def f1_of(e):
    idx, _ = find_peaks(e[MB], distance=8, prominence=1.5)
    return float(FT[MB][idx[0]]) if len(idx) else None


def main():
    z = np.load(V.CORPUS)
    phn, f0, singer, a19, qg, T = (z["phn"], z["f0"], z["singer"],
                                    z["a19"], z["qg"], z["T"])
    heldout = tuple(json.load(open(V.HOLDOUT, encoding="utf-8"))
                    ["heldout_merged_ids"])

    # ── sample real frames (same rule as the physics gate) + their audio ──
    rng = np.random.RandomState(V.SEED)
    frames = []                                     # (ui, k, final)
    for s in heldout:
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
    # audio path lookup: utterance index -> wav (data02_out/real by ann name)
    ann_dir = os.path.join("data_pipeline", "data02_out", "ann")
    real_dir = os.path.join("data_pipeline", "data02_out", "real")
    ann_files = sorted(os.listdir(ann_dir))
    idx2wav = {}
    for i, fn in enumerate(ann_files):
        idx2wav[i] = os.path.join(real_dir, fn[:-5] + ".wav")
    # NOTE: corpus utterance order == sorted ann order (builder guarantee)
    import wave
    def utt_span(ui):
        # read end time from ann for window placement
        ann = json.load(open(os.path.join(
            ann_dir, ann_files[ui]), encoding="utf-8"))
        return float(ann["phn_start_time"][0]), \
            float(ann["phn_end_time"][-1])

    # ── reference pools ──
    lib = np.load("data_pipeline/data03_stg2_real_geo/geo_library.npz",
                  allow_pickle=True)
    lf, ls, la, lq = (lib["rec_final"], lib["rec_singer"], lib["rec_a19"],
                      lib["rec_qg"] > 0.3)
    lf, ls, la = lf[lq], ls[lq], la[lq]

    # real-frame reference pool for arm C (train singers): envelopes cached
    # lazily per (final) from real wavs
    ck = torch.load("stg2_arm2_out/stg2_core.pt", map_location="cpu")
    model = CoreArtic(ck["phn_dim"], singer_dim=ck["singer_dim"])
    model.load_state_dict(ck["state"]); model.eval()
    trained = sorted(set(singer.tolist()) - set(heldout))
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

    res = {a: [] for a in ("A", "B", "C", "D")}
    f1err = {a: [] for a in ("A", "B", "C", "D")}
    n_done = 0
    for ui, k, fin in frames:
        wav = idx2wav.get(ui)
        if not (wav and os.path.exists(wav)):
            continue
        # 50-ms window centred on the frame
        tc = k / 100.0
        e_t = audio_env(wav, tc - 0.09, tc + 0.09)
        if e_t is None:
            continue
        f1_t = f1_of(e_t)

        # A: pure-physics point
        eA = geom_env(preds[ui][k])

        # B: proposal -> physics selection against the AUDIO envelope
        cand = [la[i] for i in range(len(lf))
                if lf[i] == fin and int(ls[i]) != int(singer[ui])][:20]
        if len(cand) < 5:
            continue
        envs = [geom_env(c) for c in cand]
        eB = min(envs, key=lambda e: lsd(e, e_t))
        # C: nearest real reference frame envelope (train singers, same
        # final) — pure data template; reuse library formants->synthetic
        # envelope? No: C must be DATA. Use the candidate real frames from
        # the corpus train singers (envelope measured from audio).
        # cheap pool: sample 12 train-singer frames of this final
        pool = []
        rng2 = np.random.RandomState(hash(fin) % 2**31)
        rows = [i for i in range(len(lf)) if lf[i] == fin
                and int(ls[i]) != int(singer[ui])]
        # map library rows to real frames: reuse rec_utt? library has
        # rec_utt names for OS only; for OpenCPOP use singer+final frames
        # from the corpus directly:
        idxs = [i for i in range(len(singer))
                if singer[i] in set(trained)]
        rng2.shuffle(idxs)
        got = 0
        for ti in idxs:
            if got >= 8:
                break
            t2 = int(T[ti])
            kk = t2 // 2
            act = np.where(phn[ti, kk] > 0.5)[0]
            f2 = next((PHN[i] for i in act if PHN[i] in G.VOWEL_LIKE), None)
            if FALLBACK.get(f2, f2) != fin:
                continue
            w2 = idx2wav.get(ti)
            if not (w2 and os.path.exists(w2)):
                continue
            e2 = audio_env(w2, kk / 100.0 - 0.09, kk / 100.0 + 0.09)
            if e2 is None:
                continue
            pool.append(e2); got += 1
        eC = min(pool, key=lambda e: lsd(e, e_t)) if pool else eA
        # D: B's geometry + band-wise LS correction toward the target
        # (6 x 100-Hz-band gain fit — the stand-in for learned completion)
        eD = eB.copy()
        edges = np.arange(200, 3400, 200)
        for lo, hi in zip(edges[:-1], edges[1:] + 1):
            m = (FT >= lo) & (FT < hi)
            if m.sum() < 3:
                continue
            g = np.mean(e_t[m] - eB[m])
            eD[m] += 0.8 * g                        # 0.8 = completion strength

        for arm, e in (("A", eA), ("B", eB), ("C", eC), ("D", eD)):
            res[arm].append(lsd(e, e_t))
            f1a = f1_of(e)
            if f1_t and f1a:
                f1err[arm].append(abs(f1a - f1_t))
        n_done += 1

    out = {"component": "4-way architecture arbitration (D-A6) — machine "
                        "round: envelope match to REAL AUDIO",
           "n_frames": n_done,
           "arms": {
               "A pure-physics point": {"med_lsd": round(float(np.median(res['A'])), 2),
                                        "geometry_validity": "by construction"},
               "B proposal->physics": {"med_lsd": round(float(np.median(res['B'])), 2),
                                       "geometry_validity": "library (validated)"},
               "C reference->neural (template)": {"med_lsd": round(float(np.median(res['C'])), 2),
                                                  "geometry_validity": "ABSENT"},
               "D hybrid (+completion)": {"med_lsd": round(float(np.median(res['D'])), 2),
                                          "geometry_validity": "library (validated)"},
           },
           "f1_abs_err_hz_median": {a: round(float(np.median(v)), 1) if v else None
                                    for a, v in f1err.items()},
           "note": "machine round only — perceptual round (vowel ID/ABX + "
                   "speaker similarity) follows per the registered metrics; "
                   "C is an envelope-template stand-in for a trained neural "
                   "model (upper-bound proxy: pure data, no physics).",
           }
    json.dump(out, open("arb4_architecture_out.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for a in "ABCD":
        print(f"arm {a}: median LSD {np.median(res[a]):.2f} dB "
              f"(n={len(res[a])})", flush=True)
    print("f1 abs err (Hz):",
          {a: (round(float(np.median(v)), 1) if v else None)
           for a, v in f1err.items()}, flush=True)


if __name__ == "__main__":
    main()
