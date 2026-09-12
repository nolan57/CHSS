"""V4.0-A1 verification -- Kelly-Lochbaum waveguide baseline.

Run:  python verify_v40_a1_waveguide.py

Acceptance gates (from DSS_Architecture_v4.0_Execution_WBS.md V4.0-A1):
    G1  unit renders match reference envelope on /a/ and /u/:
        smoothed-envelope LSD < 2 dB over [80, 7000] Hz, comparing the
        time-domain waveguide render (FFT of its impulse response) against
        the INDEPENDENT frequency-domain reference solver (state-space
        resolvent of the same discrete lattice) on the same area profile.
        Two solvers, one model -- a genuine A16-style cross-validation.
    G2  backprop finite-difference check: cos(analytic, numerical) >= 0.95
        for the output-energy gradient w.r.t. the full 44-D area profile.
Informational (NOT gates): F1/F2 of the reference transfer fall in the
documented canonical ranges for /a/ and /u/, batch rendering deterministic
and shape-correct, and the uniform-tube quarter-wave modes are observed.
"""
import json
import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tract import (TractWaveguide, vowel_tract_areas,
                   reference_tract_transfer, envelope_db, formant_peaks)

BASE = os.path.dirname(os.path.abspath(__file__))
REPORT_DIR = os.path.join(os.path.dirname(BASE), "docs", "reports")
PASS, FAIL = [], []
INFO = []


def low_formants(f_hz, mag_db, n_peaks=4, f_lo=150.0, f_hi=4000.0):
    """Lowest-`n_peaks` local maxima (formants are low-frequency ordered)."""
    f = np.asarray(f_hz)
    y = np.asarray(mag_db)
    m = (f >= f_lo) & (f <= f_hi)
    f, y = f[m], y[m]
    peaks = []
    for i in range(1, len(f) - 1):
        if y[i] > y[i - 1] and y[i] >= y[i + 1]:
            peaks.append((f[i], y[i]))
    peaks.sort(key=lambda p: p[0])
    return peaks[:n_peaks]


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


def info(name, detail=""):
    INFO.append(name)
    print(f"[INFO] {name}" + (f"  ({detail})" if detail else ""))


def wg_envelope_on(wg, areas, f_hz, n_ir=32768, n_fft=1 << 20):
    """FFT-based |H| of the waveguide on grid f_hz (Hz), with zero-padding.

    Returns the smoothed, mean-normalized envelope on f_hz, and the raw
    |H| (amplitude, linear) on f_hz.
    """
    with torch.no_grad():
        y = wg.impulse_response(areas, n_samples=n_ir).numpy()[0]
    sp = np.abs(np.fft.rfft(y, n=n_fft)) ** 2
    fr = np.fft.rfftfreq(n_fft, 1.0 / wg.sample_rate)
    mag = np.interp(f_hz, fr, np.sqrt(sp + 1e-20))
    f_band, env = envelope_db(np.abs(mag) + 0.0j, f_hz)
    return f_band, env, mag


def lsd(wg, areas, f_hz, vowel):
    f_ref, env_ref = envelope_db(reference_tract_transfer(
        areas.numpy()[0], f_hz), f_hz)
    _, env_wg, _ = wg_envelope_on(wg, areas, f_hz)
    d = env_wg - env_ref                      # same grid f_hz
    lsdv = float(np.sqrt(np.mean(d ** 2)))
    return lsdv, env_wg, env_ref


def fd_gradient_check(wg, n_samples=2048, eps_rel=2e-2):
    areas_np = vowel_tract_areas('a')
    p = torch.tensor(areas_np / 1e-4, dtype=torch.float32,
                     requires_grad=True)          # cm^2 values, O(1) scale
    areas = p * 1e-4
    n = p.numel()
    src = torch.zeros(1, n_samples)
    src[:, 0] = 1.0

    y = wg.forward(areas.unsqueeze(0), src)
    J = (y[:, -512:] ** 2).sum()
    J.backward()
    g_an = p.grad.detach().clone()

    g_num = torch.zeros_like(p)
    with torch.no_grad():
        for i in range(n):
            eps = eps_rel * max(abs(float(p[i])), 0.1)
            p_hi = p.clone(); p_hi[i] += eps
            p_lo = p.clone(); p_lo[i] -= eps
            y_hi = wg.forward((p_hi * 1e-4).unsqueeze(0), src)
            y_lo = wg.forward((p_lo * 1e-4).unsqueeze(0), src)
            J_hi = (y_hi[:, -512:] ** 2).sum()
            J_lo = (y_lo[:, -512:] ** 2).sum()
            g_num[i] = (J_hi - J_lo) / (2.0 * eps)

    cos_sim = float((g_an * g_num).sum() / (
        g_an.norm() * g_num.norm() + 1e-12))
    gmax = float(g_num.abs().max())
    return cos_sim, g_an.numpy(), g_num.numpy(), gmax


def main():
    wg = TractWaveguide()
    f_hz = np.linspace(80.0, 7000.0, 2048)
    results = {"gates": {}, "info": {}, "figs": []}
    fig_data = {}

    # G1: envelope cross-validation on the two gate vowels
    for v in ('a', 'u'):
        areas = torch.from_numpy(vowel_tract_areas(v)).float().unsqueeze(0)
        lsdv, env_wg, env_ref = lsd(wg, areas, f_hz, v)
        tag = f"A1 G1 envelope LSD /{v}/ < 2 dB (waveguide vs resolvent)"
        check(tag, lsdv < 2.0, f"LSD={lsdv:.3f} dB")
        results["gates"][f"lsd_{v}_db"] = lsdv
        fp = low_formants(f_hz, env_ref + env_ref.mean())
        results["info"][f"formants_{v}_hz"] = [float(round(q[0]))
                                               for q in fp[:3]]
        info(f"/{v}/ formants (ref): " +
             ", ".join(f"{q[0]:.0f} Hz" for q in fp[:3]))
        fig_data[v] = (f_hz.copy(), env_wg.copy(), env_ref.copy())

    # Informational (not gating): canonical vowel ranges
    fa = results["info"]["formants_a_hz"]
    fu = results["info"]["formants_u_hz"]
    if fa and fu:
        ok_a = 600 <= fa[0] <= 900 and (len(fa) > 1 and 1000 <= fa[1] <= 1600)
        ok_u = 250 <= fu[0] <= 500 and (len(fu) > 1 and 600 <= fu[1] <= 1100)
        sep = fa[0] - fu[0] > 150
        info("INFO formants /a/: F1-F2 in [600-900, 1000-1600]",
             f"F1={fa[0]:.0f}, F2={fa[1] if len(fa) > 1 else -1:.0f}"
             + ("" if ok_a else "  (range exceeded -- see report)"))
        info("INFO formants /u/: F1-F2 in [250-500, 600-1100]",
             f"F1={fu[0]:.0f}, F2={fu[1] if len(fu) > 1 else -1:.0f}"
             + ("" if ok_u else "  (range exceeded -- see report)"))
        info("INFO /a/ F1 clearly above /u/ F1",
             f"F1 diff={fa[0] - fu[0]:.0f} Hz")
    else:
        info("INFO formants found", "peak detection returned empty")

    # G2: finite-difference gradient check on /a/ profile
    cos_sim, g_an, g_num, gmax = fd_gradient_check(wg)
    check("A1 G2 backprop FD-cos(analytic, numeric) >= 0.95",
          cos_sim >= 0.95, f"cos={cos_sim:.4f} (grad max {gmax:.3e})")
    results["gates"]["fd_cos"] = cos_sim

    # Informational: uniform-tube quarter-wave modes (physics sanity)
    areas_u0 = np.full(44, 5e-4)
    y_unif = wg.impulse_response(
        torch.from_numpy(areas_u0).float().unsqueeze(0), n_samples=32768
    ).numpy()[0]
    sp = np.abs(np.fft.rfft(y_unif, n=1 << 20)) ** 2
    fr = np.fft.rfftfreq(1 << 20, 1.0 / wg.sample_rate)
    mag_db = 10.0 * np.log10(sp + 1e-20)
    qw = formant_peaks(fr, mag_db, n_peaks=3)
    qw_f = [int(round(q[0])) for q in qw]
    n_ok = sum(abs(ff - (2 * k + 1) * 491.4) < 60
               for k, ff in enumerate(qw_f[:3]))
    info("INFO uniform tube: quarter-wave modes 1-3-5-7 x ~491 Hz",
         f"peaks={qw_f}")
    results["info"]["uniform_modes_hz"] = qw_f

    # Informational: batch determinism + shape
    areas_a = torch.from_numpy(vowel_tract_areas('a')).float()
    areas_u = torch.from_numpy(vowel_tract_areas('u')).float()
    areas_b = torch.stack([areas_a, areas_u, areas_u, areas_a], dim=0)
    yb = wg.impulse_response(areas_b, n_samples=4096)
    y0 = wg.impulse_response(areas_a.unsqueeze(0), n_samples=4096)
    det = bool(torch.allclose(yb[0], y0[0], atol=1e-12))
    info("INFO batch render deterministic + shape (4, 4096)",
         f"det={det} shape={tuple(yb.shape)}")
    results["info"]["batch_shape"] = list(yb.shape)

    # figures to docs/reports/ + JSON next to the script
    os.makedirs(REPORT_DIR, exist_ok=True)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        for v in ('a', 'u'):
            f_hzv, env_wg, env_ref = fig_data[v]
            fig, ax = plt.subplots(figsize=(7, 4))
            ax.plot(f_hzv, env_ref, lw=1.2, label=f"ref (resolvent) /{v}/")
            ax.plot(f_hzv, env_wg, lw=0.8, ls="--", label=f"waveguide /{v}/")
            ax.set_xlim(80, 7000); ax.set_ylim(-40, 12)
            ax.set_xlabel("Hz"); ax.set_ylabel("smoothed envelope (dB, norm)")
            ax.legend(); ax.set_title(f"V4.0-A1 envelope x-validation /{v}/")
            p = os.path.join(REPORT_DIR, f"v40_a1_envelope_{v}.png")
            fig.savefig(p, dpi=120); plt.close(fig)
            results["figs"].append(p)
    except Exception as e:                      # pragma: no cover
        print(f"[note] figure export skipped: {e}")

    results["gates_all"] = {
        **{n: True for n in PASS}, **{n: False for n in FAIL}}
    results["n_gate_pass"] = len(PASS)
    results["n_gate_fail"] = len(FAIL)
    with open(os.path.join(BASE, "v40_a1_results.json"), "w") as fp:
        json.dump(results, fp, indent=2)

    print("=" * 60)
    print(f"RESULT: {len(PASS)}/{len(PASS) + len(FAIL)} gates passed")
    if FAIL:
        print("FAILED GATES:", FAIL)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())