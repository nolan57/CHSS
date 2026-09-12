"""V4.0-B3 gate verifier: monotonicity verification protocol (Roadmap v2.0
section 5.2 / M3.2 protocol, re-run over the V4.0 waveguide + direct 6D map).

Protocol (per axis, ALL 6 dims, sweeps pre-decoupled):
  1. linear sweep of the axis across its full domain in 20 equal steps,
     holding all other 5 controls constant at mid;  "pre-decoupled" holds
     structurally because DirectControlMap is single-owner (W diagonal and
     4 active / 2 zero columns => M^-1 = identity).
  2. measure each axis' OWN observable:
        f0     -> fd F1 (length-warp formant scaling), in Hz step
        tension-> fd F2
        larynx -> fd spectral centroid (dimming)
        omega  -> RENDERED spectral centroid (damping; fd is damping-blind)
        airflow/attack -> output bit-identical to base (no-change gate)
  3. PASS per axis: Spearman >= 0.95 AND local non-monotonic points
     <= 5% of total steps (=<1 of 20, tolerated for spectral leakage).
Cross-talk: full response matrix rho[axis, observable] reported (diagonal
must be >=0.95 for active axes; off-diagonals informational, "no re-coupling"
spirit).
Artifacts: v40_b3_results.json + docs/reports/v40_b3_axes.png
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
from tract.source_interface import lf_flow, lf_to_lattice

BASE = os.path.dirname(os.path.abspath(__file__))
REPORT_DIR = os.path.join(os.path.dirname(BASE), "docs", "reports")

SPEARMAN_TOL = 0.95
NONMONO_TOL = 0.05
N_STEPS = 20
ACTIVE = [0, 1, 3, 4]            # f0, tension, larynx, omega
FORBIDDEN = [2, 5]               # airflow, attack
MID = torch.tensor([[0.5, 0.5, 0.5, 0.5, 0.5, 0.5]])

PASS, FAIL = [], []


def check(name, ok, note=""):
    tag = "PASS" if ok else "FAIL"
    (PASS if ok else FAIL).append(name)
    print(f"[{tag}] {name}  ({note})", flush=True)


def rankdata(x):
    return np.argsort(np.argsort(x)).astype(float) + 1.0


def spearman(x, y):
    if np.ptp(y) == 0.0:
        return 0.0
    xr, yr = rankdata(x), rankdata(y)
    xm, ym = xr.mean(), yr.mean()
    num = np.sum((xr - xm) * (yr - ym))
    den = np.sqrt(np.sum((xr - xm) ** 2) * np.sum((yr - ym) ** 2))
    return float(num / den)


def local_nonmonotonic(y):
    d = np.diff(y)
    if np.allclose(d, 0):
        return 0.0
    trend = np.sign(np.sum(d))
    flips = int(np.sum((d * trend) < 0))
    return flips / (len(d) if len(d) else 1)


def main():
    from tract.resonance_control import tract_formants, spectral_centroid
    from tract.waveguide import TractWaveguide

    results = {"axes": {}, "cross_talk": {}, "gates": {}}
    torch.manual_seed(0)
    dm = DirectControlMap(vowel="a")
    model = dm.model
    wg = TractWaveguide()
    u_g, _ = lf_flow(200.0, 0.5, 0.4, 0.5, 0.5, 0.3, int(0.8 * 16000))
    u_lat = lf_to_lattice(u_g, wg.sample_rate, duration_s=0.8)

    def obs_fd1(cp):
        return float(tract_formants(model, cp, n=2)[0][0])

    def obs_fd2(cp):
        return float(tract_formants(model, cp, n=2)[1][0])

    def obs_fdc(cp):
        return float(spectral_centroid(model, cp))

    def obs_rdc(cp):
        return float(rendered_centroid(model, wg, cp, u_lat))

    observables = {"fd_F1": obs_fd1, "fd_F2": obs_fd2,
                   "fd_centroid": obs_fdc, "rendered_centroid": obs_rdc}
    axis_obs = {0: "fd_F1", 1: "fd_F2", 3: "fd_centroid", 4: "rendered_centroid"}
    axis_range = {0: (140.0, 260.0), 1: (0.0, 1.0), 3: (0.0, 1.0), 4: (0.0, 1.0)}

    cross = np.zeros((6, len(observables)))
    for j in ACTIVE:
        lo, hi = axis_range[j]
        x = np.linspace(lo, hi, N_STEPS)
        per_obs = {k: [] for k in observables}
        for v in x:
            c = MID.clone()
            c[0, j] = v
            cp = dm.control_points(c).squeeze(0)
            for k, fn in observables.items():
                per_obs[k].append(fn(cp))
        own = axis_obs[j]
        y = np.asarray(per_obs[own])
        rho = spearman(x, y)
        flips = local_nonmonotonic(y)
        ok = abs(rho) >= SPEARMAN_TOL and flips <= NONMONO_TOL
        results["axes"][j] = {
            "domain": axis_range[j], "x": x.tolist(), "y": y.tolist(),
            "rho": rho, "local_nonmonotonic_frac": flips, "pass": ok}
        check(f"G{j+1} axis {['f0','tension','airflow','larynx','omega','attack'][j]}"
              f" -> {own} Spearman>=0.95 & <=5% flips", ok,
              f"{own} {y[0]:.2f}->{y[-1]:.2f}; rho={rho:.3f}, "
              f"flips={flips * 100:.1f}%")
        for k, val in per_obs.items():
            cross[j, list(observables).index(k)] = spearman(x, np.asarray(val))

    # forbidden axes: pre-decoupled sweeps must leave output bit-identical
    for j in FORBIDDEN:
        identical = all(
            torch.equal(dm.control_points(torch.zeros(1, 6)),
                        dm.control_points(c))
            for c in (torch.zeros(1, 6).scatter_(
                1, torch.tensor([[j]]), v) for v in np.linspace(0, 1, N_STEPS)))
        results["axes"][j] = {"flat": True, "bit_identical": identical,
                              "rho": 0.0, "local_nonmonotonic_frac": 0.0,
                              "pass": identical}
        check(f"G{j+1} axis {['f0','tension','airflow','larynx','omega','attack'][j]}"
              " frozen (single-owner forfeit)", identical,
              "output bit-identical over 0->1 sweep")

    results["cross_talk"] = {
        ["f0", "tension", "airflow", "larynx", "omega", "attack"][i]:
            {k: round(float(cross[i, m]), 4)
             for m, k in enumerate(observables)}
        for i in range(6)}
    info = {f"axis_{i}": results["axes"][i] for i in range(6)}
    results["info"] = info
    _export_fig(results)

    results["gates"] = {f"B3_axis{i}": results["axes"][i]["pass"] for i in range(6)}
    with open(os.path.join(BASE, "v40_b3_results.json"), "w",
              encoding="utf-8") as fp:
        json.dump(results, fp, indent=2, default=float)

    print("=" * 60)
    print(f"RESULT: {len(PASS)}/{len(PASS) + len(FAIL)} gates passed")
    if FAIL:
        print("FAILED GATES:", FAIL)
    return 1 if FAIL else 0


def _export_fig(results):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        names = {0: "f0→F1", 1: "tension→F2", 2: "airflow (frozen)",
                 3: "larynx→centroid", 4: "omega→rendered centroid",
                 5: "attack (frozen)"}
        fig, ax = plt.subplots(3, 2, figsize=(11, 11))
        for i, a in enumerate(ax.ravel()):
            d = results["axes"][i]
            if d.get("bit_identical", False) or d.get("flat", False):
                a.text(0.5, 0.5, names[i] + "\nbit-identical (zero column)",
                       ha="center", va="center", transform=a.transAxes)
                a.set_xlabel("axis 0→1"); a.set_ylabel("response")
            else:
                a.plot(d["x"], d["y"], "o-")
                a.set_xlabel("axis value"); a.set_ylabel("observable")
                a.set_title(f"{names[i]}  rho={d['rho']:.3f}")
        fig.tight_layout()
        os.makedirs(REPORT_DIR, exist_ok=True)
        p = os.path.join(REPORT_DIR, "v40_b3_axes.png")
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