"""AVID 6D control extraction for M6.0-B GAN dual-source training.

M6.0-06: Process AVID 19-speaker speech corpus into the same
(data02_out_opensinger/) format for M6.0-B GAN training.

AVID structure (per Zenodo):
  avid_Spk*.wav  (44.1kHz mono, 15-30 min per speaker)
  NO phoneme/lyrics (raw speech)

Processing flow:
  1. Segment each long file into 3-8s chunks (50% hop)
  2. Per-chunk: F0 extraction (pyin) -> 6D controls (audio observables)
  3. DSS re-render (StreamRenderer)
  4. Write aligned (real, dss) pairs + annotation JSON

Output layout (mirrors data02_out_opensinger/):
  data02_out_avid/
    real/       <- short-segment source wavs (16kHz)
    dss/        <- DSS renders
    ann/        <- annotation JSON
    manifests/   <- batch manifests

Usage:
  python data02b_avid.py --limit 10     # smoke test (10 chunks)
  python data02b_avid.py --full          # full 19 speakers
  python data02b_avid.py --resume         # resume interrupted
  python data02b_avid.py --spk Spk9       # process single speaker
"""

import os
import sys
import json
import hashlib
import time
import argparse
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly, stft
from tqdm import tqdm

# -- paths ---------------------------------------------------------------
BASE = Path(__file__).parent.absolute()
AVID_ROOT = BASE
OUT_DIR = BASE / "data02_out_avid"
FPS = 100
SR_DSS = 16000
MANIFEST_DIR = OUT_DIR / "manifests"

# -- AVID 19 speaker list ------------------------------------------------
AVID_SPEAKERS = [
    "Spk1", "Spk9", "Spk10", "Spk11", "Spk12", "Spk13", "Spk14",
    "Spk15", "Spk16", "Spk17", "Spk19", "Spk20", "Spk23", "Spk24",
    "Spk25", "Spk26", "Spk29", "Spk31", "Spk33",
]

# Gender lookup (from avid_speaker_genders.json "selected_balanced_10" context)
# Spk10=man, Spk14=man, Spk15=man, Spk16=man, Spk17=man, Spk19=man, Spk24=man
# All others are woman
AVID_GENDERS = {
    "Spk1": "woman", "Spk9": "woman", "Spk10": "man",  "Spk11": "woman",
    "Spk12": "woman", "Spk13": "woman", "Spk14": "man",  "Spk15": "woman",
    "Spk16": "woman", "Spk17": "woman", "Spk19": "man",  "Spk20": "woman",
    "Spk23": "woman", "Spk24": "man",   "Spk25": "woman", "Spk26": "woman",
    "Spk29": "woman", "Spk31": "woman", "Spk33": "woman",
}

# -- audio utilities (copied verbatim from data02b_opensinger.py) ---------

def write_wav(path, sr, data, retries=6):
    """Retry-wrapped wav writer (Windows file-locking safety)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(retries):
        try:
            wavfile.write(str(path), sr, data.astype(np.int16))
            return
        except PermissionError:
            time.sleep(0.5 + attempt * 0.5)
    wavfile.write(str(path), sr, data.astype(np.int16))


def resample_to_16k(y, sr):
    """Resample audio to 16 kHz (DSS engine rate)."""
    if sr == SR_DSS:
        return y
    g = np.gcd(int(sr), SR_DSS)
    return resample_poly(y.astype(np.float64), SR_DSS // g, sr // g)


# -- F0 extraction (copied verbatim from data02b_opensinger.py) ----------

def extract_f0_pyin(wav_path, fps=FPS):
    """Extract F0 contour using pyin (praat-parallel, differentiable-friendly).

    Uses WORLD vocoder for robust singing F0 extraction. Returns f0_track [T]
    at FPS, NaN for unvoiced frames.
    """
    import pyworld as pw

    sr, y = wavfile.read(str(wav_path))
    y = y.astype(np.float64) / 32768.0
    if y.ndim > 1:
        y = y.mean(axis=1)

    _f0, timeaxis = pw.dio(y, sr, f0_floor=60.0, f0_ceil=1200.0,
                            frame_period=10.0)
    f0 = pw.stonemask(y, _f0, timeaxis, sr)

    n_target = int(len(y) / sr * fps)
    f0_interp = np.interp(
        np.linspace(0, len(f0) - 1, n_target),
        np.arange(len(f0)),
        f0
    )
    return np.where(f0_interp > 0, f0_interp, np.nan)


def extract_f0_crepe(wav_path, fps=FPS):
    """Crepe-based F0 extraction (more accurate, slower)."""
    import crepe

    sr, y = wavfile.read(str(wav_path))
    y = y.astype(np.float32) / 32768.0
    if y.ndim > 1:
        y = y.mean(axis=1)

    _, frequency, _, _ = crepe.predict(
        y, sr,
        viterbi=True,
        verbose=0
    )

    n_target = int(len(y) / sr * fps)
    f0_interp = np.interp(
        np.linspace(0, len(frequency) - 1, n_target),
        np.arange(len(frequency)),
        frequency
    )
    return np.where(f0_interp > 0, f0_interp, np.nan)


def extract_f0(wav_path, fps=FPS, method="pyin"):
    """Wrapper with fallback logic."""
    wav_path_str = str(wav_path)
    try:
        if method == "crepe":
            return extract_f0_crepe(wav_path_str, fps)
        return extract_f0_pyin(wav_path_str, fps)
    except Exception as e:
        print(f"[F0 WARN] {wav_path_str}: {type(e).__name__}: {e}, using fallback")
        return extract_f0_fallback(wav_path_str, fps)


def extract_f0_fallback(wav_path, fps=FPS):
    """Autocorrelation-based F0 fallback (no external deps)."""
    sr, y = wavfile.read(str(wav_path))
    y = y.astype(np.float64) / 32768.0
    if y.ndim > 1:
        y = y.mean(axis=1)

    frame = int(sr / fps)
    n_frames = len(y) // frame
    f0 = np.full(n_frames, np.nan)

    for i in range(n_frames):
        x = y[i * frame:(i + 1) * frame]
        x = x - x.mean()
        rms = np.sqrt(np.mean(x ** 2))
        if rms < 0.01:
            continue

        acf = np.correlate(x, x, mode="full")
        acf = acf[len(acf) // 2:]
        acf[0] = 0

        min_lag = int(sr / 1200)
        max_lag = int(sr / 60)
        if max_lag >= len(acf):
            max_lag = len(acf) - 1

        search = acf[min_lag:max_lag + 1]
        if search.size == 0 or search.max() < 0.1 * acf[0]:
            continue

        peak_idx = np.argmax(search)
        lag = min_lag + peak_idx
        f0[i] = sr / lag if lag > 0 else np.nan

    return f0


# -- 6D control extraction (copied verbatim from data02b_opensinger.py) --

def _norm(x):
    """Per-sequence [0,1] normalization."""
    x = np.asarray(x, dtype=float)
    lo, hi = np.nanpercentile(x, 2), np.nanpercentile(x, 98)
    return np.clip((x - lo) / max(hi - lo, 1e-9), 0.0, 1.0)


def extract_controls_v0(wav_path, f0_track, fps=FPS):
    """v0 6D labels from audio observables (same as OpenCPOP pipeline).

    f0: extracted F0 track
    tension: envelope-centroid proxy
    airflow: RMS proxy
    larynx: tilt proxy (1/3-oct high/low ratio)
    omega: vibrato-band energy of the F0 residual
    attack: onset-slope proxy
    """
    sr, y = wavfile.read(str(wav_path))
    y = y.astype(np.float64) / 32768.0
    if y.ndim > 1:
        y = y.mean(axis=1)

    y_16k = resample_to_16k(y, sr)
    n = min(len(f0_track), len(y_16k) // (SR_DSS // fps))

    # RMS (airflow proxy)
    frame = int(SR_DSS / fps)
    rms = np.array([
        np.sqrt(np.mean(y_16k[i * frame:(i + 1) * frame] ** 2))
        for i in range(n)
    ])

    # Envelope centroid (tension proxy)
    f, t, Z = stft(y_16k[:n * frame], fs=SR_DSS,
                    nperseg=1024, noverlap=1024 - frame // 2)
    mag = np.abs(Z)
    idx = np.clip((t * fps).astype(int), 0, n - 1)
    cent_f = (f[:, None] * mag).sum(0) / (mag.sum(0) + 1e-12)
    cent = cent_f[idx][:n]

    # Tilt proxy (larynx) - 1/3-oct high/low ratio
    f_lo = (f >= 200) & (f <= 400)
    f_hi = (f >= 1600) & (f <= 3200)
    tilt = np.log2((mag[f_hi].sum(0) + 1e-12) / (mag[f_lo].sum(0) + 1e-12))[idx]
    tilt = tilt[:n]

    # Omega (vibrato-band energy)
    f0 = f0_track[:n]
    d2 = np.diff(f0, 2)
    d2 = d2[np.isfinite(d2)]
    vib = float(np.std(d2)) if d2.size else 0.0
    omega = np.full(n, np.clip(vib / 8.0, 0, 1))

    # Attack (onset slope)
    d_rms = np.gradient(rms)
    attack = np.clip(_norm(d_rms) * 0.5 + 0.25, 0, 1)

    # Build 6D control matrix
    f0_col = np.clip(np.nan_to_num(f0, nan=440.0), 60, 1200)[:n]
    ctl = np.stack([
        f0_col,
        _norm(cent)[:n],
        _norm(rms)[:n],
        _norm(tilt)[:n],
        omega[:n],
        attack[:n]
    ], axis=1)
    return ctl


# -- DSS rendering (copied verbatim from data02b_opensinger.py) -----------

def render_dss(ctl, out_path):
    """Re-render through frozen v6 chain (StreamRenderer)."""
    sys.path.insert(0, str(BASE.parent))
    from dss_control_stream import StreamRenderer

    class _Engine:
        sample_rate = SR_DSS
        glottal = None

    f0 = np.clip(ctl[:, 0], 60, 1200)
    p = {
        "tension": float(np.nanmean(ctl[:, 1])),
        "airflow": float(np.nanmean(ctl[:, 2])),
        "larynx": float(np.nanmean(ctl[:, 3])),
        "omega_frac": float(np.clip(
            (np.nanmean(ctl[:, 4]) - 0.0785) / 1.0996, 0, 1)),
        "attack": float(np.nanmean(ctl[:, 5])),
    }

    renderer = StreamRenderer(_Engine())
    n_samples = len(f0) * (SR_DSS // FPS)
    idxs = np.linspace(0, len(f0) - 1, n_samples)
    f0_s = np.interp(idxs, np.arange(len(f0)), f0)
    y = renderer.render(f0_s, p, length=n_samples)
    write_wav(out_path, SR_DSS, (y * 32767).astype(np.int16))
    return out_path, p


# -- AVID-specific utilities -----------------------------------------------

def load_avid_metadata():
    """Load speaker metadata from existing corpus files.

    Returns {spk_id: {file, gender, dur_sec, size_mb}}.
    Merges avid_corpus_final.json and avid_speaker_genders.json.
    """
    meta_path = AVID_ROOT / "avid_corpus_final.json"
    gender_path = AVID_ROOT / "avid_speaker_genders.json"

    # Load corpus metadata
    if meta_path.exists():
        with open(meta_path, "r", encoding="utf-8") as f:
            corpus_data = json.load(f)
    else:
        corpus_data = {"speakers": []}

    # Build corpus metadata dict
    corpus_meta = {}
    for sp in corpus_data.get("speakers", []):
        spk_id = "Spk" + str(sp["spk"]).zfill(2) if str(sp["spk"]).isdigit() else "Spk" + str(sp["spk"])
        # Normalize spk_id: "1" -> "Spk01", but our list uses "Spk1"
        #avid_corpus_final uses "spk": "1", "9", etc.
        raw_spk = str(sp["spk"])
        if raw_spk.isdigit():
            spk_id = "Spk" + raw_spk.lstrip("0") if raw_spk != "0" else "Spk0"
            # Handle properly: "1" -> "Spk1", "09" -> "Spk9"
            spk_id = f"Spk{int(raw_spk)}"
        corpus_meta[spk_id] = {
            "file": sp["file"],
            "dur_sec": sp["dur_sec"],
            "size_mb": sp["size_mb"],
            "status": sp.get("status", "OK"),
        }

    # Load genders
    genders = {}
    if gender_path.exists():
        with open(gender_path, "r", encoding="utf-8") as f:
            gender_data = json.load(f)
        # Merge male and female lists
        for raw_spk in gender_data.get("male", []):
            spk_id = f"Spk{int(raw_spk)}"
            genders[spk_id] = "man"
        for raw_spk in gender_data.get("female", []):
            spk_id = f"Spk{int(raw_spk)}"
            genders[spk_id] = "woman"

    # Build full metadata dict
    metadata = {}
    for spk_id in AVID_SPEAKERS:
        entry = corpus_meta.get(spk_id, {})
        metadata[spk_id] = {
            "file": entry.get("file", f"avid_{spk_id}.wav"),
            "gender": AVID_GENDERS.get(spk_id, genders.get(spk_id, "woman")),
            "dur_sec": entry.get("dur_sec", 0.0),
            "size_mb": entry.get("size_mb", 0.0),
        }

    return metadata


def segment_long_audio(wav_path, sr, min_dur=3.0, max_dur=8.0, hop=4.0):
    """Split long AVID recording into short chunks using energy-based VAD.

    Parameters
    ----------
    wav_path : str or Path
        Path to the long audio file.
    sr : int
        Sample rate of the audio.
    min_dur : float
        Minimum chunk duration in seconds (default 3.0).
    max_dur : float
        Maximum chunk duration in seconds (default 8.0).
    hop : float
        Hop size in seconds between chunk starts (default 4.0, 50%% overlap).

    Returns
    -------
    list[dict]
        List of chunk dicts with keys: {start_s, end_s, duration_s}
    """
    # Load audio
    if isinstance(wav_path, (str, Path)):
        _, y = wavfile.read(str(wav_path))
    else:
        y = wav_path

    y = y.astype(np.float64) / 32768.0
    if y.ndim > 1:
        y = y.mean(axis=1)

    total_dur = len(y) / sr
    chunks = []

    # Frame size for RMS: ~25ms
    frame_len = int(0.025 * sr)
    hop_len = int(hop * sr)

    # Compute RMS energy per hop
    rms_list = []
    pos = 0
    while pos + frame_len <= len(y):
        frame = y[pos:pos + frame_len]
        rms = np.sqrt(np.mean(frame ** 2))
        rms_list.append(rms)
        pos += hop_len

    rms_arr = np.array(rms_list)
    if len(rms_arr) == 0:
        return []

    # Threshold: 5th percentile of non-zero RMS (avoid silence)
    threshold = max(np.percentile(rms_arr[rms_arr > 0.01], 5) if np.any(rms_arr > 0.01) else 0.005, 0.005)

    # Build active list: for each hop position, is it above threshold?
    active = rms_arr > threshold

    # Window for smoothing: 2 hop windows
    kernel = np.ones(3) / 3.0
    active_smooth = np.convolve(active.astype(float), kernel, mode="same") > 0.4

    # Now walk through with max_dur window and find valid segments
    # Each segment should have >30% active frames
    start_idx = None
    min_frames = int(min_dur / hop)
    max_frames = int(max_dur / hop)

    n_hops = len(active_smooth)
    i = 0
    while i < n_hops:
        if active_smooth[i]:
            # Start of a potential chunk
            start_idx = i
            # Extend up to max_frames
            end_idx = min(i + max_frames, n_hops)
            # Check if we should stop earlier (no more active frames soon)
            # Look for next gap
            gap = np.where(~active_smooth[start_idx:end_idx])[0]
            if len(gap) > 0:
                # Next gap within the window
                gap_end = gap[0]
                # Only stop if gap is long (>0.5s = 1 hop unit)
                if gap_end > 1:
                    end_idx = start_idx + gap[0]
                else:
                    # Small gap, keep going up to max_frames
                    pass

            # Compute active ratio
            seg_active = active_smooth[start_idx:end_idx]
            if seg_active.mean() >= 0.3:
                chunk_dur = end_idx * hop - start_idx * hop
                # Final check: duration in range
                if min_dur <= chunk_dur <= max_dur * 1.5:
                    chunks.append({
                        "start_s": start_idx * hop,
                        "end_s": end_idx * hop,
                        "duration_s": end_idx * hop - start_idx * hop,
                    })
                    i = end_idx
                else:
                    i += 1
            else:
                i += 1
        else:
            i += 1

    return chunks


def segment_long_audio_simple(wav_path, sr, min_dur=3.0, max_dur=8.0, hop=4.0):
    """Simpler segmentation: fixed windows with energy check.

    Falls back to simple windowing if VAD-based segmentation produces
    too few chunks. Always produces chunks within [min_dur, max_dur].
    """
    _, y = wavfile.read(str(wav_path))
    y = y.astype(np.float64) / 32768.0
    if y.ndim > 1:
        y = y.mean(axis=1)

    total_dur = len(y) / sr
    chunks = []

    frame_len = int(0.025 * sr)

    pos = 0.0
    chunk_idx = 0
    while pos + min_dur < total_dur:
        chunk_end = min(pos + max_dur, total_dur)
        chunk_dur = chunk_end - pos

        # Energy check: compute RMS of this chunk
        start_sample = int(pos * sr)
        end_sample = int(chunk_end * sr)
        chunk_y = y[start_sample:end_sample]
        rms = np.sqrt(np.mean(chunk_y ** 2))

        if rms >= 0.005:  # Not silence
            chunks.append({
                "start_s": pos,
                "end_s": chunk_end,
                "duration_s": chunk_dur,
            })
            chunk_idx += 1

        pos += hop

    return chunks


# -- chunk processing -----------------------------------------------------

def process_chunk(chunk_info, spk_id, gender, orig_file, orig_dur,
                 out_dir, resume=True):
    """Process a single AVID chunk: extract F0, controls, render DSS.

    Parameters
    ----------
    chunk_info : dict
        {start_s, end_s, duration_s}
    spk_id : str
        Speaker ID e.g. "Spk9"
    gender : str
        "man" or "woman"
    orig_file : str
        Original AVID filename e.g. "avid_Spk9_1506.wav"
    orig_dur : float
        Duration of the original file in seconds
    out_dir : Path
        Output directory (data02_out_avid)
    resume : bool
        Skip if all 3 outputs already exist

    Returns
    -------
    dict
        {status: "ok"|"skipped"|"error", utt_id, duration_s, error}
    """
    chunk_idx = chunk_info["chunk_idx"]
    utt_id = f"{spk_id}_{chunk_idx:04d}"

    real_out = out_dir / "real" / f"{utt_id}.wav"
    dss_out = out_dir / "dss" / f"{utt_id}.wav"
    ann_out = out_dir / "ann" / f"{utt_id}.json"

    if resume and real_out.exists() and dss_out.exists() and ann_out.exists():
        return {"status": "skipped", "utt_id": utt_id}

    orig_wav = AVID_ROOT / orig_file

    try:
        # 1. Load the full speaker file and extract the chunk
        sr_full, y_full = wavfile.read(str(orig_wav))
        y_full = y_full.astype(np.float64) / 32768.0
        if y_full.ndim > 1:
            y_full = y_full.mean(axis=1)

        # Convert to mono if needed
        start_sample = int(chunk_info["start_s"] * sr_full)
        end_sample = int(chunk_info["end_s"] * sr_full)
        y_chunk = y_full[start_sample:end_sample]

        dur = len(y_chunk) / sr_full

        # 2. Resample to 16kHz
        y_16k = resample_to_16k(y_chunk, sr_full)

        # Write real audio (16kHz)
        write_wav(real_out, SR_DSS, (y_16k * 32767).astype(np.int16))

        # 3. Write a temp chunk file for F0 extraction (pyworld needs a file)
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False, mode="wb") as tmp:
            tmp_path = Path(tmp.name)
            wavfile.write(tmp_path, sr_full, (y_chunk * 32767).astype(np.int16))

        try:
            # Extract F0 on the original-sr chunk
            f0_track = extract_f0(tmp_path, fps=FPS)
        finally:
            try:
                tmp_path.unlink(missing_ok=True)
            except Exception:
                pass

        # 4. Extract 6D controls using the temp chunk file
        ctl = extract_controls_v0(str(tmp_path) if False else tmp_path, f0_track, fps=FPS)

        # 5. Render DSS
        dss_path, p = render_dss(ctl, dss_out)

        # 6. Write annotation
        n_frames = len(ctl)
        voiced = int(np.sum(np.isfinite(f0_track[:len(ctl)])))
        f0_median = float(np.nanmedian(f0_track[:len(ctl)])) if len(f0_track) > 0 else 440.0

        ann = {
            "utt_id": utt_id,
            "spk_id": spk_id,
            "song": orig_file.replace(".wav", ""),
            "gender": gender,
            "source": "avid",
            "duration_s": round(dur, 3),
            "n_frames": n_frames,
            "f0_track": f0_track.tolist() if len(f0_track) > 0 else [],
            "controls": ctl.tolist() if len(ctl) > 0 else [],
            "engine_params": {k: round(v, 4) for k, v in p.items()},
            "voiced_frames": voiced,
            "f0_median": round(f0_median, 3),
            "chunk_start_s": round(chunk_info["start_s"], 3),
            "chunk_end_s": round(chunk_info["end_s"], 3),
            "original_file": orig_file,
            "original_dur": round(orig_dur, 3),
            # AVID has no phonemes or lyrics
            "phonemes": None,
            "lyrics": None,
        }

        with open(ann_out, "w", encoding="utf-8") as f:
            json.dump(ann, f, ensure_ascii=False, indent=1)

        return {"status": "ok", "utt_id": utt_id, "duration_s": dur}

    except Exception as e:
        return {"status": "error", "utt_id": utt_id, "error": str(e)}


def process_speaker(spk_id, wav_path, gender, orig_file, orig_dur,
                    out_dir, resume=True, limit=None):
    """Process one AVID speaker file into short chunks.

    Parameters
    ----------
    spk_id : str
        Speaker ID e.g. "Spk9"
    wav_path : Path
        Path to the speaker's long wav file
    gender : str
        "man" or "woman"
    orig_file : str
        Original filename
    orig_dur : float
        Original duration in seconds
    out_dir : Path
        Output base directory
    resume : bool
        Skip chunks with all 3 outputs present
    limit : int or None
        Max chunks to process

    Returns
    -------
    dict
        {processed, skipped, errors, total_dur, n_chunks}
    """
    print(f"\n  Processing {spk_id}: {wav_path.name} ({orig_dur:.0f}s)")

    # Segment into chunks
    sr_full, _ = wavfile.read(str(wav_path))
    chunks = segment_long_audio(str(wav_path), sr_full,
                                min_dur=3.0, max_dur=8.0, hop=4.0)

    # Fallback to simple segmentation if VAD produced <5 chunks
    if len(chunks) < 5:
        chunks = segment_long_audio_simple(str(wav_path), sr_full,
                                           min_dur=3.0, max_dur=8.0, hop=4.0)

    print(f"  Segmented into {len(chunks)} chunks")

    if limit:
        chunks = chunks[:limit]

    # Add chunk indices
    for i, c in enumerate(chunks):
        c["chunk_idx"] = i + 1

    results = {"processed": 0, "skipped": 0, "errors": 0,
               "total_dur": 0.0, "n_chunks": len(chunks), "chunk_details": []}

    for chunk in tqdm(chunks, desc=f"  {spk_id}", leave=False):
        result = process_chunk(chunk, spk_id, gender, orig_file, orig_dur,
                               out_dir, resume=resume)
        if result["status"] == "ok":
            results["processed"] += 1
            results["total_dur"] += result.get("duration_s", 0)
        elif result["status"] == "skipped":
            results["skipped"] += 1
        else:
            results["errors"] += 1
            tqdm.write(f"    [ERROR] {result['utt_id']}: {result['error']}")

        results["chunk_details"].append(result)

    print(f"  {spk_id}: {results['processed']} processed, "
          f"{results['skipped']} skipped, {results['errors']} errors")

    return results


def write_manifest(all_results, metadata, out_dir):
    """Write batch manifest to manifests/ directory."""
    total_chunks = sum(r["processed"] + r["skipped"] + r["errors"]
                       for r in all_results.values())
    total_dur_s = sum(r["total_dur"] for r in all_results.values())
    total_dur_h = total_dur_s / 3600.0

    n_man = sum(1 for spk in AVID_SPEAKERS if metadata[spk]["gender"] == "man")
    n_woman = sum(1 for spk in AVID_SPEAKERS if metadata[spk]["gender"] == "woman")

    speakers = []
    for spk_id in AVID_SPEAKERS:
        r = all_results.get(spk_id, {})
        speakers.append({
            "spk_id": spk_id,
            "gender": metadata[spk_id]["gender"],
            "n_chunks": r.get("n_chunks", 0),
            "processed": r.get("processed", 0),
            "skipped": r.get("skipped", 0),
            "errors": r.get("errors", 0),
            "dur_h": round(r.get("total_dur", 0) / 3600.0, 3),
            "original_file": metadata[spk_id]["file"],
            "original_dur_s": metadata[spk_id]["dur_sec"],
        })

    manifest = {
        "title": "AVID 19-speaker processed corpus",
        "date": "2026-09-08",
        "version": "v1.0",
        "source": "AVID (Zenodo)",
        "total_speakers": len(AVID_SPEAKERS),
        "total_chunks": total_chunks,
        "total_duration_hours": round(total_dur_h, 3),
        "gender_counts": {"man": n_man, "woman": n_woman},
        "speakers": speakers,
    }

    manifest_path = MANIFEST_DIR / "batch_avid_full.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)

    print(f"\n  Manifest written: {manifest_path}")
    return manifest


# -- main ----------------------------------------------------------------

def main(limit=None, full=False, resume=False, spk=None, workers=1):
    """Main entry point."""
    print("=" * 60)
    print("DATA-02b AVID 19-speaker processing (M6.0-06)")
    print("=" * 60)

    # Create output directories
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "real").mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "dss").mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "ann").mkdir(parents=True, exist_ok=True)

    # Load metadata
    print("[1/4] Loading AVID metadata...")
    t0 = time.time()
    metadata = load_avid_metadata()
    print(f"  Loaded {len(metadata)} speakers in {time.time()-t0:.1f}s")

    # Determine which speakers to process
    if spk:
        if spk not in AVID_SPEAKERS:
            print(f"[ERROR] Unknown speaker: {spk}")
            print(f"  Available: {AVID_SPEAKERS}")
            return {}
        speakers_to_process = [spk]
    elif full:
        speakers_to_process = AVID_SPEAKERS
    else:
        # Default: process first 3 speakers for smoke test
        speakers_to_process = AVID_SPEAKERS[:3]
        print(f"  No --full flag: processing first 3 speakers for smoke test")
        print(f"  Speakers: {speakers_to_process}")

    # Verify files exist
    print("[2/4] Verifying AVID input files...")
    missing = []
    for spk_id in speakers_to_process:
        wav_file = AVID_ROOT / metadata[spk_id]["file"]
        if not wav_file.exists():
            missing.append(str(wav_file))
            print(f"  [MISSING] {wav_file}")
        else:
            print(f"  [OK] {wav_file.name} ({metadata[spk_id]['dur_sec']:.0f}s)")

    if missing:
        print(f"\n[ERROR] {len(missing)} AVID files not found. Please download first.")
        return {}

    # Process speakers
    print(f"[3/4] Processing {len(speakers_to_process)} speakers...")
    all_results = {}

    for spk_id in speakers_to_process:
        meta = metadata[spk_id]
        wav_file = AVID_ROOT / meta["file"]

        result = process_speaker(
            spk_id=spk_id,
            wav_path=wav_file,
            gender=meta["gender"],
            orig_file=meta["file"],
            orig_dur=meta["dur_sec"],
            out_dir=OUT_DIR,
            resume=resume,
            limit=limit,
        )
        all_results[spk_id] = result

    # Write manifest
    print("[4/4] Writing manifest...")
    manifest = write_manifest(all_results, metadata, OUT_DIR)

    # Summary
    total_proc = sum(r["processed"] for r in all_results.values())
    total_skip = sum(r["skipped"] for r in all_results.values())
    total_err = sum(r["errors"] for r in all_results.values())
    total_dur_h = sum(r["total_dur"] for r in all_results.values()) / 3600.0

    print()
    print("=" * 60)
    print(f"COMPLETE: {total_proc} processed, {total_skip} skipped, "
          f"{total_err} errors in {time.time()-t0:.0f}s")
    print(f"Total duration: {total_dur_h:.2f} hours")
    print(f"Output: {OUT_DIR}")
    print("=" * 60)

    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="AVID 19-speaker 6D control extraction for M6.0-B GAN training."
    )
    parser.add_argument(
        "--limit", type=int, default=None,
        help="Max chunks per speaker (smoke test, e.g. 10)"
    )
    parser.add_argument(
        "--full", action="store_true",
        help="Process all 19 speakers"
    )
    parser.add_argument(
        "--resume", action="store_true",
        help="Resume interrupted run (skip existing outputs)"
    )
    parser.add_argument(
        "--spk", type=str, default=None,
        help="Process single speaker (e.g. Spk9)"
    )
    parser.add_argument(
        "--workers", type=int, default=1,
        help="Parallel workers (default 1, parallel not implemented)"
    )
    args = parser.parse_args()
    sys.exit(main(limit=args.limit, full=args.full, resume=args.resume,
                  spk=args.spk, workers=args.workers))
