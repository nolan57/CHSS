# -*- coding: utf-8 -*-
"""Generate smooth-render audio for the 5 canonical vowels for listening."""
import os, sys
sys.path.insert(0, r"D:\Docs\SS\DSS_project")
os.chdir(r"D:\Docs\SS\DSS_project")
import numpy as np, torch, soundfile as sf
import verify_v40_c2_tract_calibration as cal
from tract.source_interface import render_engine_16k

def smooth(a44, p=6):
    for _ in range(p):
        pad = np.concatenate([[a44[0]], a44, [a44[-1]]])
        a44 = np.convolve(pad, np.ones(3)/3, mode="same")[1:-1]
    return np.clip(a44, 0.3e-4, None)

OUT = "data_pipeline/can_audio/dlen"
os.makedirs(OUT, exist_ok=True)
for v in ("a","i","u","e","o"):
    a44 = np.asarray(cal.canonical_areas(v), dtype=np.float64)
    a_s = smooth(a44, 6)
    from tract.source_interface import render_engine_16k
    p16,_,_ = render_engine_16k(torch.tensor(a_s, dtype=torch.float32).unsqueeze(0), f0=200.0, duration=0.5)
    x = p16[0].detach().numpy()[int(0.1*16000):]
    x = x / np.abs(x).max() * 0.8
    sf.write(os.path.join(OUT, f"p7_smooth_{v}.wav"), x, 16000)
    print(f"wrote p7_smooth_{v}.wav peak={np.abs(x).max():.2f}")
print("done")
