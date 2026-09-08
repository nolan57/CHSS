"""DATA-02 Track B extension: OpenSinger full corpus processing.

M6.0-06: Scale up parallel corpus from 3,240 OpenCPOP pairs to full
OpenSinger 43,075 pairs (16,454 ManRaw + 26,621 WomanRaw).

OpenSinger structure (per README):
  OpenSinger/ManRaw/<song>/<song>_<utt>.wav   (44.1 kHz mono)
  OpenSinger/ManRaw/<song>/<song>_<utt>.lab   (space-separated phonemes)
  OpenSinger/ManRaw/<song>/<song>_<utt>.txt   (lyrics)

Unlike OpenCPOP (which has MIDI notes), OpenSinger has phoneme-level
alignment only. Processing flow:

  1. Scan corpus: collect (wav, lab, txt) triplets
  2. Per-utterance F0 extraction via pyin (robust pitch tracking)
  3. 6D control extraction: same v0 observables as OpenCPOP pipeline
  4. DSS re-render via StreamRenderer
  5. Write aligned (real, dss) pairs + manifests

Output layout (mirrors data02_out/):
  data02_out_opensinger/
    real/       <- copied source wavs (resampled to 16 kHz)
    dss/        <- DSS renders
    ann/        <- annotation JSON (F0 track, controls, phonemes)
    manifests/   <- batch manifests

Usage:
  python data02b_opensinger.py --limit 100    # quick smoke test
  python data02b_opensinger.py --full          # full 43,075 corpus
  python data02b_opensinger.py --resume        # resume interrupted run
"""
import os
import sys
import json
import glob
import hashlib
import time
import argparse
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly, stft
from tqdm import tqdm

# ── paths ──────────────────────────────────────────────────────────────────
BASE = Path(__file__).parent.absolute()
OPENSINGER_ROOT = BASE / "opensinger_extracted" / "OpenSinger"
OUT_DIR = BASE / "data02_out_opensinger"
FPS = 100
SR_DSS = 16000
MANIFEST_DIR = OUT_DIR / "manifests"

# ── audio utilities ────────────────────────────────────────────────────────
def write_wav(path, sr, data, retries=6):
    """Retry-wrapped wav writer (Windows file-locking safety)."""
    from scipy.io import wavfile as _wavfile
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(retries):
        try:
            _wavfile.write(str(path), sr, data.astype(np.int16))
            return
        except PermissionError:
            time.sleep(0.5 + attempt * 0.5)
    _wavfile.write(str(path), sr, data.astype(np.int16))


def resample_to_16k(y, sr):
    """Resample audio to 16 kHz (DSS engine rate)."""
    if sr == SR_DSS:
        return y
    g = np.gcd(int(sr), SR_DSS)
    return resample_poly(y.astype(np.float64), SR_DSS // g, sr // g)


# ── F0 extraction (pyin-based, robust) ──────────────────────────────────────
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

    # World-based F0 extraction (fast, singing-robust)
    _f0, timeaxis = pw.dio(y, sr, f0_floor=60.0, f0_ceil=1200.0,
                            frame_period=10.0)
    f0 = pw.stonemask(y, _f0, timeaxis, sr)  # refine

    # Resample to target FPS
    n_target = int(len(y) / sr * fps)
    f0_interp = np.interp(
        np.linspace(0, len(f0) - 1, n_target),
        np.arange(len(f0)),
        f0
    )
    return np.where(f0_interp > 0, f0_interp, np.nan)


def extract_f0_crepe(wav_path, fps=FPS):
    """Crepe-based F0 extraction (more accurate, slower).

    Fallback if pyin is unavailable. Requires crepe installation:
      pip install crepe
    """
    import crepe

    sr, y = wavfile.read(wav_path)
    y = y.astype(np.float32) / 32768.0
    if y.ndim > 1:
        y = y.mean(axis=1)

    # Run crepe
    _, frequency, _, _ = crepe.predict(
        y, sr,
        viterbi=True,
        verbose=0
    )

    # Resample to target FPS
    n_target = int(len(y) / sr * fps)
    f0_interp = np.interp(
        np.linspace(0, len(frequency) - 1, n_target),
        np.arange(len(frequency)),
        frequency
    )
    return np.where(f0_interp > 0, f0_interp, np.nan)


def extract_f0(wav_path, fps=FPS, method="pyin"):
    """Wrapper with fallback logic."""
    # Accept both str and Path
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
    sr, y = wavfile.read(wav_path)
    y = y.astype(np.float64) / 32768.0
    if y.ndim > 1:
        y = y.mean(axis=1)

    # Simple autocorrelation pitch tracking
    frame = int(sr / fps)
    n_frames = len(y) // frame
    f0 = np.full(n_frames, np.nan)

    for i in range(n_frames):
        x = y[i * frame:(i + 1) * frame]
        x = x - x.mean()
        rms = np.sqrt(np.mean(x ** 2))
        if rms < 0.01:
            continue

        # Autocorrelation
        acf = np.correlate(x, x, mode="full")
        acf = acf[len(acf) // 2:]
        acf[0] = 0  # zero-lag

        # Find peak in valid F0 range (60-1200 Hz)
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


# ── 6D control extraction (mirrors data02_singing.py v0 observables) ─────────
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
    sr, y = wavfile.read(wav_path)
    y = y.astype(np.float64) / 32768.0
    if y.ndim > 1:
        y = y.mean(axis=1)

    # Resample to 16 kHz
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

    # Tilt proxy (larynx) — 1/3-oct high/low ratio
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


# ── DSS rendering ───────────────────────────────────────────────────────────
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


# ── corpus scanning ─────────────────────────────────────────────────────────
def scan_opensinger():
    """Scan OpenSinger root, return list of (wav, lab, txt, gender) tuples."""
    entries = []
    for gender, subdir in [("ManRaw", "Man"), ("WomanRaw", "Woman")]:
        root = OPENSINGER_ROOT / subdir
        if not root.exists():
            root = OPENSINGER_ROOT / gender  # fallback for actual naming
        if not root.exists():
            print(f"[WARN] {root} not found, skipping")
            continue

        for song_dir in root.iterdir():
            if not song_dir.is_dir() or song_dir.name.startswith('.'):
                continue
            for lab_file in song_dir.glob("*.lab"):
                if lab_file.name.startswith('._'):
                    continue
                wav_file = lab_file.with_suffix(".wav")
                txt_file = lab_file.with_suffix(".txt")
                if wav_file.exists() and txt_file.exists():
                    entries.append({
                        "wav": str(wav_file),
                        "lab": str(lab_file),
                        "txt": str(txt_file),
                        "gender": gender.replace("Raw", "").lower(),
                        "song": song_dir.name,
                        "utt": lab_file.stem,
                    })
    return entries


def read_lab_phonemes(lab_path):
    """Parse OpenSinger .lab file, return list of phonemes."""
    with open(lab_path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read().strip()
    # Space-separated phonemes
    phonemes = content.split()
    # Remove <EOS> marker
    if phonemes and phonemes[0] == "<EOS>":
        phonemes = phonemes[1:]
    return phonemes


def read_txt_lyrics(txt_path):
    """Read OpenSinger .txt file (lyrics text)."""
    with open(txt_path, "r", encoding="utf-8", errors="replace") as f:
        return f.read().strip()


# ── main processing ────────────────────────────────────────────────────────
def process_utterance(entry, out_dir, resume=True):
    """Process single OpenSinger utterance: extract F0, controls, render DSS."""
    utt_id = entry["utt"]
    real_out = out_dir / "real" / f"{utt_id}.wav"
    dss_out = out_dir / "dss" / f"{utt_id}.wav"
    ann_out = out_dir / "ann" / f"{utt_id}.json"

    # Resume check
    if resume and real_out.exists() and dss_out.exists() and ann_out.exists():
        return {"status": "skipped", "utt_id": utt_id}

    try:
        # 1. Load and resample audio
        sr, y = wavfile.read(entry["wav"])
        y = y.astype(np.float64) / 32768.0
        if y.ndim > 1:
            y = y.mean(axis=1)
        y_16k = resample_to_16k(y, sr)
        dur = len(y_16k) / SR_DSS

        # Write resampled real audio
        write_wav(real_out, SR_DSS, (y_16k * 32767).astype(np.int16))

        # 2. Extract F0
        f0_track = extract_f0(entry["wav"], fps=FPS)

        # 3. Extract 6D controls
        ctl = extract_controls_v0(entry["wav"], f0_track, fps=FPS)

        # 4. Render DSS
        dss_path, p = render_dss(ctl, dss_out)

        # 5. Write annotation
        phonemes = read_lab_phonemes(entry["lab"])
        lyrics = read_txt_lyrics(entry["txt"])
        ann = {
            "utt_id": utt_id,
            "song": entry["song"],
            "gender": entry["gender"],
            "duration_s": round(dur, 3),
            "n_frames": len(ctl),
            "phonemes": phonemes,
            "lyrics": lyrics,
            "f0_track": f0_track.tolist() if len(f0_track) > 0 else [],
            "controls": ctl.tolist() if len(ctl) > 0 else [],
            "engine_params": {k: round(v, 4) for k, v in p.items()},
            "voiced_frames": int(np.sum(np.isfinite(f0_track[:len(ctl)]))),
            "f0_median": float(np.nanmedian(f0_track[:len(ctl)]))
                if len(f0_track) > 0 else 440.0,
        }
        with open(ann_out, "w", encoding="utf-8") as f:
            json.dump(ann, f, ensure_ascii=False, indent=1)

        return {"status": "ok", "utt_id": utt_id, "duration_s": dur}

    except Exception as e:
        return {"status": "error", "utt_id": utt_id, "error": str(e)}


def main(limit=None, full=False, resume=False, workers=1):
    """Main entry point."""
    print("=" * 60)
    print("DATA-02 OpenSinger extension (M6.0-06)")
    print("=" * 60)

    # Create output directories
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "real").mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "dss").mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "ann").mkdir(parents=True, exist_ok=True)

    # Scan corpus
    print("[1/4] Scanning OpenSinger corpus...")
    t0 = time.time()
    entries = scan_opensinger()
    print(f"  Found {len(entries)} utterances in {time.time()-t0:.1f}s")
    print(f"  ManRaw: {sum(1 for e in entries if e['gender']=='man')}")
    print(f"  WomanRaw: {sum(1 for e in entries if e['gender']=='woman')}")

    if limit:
        entries = entries[:limit]
        print(f"  Limited to {limit} utterances")

    # Process
    print(f"[2/4] Processing {len(entries)} utterances...")
    results = []
    errors = []

    for entry in tqdm(entries, desc="Processing"):
        # entry.wav is a string; wrap as Path for path operations
        entry_copy = dict(entry)
        entry_copy["wav"] = Path(entry["wav"])
        entry_copy["lab"] = Path(entry["lab"])
        entry_copy["txt"] = Path(entry["txt"])
        result = process_utterance(entry_copy, OUT_DIR, resume=resume)
        if result["status"] == "ok":
            results.append(result)
        elif result["status"] == "error":
            errors.append(result)
            tqdm.write(f"[ERROR] {result['utt_id']}: {result['error']}")
        # status=skipped not counted

    # Write manifest
    print(f"[3/4] Writing manifest...")
    code_fp = hashlib.sha256(
        open(__file__, "rb").read()
    ).hexdigest()[:16]

    manifest = {
        "code_fp": code_fp,
        "pipeline_version": "DATA-02b OpenSinger v0",
        "total_found": len(entries),
        "processed": len(results),
        "skipped": len(entries) - len(results) - len(errors),
        "errors": len(errors),
        "duration_s": sum(r.get("duration_s", 0) for r in results),
        "gender_counts": {
            "man": sum(1 for e in entries if e["gender"] == "man"),
            "woman": sum(1 for e in entries if e["gender"] == "woman"),
        }
    }
    manifest_path = MANIFEST_DIR / f"batch_opensinger_{'full' if full else 'partial'}.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1)
    print(f"  Manifest: {manifest_path}")

    # Error report
    if errors:
        error_path = MANIFEST_DIR / "errors.json"
        with open(error_path, "w", encoding="utf-8") as f:
            json.dump(errors, f, indent=1)
        print(f"[4/4] {len(errors)} errors (see {error_path})")
    else:
        print("[4/4] No errors!")

    print()
    print("=" * 60)
    print(f"COMPLETE: {len(results)}/{len(entries)} processed "
          f"({len(errors)} errors) in {time.time()-t0:.0f}s")
    print(f"Output: {OUT_DIR}")
    print("=" * 60)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--limit", type=int, default=None,
                        help="Limit to N utterances (for smoke test)")
    parser.add_argument("--full", action="store_true",
                        help="Run full corpus (43,075 utterances)")
    parser.add_argument("--resume", action="store_true",
                        help="Resume interrupted run (skip existing outputs)")
    parser.add_argument("--workers", type=int, default=1,
                        help="Parallel workers (default 1, parallel not implemented)")
    args = parser.parse_args()
    sys.exit(main(limit=args.limit, full=args.full,
                   resume=args.resume, workers=args.workers))
