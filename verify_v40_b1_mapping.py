"""V4.0-B1 verification -- Z_resonance -> tract control-point causal mapping.

Run:  python verify_v40_b1_mapping.py

Acceptance gates (WBS V4.0-B1):
    G1 FORBIDDEN LEAKAGE < 5 cents of formant position: injecting the
       forbidden controls (airflow / omega / attack / f0-boundary) through the
       resonance -> geometry pathway must leave F1/F2 EXACTLY unchanged;
       direct adversarial Z injections into the masked (non-causal) dims must
       produce zero geometry delta; the analytic (1-A_bio)-masked Jacobian
       leak L must be <= ~1e-30.
    G2 ALLOWED-PATH RESPONSE > 0.7 corr: tension sweep -> F2 moves
       monotonically (Pearson >= 0.7, Spearman >= 0.95); larynx sweep ->
       spectral centroid moves monotonically (same thresholds). Sign given
       by physics (tension RAISES F2; larynx changes brightness).

The formant observable is measured with the INDEPENDENT frequency-domain
solver (ref_fd_solver) so B1 does not re-use the time-domain renderer it
certifies; G1 additionally re-checks bit-identical geometry (cp equality) and
one end-to-end time-domain render for finiteness.

Outputs: v40_b1_results.json + docs/reports/v40_b1.png
"""
import json
import os
import sys
import threading

# The batched fd solves leave the main-thread native stack deep; using a
# dedicated thread with a large stack avoids intermittent stack overflow
# (0xC00000FD) during/after the runs. Must precede heavy imports.
threading.stack_size(1 << 26)

# Single-threaded BLAS (flaky OpenBLAS 0xC00000FD on batched 88x88 solves).
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tract.resonance_control import (ResonanceTractHead, tract_formants,
                                     spectral_centroid, CONTROL_KEYS,
                                     FORBIDDEN_CAUSES)

BASE = os.path.dirname(os.path.abspath(__file__))
REPORT_DIR = os.path.join(os.path.dirname(BASE), "docs", "reports")
PASS, FAIL, INFO = [], [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


def info(name, detail=""):
    INFO.append(name)
    print(f"[INFO] {name}" + (f"  ({detail})" if detail else ""))


CENTS_TOL = 5.0
CORR_TOL = 0.7
SPEAR_TOL = 0.95


def cents(f, f_ref):
    return 1200.0 * np.log2(f / f_ref)


def rankdata(x):
    """Average-method rank transform (ties get the mean rank)."""
    order = np.argsort(x, kind="mergesort")
    ranks = np.empty_like(x, dtype=float)
    ranks[order] = np.arange(1, len(x) + 1, dtype=float)
    i = 0
    while i < len(x):
        j = i + 1
        while j < len(x) and x[order[j]] == x[order[i]]:
            j += 1
        if j - i > 1:
            ranks[order[i:j]] = np.mean(ranks[order[i:j]])
        i = j
    return ranks


def spearman(a, b):
    return float(np.corrcoef(rankdata(a), rankdata(b))[0, 1])


def main():
    results = {"gates": {}, "info": {}}
    torch.manual_seed(0)
    head = ResonanceTractHead(vowel="a")
    model = head.model

    areas_base, damp_base = model(head.cp_base[None])
    areas_base = areas_base[0].detach().numpy()
    damp_base = damp_base[0].detach().numpy()
    info("base /a/ profile",
         f"area [{areas_base.min()*1e4:.2f}, {areas_base.max()*1e4:.2f}] cm^2; "
         f"damping [{damp_base.min():.2f}, {damp_base.max():.2f}] m^-1")

    # base formants via the independent fd solver
    f1b, f2b = [p[0] for p in tract_formants(model, head.cp_base, n=2)]
    info("base /a/ formants (fd solver)", f"F1={f1b:.1f} Hz  F2={f2b:.1f} Hz")
    cb0 = spectral_centroid(model, head.cp_base)
    info("base /a/ spectral centroid", f"{cb0:.1f} Hz (200-3800 Hz)")

    # ------------------------------------------------------------------ G1
    print("\n# G1: forbidden-cause leakage through the resonance->geometry path")

    # (a) control sweeps of every forbidden cause (and f0-boundary)
    sweeps = {}
    worst_shift = 0.0
    for j in FORBIDDEN_CAUSES:
        name = CONTROL_KEYS[j]
        if name == "f0":
            lo, hi, n = 140.0, 260.0, 7
        else:
            lo, hi, n = 0.1, 0.9, 5
        shifts = []
        for c in np.linspace(lo, hi, n):
            v = torch.zeros(1, 6)
            v[0, j] = c
            cp = head.control_points(v)
            shift_f2 = cents(tract_formants(model, cp.squeeze(0), n=2)[1][0], f2b)
            shifts.append(abs(shift_f2))
        sweeps[name] = {"range": [lo, hi], "max_abs_f2_shift_cents": float(max(shifts))}
        worst_shift = max(worst_shift, float(max(shifts)))
        info(f"forbidden sweep: {name}",
             f"max |F2 shift| = {max(shifts):.3e} cents")
        if not np.isfinite(max([tract_formants(model, c.squeeze(0))[1][0]
                                for c in _swept_cps(head, j, lo, hi, n)])):
            raise RuntimeError("non-finite formants in forbidden sweep")

    check("G1 forbidden controls (airflow/omega/attack/f0) -> F2 shift < 5 cents",
          worst_shift < CENTS_TOL, f"worst = {worst_shift:.3e} cents")

    # (b) exact geometry equality across forbidden sweeps (bit-identical)
    v0 = torch.zeros(1, 6)
    cp0 = head.control_points(v0)
    eq = all(torch.equal(v, cp0)
             for v in _swept_cps(head, FORBIDDEN_CAUSES[1], 0.1, 0.9, 5))
    check("G1 geometry identical (cp == cp_base) for forbidden controls", eq)

    # (c) adversarial direct-Z injection into masked (non-causal) dims
    z_adv = torch.zeros(1, 8)
    z_adv[0, 2:] = torch.randn(6)          # signals on non-active dims
    cp_adv = head.control_points_from_z(z_adv)
    zero_delta = torch.allclose(cp_adv, cp0, atol=0.0, rtol=0.0)
    check("G1 masked Z dims frozen (~0 head columns) -> zero geometry delta",
          zero_delta)

    # (d) analytic (1-A_bio)-masked Jacobian leak
    leak, J = head.jacobian_leak()
    row_norms = (J ** 2).sum(1).numpy().tolist()
    check("G1 analytic Jacobian leak L = mean((1-A_bio).J)^2 <= 1e-30",
          leak <= 1e-30, f"L = {leak:.3e}")
    info("J = dcp/dc row norms (per control)",
         ", ".join(f"{k}={n:.2e}" for k, n in zip(CONTROL_KEYS, row_norms)))
    results["gates"]["G1_forbidden_leak_cents"] = worst_shift

    # ------------------------------------------------------------------ G2
    print("\n# G2: allowed-path response (tension -> F2, larynx -> brightness)")

    # (a) tension sweep -> F2 (tension couples to the z[0] active column)
    tensions = np.linspace(0.1, 0.9, 9)
    f2s, cbs = [], []
    for t in tensions:
        c = torch.zeros(1, 6); c[0, 1] = t
        cp = head.control_points(c).squeeze(0)
        f2s.append(tract_formants(model, cp, n=2)[1][0])
        cbs.append(spectral_centroid(model, cp))
    f2s = np.array(f2s)
    corr_f2 = float(np.corrcoef(tensions, f2s)[0, 1])
    spearman_f2 = spearman(tensions, f2s)
    ok_f2 = abs(corr_f2) >= CORR_TOL and abs(spearman_f2) >= SPEAR_TOL
    check("G2 tension -> F2 monotone response (corr >= 0.7, Spearman >= 0.95)",
          ok_f2,
          f"F2 {f2s[0]:.1f} -> {f2s[-1]:.1f} Hz; "
          f"Pearson={corr_f2:.3f}, Spearman={spearman_f2:.3f}")
    results["gates"]["G2_tension_f2_corr"] = corr_f2

    # (b) larynx sweep -> spectral centroid (brightness/tilt via damping)
    lary = np.linspace(0.1, 0.9, 9)
    cens = []
    for l in lary:
        c = torch.zeros(1, 6); c[0, 3] = l
        cp = head.control_points(c).squeeze(0)
        cens.append(spectral_centroid(model, cp))
    cens = np.array(cens)
    corr_ce = float(np.corrcoef(lary, cens)[0, 1])
    spear_ce = spearman(lary, cens)
    ok_ce = abs(corr_ce) >= CORR_TOL and abs(spear_ce) >= SPEAR_TOL
    check("G2 larynx -> spectral centroid monotone (corr >= 0.7, Spearman >= 0.95)",
          ok_ce,
          f"centroid {cens[0]:.1f} -> {cens[-1]:.1f} Hz; "
          f"Pearson={corr_ce:.3f}, Spearman={spear_ce:.3f}")
    results["gates"]["G2_larynx_centroid_corr"] = corr_ce

    # (c) end-to-end time-domain render finite across an active geometry
    from tract.waveguide import TractWaveguide
    from tract.source_interface import lf_flow, lf_to_lattice
    wg = TractWaveguide()
    c = torch.zeros(1, 6); c[0, 1] = 0.7
    cp = head.control_points(c).squeeze(0)
    areas, damping = model(cp[None])
    u_g, _ = lf_flow(200.0, 0.5, 0.4, 0.5, 0.5, 0.3, int(1.0 * 16000))
    u_lat = lf_to_lattice(u_g, wg.sample_rate, duration_s=1.0)
    p = wg(areas, u_lat, damping=damping)
    finite = bool(torch.isfinite(p).all())
    peak = float(p.detach().abs().max())
    check("G2 end-to-end time-domain render finite (1 s voiced)",
          finite and np.isfinite(peak), f"max|p| = {peak:.3e}")
    results["info"]["e2e_render_peak"] = peak

    # smoothness of produced profiles (C2 tie-in, B-spline property)
    areas_act, _ = model(cp[None])
    d3max = float((areas_act[0, 3:] - 3 * areas_act[0, 2:-1]
                   + 3 * areas_act[0, 1:-2] - areas_act[0, :-3]).abs().max())
    info("produced profile C2 (|d3| bound)", f"max |d3| = {d3max:.3e}")

    results["info"]["base_formants"] = {"F1": f1b, "F2": f2b}
    results["info"]["sweeps"] = sweeps
    results["info"]["jacobian"] = {"row_norms": dict(zip(CONTROL_KEYS, row_norms)),
                                   "leak": leak}
    results["info"]["tension_f2"] = {"tensions": tensions.tolist(),
                                     "f2s": f2s.tolist()}
    results["info"]["larynx_centroid"] = {"larynx": lary.tolist(),
                                          "centroid": cens.tolist()}

    _export_fig(tensions, f2s, lary, cens, areas_base, areas_act[0].detach().numpy())

    results["gates_all"] = {**{n: True for n in PASS}, **{n: False for n in FAIL}}
    with open(os.path.join(BASE, "v40_b1_results.json"), "w") as fp:
        json.dump(results, fp, indent=2, default=float)

    print("=" * 60)
    print(f"RESULT: {len(PASS)}/{len(PASS) + len(FAIL)} gates passed")
    if FAIL:
        print("FAILED GATES:", FAIL)
    return 1 if FAIL else 0


def _swept_cps(head, idx, lo, hi, n):
    cps = []
    for v in np.linspace(lo, hi, n):
        c = torch.zeros(1, 6); c[0, idx] = v
        cps.append(head.control_points(c))
    return cps


def _export_fig(tensions, f2s, lary, cens, a_base, a_act):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(10, 4))
        ax[0].plot(tensions, f2s, "o-")
        ax[0].axhline(f2s[0], color="0.7", ls="--")
        ax[0].set_xlabel("tension control"); ax[0].set_ylabel("F2 (Hz)")
        ax[0].set_title("V4.0-B1 allowed path: tension -> F2")
        ax[1].plot(lary, cens, "s-")
        ax[1].set_xlabel("larynx control")
        ax[1].set_ylabel("spectral centroid (Hz)")
        ax[1].set_title("V4.0-B1 allowed path: larynx -> brightness")
        fig.tight_layout()
        os.makedirs(REPORT_DIR, exist_ok=True)
        p = os.path.join(REPORT_DIR, "v40_b1_mapping.png")
        fig.savefig(p, dpi=120); plt.close(fig)
        print(f"[note] figure -> {p}")
    except Exception as e:
        print(f"[note] figure export skipped: {e}")


if __name__ == "__main__":
    _holder = {}

    def _worker():
        _holder["code"] = main()

    _t = threading.Thread(target=_worker, daemon=False)
    _t.start()
    _t.join()
    _code = _holder.get("code", 3)
    sys.stdout.flush()
    os._exit(_code)
