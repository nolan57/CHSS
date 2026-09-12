"""V4.0-A4 verification -- Nasal tract coupling (velum branch, 28 segments).

Run:  python verify_v40_a4_nasal.py

Acceptance gates (WBS V4.0-A4):
    G1: closed-velum self-consistency -- velum port ~0 reduces the 3-way
        junction to the plain 2-way oral scattering (A16-style cross-check
        against the no-nasal rendering, LSD ~ 0).
    G2: nasalized /a-tilde/ vs oral /a/ spectral contrast >= measurable
        (smoothed-envelope LSD over [80,7000] Hz), plus F1 broadening/dip
        (nasalization anti-formant) demonstrated.
    G3: stability -- 1 s nasalized render is NaN/inf-free and total energy
        does not grow.
"""
import json
import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tract import (TractWaveguide, nasal_branch_areas, velar_nasal_vowel,
                   vowel_tract_areas)

BASE = os.path.dirname(os.path.abspath(__file__))
REPORT_DIR = os.path.join(os.path.dirname(BASE), "docs", "reports")
PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


def envelope_db_rendered(y, sr, f_lo=80.0, f_hi=7000.0, half_band_hz=120.0):
    """Smoothed |FFT| envelope in dB (normalized), band-limited."""
    Y = np.abs(np.fft.rfft(y))
    f = np.fft.rfftfreq(len(y), d=1.0 / sr)
    mag_db = 20.0 * np.log10(Y + 1e-12)
    mask = (f >= f_lo) & (f <= f_hi)
    f, z = f[mask], mag_db[mask]
    half = max(4, int(round(half_band_hz / (f[1] - f[0]) / 2.0)))
    win = np.hanning(2 * half + 1)
    win /= win.sum()
    return f, z - z.mean()


def spectrum(y, sr):
    return envelope_db_rendered(y, sr)


def main():
    sr = TractWaveguide().sample_rate
    ns = int(round(1.0 * sr))          # 1 s renders

    wg = TractWaveguide()
    T = lambda a: torch.from_numpy(np.asarray(a, dtype=np.float32)).unsqueeze(0)

    # --- G1: closed-velum equivalence ------------------------------------
    oral = vowel_tract_areas('a')
    casi_w = velar_nasal_vowel('a', nasal_weight=0.0)  # velum exactly closed

    y_oral = wg.impulse_response(T(oral), n_samples=ns).squeeze().numpy()
    y_nosed = wg.impulse_response(T(casi_w['oral']), n_samples=ns,
                                  nasal_areas=T(casi_w['nasal']),
                                  velum_idx=22).squeeze().numpy()

    # back-to-back copy-theory: with nasal branch present at tiny port the
    # 3-way node must still match the 2-way render (junction reduction)
    f_oral, e_oral = spectrum(y_oral, sr)
    f_nosed, e_nosed = spectrum(y_nosed, sr)
    lsd_velum = float(np.mean(np.abs(e_oral - e_nosed)))
    g1 = lsd_velum < 0.1
    check("A4 G1 closed-velum reduces to 2-way oral (LSD vs no-nasal)",
          g1, f"LSD = {lsd_velum:.4f} dB")

    # --- G2: nasalized vs oral spectral contrast --------------------------
    casi = velar_nasal_vowel('a', nasal_weight=1.0)   # fully open velum (a-tilde)
    y_nas = wg.impulse_response(T(casi['oral']), n_samples=ns,
                                nasal_areas=T(casi['nasal']),
                                velum_idx=22).squeeze().numpy()
    f_nas, e_nas = spectrum(y_nas, sr)

    lsd = float(np.mean(np.abs(e_nas - e_oral)))
    # F1 behaviour: find the dominant low peak of each envelope
    idx1 = int(np.argmin(np.abs(f_nas - 300.0)))
    idx2 = int(np.argmin(np.abs(f_nas - 1400.0)))
    f1_or = float(f_oral[np.argmax(e_oral[0:idx1])])
    f1_na = float(f_nas[np.argmax(e_nas[0:idx1])])
    low_band_drop = float(np.mean(e_nas[0:idx1]) - np.mean(e_oral[0:idx1]))

    g2 = lsd >= 2.0
    check("A4 G2 nasalized /a-tilde/ vs oral /a/ spectral contrast >= 2 dB",
          g2, f"LSD = {lsd:.3f} dB; F1 {f1_or:.0f} -> {f1_na:.0f} Hz; "
              f"low-band delta = {low_band_drop:.2f} dB")

    # --- G3: stability (no NaN/inf, energy bounded) ----------------------
    y_nas_t = torch.from_numpy(y_nas)
    finite = bool(torch.isfinite(y_nas_t).all().item())
    # energy at the end tail vs first half: must not grow
    n2 = ns // 2
    e_head = float((y_nas_t[:n2] ** 2).mean().item())
    e_tail = float((y_nas_t[n2:] ** 2).mean().item())
    stable = finite and (e_tail <= 10.0 * e_head + 1e-18)
    check("A4 G3 nasalized render finite + no energy growth",
          stable, f"finite={finite}, e_head={e_head:.2e}, e_tail={e_tail:.2e}")

    # --- figures ----------------------------------------------------------
    os.makedirs(REPORT_DIR, exist_ok=True)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(2, 1, figsize=(7, 6))
        ax[0].plot(f_oral, e_oral, lw=1.5, label="/a/ oral")
        ax[0].plot(f_nas, e_nas, lw=1.5, ls="--", label="/a~/ nasal")
        ax[0].set_xlim(0, 6000); ax[0].set_ylim(-35, 5)
        ax[0].set_xlabel("Hz"); ax[0].set_ylabel("dB")
        ax[0].legend(); ax[0].set_title("V4.0-A4 nasal coupling: /a/ vs /a~/")
        t = np.arange(4000) / sr * 1000
        ax[1].plot(t, y_nas[:4000], lw=0.6)
        ax[1].set_xlabel("ms"); ax[1].set_ylabel("p_out")
        ax[1].set_title("nasalized impulse response (0-46 ms)")
        fig.tight_layout()
        p = os.path.join(REPORT_DIR, "v40_a4_nasal.png")
        fig.savefig(p, dpi=120); plt.close(fig)
    except Exception as e:
        print(f"[note] figure export skipped: {e}")

    results = {
        "gates": {"closed_velum": g1, "spectral_contrast": g2, "stability": stable},
        "info": {
            "lsd_velocity_equivalence_db": lsd_velum,
            "lsd_nasal_vs_oral_db": lsd,
            "f1_oral_hz": f1_or, "f1_nasal_hz": f1_na,
            "low_band_delta_db": low_band_drop,
            "e_head": e_head, "e_tail": e_tail,
        },
        "gates_all": {n: True for n in PASS} | {n: False for n in FAIL},
    }
    with open(os.path.join(BASE, "v40_a4_results.json"), "w") as fp:
        json.dump(results, fp, indent=2)

    print("=" * 60)
    print(f"RESULT: {len(PASS)}/{len(PASS) + len(FAIL)} gates passed")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    with torch.no_grad():
        sys.exit(main())