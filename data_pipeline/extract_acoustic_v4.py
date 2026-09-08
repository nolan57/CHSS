"""Acoustic feature extraction v4 - using parselmouth high-level API

Replaces praat.call low-level interface with Python methods:
- pitch = snd.to_pitch()
- manipulation = Manipulation
- Direct spectral feature computation (numpy-based)
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import json
import os
import random
import wave
import numpy as np
import parselmouth
from parselmouth import praat

random.seed(42)
DATA_ROOT = r"D:\Docs\SS\DSS_project\data_pipeline"
OS_OUT = os.path.join(DATA_ROOT, "data02_out_opensinger")
REAL_DIR = os.path.join(OS_OUT, "real")


def extract_v4(wav_path: str) -> dict:
    """Extract acoustic features using parselmouth Python API."""
    with wave.open(wav_path, "rb") as w:
        sr = w.getframerate()
        frames = w.readframes(w.getnframes())
        samples = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0

    snd = parselmouth.Sound(samples, sampling_frequency=sr)
    feats = {"file": os.path.basename(wav_path), "duration_s": round(len(samples)/sr, 3)}

    # === F0 via pitch object ===
    try:
        pitch = snd.to_pitch(time_step=0.01, pitch_floor=75, pitch_ceiling=500)
        f0_vals = pitch.selected_array['frequency']
        voiced = f0_vals[f0_vals > 0]
        if len(voiced) > 0:
            feats["f0_mean_hz"] = round(float(np.mean(voiced)), 2)
            feats["f0_std_hz"] = round(float(np.std(voiced)), 2)
            feats["f0_min_hz"] = round(float(np.min(voiced)), 2)
            feats["f0_max_hz"] = round(float(np.max(voiced)), 2)
        else:
            feats["f0_mean_hz"] = None
    except Exception:
        feats["f0_mean_hz"] = None

    # === Jitter via Pitch + manual computation ===
    # Jitter = period-to-period F0 variation, normalized
    try:
        f0_vals = pitch.selected_array['frequency']
        periods = []
        for i in range(1, len(f0_vals)):
            if f0_vals[i] > 0 and f0_vals[i-1] > 0:
                p1 = 1.0 / f0_vals[i-1]
                p2 = 1.0 / f0_vals[i]
                periods.append(abs(p1 - p2) / ((p1 + p2) / 2))
        if periods:
            jitter_local = 100 * np.mean(periods)
            feats["jitter_local_pct"] = round(float(jitter_local), 4)
    except Exception:
        pass
    if "jitter_local_pct" not in feats:
        feats["jitter_local_pct"] = None

    # === Shimmer via amplitude variation ===
    try:
        # Compute frame-level RMS
        frame_ms = 30
        frame_size = int(sr * frame_ms / 1000)
        hop = frame_size // 2
        rms_vals = []
        for start in range(0, len(samples) - frame_size, hop):
            f = samples[start:start+frame_size]
            rms_vals.append(np.sqrt(np.mean(f**2)))
        rms_arr = np.array(rms_vals)
        # Shimmer local: amp[i] vs amp[i+1]
        if len(rms_arr) > 1:
            shimmers = []
            for i in range(1, len(rms_arr)):
                if rms_arr[i] > 0 and rms_arr[i-1] > 0:
                    shimmers.append(abs(rms_arr[i] - rms_arr[i-1]) / ((rms_arr[i] + rms_arr[i-1]) / 2))
            if shimmers:
                shimmer_local = 20 * np.log10(np.mean(shimmers))  # dB
                feats["shimmer_local_db"] = round(float(shimmer_local), 4)
    except Exception:
        pass
    if "shimmer_local_db" not in feats:
        feats["shimmer_local_db"] = None

    # === HNR via direct spectrum method ===
    try:
        spectrum = snd.to_spectrum()
        # Get power values from spectrum
        n_bins = spectrum.nx
        powers = np.zeros(n_bins+1)
        for i in range(1, n_bins+1):
            r = spectrum.values[0][i-1]  # Real part
            powers[i] = r * r
        # Harmonic frequencies (integer multiples of F0 mean)
        if feats.get("f0_mean_hz"):
            f0 = feats["f0_mean_hz"]
            # Estimate harmonic and noise power
            f_res = sr / (2 * n_bins)
            h_power = 0
            n_power = 0
            for k in range(1, 20):  # first 20 harmonics
                target_f = k * f0
                bin_idx = int(target_f / f_res)
                if bin_idx < n_bins:
                    # harmonic region: bins within +/- 50Hz of target
                    win = 50
                    for b in range(max(1, bin_idx - int(win/f_res)), min(n_bins, bin_idx + int(win/f_res) + 1)):
                        h_power += powers[b]
                # noise: regions between harmonics (avg)
            # Simple HNR: ratio of harmonic peak vs spectrum median
            non_zero = powers[powers > 0]
            if len(non_zero) > 0:
                hnr_db = 10 * np.log10(np.max(powers) / np.median(non_zero))
                feats["hnr_db"] = round(float(hnr_db), 3)
    except Exception:
        pass
    if "hnr_db" not in feats:
        feats["hnr_db"] = None

    # === Spectral tilt via numpy FFT ===
    try:
        spec = np.fft.rfft(samples)
        mag = np.abs(spec)
        freqs = np.fft.rfftfreq(len(samples), 1/sr)
        # Band energies
        low_band = (freqs >= 100) & (freqs < 1000)
        high_band = (freqs >= 1000) & (freqs < 4000)
        e_low = np.sum(mag[low_band]**2)
        e_high = np.sum(mag[high_band]**2)
        if e_high > 0:
            tilt_db = 10 * np.log10(e_low / e_high)
            feats["spectral_tilt_db"] = round(float(tilt_db), 3)
        # Centroid
        if np.sum(mag) > 0:
            cent = np.sum(mag * freqs) / np.sum(mag)
            feats["spectral_centroid_hz"] = round(float(cent), 2)
    except Exception:
        pass
    if "spectral_tilt_db" not in feats:
        feats["spectral_tilt_db"] = None
    if "spectral_centroid_hz" not in feats:
        feats["spectral_centroid_hz"] = None

    # === CPP via numpy cepstrum ===
    try:
        # Compute cepstrum from power spectrum
        spec = np.fft.rfft(samples)
        log_power = np.log(np.abs(spec)**2 + 1e-12)
        cepstrum = np.fft.irfft(log_power)
        # CPP: peak in quefrency range 60Hz-333Hz (i.e., 3-16.7ms)
        # quefrency (in samples) = sr / freq
        sr_int = sr
        quef_min = int(sr_int / 333.3)  # ~48 samples at 16kHz
        quef_max = int(sr_int / 60)  # ~267 samples
        if quef_max < len(cepstrum):
            peak = np.max(cepstrum[quef_min:quef_max])
            # Normalize by average cepstrum in higher quefrencies (noise floor)
            noise_floor = np.mean(cepstrum[quef_max:min(quef_max*5, len(cepstrum))])
            if noise_floor > 0:
                cpp_db = 20 * np.log10(peak / noise_floor)
                feats["cpp_db"] = round(float(cpp_db), 3)
    except Exception:
        pass
    if "cpp_db" not in feats:
        feats["cpp_db"] = None

    return feats


print("=" * 70)
print("DATA-03 v4: numpy + parselmouth hybrid extraction")
print("=" * 70)

real_files = sorted(os.listdir(REAL_DIR))
sample_files = random.sample(real_files, 50)

results = []
for fn in sample_files:
    wav_path = os.path.join(REAL_DIR, fn)
    try:
        feats = extract_v4(wav_path)
        results.append(feats)
    except Exception as e:
        print(f"  FAIL {fn}: {e}")

print(f"\nExtraction: {len(results)}/{len(sample_files)} successful")

print("\nFeature statistics:")
feat_keys = ["f0_mean_hz", "f0_std_hz", "jitter_local_pct", "shimmer_local_db",
             "hnr_db", "cpp_db", "spectral_tilt_db", "spectral_centroid_hz"]
for k in feat_keys:
    vals = [r.get(k) for r in results if r.get(k) is not None]
    pct = 100*len(vals)/max(len(results),1)
    if vals:
        print(f"  {k:25} rate={pct:>5.1f}%  mean={np.mean(vals):>10.3f} std={np.std(vals):>8.3f} "
              f"min={np.min(vals):>10.3f} max={np.max(vals):>10.3f}")
    else:
        print(f"  {k:25} rate={pct:>5.1f}% (failed)")

# Save
report_path = os.path.join(DATA_ROOT, "style_labels", "acoustic_features_v4.json")
with open(report_path, "w", encoding="utf-8") as f:
    json.dump({
        "version": "v4",
        "method": "parselmouth + numpy hybrid",
        "extracted_count": len(results),
        "feature_schema": {
            "f0_mean_hz": "Mean F0 (Hz)",
            "jitter_local_pct": "Local jitter from F0 variation",
            "shimmer_local_db": "Local shimmer from amplitude variation",
            "hnr_db": "HNR from spectrum peak/median ratio",
            "cpp_db": "CPP from numpy cepstrum",
            "spectral_tilt_db": "Spectral tilt (low/high band energy)",
            "spectral_centroid_hz": "Spectral centroid",
        },
        "samples": results,
    }, f, indent=2, ensure_ascii=False)
print(f"\nReport: {report_path}")
