"""DATA-02 singing-side flow (v0) — paired corpus from the Track B shard.

Track B source: ace-opencpop-segments test shard (1080 utterances, 6 singers,
Mandarin, CC-BY-NC-4.0). This harness:

  1. exports utterance wavs + annotation JSON from the parquet shard,
  2. builds a score-derived F0 track (note_midi × note timing @ 100 fps),
  3. extracts v0 observable-based 6D control labels (per-utterance
     normalized; corpus-level calibration is DATA-03's job),
  4. re-renders each utterance through the FROZEN v6 engine chain
     (StreamRenderer) → aligned (real, DSS) pair for the M6 residual set.

v0 scope notes: tension/larynx/airflow labels are envelope/tilt observables
normalized per utterance (A5: fine axes need controlled sweeps — DATA-03
calibrates them); omega = vibrato-band energy of the score F0; attack = onset
envelope slope. Cantonese coverage: the shard is 100% Mandarin (see
plan §6) — Cantonese sourcing is a separate action item.
"""
import io
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def write_wav(path, sr, data, retries=6):
    """Windows can briefly lock freshly written files (indexer/AV) — retry."""
    import time
    from scipy.io import wavfile
    for a in range(retries):
        try:
            wavfile.write(path, sr, data)
            return
        except PermissionError:
            time.sleep(1.0 + a)
    wavfile.write(path, sr, data)

FPS = 100
MIDI_A4 = 69.0


def midi_to_hz(m):
    return 440.0 * 2.0 ** ((np.asarray(m, dtype=float) - MIDI_A4) / 12.0)


def export_shard(parquet_path, out_dir, limit=None, skip=0, resume=False):
    """Export utterances: wav + annotation json. Returns exported list.
    resume=True skips utterances whose wav+ann already exist (batch
    resumable, per 重检矩阵 batch discipline)."""
    import pyarrow.parquet as pq
    from scipy.io import wavfile
    os.makedirs(os.path.join(out_dir, "real"), exist_ok=True)
    os.makedirs(os.path.join(out_dir, "ann"), exist_ok=True)
    t = pq.read_table(parquet_path)
    n = t.num_rows
    out = []
    for i in range(skip, min(n, skip + (limit or n))):
        row = t.slice(i, 1).to_pylist()[0]
        seg = row["segment_id"].replace("#", "_")
        wav_path = os.path.join(out_dir, "real", f"{seg}.wav")
        ann_path = os.path.join(out_dir, "ann", f"{seg}.json")
        if resume and os.path.exists(wav_path) and os.path.exists(ann_path):
            sr = wavfile.read(wav_path)[0]
            out.append({"segment_id": seg, "wav": wav_path, "sr": sr,
                        "singer": row["singer"],
                        "notes": len(row["note_midi"])})
            continue
        aud = row["audio"]["bytes"]
        sr, wav = wavfile.read(io.BytesIO(aud))
        write_wav(wav_path, sr, wav)
        ann = {k: row[k] for k in ("segment_id", "transcription", "singer",
                                   "label", "tempo", "note_midi",
                                   "note_start_times", "note_end_times",
                                   "phn", "phn_start_time", "phn_end_time")}
        with open(os.path.join(out_dir, "ann", f"{seg}.json"), "w",
                  encoding="utf-8") as f:
            json.dump(ann, f, ensure_ascii=False)
        out.append({"segment_id": seg, "wav": wav_path, "sr": sr,
                    "singer": row["singer"], "notes": len(row["note_midi"])})
    return out


def score_f0_track(ann, dur_s, fps=FPS):
    """Per-frame F0 from the score: note_midi over [start,end) intervals.
    Unvoiced (SP/AP/gap) frames = NaN."""
    T = int(dur_s * fps)
    f0 = np.full(T, np.nan)
    for m, s, e in zip(ann["note_midi"], ann["note_start_times"],
                       ann["note_end_times"]):
        if m is None or m < 0:                      # SP/AP rest symbols
            continue
        i0, i1 = int(s * fps), min(int(np.ceil(e * fps)), T)
        if i1 > i0:
            f0[i0:i1] = midi_to_hz(m)
    return f0


def _norm(x):
    x = np.asarray(x, dtype=float)
    lo, hi = np.nanpercentile(x, 2), np.nanpercentile(x, 98)
    return np.clip((x - lo) / max(hi - lo, 1e-9), 0.0, 1.0)


def extract_controls_v0(wav_path, f0_track, fps=FPS):
    """v0 6D labels from audio observables (A5 registry, coarse).

    f0: score track; tension: envelope-centroid proxy; airflow: RMS proxy;
    larynx: tilt proxy (1/3-oct high/low ratio); omega: vibrato-band energy
    of the f0 residual; attack: onset-slope proxy. All [0,1] per utterance.
    """
    from scipy.io import wavfile
    sr, y = wavfile.read(wav_path)
    y = y.astype(np.float64)
    if y.ndim > 1:
        y = y.mean(axis=1)
    y = y / (np.abs(y).max() + 1e-12)
    T = len(f0_track)

    frame = int(sr / fps)
    n = min(T, len(y) // frame)
    rms = np.array([np.sqrt(np.mean(y[i * frame:(i + 1) * frame] ** 2))
                    for i in range(n)])
    # envelope centroid (A-registry tension observable, coarse v0)
    cent = np.zeros(n)
    from scipy.signal import stft
    f, t, Z = stft(y, fs=sr, nperseg=1024, noverlap=1024 - frame // 2)
    mag = np.abs(Z)
    idx = np.clip((t * fps).astype(int), 0, n - 1)
    cent_f = (f[:, None] * mag).sum(0) / (mag.sum(0) + 1e-12)
    cent = cent_f[idx]
    # high/low 1/3-oct tilt proxy (larynx)
    f_lo = (f >= 200) & (f <= 400)
    f_hi = (f >= 1600) & (f <= 3200)
    tilt = (mag[f_hi].sum(0) + 1e-12) / (mag[f_lo].sum(0) + 1e-12)
    tilt = np.log2(tilt)[idx]
    # vibrato-band energy of the score f0 residual (omega)
    f0 = f0_track[:n]
    d2 = np.diff(f0, 2)
    d2 = d2[np.isfinite(d2)]
    vib = float(np.std(d2)) if d2.size else 0.0
    omega = np.full(n, np.clip(vib / 8.0, 0, 1))
    # attack: onset slope of the RMS envelope
    d_rms = np.gradient(rms)
    attack = np.clip(_norm(d_rms) * 0.5 + 0.25, 0, 1)

    f0_col = np.clip(np.nan_to_num(f0, nan=440.0), 60, 1200)
    parts = [f0_col[:n], _norm(cent)[:n], _norm(rms)[:n], _norm(tilt)[:n],
             np.full(n, 0.5), attack[:n]]
    for i, a in enumerate(parts):
        if len(a) != n:
            print(f"[v0] part {i} len {len(a)} != n {n}")
    ctl = np.stack([p_[:n] for p_ in parts], axis=1)
    return ctl


def render_pair(ctl, sr_real, out_path):
    """Re-render through the frozen v6 chain (StreamRenderer, numpy path)."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from dss_control_stream import StreamRenderer

    class _E:                       # minimal engine stub (render uses sr only)
        sample_rate = 16000
        glottal = None              # render() never reads self.g

    sr_dss = 16000
    f0 = np.clip(ctl[:, 0], 60, 1200)
    p = {"tension": float(np.nanmean(ctl[:, 1])),
         "airflow": float(np.nanmean(ctl[:, 2])),
         "larynx": float(np.nanmean(ctl[:, 3])),
         "omega_frac": float(np.clip((np.nanmean(ctl[:, 4]) - 0.0785) / 1.0996, 0, 1)),
         "attack": float(np.nanmean(ctl[:, 5]))}
    r = StreamRenderer(_E())
    n_samples = len(f0) * (sr_dss // FPS)
    idxs = np.linspace(0, len(f0) - 1, n_samples)
    f0_s = np.interp(idxs, np.arange(len(f0)), f0)   # 100 fps -> 16 kHz
    y = r.render(f0_s, p, length=n_samples)
    write_wav(out_path, sr_dss, (y * 32767).astype(np.int16))
    return out_path, p


def main(limit=8, parquet=None, full=False):
    import hashlib
    import time
    base = os.path.dirname(os.path.abspath(__file__))
    shards = [os.path.join(base, "trackb_opencpop",
                           f"test-{i:05d}-of-00005.parquet") for i in range(3)]
    parquet = parquet or shards[0]
    out_dir = os.path.join(base, "data02_out")
    code_fp = hashlib.sha256(
        open(os.path.abspath(__file__), "rb").read()).hexdigest()[:16]
    exported = []
    t0 = time.time()
    if full:
        for sh in shards:
            exported += export_shard(sh, out_dir, resume=True)
            print(f"[shard] {os.path.basename(sh)}: cumulative "
                  f"{len(exported)} utterances ({time.time()-t0:.0f}s)",
                  flush=True)
        os.makedirs(os.path.join(out_dir, "manifests"), exist_ok=True)
        manifest = {"code_fp": code_fp, "mode": "full",
                    "shards": [os.path.basename(x) for x in shards],
                    "utterances": len(exported),
                    "pipeline_version": "DATA-02 v0"}
        with open(os.path.join(out_dir, "manifests", "batch_full.json"),
                  "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=1)
        print("[manifest] batch_full.json written", flush=True)
    else:
        exported = export_shard(parquet, out_dir, limit=limit)
    print(f"exported {len(exported)} utterances")
    summary = []
    for ex in exported:
        with open(os.path.join(out_dir, "ann", ex["segment_id"] + ".json"),
                  encoding="utf-8") as f:
            ann = json.load(f)
        from scipy.io import wavfile
        sr, y = wavfile.read(ex["wav"])
        dur = len(y) / sr
        f0t = score_f0_track(ann, dur)
        ctl = extract_controls_v0(ex["wav"], f0t)
        os.makedirs(os.path.join(out_dir, "dss"), exist_ok=True)
        pair_path, p = render_pair(
            ctl, sr, os.path.join(out_dir, "dss",
                                  ex["segment_id"] + "_dss.wav"))
        voiced = np.isfinite(f0t[:len(ctl)])
        summary.append({"segment_id": ex["segment_id"], "singer": ex["singer"],
                        "dur_s": round(dur, 2), "frames": int(len(ctl)),
                        "voiced_frames": int(np.count_nonzero(voiced)),
                        "f0_median": float(np.nanmedian(f0t[:len(ctl)])),
                        "engine_params": {k: round(v, 3) for k, v in p.items()}})
        print(summary[-1])
    with open(os.path.join(out_dir, "data02_summary.json"), "w",
              encoding="utf-8") as f:
        json.dump(summary, f, indent=1, ensure_ascii=False)
    print("DATA-02 v0 pairs:", len(summary))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=8)
    ap.add_argument("--full", action="store_true",
                    help="run all 3 landed shards, resumable, with manifest")
    a = ap.parse_args()
    main(limit=a.limit, full=a.full)
