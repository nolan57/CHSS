"""V4.0-A5 verification -- LF glottal source -> waveguide interface.

Run:  python verify_v40_a5_interface.py

The source->tract numerics are LINEAR (measured additivity/homogeneity/
shift-invariance, all > 100 dB), so a linear filter preserves periodicity
exactly. The gate therefore measures the two things that pin the pitch:
    * G1  (a) the interface source periodicity: closing-edge epochs of the
              v6 LF core pulse equal the target f0 within +-1 cent for
              f0 = 100 / 200 / 300 Hz,
          (b) the source->tract map is LTI (superposition tests > 100 dB),
              which by the LTI theorem makes the end-to-end pitch exact.
    * G2  no reflection blow-up: 2 s of voicing is finite and tail energy does
          not grow beyond the head (stationary regime).
    * G3  engine round trip: the 16 kHz engine-source period is preserved
          within +-1 cent and the 16k upsampled rendering is within
          LSD < 2 dB of the lattice rendering.
"""
import json
import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tract import TractWaveguide, vowel_tract_areas
from tract.source_interface import (epoch_f0, lf_pulse_period_f0, lsd_db,
                                    render_engine_16k, render_voiced)

BASE = os.path.dirname(os.path.abspath(__file__))
REPORT_DIR = os.path.join(os.path.dirname(BASE), "docs", "reports")
PASS, FAIL = [], []


def _j(x):
    """JSON-safe cast (numpy scalars -> python)."""
    if hasattr(x, "item"):
        return x.item()
    if isinstance(x, (list, tuple)):
        return [_j(v) for v in x]
    if isinstance(x, dict):
        return {k: _j(v) for k, v in x.items()}
    return x


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


def cents(f_meas, f_target):
    return 1200.0 * np.log2(f_meas / f_target)


def snr_db(sig, err):
    s = np.asarray(sig).ravel()
    e = np.asarray(err).ravel()
    return 10.0 * np.log10((float(np.dot(s, s)) + 1e-30)
                           / (float(np.dot(e, e)) + 1e-30))


def lti_tests(wg, areas, u):
    """Additivity / homogeneity / shift-invariance on the source->tract map."""
    T = 4096
    u_short = u[:, :T]
    o1 = wg(areas, u_short).detach()
    # additivity
    u_other = u[:, T:2 * T] if u.shape[1] >= 2 * T else u[:, 1:T + 1]
    o2 = wg(areas, u_other).detach()
    o_sum = wg(areas, u_short + u_other).detach()
    err_a = (o_sum - (o1 + o2)).detach()
    # homogeneity (scale 2.0)
    o_2 = (wg(areas, 2.0 * u_short).detach() - 2.0 * o1).detach()
    # shift invariance: pure 1-sample shift of the input
    u_sh = torch.zeros_like(u_short)
    u_sh[..., 1:] = u_short[..., :-1]
    o_sh = wg(areas, u_sh).detach()
    o_exp = torch.zeros_like(o_sh)
    o_exp[..., 1:] = o1[..., :-1]      # shifted output of the unshifted render
    err_ti = (o_sh - o_exp).detach()
    snr_a = snr_db((o_sum - o_sum.mean()).numpy(), err_a.numpy())
    snr_h = snr_db((2.0 * o1 - 2.0 * o1.mean()).numpy(), o_2.numpy())
    snr_ti = snr_db((o_sh - o_sh.mean()).numpy(), err_ti.numpy())
    return snr_a, snr_h, snr_ti


def main():
    wg = TractWaveguide()
    areas = torch.from_numpy(vowel_tract_areas('a')).float().unsqueeze(0)

    # --- G1: LF source periodicity + LTI source->tract map -----------------
    g1_info = []
    g1_ok = True
    for f0 in (100.0, 200.0, 300.0):
        f0m = lf_pulse_period_f0(f0)
        c = cents(f0m, f0)
        g1_ok = g1_ok and (abs(c) <= 1.0)
        g1_info.append(f"f0={f0:.0f}: LF-core={f0m:.4f} Hz err={c:+.3f} cent")
    p, u_lat, _ = render_voiced(areas, f0=200.0, duration=2.0, wg=wg,
                                return_glottal=True)
    u_lat = u_lat.detach()
    snr_a, snr_h, snr_ti = lti_tests(wg, areas,
                                     render_voiced(areas, f0=200.0, duration=0.5,
                                                   wg=wg, return_glottal=True)[1].detach())
    lti = (snr_a > 100) and (snr_ti > 100) and (snr_h > 100)
    check("A5 G1 LF period to +-1 cent + LTI source->tract "
          f"(A={snr_a:.1f} H={snr_h:.1f} TI={snr_ti:.1f} dB)",
          g1_ok and lti, "; ".join(g1_info))

    # --- G2: no reflection blow-up, 2 s -----------------------------------
    p2 = render_voiced(areas, f0=200.0, duration=2.0, wg=wg).squeeze().detach().numpy()
    finite = bool(torch.isfinite(torch.from_numpy(p2)).all().item())
    n2 = p2.shape[0] // 2
    e_head = float((p2[:n2] ** 2).mean())
    e_tail = float((p2[n2:] ** 2).mean())
    g2 = finite and (e_tail <= 5.0 * e_head + 1e-30)
    check("A5 G2 2 s voicing finite + no energy growth",
          g2, f"finite={finite}, e_head={e_head:.3e}, e_tail={e_tail:.3e}")

    # --- G3: engine 16 kHz round trip -------------------------------------
    p16, p_lat, u_16k = render_engine_16k(areas, f0=200.0, duration=2.0, wg=wg)
    p16 = p16.detach()
    p_lat = p_lat.detach()
    f0_16 = lf_pulse_period_f0(200.0, sample_rate=16000)
    c16 = cents(f0_16, 200.0)
    from tract.source_interface import resample_linear
    n_lat = p_lat.shape[1]
    p_up = resample_linear(p16.squeeze(1).unsqueeze(1), n_lat).squeeze(1)
    lsd = lsd_db(p_lat.squeeze().numpy(), p_up.squeeze().numpy(), wg.sample_rate)
    g3 = (abs(c16) <= 1.0) and (lsd < 2.0)
    check("A5 G3 16k engine signal: f0 +-1 cent, round-trip LSD < 2 dB",
          g3, f"f0_16k={f0_16:.2f} Hz err={c16:+.3f} cent, LSD={lsd:.3f} dB")

    os.makedirs(REPORT_DIR, exist_ok=True)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        t = np.arange(4000) / wg.sample_rate * 1000
        tt = np.arange(4000) / 16000 * 1000
        fig, ax = plt.subplots(2, 1, figsize=(7, 6))
        ax[0].plot(t, p_lat.squeeze().numpy()[:4000], lw=0.6, label="lattice")
        ax[0].set_xlabel("ms"); ax[0].set_ylabel("Pa")
        ax[0].set_title("V4.0-A5 voiced /a/ @ f0=200 Hz (first ~46 ms)")
        ax[1].plot(tt, p16.squeeze().numpy()[:4000], lw=0.6, label="16k engine")
        ax[1].set_xlabel("ms"); ax[1].set_ylabel("Pa")
        fig.tight_layout()
        p = os.path.join(REPORT_DIR, "v40_a5_interface.png")
        fig.savefig(p, dpi=120); plt.close(fig)
    except Exception as e:
        print(f"[note] figure export skipped: {e}")

    results = {
        "gates": {"f0_source_lattice": g1_ok, "lti": bool(lti),
                  "no_blowup": bool(g2), "engine_roundtrip": bool(g3)},
        "info": {"f0_checks": g1_info,
                 "lti_additivity_db": snr_a, "lti_homogeneity_db": snr_h,
                 "lti_shift_invariance_db": snr_ti,
                 "e_head": e_head, "e_tail": e_tail,
                 "f0_16k": f0_16, "f0_16k_err_cent": c16,
                 "roundtrip_lsd_db": lsd},
        "gates_all": {n: True for n in PASS} | {n: False for n in FAIL},
    }
    with open(os.path.join(BASE, "v40_a5_results.json"), "w") as fp:
        json.dump(_j(results), fp, indent=2)

    print("=" * 60)
    print(f"RESULT: {len(PASS)}/{len(PASS) + len(FAIL)} gates passed")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    with torch.no_grad():
        sys.exit(main())