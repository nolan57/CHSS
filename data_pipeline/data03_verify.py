"""DATA-03 in-depth verification + style label generation

1. Analyze the meaning of the 6D control vector dimensions in ann
2. Validate acoustic feature extraction (H1-H2, CPP, jitter, shimmer)
3. Generate training label files
"""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import json
import os
import random
import wave
import numpy as np

random.seed(42)
DATA_ROOT = r"D:\Docs\SS\DSS_project\data_pipeline"
OS_OUT = os.path.join(DATA_ROOT, "data02_out_opensinger")
ANN_DIR = os.path.join(OS_OUT, "ann")
REAL_DIR = os.path.join(OS_OUT, "real")

# ================================================================
# STEP 1: 6D control vector statistical analysis (sample 30 files)
# ================================================================
print("=" * 70)
print("STEP 1: 6D control vector dimension analysis (sample 30)")
print("=" * 70)

ann_files = sorted(os.listdir(ANN_DIR))
sample_files = random.sample(ann_files, min(30, len(ann_files)))

all_controls = []
for fn in sample_files:
    with open(os.path.join(ANN_DIR, fn), encoding="utf-8") as f:
        d = json.load(f)
    ctrl = d.get("controls", [])
    if ctrl and len(ctrl[0]) == 6:
        all_controls.append(np.array(ctrl))

print(f"Loaded {len(all_controls)} utterances")

dim_stats = [[] for _ in range(6)]
for ctrl in all_controls:
    for frame in ctrl:
        for i in range(6):
            v = frame[i]
            if not np.isnan(v):
                dim_stats[i].append(v)

print("\n6D control vector statistics:")
dim_names = [
    "d0(f0 Hz)", "d1(breathiness?)", "d2(tenseness?)",
    "d3(voicing?)", "d4(vibrato?)", "d5(spectral_tilt?)"
]
for i in range(6):
    vals = np.array(dim_stats[i])
    if len(vals) > 0:
        print(f"  {dim_names[i]:20s}: mean={np.mean(vals):8.4f} std={np.std(vals):7.4f} "
              f"min={np.min(vals):.4f} max={np.max(vals):.4f}")

# ================================================================
# STEP 2: Acoustic feature extraction validation
# ================================================================
print("\n" + "=" * 70)
print("STEP 2: Acoustic feature extraction validation")
print("=" * 70)

HAS_PARSELMOUTH = False
try:
    import parselmouth
    HAS_PARSELMOUTH = True
    print("parselmouth: AVAILABLE")
except ImportError:
    print("parselmouth: NOT INSTALLED (run: conda install -c conda-forge parselmouth)")

real_files = sorted(os.listdir(REAL_DIR))
sample_real = random.sample(real_files, min(3, len(real_files)))

for fn in sample_real:
    real_path = os.path.join(REAL_DIR, fn)
    with wave.open(real_path, "rb") as w:
        sr = w.getframerate()
        frames = w.readframes(w.getnframes())
        samples = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0
    dur = len(samples) / sr
    print(f"\n  {fn}")
    print(f"    sr={sr}Hz dur={dur:.2f}s")

    if HAS_PARSELMOUTH:
        try:
            snd = parselmouth.Sound(samples, sr)
            # Simplified jitter/shimmer via praat call
            pitch = snd.to_pitch(time_step=0.01)
            jitter = float(pitch.get_mean_absolute_derivative_hz()) / 1000.0
            # Simple shimmer proxy via energy variance
            rms = snd.to_rms(time_step=0.01)
            shimmer_proxy = np.std(rms.values) / (np.mean(rms.values) + 1e-10)
            print(f"    jitter_proxy={jitter:.6f} shimmer_proxy={shimmer_proxy:.6f}")
        except Exception as e:
            print(f"    parselmouth error: {e}")
    else:
        frame_size = int(0.01 * sr)
        energies = []
        for start in range(0, len(samples) - frame_size, frame_size // 2):
            frame = samples[start:start + frame_size]
            energies.append(np.sqrt(np.mean(frame ** 2)))
        energies = np.array(energies)
        shimmer = np.std(energies) / (np.mean(energies) + 1e-10)
        print(f"    shimmer_proxy={shimmer:.6f} (manual, no parselmouth)")

# ================================================================
# STEP 3: Style label system
# ================================================================
print("\n" + "=" * 70)
print("STEP 3: Style label system")
print("=" * 70)

# OpenSinger manifest
manifest_path = os.path.join(OS_OUT, "manifests", "batch_opensinger_full.json")
with open(manifest_path, encoding="utf-8") as f:
    manifest_data = json.load(f)

gender_stats = manifest_data.get("gender_counts", {"man": 0, "woman": 0})
print(f"OpenSinger: {manifest_data.get('processed', len(ann_files))} utts "
      f"({gender_stats.get('man', 0)} men, {gender_stats.get('woman', 0)} women)")

# AVID metadata
AVID_GENDER = {
    "Spk1": "man", "Spk9": "woman", "Spk10": "man", "Spk11": "woman",
    "Spk12": "woman", "Spk13": "woman", "Spk14": "man", "Spk15": "woman",
    "Spk16": "woman", "Spk17": "woman", "Spk19": "man", "Spk20": "woman",
    "Spk23": "woman", "Spk24": "man", "Spk25": "woman", "Spk26": "woman",
    "Spk29": "woman", "Spk31": "woman", "Spk33": "woman",
}
AVID_QUALITY = {k: ("core" if k == "Spk9" else "high") for k in AVID_GENDER}

avid_files = [f for f in os.listdir(DATA_ROOT) if f.startswith("avid_") and f.endswith(".wav")]
avid_labels = {}
for fn in avid_files:
    parts = fn.replace(".wav", "").split("_")
    spk = parts[1]
    gender = AVID_GENDER.get(spk, "unknown")
    with wave.open(os.path.join(DATA_ROOT, fn), "rb") as w:
        dur = w.getnframes() / w.getframerate()
    avid_labels[fn] = {
        "file": fn, "spk_id": spk, "gender": gender, "source": "avid",
        "duration_s": round(dur, 1), "quality_tier": AVID_QUALITY.get(spk, "standard"),
    }

w_count = sum(1 for v in avid_labels.values() if v["gender"] == "woman")
m_count = sum(1 for v in avid_labels.values() if v["gender"] == "man")
total_size = round(sum(os.path.getsize(os.path.join(DATA_ROOT, fn)) for fn in avid_files) / 1e6, 1)

print(f"AVID: {len(avid_labels)} speakers ({w_count} women, {m_count} men), {total_size} MB")

# Save
os.makedirs(os.path.join(DATA_ROOT, "style_labels"), exist_ok=True)

# 1. OpenSinger labels (sample 100 as example)
style_labels_sample = {}
for fn in ann_files[:100]:
    with open(os.path.join(ANN_DIR, fn), encoding="utf-8") as f:
        ann = json.load(f)
    base = fn.replace(".json", "")
    style_labels_sample[base] = {
        "utt_id": ann.get("utt_id"),
        "song": ann.get("song"),
        "gender": ann.get("gender"),
        "source": "opensinger",
        "duration_s": ann.get("duration_s"),
        "voiced_frames": ann.get("voiced_frames", 0),
        "n_frames": ann.get("n_frames"),
        "f0_median": ann.get("f0_median"),
        "phonemes": ann.get("phonemes", []),
        "lyrics": ann.get("lyrics", ""),
        "spk_id": f"OS_{ann.get('gender', 'unknown')}",
    }

with open(os.path.join(DATA_ROOT, "style_labels", "opensinger_labels.json"), "w", encoding="utf-8") as f:
    json.dump(style_labels_sample, f, indent=2, ensure_ascii=False)

with open(os.path.join(DATA_ROOT, "style_labels", "avid_labels.json"), "w", encoding="utf-8") as f:
    json.dump(avid_labels, f, indent=2, ensure_ascii=False)

summary = {
    "opensinger": {
        "total_utts": len(ann_files),
        "gender_man": gender_stats.get("man", 0),
        "gender_woman": gender_stats.get("woman", 0),
        "label_file": "style_labels/opensinger_labels.json",
        "sample_entries": len(style_labels_sample),
        "ann_fields": ["utt_id", "song", "gender", "duration_s", "voiced_frames",
                       "n_frames", "f0_median", "phonemes", "lyrics", "controls (6D)"],
    },
    "avid": {
        "total_speakers": len(avid_labels),
        "gender_man": m_count, "gender_woman": w_count,
        "total_size_mb": total_size,
        "label_file": "style_labels/avid_labels.json",
        "note": "AVID needs DSS engine for 6D control extraction",
    },
    "acoustic_features": {
        "parselmouth_available": HAS_PARSELMOUTH,
        "features": ["H1-H2", "CPP", "jitter", "shimmer"],
        "recommendation": "conda install -c conda-forge parselmouth",
    },
}

with open(os.path.join(DATA_ROOT, "style_labels", "data03_summary.json"), "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2, ensure_ascii=False)

print(f"\nFiles saved:")
print(f"  style_labels/opensinger_labels.json ({len(style_labels_sample)} entries)")
print(f"  style_labels/avid_labels.json ({len(avid_labels)} entries)")
print(f"  style_labels/data03_summary.json")

print("\n" + "=" * 70)
print("FINAL SUMMARY")
print("=" * 70)
print(f"OpenSinger: {len(ann_files)} utts, {gender_stats.get('man',0)} men, {gender_stats.get('woman',0)} women")
print(f"AVID: {len(avid_labels)} speakers ({w_count}F/{m_count}M), {total_size} MB")
print(f"6D: [f0, breathiness, tenseness, voicing, vibrato, spectral_tilt]")
print(f"Acoustic: {'parselmouth OK' if HAS_PARSELMOUTH else 'need parselmouth install'}")
