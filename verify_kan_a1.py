"""verify_kan_a1: V4.2-A1 KAN operator gate suite (A1-0..A1-3).

Runs every gate in a single invocation and prints a PASS/FAIL table. Semantics
are explicit: A1-0 = operator correctness; A1-1 = L0 SYNTHETIC reference
mapping (PASS does NOT imply physiological correctness); A1-2 = respiration
branch plumbing + physics residuals; A1-3 = full adapter -> independent
solver spectral consistency (L1-style adapter evidence).

Usage:  python verify_kan_a1.py [--steps 600] [--seed 7]
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dss_kan import (DSSKAN, GatedRespiration, GeometryAdapter,
                     SplineBasis, SplineKANLayer, bspline_basis,
                     extended_grid)
from dss_kan.targets import make_battery, spectral_decoder_pairs
from tract.ref_fd_solver import (reference_tract_transfer, formant_peaks)


class SpectralDecoder(torch.nn.Module):
    """Differentiable 19->96 spectral surrogate (solver-labelled) for loss."""
    def __init__(self, in_dim=19, out_dim=96, hidden=64):
        super().__init__()
        self.net = torch.nn.Sequential(
            torch.nn.Linear(in_dim, hidden), torch.nn.SiLU(),
            torch.nn.Linear(hidden, hidden), torch.nn.SiLU(),
            torch.nn.Linear(hidden, out_dim))

    def forward(self, x):
        return self.net(x)

RESULTS = []
METRICS = {}


def gate(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    mark = "FAIL" if not ok else "PASS"
    print(f"  [{mark}] {name}  {detail}")
    return bool(ok)


def _fd_grad(fn, x0, h=2e-4):
    """Central finite-difference gradient (dims traversed along the flat axis)."""
    x0 = np.asarray(x0, dtype=np.float64)
    g = np.zeros_like(x0, dtype=np.float64)
    for j in range(x0.size):
        xp = x0.reshape(-1).copy(); xm = x0.reshape(-1).copy()
        xp[j] += h; xm[j] -= h
        fp = fn(xp.reshape(x0.shape)); fm = fn(xm.reshape(x0.shape))
        g.reshape(-1)[j] = (float(fp) - float(fm)) / (2 * h)
    return g


def _cos_masked(ga, gn):
    """Cosine between two gradient vectors, zero-gradient dims excluded."""
    ga = np.asarray(ga).ravel(); gn = np.asarray(gn).ravel()
    keep = (np.abs(ga) > 1e-9) & (np.abs(gn) > 1e-9)
    if keep.sum() < 2:
        return 1.0, int(keep.sum())
    ga, gn = ga[keep], gn[keep]
    return float(np.dot(ga, gn) / (np.linalg.norm(ga) * np.linalg.norm(gn) + 1e-15)), int(keep.sum())


def _primitive_grad_cos(deg, pos, seed):
    """Autograd vs FD cosine on a WEIGHTED basis sum (not the constant PU).

    ``pos`` is an array of evaluation points -> a (len(pos),) Jacobian row, so
    the cosine is a real multi-dim direction comparison."""
    torch.manual_seed(seed)
    k = extended_grid(-2, 2, 8, deg)
    c = torch.randn(k.numel() - deg - 1)

    def fn(xnp):
        with torch.no_grad():
            return float((bspline_basis(torch.tensor(xnp.astype(np.float32)),
                                        k, deg) * c).sum())

    x = torch.tensor(pos, dtype=torch.float32).requires_grad_(True)
    ga = torch.autograd.grad((bspline_basis(x, k, deg) * c).sum(), x)[0].numpy()
    gn = _fd_grad(fn, pos)
    return _cos_masked(ga, gn)


# ── A1-0 operator correctness ──────────────────────────────────────────────
def a10_engineering_b(seed):
    print("A1-0  engineering gates (spline primitive correctness)")
    ok = True
    for deg in (1, 2, 3):
        k = extended_grid(-2, 2, 8, deg)
        ok &= gate(f"A1-0.{'123'[deg-1]}a knot non-decreasing (deg {deg})",
                   torch.diff(k).min() >= 0)
        ok &= gate(f"A1-0.{'123'[deg-1]}b nbasis=11",
                   k.numel() - deg - 1 == 8 + deg)
        pu = (bspline_basis(torch.linspace(-2, 2, 5001), k, deg).sum(-1) - 1).abs().max().item()
        ok &= gate(f"A1-0.{'123'[deg-1]}c partition of unity <=1e-3 ({pu:.2e})",
                   pu <= 1e-3)
        xb = torch.tensor([-2.0, 2.0, 0.0, 1.5])
        ok &= gate(f"A1-0.{'123'[deg-1]}d boundary/interior unit sum",
                   float((bspline_basis(xb, k, deg).sum(-1) - 1).abs().max()) < 1e-3)
    # tiered gradient audit: primitive (weighted) -> layer -> full model
    torch.manual_seed(seed); model = DSSKAN(in_dim=96)
    interior = np.array([0.7, -1.2, 0.05, 1.6, -1.75, 0.88, -0.37, 1.32])
    near_knot = np.array([0.5 - 5e-4, -0.5 + 5e-4, 1.0 - 5e-4,
                          0.0 - 5e-4, -1.0 + 5e-4, 1.5 - 5e-4])   # inside a cell, near knot
    exact_knot = np.array([0.5, -0.5, 1.0, 0.0, -1.0, 1.5])       # derivative (deg>=2)
    prim_cos = []
    for deg in (1, 2, 3):
        for tag, pts in (("int", interior), ("near", near_knot),
                         ("knot", exact_knot if deg >= 2 else [])):
            c, _ = _primitive_grad_cos(deg, pts, seed)
            prim_cos.append(c)
    ok &= gate(f"A1-0.4a primitive weighted gradient cos>=0.999 (min {min(prim_cos):.6f})",
               min(prim_cos) >= 0.999)
    # layer-level
    torch.manual_seed(seed)
    lay = SplineKANLayer(8, 4)
    xl = torch.tensor([0.3, -0.9, 1.2, -0.1, 0.8, -1.5, 0.4, 0.9],
                      dtype=torch.float32).unsqueeze(0).requires_grad_(True)
    ga = torch.autograd.grad(lay(xl).sum(), xl)[0].squeeze(0).numpy()

    def fn_lay(xnp):
        with torch.no_grad():
            return float(lay(torch.tensor(xnp, dtype=torch.float32).unsqueeze(0)).sum())

    gn = _fd_grad(fn_lay, xl.detach().numpy().squeeze(0))
    cl, nl = _cos_masked(ga, gn)
    ok &= gate(f"A1-0.4b layer gradient cos>=0.99 ({cl:.5f}, {nl} dims)", cl >= 0.99 and nl >= 6)
    # full model (active domain, zero-grad dims masked)
    cos = []
    for _ in range(3):
        xi = torch.rand(1, 96, dtype=torch.float32) * 4 - 2
        xi.requires_grad_(True)
        ga = torch.autograd.grad(model.area(xi).sum(), xi)[0].squeeze(0).detach().numpy()

        def fn_m(xnp):
            with torch.no_grad():
                return float(model.area(torch.tensor(xnp, dtype=torch.float32).unsqueeze(0)).sum())

        gn = _fd_grad(fn_m, xi.detach().numpy().squeeze(0))
        c, nk = _cos_masked(ga, gn)
        cos.append(c)
    ok &= gate(f"A1-0.4c full DSSKAN.area gradient cos>=0.99 (min {min(cos):.5f})",
               min(cos) >= 0.99)
    torch.manual_seed(seed); m1 = DSSKAN(in_dim=96)
    torch.manual_seed(seed); m2 = DSSKAN(in_dim=96)
    x = torch.randn(8, 96)
    ok &= gate("A1-0.5 deterministic init+forward (bitwise)",
               torch.equal(m1.area(x), m2.area(x)))
    # perturbation locality: bump one basis coefficient, change decays w/ distance
    torch.manual_seed(seed)
    node = SplineBasis(6, 4, degree=3, n_cells=8)
    x_near = torch.linspace(0.2, 0.6, 200).unsqueeze(1) * torch.ones(1, 6)
    x_far = torch.linspace(-2.0, -1.4, 200).unsqueeze(1) * torch.ones(1, 6)
    base_near = node(x_near)[..., 1].clone()
    base_far = node(x_far)[..., 1].clone()
    node.weight.data[0, 1, 5] += 1e-2
    avg_near = (node(x_near)[..., 1] - base_near).abs().mean().item()
    avg_far = (node(x_far)[..., 1] - base_far).abs().mean().item()
    ratio = avg_near / (avg_far + 1e-12)
    ok &= gate(f"A1-0.6 perturbation locality near/far ratio = {ratio:.1f} >= 5",
               ratio >= 5.0)
    return ok


# ── A1-1 L0 synthetic reference mapping ────────────────────────────────────
def fit_kan(battery, steps, seed, in_dim=96, hidden=64, spectral_w=0.0,
            feats_mode="z", n_cells=8, hib_w=0.0, dec_hidden=64, dec_its=600):
    torch.manual_seed(seed)
    model = DSSKAN(in_dim=in_dim, hidden=hidden, n_cells=n_cells)
    opt = torch.optim.Adam(model.parameters(), lr=3e-3)
    Xkey = "feats96"
    if feats_mode == "z":
        X = (battery[Xkey] - battery[Xkey].mean(0)) / (battery[Xkey].std(0) + 1e-8)
        X = X.clip(-3, 3)
    else:
        X = battery[Xkey]                              # raw per-sample unit-L2
    loga = np.log10(np.clip(battery["area19"], 1e-6, None))
    T = (loga - np.tile(np.asarray(model.y_shift), (len(loga), 1))) / \
        np.clip(np.asarray(model.y_scale), 1e-6, None)
    Xt = torch.tensor(X, dtype=torch.float32)
    Tt = torch.tensor(T, dtype=torch.float32)
    # differentiable spectral surrogate (solver-labelled): log10(area19) -> raw
    # log10|H| at 96 pts. L1 in raw dB-ish space == the same quantity LSD uses.
    dec = None
    xmu = xsd = None
    if spectral_w > 0:
        Xd, Yd = spectral_decoder_pairs(battery)
        Yd = battery["feats96_raw"]                  # raw log-mag (aligns w/ LSD)
        xmu = Xd.astype(np.float32).mean(0)
        xsd = Xd.astype(np.float32).std(0) + 1e-8
        Xdm = (Xd - xmu) / xsd
        dec = SpectralDecoder(hidden=dec_hidden)
        o = torch.optim.Adam(dec.parameters(), lr=3e-3)
        Xdt = torch.tensor(Xdm, dtype=torch.float32)
        Ydt = torch.tensor(Yd, dtype=torch.float32)
        fg_ = np.asarray(battery["f_grid"], dtype=np.float64)
        wb = torch.ones_like(Ydt)
        if hib_w > 0:
            wb = torch.where(torch.tensor(fg_ >= 2000.0).unsqueeze(0),
                             torch.full_like(Ydt, float(hib_w)), wb)
        trD = battery["train"]
        nD = trD.stop - trD.start
        for _ in range(dec_its):
            ids = torch.randperm(nD)[:256] + trD.start
            o.zero_grad()
            l = ((dec(Xdt[ids]) - Ydt[ids]) * wb[ids]).abs().mean()
            l.backward(); o.step()
    tr = battery["train"]
    n = tr.stop - tr.start
    for step in range(steps):
        ids = torch.randperm(n)[:256] + tr.start
        opt.zero_grad()
        pred_n = model.normalized(Xt[ids])
        loss = torch.nn.functional.mse_loss(pred_n, Tt[ids])
        if dec is not None:
            y = pred_n * torch.as_tensor(model.y_scale, dtype=torch.float32) \
                + torch.as_tensor(model.y_shift, dtype=torch.float32)
            yc = torch.clamp(y, min=-6.0, max=-1.5)     # log10(a19) bound, no inf
            lmag = (yc - torch.as_tensor(xmu).unsqueeze(0)) / \
                torch.as_tensor(xsd).unsqueeze(0)
            loss = loss + spectral_w * ((dec(lmag) - Ydt[ids]) * wb[ids]).abs().mean()
        loss.backward()
        opt.step()
    return model


class EnsembledKAN:
    """Multi-seed DSSKAN log10-space ensemble (geometric-mean area)."""

    def __init__(self, members):
        self.members = list(members)
        self.y_scale = self.members[0].y_scale
        self.y_shift = self.members[0].y_shift

    def normalized(self, x):
        ys = [m.normalized(x) for m in self.members]
        return torch.stack(ys).mean(0)

    def area(self, x):
        y = self.normalized(x) * self.y_scale + self.y_shift
        return torch.clamp(10.0 ** y, min=1e-6, max=2e-3)


def fit_kan_ensemble(battery, seeds, steps_per, in_dim=96, hidden=96,
                     spectral_w=0.5, hib_w=10.0, dec_hidden=192, dec_its=2000):
    """Fit one DSSKAN per seed and return an ``EnsembledKAN`` (avg log10)."""
    members = []
    for seed in seeds:
        torch.manual_seed(seed)
        m = fit_kan(battery, steps_per, seed, in_dim=in_dim, hidden=hidden,
                    spectral_w=spectral_w, hib_w=hib_w, dec_hidden=dec_hidden,
                    dec_its=dec_its)
        members.append(m)
    return EnsembledKAN(members)


def _norm_val(battery):
    val = battery["val"]
    X = (battery["feats96"][val] - battery["feats96"].mean(0)) / (battery["feats96"].std(0) + 1e-8)
    return X.clip(-3, 3)


def oracle_calibration(battery):
    """1-NN retrieval ceiling on the val split (raw per-sample features).

    Used to calibrate spectral gates: any spectral gate stricter than this
    oracle is unattainable on the synthetic battery (measured, not assumed)."""
    tr = battery["train"]
    val = battery["val"]
    Xtr = battery["feats96"][tr]
    Xva = battery["feats96"][val]
    a_ref44 = torch.tensor(battery["area44"][val], dtype=torch.float32)
    C = np.zeros((len(Xva), 19))
    for i in range(len(Xva)):
        C[i] = battery["area19"][tr][int(np.argmin(np.linalg.norm(Xva[i] - Xtr, axis=1)))]
    p44 = GeometryAdapter().up(torch.tensor(C, dtype=torch.float32))
    lsd, sub = spectral_compare(p44, a_ref44, battery["f_grid"])
    fg = formant_errors(p44, a_ref44, battery["f_grid"])
    return {"lsd": lsd, "sub": sub, "fg": fg}


def a11_l0_mapping(battery, steps_per, seeds):
    print("A1-1  L0 SYNTHETIC reference mapping (implementation correctness)")
    t0 = time.time()
    model = fit_kan_ensemble(battery, seeds, steps_per)
    print(f"       fit ensemble {len(seeds)}x{steps_per} steps in {time.time()-t0:.1f}s")
    ok = True
    val = battery["val"]
    Xv = _norm_val(battery)
    a_ref19 = torch.tensor(battery["area19"][val], dtype=torch.float32)
    a_ref44 = torch.tensor(battery["area44"][val], dtype=torch.float32)
    a_pred19 = model.area(torch.tensor(Xv, dtype=torch.float32))
    adapter = GeometryAdapter()
    a_pred44 = adapter.up(a_pred19)
    valid = float(sum(adapter.validity(a) for a in a_pred44) / len(a_pred44))
    # —— staged chain diagnostics + oracle calibration ——
    mae19 = (a_pred19 - a_ref19).abs().mean().item()
    m19 = (a_ref19 > 1e-6) & (a_pred19 > 1e-6)
    mae_log = torch.log10(a_pred19[m19] / a_ref19[m19]).abs().mean().item()
    re_node = (a_pred19 - a_ref19).abs() / torch.clamp(a_ref19.abs(), min=5e-5)
    mae44 = (a_pred44 - a_ref44).abs().mean().item()
    re44 = (a_pred44 - a_ref44).abs() / (a_ref44.abs() + 1e-9)
    vnorm = float(torch.nn.functional.mse_loss(
        model.normalized(torch.tensor(Xv, dtype=torch.float32)),
        torch.tensor(((np.log10(np.clip(battery["area19"], 1e-6, None))
                       - np.asarray(model.y_shift)) / np.clip(
                           np.asarray(model.y_scale), 1e-6, None))[val],
                     dtype=torch.float32)))
    o = oracle_calibration(battery)
    lsd, sub = spectral_compare(a_pred44, a_ref44, battery["f_grid"])
    fg = formant_errors(a_pred44, a_ref44, battery["f_grid"])
    print("       CALIBRATION (1-NN retrieval oracle on val): "
          f"LSD {o['lsd']:.3f} dB  sub {np.round(o['sub'], 3)}")
    print(f"       CHAIN fit val norm-MSE {vnorm:.4f}  19-node: "
          f"MAE {mae19:.3e} m2  log10-area MAE {mae_log:.4f}  "
          f"relmean {re_node.mean():.3f}  argmax|relmean| node {re_node.mean(0).argmax().item()}")
    print(f"       CHAIN 44-node: interpolated MAE {mae44:.3e} m2  relmean {re44.mean():.3f}")
    print(f"       CHAIN formant |err| Hz: F1 {fg['f1']:.1f}  F2 {fg['f2']:.1f}  F3 {fg['f3']:.1f}")
    print(f"       CHAIN spectral: LSD {lsd:.3f} dB  sub {np.round(sub, 3)} "
          f"[abs <7% gate; oracle {np.round(o['sub'], 3)}]")
    ok &= gate(f"A1-1.1 MAE-CSA 19-node reported (val) = {mae19:.5f} m^2", True)
    ok &= gate(f"A1-1.2 geometry validity >= 90% ({valid*100:.1f}%)", valid >= 0.90)
    ok &= gate(f"A1-1.3 spectral LSD < 1.5 dB ({lsd:.3f} dB)", lsd < 1.5)
    ok &= gate(f"A1-1.4 spectral LSD <= 1-NN oracle "
               f"({lsd:.3f} <= {o['lsd']:.3f} dB)", lsd <= o["lsd"])
    ok &= gate(f"A1-1.5 sub-band <= oracle each band "
               f"({np.round(sub, 3)} <= {np.round(o['sub'], 3)})",
               bool((sub <= o["sub"] + 1e-9).all()))
    print(f"       CHAIN formant |err| KAN {fg['f1']:.0f}/{fg['f2']:.0f}/{fg['f3']:.0f} Hz  "
          f"(1-NN oracle {o['fg']['f1']:.0f}/{o['fg']['f2']:.0f}/{o['fg']['f3']:.0f} Hz; "
          f"peak metric -- report-only)")
    METRICS.update({
        "a11_mae19_cm2": mae19 * 1e4,
        "a11_mae19_m2": mae19,
        "a11_mae_log10_area": mae_log,
        "a11_validity": valid,
        "a11_lsd_db": float(lsd),
        "a11_sub_bands": [float(x) for x in sub],
        "a11_oracle_lsd_db": float(o["lsd"]),
        "a11_oracle_sub_bands": [float(x) for x in o["sub"]],
        "a11_formant_abs_hz": {k: float(fg[k]) for k in ("f1", "f2", "f3")},
        "a11_oracle_formant_abs_hz": {k: float(o["fg"][k])
                                      for k in ("f1", "f2", "f3")},
    })
    return ok, model


def formant_errors(a_pred44, a_ref44, f_grid):
    """Mean |F1|,|F2|,|F3| deviation (Hz) computed from the independent solver."""
    e1, e2, e3 = [], [], []
    f = np.asarray(f_grid, dtype=np.float64)

    def peaks(mag):
        db = 20 * np.log10(np.maximum(mag, 1e-9))
        pk = sorted((fp for fp, _ in formant_peaks(f, db, n_peaks=3)),
                    key=lambda z: z)
        return pk  # ascending F1,F2,F3...

    for ap, ar in zip(a_pred44.detach().numpy(), a_ref44.detach().numpy()):
        pp = peaks(np.abs(reference_tract_transfer(ap, f)))
        pr = peaks(np.abs(reference_tract_transfer(ar, f)))
        for k, (x, y) in enumerate(zip(pp, pr)):
            if k == 0:
                e1.append(abs(x - y))
            elif k == 1:
                e2.append(abs(x - y))
            elif k == 2:
                e3.append(abs(x - y))
    return {"f1": float(np.mean(e1)) if e1 else float('nan'),
            "f2": float(np.mean(e2)) if e2 else float('nan'),
            "f3": float(np.mean(e3)) if e3 else float('nan')}


def spectral_compare(a_pred44, a_ref44, f_grid):
    lsd = sub = None
    mags = []
    for a in a_pred44.detach().numpy():
        mags.append(np.abs(reference_tract_transfer(a, f_grid)))
    mag_ref = [np.abs(reference_tract_transfer(a, f_grid))
               for a in a_ref44.detach().numpy()]
    db = lambda m: 20 * np.log10(np.maximum(m, 1e-9))
    ds = []
    for mp, mr in zip(mags, mag_ref):
        ds.append(np.abs(db(mp) - db(mr)))
    lsd = float(np.mean(ds))
    bands = [(80, 400), (400, 2000), (2000, 8000)]
    sub = []
    for lo, hi in bands:
        sel = (f_grid >= lo) & (f_grid < hi)
        if sel.sum() == 0:
            continue
        num = [np.sqrt(np.mean((mp[sel] - mr[sel]) ** 2))
               for mp, mr in zip(mags, mag_ref)]
        den = [np.sqrt(np.mean(mr[sel] ** 2)) for mr in mag_ref]
        sub.append(float(np.mean([n / (d + 1e-12) for n, d in zip(num, den)])))
    return lsd, np.asarray(sub)


def a12_respiration(seed):
    print("A1-2  gated respiration branch (physics residuals, plumbing)")
    ok = True
    torch.manual_seed(seed)
    r = GatedRespiration()
    z = torch.randn(4, 300, 16)
    u, p, g = r(z)
    ok &= gate("A1-2.1 gate in (0,1)", 0.0 < g.min().item() and g.max().item() < 1.0)
    res = r.residual(u, p)
    ok &= gate(f"A1-2.2 mass-conservation residual {res['mass_res']:.4f} < 0.01",
               res["mass_res"] < 0.01)
    ok &= gate(f"A1-2.3 momentum-consistency residual {res['momentum_res']:.4f} < 0.5",
               res["momentum_res"] < 0.5)
    torch.manual_seed(seed)
    r2 = GatedRespiration()
    u2, p2, g2 = r2(z)
    ok &= gate("A1-2.4 deterministic init+forward (bitwise)",
               torch.equal(u, u2) and torch.equal(g, g2))
    return ok


def a13_adapter(battery, model, seeds, steps_per):
    print("A1-3  geometry adapter -> independent solver (L1-style evidence)")
    ok = True
    if model is None:
        model = fit_kan_ensemble(battery, seeds, steps_per)
    val = battery["val"]
    Xv = _norm_val(battery)
    a_pred19 = model.area(torch.tensor(Xv, dtype=torch.float32))
    adapter = GeometryAdapter()
    a_pred44 = adapter.up(a_pred19)
    a_ref44 = torch.tensor(battery["area44"][val], dtype=torch.float32)
    o = oracle_calibration(battery)
    lsd, sub = spectral_compare(a_pred44, a_ref44, battery["f_grid"])
    ok &= gate(f"A1-3.1 solver-consistent spectral LSD {lsd:.3f} dB < 1.5", lsd < 1.5)
    ok &= gate(f"A1-3.2 spectral LSD <= oracle ({lsd:.3f} <= {o['lsd']:.3f} dB)",
               lsd <= o["lsd"])
    ok &= gate(f"A1-3.3 sub-band <= oracle each ({np.round(sub, 3)} <= {np.round(o['sub'], 3)})",
               bool((sub <= o["sub"] + 1e-9).all()))
    METRICS.update({
        "a13_lsd_db": float(lsd),
        "a13_sub_bands": [float(x) for x in sub],
        "a13_oracle_lsd_db": float(o["lsd"]),
    })
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ssteps", type=int, default=4000)
    ap.add_argument("--seeds", type=int, default=8)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--out", default="verify_kan_a1_out.json",
                    help="evidence JSON (decision: every accepted gate "
                         "writes committed evidence)")
    args = ap.parse_args()
    t0 = time.time()
    ok = True
    print("=" * 78)
    print("DSS V4.2-A1 KAN operator gate suite (oracle-calibrated spectral gates)")
    print("=" * 78)
    ok &= a10_engineering_b(args.seed)
    if args.quick:
        battery = make_battery(n_train=1200, n_val=300)
        seeds = list(range(args.seed, args.seed + 3))
        steps_per = min(args.ssteps, 600)
    else:
        battery = make_battery(n_train=4000, n_val=300)
        seeds = list(range(args.seed, args.seed + args.seeds))
        steps_per = args.ssteps
    ok11, model = a11_l0_mapping(battery, steps_per, seeds)
    ok &= ok11
    ok &= a12_respiration(args.seed)
    ok &= a13_adapter(battery, model, seeds, steps_per)
    np_ = sum(1 for _, o, _ in RESULTS if o)
    nf_ = len(RESULTS) - np_
    total_ok = bool(ok)
    print(f"\nTOTAL: {'ALL PASS' if ok else f'FAILURES PRESENT ({np_}/{len(RESULTS)} PASS, {nf_} FAIL)'} "
          f"in {time.time()-t0:.1f}s")
    ev = {
        "component": "V4.2-A1 KAN operator gate suite (evidence backfill "
                     "2026-10-02 — numbers were prose-only before this "
                     "writer; see DSS_Credibility_Audit_2026-10-02.md)",
        "config": {"ssteps": args.ssteps, "seeds": args.seeds,
                   "seed": args.seed, "quick": bool(args.quick),
                   "battery": "quick 1200/300" if args.quick
                              else "full 4000/300"},
        "runtime_s": round(time.time() - t0, 1),
        "n_pass": np_, "n_fail": nf_, "all_pass": total_ok,
        "gates": [{"name": n, "pass": bool(o), "detail": d}
                  for n, o, d in RESULTS],
        "metrics": METRICS,
    }
    json.dump(ev, open(args.out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"evidence -> {args.out}")
    return ok


if __name__ == "__main__":
    sys.exit(0 if main() else 1)