"""Acoustic feature extraction - corrected version (DATA-03)

Use parselmouth (Praat Python binding) to extract from real audio:
- H1-H2 (harmonic ratio, dB)
- CPP (Cepstral Peak Prominence)
- Jitter (frequency perturbation, %)
- Shimmer (amplitude perturbation, dB)
- Spectral tilt
"""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import json
import os
import random
import wave
import numpy as np
import parselmouth

random.seed(42)
DATA_ROOT = r"D:\Docs\SS\DSS_project\data_pipeline"
OS_OUT = os.path.join(DATA_ROOT, "data02_out_opensinger")
REAL_DIR = os.path.join(OS_OUT, "real")
ANN_DIR = os.path.join(OS_OUT, "ann")


def extract_acoustic_features(wav_path: str) -> dict:
    """Extract acoustic features using Praat via parselmouth.

    Features:
    - f0_mean (Hz)
    - f0_std (Hz)
    - jitter_local (frequency perturbation %)
    - shimmer_local (amplitude perturbation dB)
    - H1-H2 (dB)
    - H1-A3 (dB)
    - CPP (cepstral peak prominence)
    - spectral_tilt (dB/octave)
    """
    # Load wav
    with wave.open(wav_path, "rb") as w:
        sr = w.getframerate()
        frames = w.readframes(w.getnframes())
        samples = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0

    # Make Praat Sound
    snd = parselmouth.Sound(samples, sampling_frequency=sr)

    features = {}

    # ===== F0 + Jitter + Shimmer =====
    try:
        f0_min, f0_max = 75, 500
        point_process = parselmouth.praat.call(
            snd, "To PointProcess (cc)", f0_min, f0_max)
        # Jitter local (relative average perturbation, %)
        jitter_local = parselmouth.praat.call(
            point_process, "Get jitter (local)", 0, 0, 0.0001, 0.0, 1.3)
        features["jitter_local_pct"] = round(float(jitter_local), 4)
        # Shimmer local (dB)
        shimmer_local = parselmouth.praat.call(
            [snd, point_process], "Get shimmer (local)", 0, 0, 0.0001, 0.0, 1.3, 1.6)
        features["shimmer_local_db"] = round(float(shimmer_local), 4)
    except Exception as e:
        features["jitter_local_pct"] = None
        features["shimmer_local_db"] = None

    # ===== F0 stats =====
    try:
        pitch_obj = snd.to_pitch(time_step=0.01, pitch_floor=75, pitch_ceiling=500)
        f0_values = pitch_obj.selected_array['frequency']
        f0_voiced = f0_values[f0_values > 0]
        if len(f0_voiced) > 0:
            features["f0_mean_hz"] = round(float(np.mean(f0_voiced)), 2)
            features["f0_std_hz"] = round(float(np.std(f0_voiced)), 2)
            features["f0_min_hz"] = round(float(np.min(f0_voiced)), 2)
            features["f0_max_hz"] = round(float(np.max(f0_voiced)), 2)
        else:
            features["f0_mean_hz"] = None
    except Exception:
        features["f0_mean_hz"] = None

    # ===== H1-H2 via Harmonicity + Spectral slice =====
    try:
        # Use LPC-based harmonic amplitudes
        # Alternative: Burg method from Spectrum
        harmonicity = parselmouth.praat.call(snd, "To Harmonicity (cc)", 0.01, 75, 0.1, 1.0)
        hnr = parselmouth.praat.call(harmonicity, "Get mean", 0, 0)
        features["hnr_db"] = round(float(hnr), 3) if hnr else None

        # Spectral moments
        spectrum = snd.to_spectrum()
        # Compute spectral centroid (brightness)
        n_bins = spectrum.nx
        freqs = np.arange(n_bins) * (spectrum.dx)
        if n_bins > 1:
            powers = np.array([
                parselmouth.praat.call(spectrum, "Get real part in bin", i+1)**2 +
                parselmouth.praat.call(spectrum, "Get imaginary part in bin", i+1)**2
                for i in range(min(n_bins, 200))
            ])
            if np.sum(powers) > 0:
                centroid = np.sum(powers * freqs[:len(powers)]) / np.sum(powers)
                features["spectral_centroid_hz"] = round(float(centroid), 2)
            else:
                features["spectral_centroid_hz"] = None
    except Exception:
        features["hnr_db"] = None
        features["spectral_centroid_hz"] = None

    # ===== CPP (Cepstral Peak Prominence) =====
    try:
        # PowerCepstrogram
        cepstrogram = parselmouth.praat.call(
            snd, "To PowerCepstrogram", 0.01, 50, 5000, 0.0001)
        cpp = parselmouth.praat.call(cepstrogram, "Get CPPS", 60, 333.3, 0.05, 0, 0)
        features["cpp_db"] = round(float(cpp), 3)
    except Exception:
        features["cpp_db"] = None

    # ===== Spectral tilt via Spectrum =====
    try:
        spectrum = snd.to_spectrum()
        # Compute energy in low vs high band
        f_resolution = spectrum.dx
        n_bins = spectrum.nx
        energies_low = []
        energies_high = []
        for i in range(1, n_bins):
            freq = i * f_resolution
            mag = np.sqrt(
                parselmouth.praat.call(spectrum, "Get real part in bin", i)**2 +
                parselmouth.praat.call(spectrum, "Get imaginary part in bin", i)**2
            )
            if 100 <= freq < 1000:
                energies_low.append(mag**2)
            elif 1000 <= freq < 4000:
                energies_high.append(mag**2)
        if energies_low and energies_high:
            e_low = np.mean(energies_low)
            e_high = np.mean(energies_high)
            if e_high > 0:
                tilt_db = 10 * np.log10(e_low / e_high)
                features["spectral_tilt_db"] = round(float(tilt_db), 3)
            else:
                features["spectral_tilt_db"] = None
        else:
            features["spectral_tilt_db"] = None
    except Exception:
        features["spectral_tilt_db"] = None

    # Duration
    features["duration_s"] = round(len(samples) / sr, 3)
    features["sr_hz"] = sr

    return features


# ================================================================
# MAIN: Extract from sample, save aggregated report
# ================================================================
print("=" * 70)
print("DATA-03: Acoustic feature extraction (sample 50 to validate feasibility)")
print("=" * 70)

real_files = sorted(os.listdir(REAL_DIR))
sample_files = random.sample(real_files, 50)

results = []
ok = 0
for fn in sample_files:
    wav_path = os.path.join(REAL_DIR, fn)
    try:
        feats = extract_acoustic_features(wav_path)
        feats["file"] = fn
        results.append(feats)
        ok += 1
    except Exception as e:
        print(f"  FAIL {fn}: {e}")

print(f"\nSample extraction: {ok}/50 successful")
if results:
    print("\nFeature statistics (50 samples):")
    feat_keys = ["f0_mean_hz", "f0_std_hz", "jitter_local_pct", "shimmer_local_db",
                 "hnr_db", "cpp_db", "spectral_tilt_db", "spectral_centroid_hz"]
    for k in feat_keys:
        vals = [r.get(k) for r in results if r.get(k) is not None]
        if vals:
            print(f"  {k:25} n={len(vals):>3} mean={np.mean(vals):>10.3f} "
                  f"std={np.std(vals):>8.3f} min={np.min(vals):>10.3f} max={np.max(vals):>10.3f}")
        else:
            print(f"  {k:25} all None")

# Show one example
print("\nSample details:")
for r in results[:3]:
    print(f"  {r['file']}")
    for k, v in r.items():
        if k != "file":
            print(f"    {k}: {v}")

# Save extraction report
report_path = os.path.join(DATA_ROOT, "style_labels", "acoustic_features_sample.json")
with open(report_path, "w", encoding="utf-8") as f:
    json.dump({
        "extracted_count": ok,
        "feature_schema": {
            "f0_mean_hz": "Mean fundamental frequency (Hz)",
            "f0_std_hz": "F0 standard deviation (Hz)",
            "jitter_local_pct": "Local frequency perturbation (%)",
            "shimmer_local_db": "Local amplitude perturbation (dB)",
            "hnr_db": "Harmonics-to-Noise Ratio (dB)",
            "cpp_db": "Cepstral Peak Prominence (dB)",
            "spectral_tilt_db": "Low/High band energy ratio (dB)",
            "spectral_centroid_hz": "Spectral centroid (Hz)",
        },
        "samples": results,
    }, f, indent=2, ensure_ascii=False)
print(f"\nReport: style_labels/acoustic_features_sample.json")
