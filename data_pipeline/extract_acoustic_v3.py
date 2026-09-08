"""声学特征提取 v3 - 修正错误处理

简化版: 使用更稳定的 Praat 调用路径，确保所有特征都被尝试。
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
from parselmouth import praat

random.seed(42)
DATA_ROOT = r"D:\Docs\SS\DSS_project\data_pipeline"
OS_OUT = os.path.join(DATA_ROOT, "data02_out_opensinger")
REAL_DIR = os.path.join(OS_OUT, "real")


def safe_call(func, *args, default=None):
    """Safely call parselmouth.praat, return default on error."""
    try:
        r = func(*args)
        if r is None or (isinstance(r, float) and (r != r)):  # NaN check
            return default
        return float(r)
    except Exception:
        return default


def extract_features(wav_path: str) -> dict:
    """Extract comprehensive acoustic features."""
    with wave.open(wav_path, "rb") as w:
        sr = w.getframerate()
        frames = w.readframes(w.getnframes())
        samples = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0

    snd = parselmouth.Sound(samples, sampling_frequency=sr)
    feats = {"file": os.path.basename(wav_path), "duration_s": round(len(samples)/sr, 3)}

    # === F0 ===
    try:
        pitch = snd.to_pitch(time_step=0.01, pitch_floor=75, pitch_ceiling=500)
        f0_vals = pitch.selected_array['frequency']
        voiced = f0_vals[f0_vals > 0]
        if len(voiced) > 0:
            feats["f0_mean_hz"] = round(float(np.mean(voiced)), 2)
            feats["f0_std_hz"] = round(float(np.std(voiced)), 2)
            feats["f0_min_hz"] = round(float(np.min(voiced)), 2)
            feats["f0_max_hz"] = round(float(np.max(voiced)), 2)
            feats["f0_voiced_frames"] = int(len(voiced))
        else:
            feats["f0_mean_hz"] = None
    except Exception as e:
        feats["f0_mean_hz"] = None

    # === Jitter (local) ===
    # Use pitch-derived point process
    try:
        point_process = praat.call(snd, "To PointProcess (cc)", 75, 500)
        # Get jitter local (%)
        j = praat.call(point_process, "Get jitter (local)", 0, 0, 0.0001, 0.0, 1.3)
        if j is not None and j == j:  # not NaN
            feats["jitter_local_pct"] = round(float(j), 4)
    except Exception:
        pass
    if "jitter_local_pct" not in feats:
        feats["jitter_local_pct"] = None

    # === Shimmer (local, dB) ===
    try:
        point_process = praat.call(snd, "To PointProcess (cc)", 75, 500)
        s = praat.call([snd, point_process], "Get shimmer (local)", 0, 0, 0.0001, 0.0, 1.3, 1.6)
        if s is not None and s == s:
            feats["shimmer_local_db"] = round(float(s), 4)
    except Exception:
        pass
    if "shimmer_local_db" not in feats:
        feats["shimmer_local_db"] = None

    # === HNR (Harmonics-to-Noise Ratio) ===
    try:
        hnr = praat.call(snd, "To Harmonicity (cc)", 0.01, 75, 0.1, 1.0)
        h = praat.call(hnr, "Get mean", 0, 0)
        if h is not None and h == h:
            feats["hnr_db"] = round(float(h), 3)
    except Exception:
        pass
    if "hnr_db" not in feats:
        feats["hnr_db"] = None

    # === CPP ===
    try:
        # PowerCepstrogram with reasonable params
        cepst = praat.call(snd, "To PowerCepstrogram", 0.02, 75, 300, 0.0001)
        cpp = praat.call(cepst, "Get CPPS", 60, 333.3, 0.05, 0, 0)
        if cpp is not None and cpp == cpp:
            feats["cpp_db"] = round(float(cpp), 3)
    except Exception:
        pass
    if "cpp_db" not in feats:
        feats["cpp_db"] = None

    # === Spectral tilt (via LTAS) ===
    try:
        ltas = praat.call(snd, "To LongTermAverageSpectrum", 0, 0, 100, 5000)
        # Get value at multiple freq
        e_500 = safe_call(praat.call, ltas, "Get value at frequency", 500)
        e_1500 = safe_call(praat.call, ltas, "Get value at frequency", 1500)
        e_2500 = safe_call(praat.call, ltas, "Get value at frequency", 2500)
        if all(v is not None and v > 0 for v in [e_500, e_1500, e_2500]):
            tilt = 10 * np.log10(e_500 / e_2500)
            feats["spectral_tilt_db"] = round(float(tilt), 3)
            feats["spectral_500_2500_ratio_db"] = round(float(tilt), 3)
    except Exception:
        pass
    if "spectral_tilt_db" not in feats:
        feats["spectral_tilt_db"] = None

    # === Spectral centroid ===
    try:
        spectrum = snd.to_spectrum()
        n_bins = min(spectrum.nx, 400)
        freqs = np.arange(n_bins) * spectrum.dx
        powers = []
        for i in range(1, n_bins+1):
            r = praat.call(spectrum, "Get real part in bin", i)
            im = praat.call(spectrum, "Get imaginary part in bin", i)
            powers.append(r*r + im*im)
        powers = np.array(powers)
        total = np.sum(powers)
        if total > 0:
            centroid = np.sum(powers * freqs) / total
            feats["spectral_centroid_hz"] = round(float(centroid), 2)
    except Exception:
        pass
    if "spectral_centroid_hz" not in feats:
        feats["spectral_centroid_hz"] = None

    return feats


print("=" * 70)
print("DATA-03 v3: 完整声学特征提取 (50 样本)")
print("=" * 70)

real_files = sorted(os.listdir(REAL_DIR))
sample_files = random.sample(real_files, 50)

results = []
for fn in sample_files:
    wav_path = os.path.join(REAL_DIR, fn)
    try:
        feats = extract_features(wav_path)
        results.append(feats)
    except Exception as e:
        print(f"  FAIL {fn}: {e}")

print(f"\n提取: {len(results)}/{len(sample_files)} 成功")

# Stats
print("\n特征统计:")
feat_keys = ["f0_mean_hz", "f0_std_hz", "jitter_local_pct", "shimmer_local_db",
             "hnr_db", "cpp_db", "spectral_tilt_db", "spectral_centroid_hz"]
for k in feat_keys:
    vals = [r.get(k) for r in results if r.get(k) is not None]
    pct = 100*len(vals)/max(len(results),1)
    if vals:
        print(f"  {k:25} 提取率={pct:>5.1f}%  mean={np.mean(vals):>10.3f} std={np.std(vals):>8.3f} "
              f"min={np.min(vals):>10.3f} max={np.max(vals):>10.3f}")
    else:
        print(f"  {k:25} 提取率={pct:>5.1f}% (失败)")

# Save
report_path = os.path.join(DATA_ROOT, "style_labels", "acoustic_features_v3.json")
with open(report_path, "w", encoding="utf-8") as f:
    json.dump({
        "version": "v3",
        "extracted_count": len(results),
        "sample_size": len(sample_files),
        "success_rate": len(results)/len(sample_files),
        "feature_schema": {
            "f0_mean_hz": "Mean F0 (Hz)",
            "f0_std_hz": "F0 standard deviation (Hz)",
            "f0_min_hz": "F0 min (Hz)",
            "f0_max_hz": "F0 max (Hz)",
            "f0_voiced_frames": "Number of voiced frames",
            "jitter_local_pct": "Local jitter (% frequency perturbation)",
            "shimmer_local_db": "Local shimmer (dB amplitude perturbation)",
            "hnr_db": "Harmonics-to-Noise Ratio (dB)",
            "cpp_db": "Cepstral Peak Prominence (dB)",
            "spectral_tilt_db": "Spectral tilt 500/2500Hz (dB)",
            "spectral_centroid_hz": "Spectral centroid (Hz)",
        },
        "samples": results,
    }, f, indent=2, ensure_ascii=False)
print(f"\n报告: style_labels/acoustic_features_v3.json")
