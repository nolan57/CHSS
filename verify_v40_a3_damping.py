"""V4.0-A3 verification -- Learnable spatially-varying damping.

Run:  python verify_v40_a3_damping.py

Acceptance gates:
    G1: damping ablations show controlled resonant-Q shift (bandwidth increases).
    G2: no instability (no NaNs or infs when damping is swept).
"""
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tract.waveguide import TractWaveguide
from tract.tract_geometry import vowel_tract_areas
from verify_v40_a1_waveguide import wg_envelope_on, low_formants

BASE = os.path.dirname(os.path.abspath(__file__))
REPORT_DIR = os.path.join(os.path.dirname(BASE), "docs", "reports")
PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


def estimate_bandwidth(f_hz, env_db, peak_f):
    """Estimate 3dB bandwidth of a peak in the envelope."""
    peak_idx = np.argmin(np.abs(f_hz - peak_f))
    peak_mag = env_db[peak_idx]
    
    # find lower -3dB point
    lo_idx = peak_idx
    while lo_idx > 0 and env_db[lo_idx] > peak_mag - 3.0:
        lo_idx -= 1
        
    # find upper -3dB point
    hi_idx = peak_idx
    while hi_idx < len(f_hz) - 1 and env_db[hi_idx] > peak_mag - 3.0:
        hi_idx += 1
        
    return f_hz[hi_idx] - f_hz[lo_idx]


def main():
    wg = TractWaveguide()
    f_hz = np.linspace(80.0, 7000.0, 2048)
    areas_np = vowel_tract_areas('a')
    areas = torch.from_numpy(areas_np).float().unsqueeze(0)
    
    # Standard damping
    damp_std = torch.full((1, wg.n_seg), 0.5, dtype=torch.float32)
    f_band, env_std, _ = wg_envelope_on(wg, areas, f_hz)
    
    # Higher damping in the pharynx (first 22 segments)
    damp_high = torch.full((1, wg.n_seg), 0.5, dtype=torch.float32)
    damp_high[0, :22] = 5.0
    
    # Need to override wg_envelope_on to accept damping
    with torch.no_grad():
        y_std = wg.impulse_response(areas, n_samples=32768, damping=damp_std).numpy()[0]
        y_high = wg.impulse_response(areas, n_samples=32768, damping=damp_high).numpy()[0]
        
    def get_env(y):
        sp = np.abs(np.fft.rfft(y, n=1<<20)) ** 2
        fr = np.fft.rfftfreq(1<<20, 1.0 / wg.sample_rate)
        mag = np.interp(f_hz, fr, np.sqrt(sp + 1e-20))
        # Simple envelope (just mag to db)
        return 20 * np.log10(mag + 1e-10)

    env_std_db = get_env(y_std)
    env_high_db = get_env(y_high)
    
    peaks = low_formants(f_hz, env_std_db)
    f1 = peaks[0][0]
    
    bw_std = estimate_bandwidth(f_hz, env_std_db, f1)
    bw_high = estimate_bandwidth(f_hz, env_high_db, f1)
    
    print(f"F1 = {f1:.1f} Hz, BW_std = {bw_std:.1f} Hz, BW_high = {bw_high:.1f} Hz")
    
    # G1 check
    check("A3 G1 damping ablations show controlled resonant-Q shift", 
          bw_high > bw_std * 1.2, 
          f"BW std={bw_std:.1f}Hz, BW high={bw_high:.1f}Hz")

    # G2 check (stability)
    is_stable = True
    for alpha in [0.0, 10.0, 50.0]:
        d = torch.full((1, wg.n_seg), alpha, dtype=torch.float32)
        y = wg.impulse_response(areas, n_samples=4096, damping=d)
        if torch.isnan(y).any() or torch.isinf(y).any():
            is_stable = False
            break
            
    check("A3 G2 no instability (no NaNs or infs)", is_stable)
    
    print("=" * 60)
    print(f"RESULT: {len(PASS)}/{len(PASS) + len(FAIL)} gates passed")
    if FAIL:
        print("FAILED GATES:", FAIL)
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())