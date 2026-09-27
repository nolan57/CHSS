# -*- coding: utf-8 -*-
"""data03_stg2_real_geo_os: OpenSinger source adapter for the Stage-2
REAL-geometry corpus (improvement-guidance paths ①+⑤, OpenSinger extension).

Consumes the SOFA MFA alignment of OpenSinger (external to this repo):
    D:/Docs/SOFA/opensinger/labels/<Speaker>/transcriptions.csv
        name, ph_seq, ph_dur          (DiffSinger-style; phone-level timing)
    D:/Docs/SOFA/opensinger/labels/<Speaker>/wavs/<name>.wav
        44.1 kHz mono copies (manifest src_wav points at the SS originals)

Why this source exists: the Route-B decision record premise E2 ("OpenSinger
has no phonetic timing") is superseded by the SOFA MFA output — 43,036 utts
aligned over 76 speakers (28 Man / 48 Woman). This unlocks (a) a far
stronger D5/R-B3 singer-independence test (76 vs 18 singers), (b) path-⑥
pitch-dependent geometry material (real songs, wide f0), (c) finals
OpenCPOP lacks (iong; ve present under its own name).

Differences vs the OpenCPOP builder (data03_stg2_real_geo.py — SHARED
inversion machinery imported from there, untouched while its full run is
in flight):
  * phone mapping MFA -> PHN_DIM=58 vocabulary (seam contract unchanged):
        ir -> i   (OpenCPOP transcribes shi/zhi/si as plain i)
        i0 -> i   (neutral-tone i)
        E  -> e   (MFA-singing /E/ variant of the ie/ei family)
        En -> an  (MFA-singing /En/ variant of the ian/an family)
        iong -> ong (existing fallback), ve -> ve (native in vocab)
  * f0: no note annotations -> per-frame f0 TRACK FROM AUDIO (parselmouth,
    floor 60 / ceiling 1000 Hz for singing, 10 ms step, voiced -> log-Hz,
    unvoiced -> 0), sampled onto the FPS=100 frame grid.
  * sampling: per speaker, top-K utterances by DISTINCT mapped finals
    (coverage-directed, deterministic tie-break by name).
  * speaker ids: compact 0..75 within this corpus (training-time merge with
    the OpenCPOP corpus will offset +18; recorded in build meta).

Outputs (under data_pipeline/data03_stg2_real_geo_os/): same schema as the
OpenCPOP builder — stg2_corpus_real.npz / stg2_real_vocab.json /
geo_library.npz / build_log.json + per-utt resume cache (git-ignored).
Verify with verify_stg2_real_geo.py --lib-dir <this dir>.
"""
import argparse
import csv
import json
import os
import pickle
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import data_pipeline.data03_stg2_real_geo as G   # shared, validated machinery
from stg2_cloud_prep import FALLBACK, PHN, PHN_IDX, PHN_DIM, SP  # noqa: F401

SOFA_LABELS = r"D:\Docs\SOFA\opensinger\labels"
OUT_DIR = os.path.join("data_pipeline", "data03_stg2_real_geo_os")
CACHE_DIR = os.path.join(OUT_DIR, "cache")

# MFA(opencpop-extension) -> PHN_DIM=58 vocabulary. Identity for the rest.
OS_MAP = {"ir": "i", "i0": "i", "E": "e", "En": "an", "iong": "ong"}

F0_FLOOR, F0_CEIL = 60.0, 1000.0          # singing range


def map_token(tok):
    return FALLBACK.get(OS_MAP.get(tok, tok), OS_MAP.get(tok, tok))


def read_speakers():
    """{speaker: [(name, ph_seq list, ph_dur list), ...]} from labels CSVs."""
    out = {}
    for spk in sorted(os.listdir(SOFA_LABELS)):
        csv_path = os.path.join(SOFA_LABELS, spk, "transcriptions.csv")
        if not os.path.isfile(csv_path):
            continue
        rows = []
        with open(csv_path, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                seq = r["ph_seq"].split()
                dur = [float(x) for x in r["ph_dur"].split()]
                if len(seq) != len(dur) or not seq:
                    continue
                rows.append((r["name"], seq, dur))
        if rows:
            out[spk] = rows
    return out


def pick_utts(rows, k):
    """Top-k utterances by distinct mapped finals; deterministic."""
    scored = []
    for name, seq, _dur in rows:
        fins = {map_token(t) for t in seq
                if map_token(t) in G.VOWEL_LIKE}
        scored.append((-len(fins), name))
    scored.sort()
    names = [n for _s, n in scored[:k]]
    return [r for r in rows if r[0] in set(names)]


def audio_f0_track(wav_path, T):
    """Per-frame log-f0 (voiced) / 0 (unvoiced) on the FPS=100 grid."""
    import parselmouth
    snd = parselmouth.Sound(wav_path)
    pitch = snd.to_pitch(time_step=1.0 / G.FPS, pitch_floor=F0_FLOOR,
                         pitch_ceiling=F0_CEIL)
    ts = np.asarray(pitch.ts())
    f0v = pitch.selected_array["frequency"]
    t_end = ts[-1] + 1.0 / G.FPS
    frames = np.arange(T) / G.FPS
    f0 = np.zeros(T, dtype=np.float64)
    if ts.size:
        idx = np.clip(np.searchsorted(ts, frames), 0, ts.size - 1)
        vals = f0v[idx]
        voiced = vals > 0
        f0[voiced] = np.log(vals[voiced])
    return f0, t_end


def segs_from_dur(seq, dur):
    """Cumulative ph_dur -> [(start_s, end_s, token)] at phone level."""
    out = []
    t = 0.0
    for tok, d in zip(seq, dur):
        out.append((t, t + d, tok))
        t += d
    return out


def process_utt(spk, name, seq, dur, wav_path):
    """Mirror of the OpenCPOP process_utterance for MFA-labelled input."""
    segs = segs_from_dur(seq, dur)
    t_end = segs[-1][1]
    T = int(np.ceil(t_end * G.FPS)) + 1
    tokens = [s[2] for s in segs]

    f0, t_audio_end = audio_f0_track(wav_path, T)
    x = G.load_wav_16k(wav_path)

    prior19 = np.asarray(G.b4.anchor19("REST"), dtype=np.float64).reshape(19)
    a19 = np.tile(prior19, (T, 1))
    qg = np.zeros(T, dtype=np.float64)
    nw = np.zeros(T, dtype=np.float64)

    plans = G.plan_windows(tokens, segs)
    records = []
    utt_id = f"{spk}/{name}"
    for plan in plans:
        i0, i1 = plan["i0"], plan["i1"]
        ok = []
        for (w0, w1, slot) in plan["anchors"]:
            if w1 <= w0 or w0 * 0.01 >= t_audio_end:
                continue
            fmed, nfr = G.window_formants(x, w0 / G.FPS, w1 / G.FPS)
            if fmed is None:
                continue
            seed = G.window_seed(utt_id, plan["tok"] + str(slot), slot)
            res = G.invert_artic(fmed, seed=seed)
            a44, rel = res["a44"], res["rel_err"]
            if a44 is None or not np.isfinite(rel) or rel > G.MIN_REL_ERR_GATE:
                continue
            q = (max(0.0, 1.0 - rel / G._QG_ERR_SCALE)
                 * min(1.0, nfr / G._QG_FRAMES_FULL)
                 * (G._QG_NASAL_PENALTY if plan["nasal"] else 1.0))
            a19_c = G.coarse_projection(a44)
            a44_rt = np.asarray(G.b4.up44(a19_c.reshape(1, -1))[0],
                                dtype=np.float64)
            scr = (np.isfinite(a44_rt).all() and (a44_rt > 0).all()
                   and a44_rt.min() >= 5e-6 and a44_rt.max() <= 2e-3)
            if not scr:
                q = 0.0
            ok.append({"slot": slot, "t0": w0, "t1": w1, "a19": a19_c,
                       "qg": float(q), "a44_rt_min": float(a44_rt.min()),
                       "a44_rt_max": float(a44_rt.max())})
            records.append({
                "final": plan["tok"], "nasal": plan["nasal"],
                "slot": slot, "utt": utt_id, "singer": spk,
                "f0_bin": 2,
                "a19": a19_c, "formants": fmed, "rel_err": rel,
                "qg": float(q), "nfr": nfr,
                "a44_min": float(a44.min()),
                "a44_rt_min": float(a44_rt.min()),
                "a44_rt_max": float(a44_rt.max()),
            })
        if not ok:
            continue
        # frame fill (mirrors the OpenCPOP builder's span interpolation)
        cs = [0.5 * (a["t0"] + a["t1"]) for a in ok]
        vals = np.stack([a["a19"] for a in ok])
        qs = np.asarray([a["qg"] for a in ok])
        fr = np.arange(i0, i1)
        cfr = (fr - i0) / max(i1 - i0, 1)
        a19_span = np.stack([np.interp(cfr, cs, vals[:, j])
                             for j in range(19)], axis=1)
        a19[i0:i1] = a19_span
        qg[i0:i1] = np.interp(cfr, cs, qs)
        if plan["nasal"]:
            r0 = i0 + int(round(G.NW_RAMP[0] * (i1 - i0)))
            r1 = i0 + int(round(G.NW_RAMP[1] * (i1 - i0)))
            if r1 > r0:
                nw[r0:r1] = np.linspace(0.0, 1.0, r1 - r0)
            nw[r1:i1] = 1.0

    phn_oh = np.zeros((T, PHN_DIM), dtype=np.float64)
    for (start, end, tok) in segs:
        i0 = int(round(start * G.FPS))
        i1 = min(max(i0, int(round(end * G.FPS))), T)
        j = PHN_IDX.get(map_token(tok), PHN_IDX[SP])
        phn_oh[i0:i1, j] = 1.0

    return {"utt": utt_id, "T": T, "a19": a19, "qg": qg, "nw": nw,
            "phn": phn_oh, "f0": f0, "singer": spk, "records": records}


SINGER_IDS = {}


def _worker(job):
    spk, name, seq, dur, wav_path = job
    cid = f"{spk}__{name}"
    cp = os.path.join(CACHE_DIR, cid + ".pkl")
    try:
        if os.path.exists(cp) and os.path.getsize(cp) > 0:
            with open(cp, "rb") as fh:
                return pickle.load(fh), None
        res = process_utt(spk, name, seq, dur, wav_path)
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(cp, "wb") as fh:
            pickle.dump(res, fh, protocol=4)
        return res, None
    except Exception as exc:                     # noqa: BLE001
        return None, f"{cid}: {exc!r}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-speaker", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0,
                    help="hard cap on total utterances (smoke)")
    ap.add_argument("--workers", type=int, default=max(1, os.cpu_count() - 2))
    args = ap.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    t0 = time.time()
    speakers = read_speakers()
    print(f"[stg2-os] {len(speakers)} speakers read from {SOFA_LABELS}",
          flush=True)

    jobs = []
    for spk, rows in sorted(speakers.items()):
        for name, seq, dur in pick_utts(rows, args.per_speaker):
            wav = os.path.join(SOFA_LABELS, spk, "wavs", name + ".wav")
            if os.path.exists(wav):
                jobs.append((spk, name, seq, dur, wav))
    if args.limit:
        jobs = jobs[:args.limit]
    # deterministic speaker -> compact id
    for spk in sorted({j[0] for j in jobs}):
        SINGER_IDS[spk] = len(SINGER_IDS)
    print(f"[stg2-os] {len(jobs)} utterances "
          f"(top-{args.per_speaker}/speaker), workers={args.workers}",
          flush=True)

    from concurrent.futures import ProcessPoolExecutor
    results, errors = [], []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for res, err in ex.map(_worker, jobs):
            if err:
                errors.append(err)
                print(f"[stg2-os] ERR {err}", flush=True)
            else:
                results.append(res)

    order = {f"{j[0]}__{j[1]}": i for i, j in enumerate(jobs)}
    results.sort(key=lambda r: order.get(r["utt"], 1 << 30))
    # replace singer names with compact ids AFTER sorting (records keep name)
    singer_np = np.asarray([SINGER_IDS[r["singer"]] for r in results],
                           dtype=np.int32)

    Tmax = max(r["T"] for r in results)
    n = len(results)
    corpus = {
        "phn": np.zeros((n, Tmax, PHN_DIM), dtype=np.float32),
        "f0": np.zeros((n, Tmax), dtype=np.float32),
        "singer": singer_np,
        "T": np.asarray([r["T"] for r in results], dtype=np.int32),
        "a19": np.zeros((n, Tmax, 19), dtype=np.float32),
        "qg": np.zeros((n, Tmax), dtype=np.float32),
        "nw": np.zeros((n, Tmax), dtype=np.float32),
    }
    for i, r in enumerate(results):
        t = r["T"]
        corpus["phn"][i, :t] = r["phn"]
        corpus["f0"][i, :t] = r["f0"]
        corpus["a19"][i, :t] = r["a19"]
        corpus["qg"][i, :t] = r["qg"]
        corpus["nw"][i, :t] = r["nw"]
    np.savez_compressed(os.path.join(OUT_DIR, "stg2_corpus_real.npz"),
                        **corpus)
    with open(os.path.join(OUT_DIR, "stg2_real_vocab.json"), "w",
              encoding="utf-8") as fh:
        json.dump({"PHN_DIM": PHN_DIM, "phn": PHN, "idx": PHN_IDX,
                   "fallbacks": FALLBACK,
                   "os_map": OS_MAP}, fh, ensure_ascii=False, indent=2)

    recs = [r for res in results for r in res["records"]]
    lib = {
        "rec_final": np.asarray([r["final"] for r in recs]),
        "rec_nasal": np.asarray([r["nasal"] for r in recs], dtype=bool),
        "rec_slot": np.asarray([r["slot"] for r in recs], dtype=np.int32),
        "rec_utt": np.asarray([r["utt"] for r in recs]),
        "rec_singer": np.asarray([r["singer"] for r in recs]),  # name
        "rec_f0_bin": np.asarray([r["f0_bin"] for r in recs], dtype=np.int32),
        "rec_a19": (np.stack([r["a19"] for r in recs]).astype(np.float32)
                    if recs else np.zeros((0, 19), dtype=np.float32)),
        "rec_formants": (np.stack([r["formants"] for r in recs])
                         .astype(np.float32) if recs
                         else np.zeros((0, 3), dtype=np.float32)),
        "rec_rel_err": np.asarray([r["rel_err"] for r in recs],
                                  dtype=np.float32),
        "rec_qg": np.asarray([r["qg"] for r in recs], dtype=np.float32),
        "rec_nfr": np.asarray([r["nfr"] for r in recs], dtype=np.int32),
        "rec_a44_min": np.asarray([r["a44_min"] for r in recs],
                                  dtype=np.float32),
        "rec_a44_rt_min": np.asarray([r["a44_rt_min"] for r in recs],
                                     dtype=np.float32),
        "rec_a44_rt_max": np.asarray([r["a44_rt_max"] for r in recs],
                                     dtype=np.float32),
    }
    np.savez_compressed(os.path.join(OUT_DIR, "geo_library.npz"), **lib)

    covered = sorted({FALLBACK.get(r["final"], r["final"]) for r in recs})
    meta = {
        "component": "Stage-2 REAL-geometry corpus — OpenSinger MFA source",
        "source": SOFA_LABELS,
        "os_map": OS_MAP,
        "n_utterances": n, "T_max": int(Tmax),
        "n_speakers": len(SINGER_IDS),
        "singer_ids": SINGER_IDS,
        "n_window_records": len(recs),
        "finals_covered": covered,
        "f0": "audio track (parselmouth floor 60 / ceiling 1000, 10 ms)",
        "errors": errors,
        "elapsed_s": round(time.time() - t0, 1),
    }
    with open(os.path.join(OUT_DIR, "build_log.json"), "w",
              encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2)
    print(f"[stg2-os] {n} utt ({len(recs)} records, {len(covered)} finals, "
          f"{len(SINGER_IDS)} singers) -> {OUT_DIR} "
          f"({meta['elapsed_s']} s, {len(errors)} errors)", flush=True)


if __name__ == "__main__":
    main()
