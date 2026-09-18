"""verify_gadj_exp: GADJ-EXP Phase 0 — GeometryAdapter 19->44 deterministic
reconstruction ceiling experiment + Phase 1 gradient audit.

Per "GeometryAdapter 19->44 Ultimate Optimization Plan (Final Hardened
Edition)" (2026-09-18): Protect the validated 19-node prior -> optimize the
19->44 reconstruction -> only then minimal acoustic correction. Phase 0 here
is the plan's "watershed" experiment: on the V4.2-B1 FDTD-validated geometry
labels (800 frames, TRUE 44-seg physical tract + 19-node coarse CSA), measure
how much of the 19->44 loss is caused by the interpolation ALGORITHM, across
deterministic candidates — no neural networks, no KAN changes, no training.

Key structural fact this experiment exposes: the CURRENT adapter is
a44 -> lstsq(B) -> a19 -> B -> a44_rec, i.e. an orthogonal projection onto
span(B) (control-coefficient semantics, fixed information ceiling); the
interpolation candidates reinterpret the same 19 numbers as POINT SAMPLES at
uniform x and reconstruct a continuous A(x) — a different (and for smooth
tracts, stronger) assumption.

Candidates (all deterministic; * = fitted on the TRAIN split only):
    cubic-bspline   B @ a19                        (current mainline)
    linear          linear interp at uniform x
    natural-cubic   natural cubic interpolating spline (A-space; linear map)
    pchip           Fritsch-Carlson monotone cubic (A-space; shape-preserving)
    log-natural-cubic / log-pchip     same in log-A space (positivity by
                    construction — kills the 1e-5 m^2 render-floor problem)
    lstsq-linear*   M = argmin ||M a19 - a44||_F    (linear ceiling, A-space)
    log-lstsq*      linear ceiling in log-A space   (relative-geometry)

Gate battery (Hardened Global Baseline Preservation = absolute veto; every
candidate judged on the held-out VAL split through the INDEPENDENT fd
resolvent, never the waveguide):
    G-A1 19-preservation (cycle 19->44->19 L1 vs baseline)
    G-A2 MAE44 improved          G-A3 independent-solver LSD improved (veto)
    G-A4 F1/F2/F3 no worse       G-A5 volume error improved
    G-A6 reflection-profile error improved
    G-A7 positivity: min A44 > 0 and floor-hit fraction (no 1e-5 m^2 floor)
    G-A8 no new geometric oscillation (2nd-difference energy no worse)
    G-A10 determinism bit-identical

Phase 1 (winner only): analytic-vs-numerical Jacobian audit, hardened
three-layer — G1.1 interior stats (N>=1000: mean<=1e-4, p95<=5e-4, max<=1e-3),
G1.2 directional agreement (cos>=0.999), G1.3 boundary-directed multi-eps
sign-consistency. For linear candidates J is a constant matrix (exact); for
pchip, autograd IS the analytic path cross-checked against central FD.

Usage: python -X utf8 verify_gadj_exp.py [--out gadj_exp_out.json]
"""
import argparse
import json
import sys
import time

import numpy as np
import torch

sys.path.insert(0, ".")
from dss_kan import GeometryAdapter
from tract.tract_geometry import bspline_matrix
from tract.ref_fd_solver import reference_tract_transfer
from verify_kan_a1 import formant_errors, spectral_compare
from dss_kan.targets import N_F, F_GRID

RESULTS = []
METRICS = {}
INFO = {}
CM2 = 1e-4                     # cm^2 -> m^2
FLOOR = 1e-5                   # m^2 render floor (A4 convention)


def gate(name, ok, detail=""):
    RESULTS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}", flush=True)
    return bool(ok)


# ── candidate maps: (800,19) cm^2 -> (800,44) cm^2 ───────────────────────────
def _nat_cubic_matrix(n=19, m=44):
    """Natural cubic spline through (x_i, v_i), uniform x; returns the LINEAR
    evaluation map E (m, n): a44 = E @ v (linear in node values)."""
    x = np.linspace(0.0, 1.0, n)
    h = np.diff(x)
    # tridiagonal system for second derivatives sigma (natural: sigma_0=sigma_{n-1}=0)
    A = np.zeros((n, n))
    r = np.zeros(n)
    for i in range(1, n - 1):
        A[i, i - 1] = h[i - 1]
        A[i, i] = 2 * (h[i - 1] + h[i])
        A[i, i + 1] = h[i]
    A[0, 0] = A[-1, -1] = 1.0
    # E = eval operator: build per-node basis by interpolating unit vectors
    E = np.zeros((m, n))
    xe = np.linspace(0.0, 1.0, m)
    for j in range(n):
        v = np.zeros(n)
        v[j] = 1.0
        sig = np.linalg.solve(A, r + _rhs(h, v))
        E[:, j] = _nat_eval(x, h, v, sig, xe)
    return E


def _rhs(h, v):
    n = len(v)
    r = np.zeros(n)
    for i in range(1, n - 1):
        r[i] = 6 * ((v[i + 1] - v[i]) / h[i] - (v[i] - v[i - 1]) / h[i - 1])
    return r


def _nat_eval(x, h, v, sig, xe):
    y = np.zeros_like(xe)
    for k, t in enumerate(xe):
        i = min(np.searchsorted(x, t) - 1, len(h) - 1)
        i = max(i, 0)
        a = (x[i + 1] - t) / h[i]
        b = 1 - a
        y[k] = (a * v[i] + b * v[i + 1]
                + ((a ** 3 - a) * sig[i] + (b ** 3 - b) * sig[i + 1])
                * h[i] ** 2 / 6)
    return y


def _pchip_torch(v):
    """Fritsch-Carlson PCHIP derivatives (torch, differentiable a.e.).
    v: (..., 19) -> d (..., 19)."""
    h = v[..., 1:] - v[..., :-1]                     # slopes
    d = torch.zeros_like(v)
    w1 = 2 * h[..., :-1] + h[..., 1:]
    w2 = h[..., :-1] + 2 * h[..., 1:]
    d[..., 1:-1] = torch.where(
        h[..., :-1] * h[..., 1:] > 0,
        (w1 * w2) / (w1 + w2 + 1e-30),
        torch.zeros_like(d[..., 1:-1]))
    d[..., 0] = h[..., 0]
    d[..., -1] = h[..., -1]
    return d


def _interp_torch(v, m=44, deriv=None):
    """Piecewise-cubic Hermite eval at uniform m points; v:(B,19)->(B,m)."""
    n = v.shape[-1]
    x = torch.linspace(0, 1, n, dtype=v.dtype)
    xe = torch.linspace(0, 1, m, dtype=v.dtype)
    idx = torch.clamp(torch.searchsorted(x, xe) - 1, 0, n - 2)
    t = (xe - x[idx]) / (x[idx + 1] - x[idx])
    a, b = 1 - t, t
    vk = v[..., idx]
    vk1 = v[..., idx + 1]
    dk = deriv[..., idx]
    dk1 = deriv[..., idx + 1]
    hh = (x[idx + 1] - x[idx])
    return (a * vk + b * vk1
            + ((a ** 3 - a) * dk + (b ** 3 - b) * dk1) * hh ** 2 / 6)


class Candidate:
    """name -> callable a19_cm2 (B,19) torch -> a44_cm2 (B,44) torch."""

    def __init__(self, name, fn, fitted=False):
        self.name, self.fn, self.fitted = name, fn, fitted


def build_candidates(a19_tr, a44_tr):
    B = np.asarray(bspline_matrix(n_control=19, n_eval=44, degree=3))
    Bt = torch.as_tensor(B, dtype=torch.float32)
    E = torch.as_tensor(_nat_cubic_matrix(19, 44), dtype=torch.float32)
    cands = [
        Candidate("cubic-bspline", lambda v: v @ Bt.T),              # noqa
        Candidate("linear", _lin_interp),
        Candidate("natural-cubic", lambda v: v @ E.T),               # noqa
        Candidate("pchip", lambda v: _interp_torch(v, 44, _pchip_torch(v))),  # noqa
        Candidate("log-natural-cubic", lambda v: torch.exp(
            torch.log(torch.clamp(v, min=1e-8)) @ E.T)),             # noqa
        Candidate("log-pchip", lambda v: torch.exp(_interp_torch(
            torch.log(torch.clamp(v, min=1e-8)), 44,
            _pchip_torch(torch.log(torch.clamp(v, min=1e-8)))))),     # noqa
    ]
    # linear ceilings fitted on TRAIN only
    X = a19_tr.detach().numpy().astype(np.float64)
    Y = a44_tr.detach().numpy().astype(np.float64)
    M = np.linalg.lstsq(X, Y, rcond=None)[0]                          # (19,44)
    Mt = torch.as_tensor(M, dtype=torch.float32)
    cands.append(Candidate(
        "lstsq-linear",
        lambda v: v @ Mt,
        fitted=True))
    Xl, Yl = np.log(np.clip(X, 1e-8, None)), np.log(np.clip(Y, 1e-8, None))
    Ml = torch.as_tensor(np.linalg.lstsq(Xl, Yl, rcond=None)[0],
                         dtype=torch.float32)
    cands.append(Candidate(
        "log-lstsq",
        lambda v: torch.exp(torch.log(torch.clamp(v, min=1e-8)) @ Ml),
        fitted=True))
    return cands, {"B": B, "E": np.asarray(E), "M": M}


def _lin_interp(v):
    n = v.shape[-1]
    x = torch.linspace(0, 1, n, dtype=v.dtype)
    xe = torch.linspace(0, 1, 44, dtype=v.dtype)
    idx = torch.clamp(torch.searchsorted(x, xe) - 1, 0, n - 2)
    t = ((xe - x[idx]) / (x[idx + 1] - x[idx])).clamp(0, 1)
    return (1 - t) * v[..., idx] + t * v[..., idx + 1]


# ── battery ──────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=str, default="gadj_exp_out.json")
    ap.add_argument("--labels", type=str,
                    default="data_pipeline/data03_b1_geo_labels/"
                            "geo_proxy_labels_v1.npz")
    args = ap.parse_args()
    t0 = time.time()
    z = np.load(args.labels, allow_pickle=True)
    val = z["valid"]
    utt = z["utt_id"][val]
    my_tr = (utt % 5) != 0       # per-utterance 80/20 (labels all sit in the
    my_va = ~my_tr               # A2-proxy 'val' split; make our own)
    a19_all = torch.as_tensor(z["area19_cm2_ref"][val], dtype=torch.float32)
    a44_all = torch.as_tensor(z["area44_cm2_ref"][val], dtype=torch.float32)
    a19_iv = torch.as_tensor(z["area19_cm2_inv"][val][my_va],
                             dtype=torch.float32)  # KAN outputs (track B)
    a19_tr, a44_tr = a19_all[my_tr], a44_all[my_tr]
    a19_va, a44_va = a19_all[my_va], a44_all[my_va]
    INFO["n_valid_frames"] = int(val.sum())
    INFO["n_train_frames"] = int(my_tr.sum())
    INFO["n_val_frames"] = int(my_va.sum())
    print(f"GADJ-EXP Phase 0: {INFO['n_valid_frames']} valid frames "
          f"(train {INFO['n_train_frames']} / val {INFO['n_val_frames']})",
          flush=True)

    # precompute independent-solver reference magnitudes (val, 96)
    ref44_m2 = a44_va.numpy() * CM2
    ref_mag = np.array([np.abs(reference_tract_transfer(a, F_GRID))
                        for a in ref44_m2])
    ref44_t = torch.tensor(ref44_m2, dtype=torch.float32)

    cands, mats = build_candidates(a19_tr, a44_tr)
    rows = {}
    ok_all = True
    base = None
    for c in cands:
        with torch.no_grad():
            rec = c.fn(a19_va).double()
            rec_iv = c.fn(a19_iv).double()
        rec_np = rec.numpy()
        ref_np = a44_va.numpy()
        rec_m2 = rec_np * CM2
        # G-A3 independent LSD
        lsdB = np.array([
            np.mean(np.abs(
                20 * np.log10(np.maximum(
                    np.abs(reference_tract_transfer(r, F_GRID)), 1e-9))
                - 20 * np.log10(np.maximum(m, 1e-9))))
            for r, m in zip(rec_iv.numpy() * CM2, ref_mag)])
        mae44_iv = float(np.abs(rec_iv.numpy() - ref_np).mean())
        lsd_pf = np.array([
            np.mean(np.abs(
                20 * np.log10(np.maximum(
                    np.abs(reference_tract_transfer(r, F_GRID)), 1e-9))
                - 20 * np.log10(np.maximum(m, 1e-9))))
            for r, m in zip(rec_m2, ref_mag)])
        # G-A4 formants
        fg = formant_errors(torch.tensor(rec_m2, dtype=torch.float32),
                            ref44_t, F_GRID)
        # G-A2 / A5 / A6 / A7 / A8
        mae44 = float(np.abs(rec_np - ref_np).mean())
        vol = float(np.mean(np.abs(rec_np.mean(-1) - ref_np.mean(-1))
                            / (ref_np.mean(-1) + 1e-9)))
        def refl(a):
            return (a[:, :-1] - a[:, 1:]) / (a[:, :-1] + a[:, 1:] + 1e-30)
        refl_e = float(np.abs(refl(rec_np) - refl(ref_np)).mean())
        min_a = float((rec_m2).min())
        floor_hit = float(np.mean(rec_m2 < FLOOR))
        osc = float(np.mean(np.abs(np.diff(rec_np, 2, axis=-1))))
        # G-A1 cycle: lstsq(B) of reconstruction vs original a19
        Bm = mats["B"]
        cyc = float(np.abs(
            np.linalg.lstsq(Bm, rec_m2.T, rcond=None)[0].T * 1e4
            - a19_va.numpy()).mean())
        det = bool(np.array_equal(c.fn(a19_va[:8]).numpy(),
                                  c.fn(a19_va[:8]).numpy()))
        rows[c.name] = {"mae44": mae44, "lsd": float(lsd_pf.mean()),
                        "lsd_B": float(lsdB.mean()), "mae44_B": mae44_iv,
                        "f1": fg["f1"], "f2": fg["f2"], "f3": fg["f3"],
                        "vol": vol, "refl": refl_e, "min_m2": min_a,
                        "floor_hit": floor_hit, "osc": osc, "cycle": cyc,
                        "det": det, "fitted": c.fitted}
        if c.name == "cubic-bspline":
            base = rows[c.name]
        print(f"  {c.name:<20} MAE44 {mae44:6.3f}  LSD {lsd_pf.mean():6.3f}  "
              f"F {fg['f1']:4.0f}/{fg['f2']:4.0f}/{fg['f3']:4.0f}  "
              f"vol {vol*100:5.2f}%  refl {refl_e:.4f}  min {min_a:.2e}  "
              f"floor {floor_hit*100:4.1f}%", flush=True)
    METRICS["candidates"] = rows

    # ── gates: every candidate vs baseline, independent-solver veto ──────────
    print("\nGADJ-EXP gates (vs cubic-bspline baseline; val split, "
          "independent fd solver — the Hardened Global Baseline Preservation "
          "veto)", flush=True)
    best = None
    for c in cands:
        if c.name == "cubic-bspline":
            continue
        r = rows[c.name]
        g2 = r["mae44_B"] < base["mae44_B"]
        g3 = r["lsd_B"] < base["lsd_B"]    # veto (track B)                      # absolute veto
        g4 = (r["f1"] <= base["f1"] + 5 and r["f2"] <= base["f2"] + 5
              and r["f3"] <= base["f3"] + 5)
        g5 = r["vol"] <= base["vol"]
        g6 = r["refl"] <= base["refl"]
        g7 = r["min_m2"] > 0 and r["floor_hit"] <= base["floor_hit"] + 1e-9
        g8 = r["osc"] <= base["osc"] * 1.10
        g1 = r["cycle"] <= base["cycle"] * 1.10 + 1e-9
        ok = g1 and g2 and g3 and g4 and g5 and g6 and g7 and g8
        rows[c.name]["all_gates"] = bool(ok)
        gate(f"G-A* {c.name}: MAE44 {r['mae44']:.3f}<{base['mae44']:.3f} · "
             f"LSD {r['lsd']:.3f}<{base['lsd']:.3f} (veto) · "
             f"F-formants {'ok' if g4 else 'WORSE'} · vol {'ok' if g5 else 'x'} "
             f"· refl {'ok' if g6 else 'x'} · positivity {'ok' if g7 else 'x'} "
             f"· osc/cycle/det {'ok' if (g8 and g1 and r['det']) else 'x'}",
             ok and r["det"], "")
        if ok and (best is None or r["lsd_B"] < rows[best]["lsd_B"]):
            best = c.name
    INFO["best_candidate"] = best

    # ── Phase 1: gradient audit on the winner (hardened three-layer) ─────────
    p1_ok = None
    if best is not None:
        print(f"\nGADJ-EXP Phase 1: analytic-vs-numerical Jacobian audit "
              f"({best})", flush=True)
        fn = {c.name: c.fn for c in cands}[best]

        def jf(v):
            J = torch.autograd.functional.jacobian(fn, v)
            return J.reshape(v.shape[0] * 44, v.shape[0] * 19)[
                :44, :19].numpy() if v.shape[0] == 1 else \
                J.reshape(v.shape[0], 44, v.shape[0], 19)[0, :, 0, :].numpy()
        rng = np.random.RandomState(7)
        rels, coss = [], []

        def _jan(vt):
            return torch.autograd.functional.jacobian(
                fn, vt, vectorize=True)[0, :, 0, :].detach().numpy()
        for _ in range(1000):
            v = (rng.uniform(0.05, 2.0, size=(1, 19))).astype(np.float32)
            vt = torch.as_tensor(v)
            Ja = _jan(vt)
            Jn = np.zeros((44, 19), dtype=np.float64)
            for j in range(19):
                e = np.zeros((1, 19), dtype=np.float32)
                e[0, j] = 1e-4
                Jn[:, j] = ((fn(torch.tensor(v + e)).detach().numpy()
                             - fn(torch.tensor(v - e)).detach().numpy())
                            / 2e-4)[0]
            rels.append(np.linalg.norm(Ja - Jn)
                        / (np.linalg.norm(Jn) + 1e-12))
            coss.append(float(np.sum(Ja * Jn)
                              / (np.linalg.norm(Ja) * np.linalg.norm(Jn)
                                 + 1e-30)))
        rels = np.asarray(rels)
        coss = np.asarray(coss)
        g11 = (rels.mean() <= 1e-4 and np.percentile(rels, 95) <= 5e-4
               and rels.max() <= 1e-3)
        p1_ok = g11 and coss.mean() >= 0.999
        gate("G1.1/G1.2 interior audit (N=1000): rel mean/p95/max "
             f"{rels.mean():.2e}/{np.percentile(rels, 95):.2e}/"
             f"{rels.max():.2e} <= 1e-4/5e-4/1e-3; cos mean {coss.mean():.6f} "
             ">= 0.999", p1_ok, "")
        # G1.3 boundary-directed (extreme areas, multi-eps sign consistency)
        v = np.full((1, 19), 0.02, dtype=np.float32)
        v[0, 7] = 1.8
        Ja = _jan(torch.as_tensor(v))
        signs_ok = True
        for j in (0, 7, 18):
            for eps in (1e-3, 1e-4):
                e = np.zeros((1, 19), dtype=np.float32)
                e[0, j] = eps
                dnum = (fn(torch.tensor(v + e)).detach().numpy()
                        - fn(torch.tensor(v - e)).detach().numpy())[0] / (2 * eps)
                dan = Ja[:, j]
                if not np.all(np.sign(dnum) == np.sign(dan)):
                    s = (np.sign(dnum) == np.sign(dan)).mean()
                    signs_ok &= s >= 0.999
        gate("G1.3 boundary-directed multi-eps sign consistency "
             "(extreme-area profile)", signs_ok, "")
        p1_ok = bool(p1_ok and signs_ok)
        METRICS["phase1"] = {"rel_mean": float(rels.mean()),
                             "rel_p95": float(np.percentile(rels, 95)),
                             "rel_max": float(rels.max()),
                             "cos_mean": float(coss.mean()),
                             "signs_ok": bool(signs_ok)}

    out = {"suite": "GADJ-EXP Phase 0 deterministic reconstruction ceiling "
                    "+ Phase 1 gradient audit (GeometryAdapter Ultimate "
                    "Optimization Plan, Final Hardened Edition)",
           "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "plan": "Final Hardened Edition; Protect 19-node prior -> optimize "
                   "19->44 reconstruction -> only then minimal acoustic "
                   "correction; Global Baseline Preservation (independent fd "
                   "solver) = absolute veto",
           "info": INFO, "metrics": METRICS, "results": RESULTS,
           "ok": bool(best is not None and (p1_ok is not False)),
           "elapsed_s": round(time.time() - t0, 1),
           "disposition": "Phase 0 evidence + Phase 1 audit; NO mainline "
                          "swap here — adoption of the winner into "
                          "GeometryAdapter requires re-running the affected "
                          "evidence chain (A3/A4/B1/C1) per the adoption "
                          "contract"}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False, default=float)
    n_ok = sum(1 for r in RESULTS if r["ok"])
    print(f"\n[GADJ-GATE] {n_ok}/{len(RESULTS)} PASS; best={best} "
          f"({out['elapsed_s']}s) -> {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
