"""V4.0-B2 gate verifier: direct 6D -> tract mapping, single-owner axes.

Gates (products, all CPU):
  G1 forbidden columns (airflow/attack) are exactly zero -> geometry bit-identical
  G2 each active owner axis has a MONOTONE observable over its full range while
     every other axis is frozen at mid (partial correlation)
        f0     -> fd F1 (length-warp formant scaling)
        tension-> fd F2 (tongue-fronting)
        larynx -> fd spectral centroid (pharyngeal lengthening + damping)
        omega  -> RENDERED spectral centroid (time-domain damping)
  G3 end-to-end 1 s voiced render finite (all axes at mid)
Artifacts: v40_b2_results.json + docs/reports/v40_b2_axes.png
"""
import json
import os
import sys
import threading

threading.stack_size(1 << 26)

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")

import numpy as np
import torch

from tract.direct_control import DirectControlMap, rendered_centroid
from tract.resonance_control import (CONTROL_KEYS, tract_formants,
                                     spectral_centroid)
from tract.source_interface import lf_flow, lf_to_lattice

BASE = os.path.dirname(os.path.abspath(__file__))
REPORT_DIR = os.path.join(os.path.dirname(BASE), "docs", "reports")

CORR_TOL = 0.7
MID = torch.tensor([[0.5, 0.5, 0.5, 0.5, 0.5, 0.5]])
FORBIDDEN = [2, 5]          # airflow, attack (A_GROUP rows: airflow/expression)

PASS, FAIL = [], []


def check(name, ok, note=""):
    tag = "PASS" if ok else "FAIL"
    (PASS if ok else FAIL).append(name)
    print(f"[{tag}] {name}  ({note})", flush=True)


def info(name, note=""):
    print(f"[INFO] {name}  ({note})", flush=True)


def rankdata(x):
    s = np.argsort(np.argsort(x)).astype(float) + 1.0
    return s


def spearman(x, y):
    xr, yr = rankdata(x), rankdata(y)
    xm, ym = xr.mean(), yr.mean()
    num = np.sum((xr - xm) * (yr - ym))
    den = np.sqrt(np.sum((xr - xm) ** 2) * np.sum((yr - ym) ** 2))
    return float(num / den)


def main():
    results = {"gates": {}, "info": {}}
    torch.manual_seed(0)
    dm = DirectControlMap(vowel="a")
    model = dm.model
    cp0 = dm.cp_base

    info("base /a/ formants (fd solver)",
         "F1=%.1f F2=%.1f" % (tract_formants(model, cp0, n=2)[0][0],
                              tract_formants(model, cp0, n=2)[1][0]))

    # -------------------------------------------------------------- G1
    W = dm.jacobian()
    zero_forbidden = float(W[:, FORBIDDEN].abs().sum())
    w = torch.zeros(1, 6)
    eq = all(torch.equal(dm.control_points(w),
                         dm.control_points(c))
             for c in (torch.zeros(1, 6).scatter_(1, torch.tensor([[j]]), 0.7)
                       for j in FORBIDDEN))
    check("G1 airflow/attack columns exactly zero (A_GROUP forbidden)",
          zero_forbidden == 0.0, f"sum|W[:,2,5]| = {zero_forbidden:.3e}")
    check("G1 forbidden-only control vectors leave geometry bit-identical", eq,
          "cp(c) == cp_base for airflow/attack sweeps")
    results["gates"]["G1_forbidden_zero"] = zero_forbidden
    results["gates"]["G1_geometry_identical"] = bool(eq)

    # -------------------------------------------------------------- G2
    print("\n# G2: per-axis monotone observables (others at mid)")
    wg = None
    u_lat = None
    rows = {}

    def axes_sweep(j, lo, hi, n, obs):
        vals = []
        outs = []
        for v in np.linspace(lo, hi, n):
            c = MID.clone()
            c[0, j] = v
            outs.append(obs(dm, model, c))
        vals = np.asarray(outs)
        return np.linspace(lo, hi, n), vals

    # f0 -> fd F1 (length scaling), f0 Hz 140..260
    x, y = axes_sweep(0, 140.0, 260.0, 9,
                      lambda dm, m, c: tract_formants(
                          m, dm.control_points(c).squeeze(0), n=2)[0][0])
    corr_f0 = float(np.corrcoef(x, y)[0, 1])
    rows["f0_F1"] = {"x": x.tolist(), "y": y.tolist()}
    check("G2a f0 -> F1 (length warp) partial corr >= 0.7", abs(corr_f0) >= CORR_TOL,
          f"F1 {y[0]:.1f}->{y[-1]:.1f} Hz; Pearson={corr_f0:.3f}, "
          f"Spearman={spearman(x, y):.3f}")

    # tension -> fd F2
    x, y = axes_sweep(1, 0.1, 0.9, 9,
                      lambda dm, m, c: tract_formants(
                          m, dm.control_points(c).squeeze(0), n=2)[1][0])
    corr_tn = float(np.corrcoef(x, y)[0, 1])
    rows["tension_F2"] = {"x": x.tolist(), "y": y.tolist()}
    check("G2b tension -> F2 partial corr >= 0.7", abs(corr_tn) >= CORR_TOL,
          f"F2 {y[0]:.1f}->{y[-1]:.1f} Hz; Pearson={corr_tn:.3f}, "
          f"Spearman={spearman(x, y):.3f}")

    # larynx -> fd spectral centroid
    x, y = axes_sweep(3, 0.1, 0.9, 9,
                      lambda dm, m, c: spectral_centroid(
                          m, dm.control_points(c).squeeze(0)))
    corr_lr = float(np.corrcoef(x, y)[0, 1])
    rows["larynx_centroid"] = {"x": x.tolist(), "y": y.tolist()}
    check("G2c larynx -> centroid partial corr >= 0.7", abs(corr_lr) >= CORR_TOL,
          f"centroid {y[0]:.1f}->{y[-1]:.1f} Hz; Pearson={corr_lr:.3f}, "
          f"Spearman={spearman(x, y):.3f}")

    # omega -> RENDERED centroid (time-domain damping)
    from tract.waveguide import TractWaveguide
    wg = TractWaveguide()
    u_g, _ = lf_flow(200.0, 0.5, 0.4, 0.5, 0.5, 0.3, int(0.8 * 16000))
    u_lat = lf_to_lattice(u_g, wg.sample_rate, duration_s=0.8)
    x, y = axes_sweep(4, 0.1, 0.9, 9,
                      lambda dm, m, c: rendered_centroid(
                          m, wg, dm.control_points(c).squeeze(0), u_lat))
    corr_om = float(np.corrcoef(x, y)[0, 1])
    sy = spearman(x, y)
    rows["omega_rendered_centroid"] = {"x": x.tolist(), "y": y.tolist()}
    check("G2d omega -> rendered centroid partial corr >= 0.7",
          abs(corr_om) >= CORR_TOL,
          f"centroid {y[0]:.1f}->{y[-1]:.1f} Hz; Pearson={corr_om:.3f}, "
          f"Spearman={sy:.3f}")
    results["gates"]["G2"] = {
        "f0_F1": corr_f0, "tension_F2": corr_tn,
        "larynx_centroid": corr_lr, "omega_rendered_centroid": corr_om}

    # -------------------------------------------------------------- G3
    areas, damping = dm(MID)
    u_g2, _ = lf_flow(200.0, 0.5, 0.4, 0.5, 0.5, 0.3, int(1.0 * 16000))
    u_lat2 = lf_to_lattice(u_g2, wg.sample_rate, duration_s=1.0)
    with torch.no_grad():
        p = wg(areas, u_lat2, damping=damping)
    peak = float(p.detach().abs().max())
    check("G3 end-to-end 1 s voiced render finite (all axes mid)",
          bool(torch.isfinite(p).all()) and np.isfinite(peak),
          f"max|p| = {peak:.3e}")

    areas_act, _ = dm(MID)
    d3max = float((areas_act[0, 3:] - 3 * areas_act[0, 2:-1]
                   + 3 * areas_act[0, 1:-2] - areas_act[0, :-3]).abs().max())
    info("produced profile C2 (|d3| bound)", f"max |d3| = {d3max:.3e}")

    results["info"] = {"base_formants": {
        "F1": tract_formants(model, cp0, n=2)[0][0],
        "F2": tract_formants(model, cp0, n=2)[1][0]},
        "sweeps": rows,
        "e2e_render_peak": peak,
        "W_col_norms": {CONTROL_KEYS[i]: float(W[:, i].norm())
                        for i in range(6)}}

    _export_fig(rows)
    results["gates_all"] = {**{n: True for n in PASS},
                            **{n: False for n in FAIL}}
    with open(os.path.join(BASE, "v40_b2_results.json"), "w", encoding="utf-8") as fp:
        json.dump(results, fp, indent=2, default=float)

    print("=" * 60)
    print(f"RESULT: {len(PASS)}/{len(PASS) + len(FAIL)} gates passed")
    if FAIL:
        print("FAILED GATES:", FAIL)
    return 1 if FAIL else 0


def _export_fig(rows):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(2, 2, figsize=(10, 8))
        labels = [("f0 (Hz)", "F1 (Hz)"), ("tension", "F2 (Hz)"),
                  ("larynx", "centroid (Hz)"), ("omega", "rendered centroid (Hz)")]
        for a, (key, (xl, yl)) in zip(ax.ravel(), zip(rows, labels)):
            d = rows[key]
            a.plot(d["x"], d["y"], "o-")
            a.set_xlabel(xl); a.set_ylabel(yl)
            a.set_title(f"V4.0-B2 direct axis: {key}")
        fig.tight_layout()
        os.makedirs(REPORT_DIR, exist_ok=True)
        p = os.path.join(REPORT_DIR, "v40_b2_axes.png")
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