"""D0-pilot — coarse audio-only anatomy inversion (Tier-2 entry).

Question answered first (Q-NOEGG order): can individual (coarse)
anatomy be STABLY recovered from dry audio alone? Full Q-NOEGG
synthetic recovery needs a Cantonese forward renderer (not built);
this pilot tests the inverse-side stability the joint inversion
depends on: ONE singer across MANY utterances must yield ONE anatomy.

Method (shared-anatomy clustering): sliding 25 ms LPC F1-F3
(can_coda.lpc_formants, n_formants=3) over voiced spans of oral open
vowels (T+L classes; nasals excluded — side branch shifts dispersion),
median per formant, vocal-tract length via Fitch formant dispersion
L = c / (2·mean(ΔF)). Beta bias note: high-f0 LPC underestimates F1
systematically; the bias is shared across items so IQR (the gated
quantity) is robust while the absolute median carries ±1 cm caveat.
Deterministic (numpy only).
"""
import numpy as np

import can_coda as B0

SR = 16000
C_SOUND_CM = 34300.0
FRAME_S = 0.060  # >= 0.05 s minimum enforced by can_coda.lpc_formants
HOP_S = 0.010


def formant_track(x, sr=SR):
    """Sliding LPC F1-F3 medians over the voiced span (nan if <5 frames)."""
    a, b = B0.voiced_span(x, sr)
    seg = x[a:b]
    n = int(FRAME_S * sr)
    hop = int(HOP_S * sr)
    f1, f2, f3 = [], [], []
    for s in range(0, max(len(seg) - n, 1), hop):
        fr = seg[s:s + n]
        if len(fr) < n:
            break
        v = B0.lpc_formants(fr, sr, n_formants=3)
        if np.isfinite(v).all() and v[0] > 150 and v[2] < 6000:
            f1.append(v[0])
            f2.append(v[1])
            f3.append(v[2])
    if len(f1) < 5:
        return (float("nan"), float("nan"), float("nan"))
    return (float(np.median(f1)), float(np.median(f2)), float(np.median(f3)))


def tract_length(f1, f2, f3):
    gaps = np.array([f2 - f1, f3 - f2])
    if (gaps <= 0).any():
        return float("nan")
    return float(C_SOUND_CM / (2.0 * gaps.mean()))
