# -*- coding: utf-8 -*-
"""FDTD-with-Zg arbiter (DEF-01): does a FINITE glottal impedance kill the
/u/ F1 dominance, as it does in the KL waveguide?

Rigid-glottis FDTD (the committed solver) = ideal boundary, same assumption
as the webster chain (+25.4 dB F1 dominance predicted). The waveguide uses
Zg = rho*c/A_glottis (5e-6 m2 -> 8.3e7 Pa s/m3) and loses F1 (~-30 dB).
This probe adds the boundary U[0] = (p_drive - p[0]) / Zg to the staggered
scheme and sweeps Zg across the waveguide's operating point.
Writes render_chain_def01_fdtd_zg.json.
"""
import json
import sys

import numpy as np

sys.path.insert(0, r"D:\Docs\SS\DSS_project")
import os
os.chdir(r"D:\Docs\SS\DSS_project")

import verify_v40_c2_tract_calibration as cal
from tract.waveguide import TractWaveguide

C = 343.0
RHO = 1.21
L = 0.175
GAMMA = 2.0 * np.pi * 9.0
R_LIP = 0.1


def step_zg(p, U, areas, dt, dx, drive_p, zg):
    N = areas.shape[0]
    # finite glottal impedance: U[0] = (p_source - p[0]) / Zg
    U[0] = (drive_p - p[0]) / zg
    dUdx = (U[1:] - U[:-1]) / dx
    p -= (RHO * C * C / areas) * dt * dUdx
    p[0] += drive_p
    A_j = 0.5 * (areas[:-1] + areas[1:])
    dpdx = (p[1:] - p[:-1]) / dx
    U[1:N] -= (A_j / RHO) * dt * dpdx - GAMMA * dt * U[1:N]
    p_lip = R_LIP * RHO * C * U[N] / areas[N - 1]
    U[N] -= (areas[N - 1] / RHO) * dt * (p_lip - p[N - 1]) / dx \
        - GAMMA * dt * U[N]
    return p_lip


def solve_zg(areas, zg, f_lo=150.0, f_hi=1600.0, df=5.0):
    N = len(areas)
    dx = L / N
    dt = 0.5 * dx / C
    freqs = np.arange(f_lo, f_hi + df, df)
    H = np.zeros(freqs.shape[0])
    for k, f in enumerate(freqs):
        n_cyc = 8 if f < 600.0 else 4
        n = int(round(n_cyc / f / dt))
        t = np.arange(n) * dt
        p = np.zeros(N)
        U = np.zeros(N + 1)
        resp = np.zeros(n)
        for s in range(n):
            resp[s] = step_zg(p, U, areas, dt, dx,
                              np.cos(2 * np.pi * f * t[s]), zg)
        use = n - n // n_cyc
        t_last = t[use:]
        H[k] = np.abs(np.mean(resp[use:]
                              * np.exp(-2j * np.pi * f * t_last))) * 2.0
    return freqs, H


def f1_dominance(freqs, H, f2_hint=1150.0):
    m250 = np.argmin(np.abs(freqs - 250.0))
    m1150 = np.argmin(np.abs(freqs - f2_hint))
    db = 20 * np.log10(H + 1e-30)
    f1 = float(freqs[np.argmax(db[m250 - 20: m250 + 20]) + m250 - 20])
    return (float(db[m250] - db[m1150]), f1)


def main():
    a44 = np.asarray(cal.canonical_areas("u"))
    rows = []
    # Zg ladder: rigid (inf) -> waveguide operating point (8.3e7) -> soft
    ladder = [("rigid (inf)", np.inf),
              ("Zg=1e9", 1e9),
              ("Zg=8.3e7 (wg A=5e-6)", 8.3e7),
              ("Zg=1e7", 1e7),
              ("Zg=3e6", 3e6),
              ("Zg=1e6", 1e6)]
    for name, zg in ladder:
        zg_eff = 1e18 if not np.isfinite(zg) else zg
        f, H = solve_zg(a44, zg_eff)
        gap, f1 = f1_dominance(f, H)
        rows.append({"zg": name, "gap_250_vs_1150_dB": round(gap, 1),
                     "f1_measured_hz": round(f1)})
        print(f"[zg] {name:24s}: F1 {f1:.0f} Hz, "
              f"250-vs-1150 gap {gap:+.1f} dB (chain rigid: +25.4)", flush=True)
    out = {
        "component": "DEF-01 arbiter: FDTD with finite glottal Zg (ruling "
                     "experiment for the formulation-level hypothesis)",
        "prediction_if_chain_artifact": "finite Zg progressively kills the "
                     "250 Hz F1 dominance in the FDTD too (matching the "
                     "waveguide's -4..-12 dB)",
        "prediction_if_waveguide_bug": "FDTD F1 dominance survives even at "
                     "the waveguide's Zg",
        "rows": rows,
    }
    json.dump(out, open("render_chain_def01_fdtd_zg.json", "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[zg] -> render_chain_def01_fdtd_zg.json", flush=True)


if __name__ == "__main__":
    main()
