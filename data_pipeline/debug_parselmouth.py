"""Debug parselmouth jitter/shimmer calls"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import os
import wave
import numpy as np
import parselmouth
from parselmouth import praat

wav_path = r"D:\Docs\SS\DSS_project\data_pipeline\data02_out_opensinger\real\9_Qinggewang_80.wav"
with wave.open(wav_path, "rb") as w:
    sr = w.getframerate()
    frames = w.readframes(w.getnframes())
    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0

print(f"sr={sr}, dur={len(samples)/sr:.2f}s, max_amp={np.max(np.abs(samples)):.4f}, rms={np.sqrt(np.mean(samples**2)):.4f}")

snd = parselmouth.Sound(samples, sampling_frequency=sr)

# Try Jitter step by step
print("\n--- Jitter debug ---")
try:
    pp = praat.call(snd, "To PointProcess (cc)", 75, 500)
    print(f"PointProcess: {pp}, npoints={praat.call(pp, 'Get number of points')}")
    # Try with different args
    j = praat.call(pp, "Get jitter (local)", 0, 0, 0.0001, 0.0, 1.3)
    print(f"jitter local: {j}")
except Exception as e:
    print(f"Jitter error: {e}")

print("\n--- Shimmer debug ---")
try:
    pp = praat.call(snd, "To PointProcess (cc)", 75, 500)
    s = praat.call([snd, pp], "Get shimmer (local)", 0, 0, 0.0001, 0.0, 1.3, 1.6)
    print(f"shimmer local: {s}")
except Exception as e:
    print(f"Shimmer error: {e}")

print("\n--- CPP debug ---")
try:
    cepst = praat.call(snd, "To PowerCepstrogram", 0.02, 75, 300, 0.0001)
    cpp = praat.call(cepst, "Get CPPS", 60, 333.3, 0.05, 0, 0)
    print(f"cpp: {cpp}")
except Exception as e:
    print(f"CPP error: {e}")

print("\n--- Spectral tilt via LTAS debug ---")
try:
    ltas = praat.call(snd, "To LongTermAverageSpectrum", 0, 0, 100, 5000)
    print(f"LTAS OK")
    v500 = praat.call(ltas, "Get value at frequency", 500)
    v1500 = praat.call(ltas, "Get value at frequency", 1500)
    print(f"v500={v500} v1500={v1500}")
except Exception as e:
    print(f"LTAS error: {e}")

print("\n--- Centroid via Spectrum ---")
try:
    sp = snd.to_spectrum()
    print(f"Spectrum OK, nx={sp.nx}, dx={sp.dx}")
    r1 = praat.call(sp, "Get real part in bin", 1)
    i1 = praat.call(sp, "Get imaginary part in bin", 1)
    print(f"bin 1: r={r1} i={i1}")
except Exception as e:
    print(f"Spectrum error: {e}")
