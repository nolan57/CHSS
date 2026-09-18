"""train_kan_a2: V4.2-A2 sequence training on aligned acoustic-phys pairs.

Loss terms (all per-frame unless noted, batch = (B, T, ...)):
    geo_mse   : MSE on normalized log10(area19)               [A1-style]
    cm2_l1    : direct L1 on cross-sectional area in cm^2     [gate objective]
    wave_res  : wave-equation consistency residual = L1 of the DIFFERENTIABLE
                surrogate (solver-labelled: log10(a19)->log10|H| at 96 pts)
                vs the input spectrum, high-band weighted      [mandated A2]
    frac_reg  : Grunwald-Letnikov fractional-order temporal penalty on the
                geometry latent AND the pressure channel        [mandated A2]
    resp      : supervised MSE on expiratory flow u (m/s) + subglottal
                pressure p (kPa) + Bernoulli momentum consistency

The surrogate used for ``wave_res`` is trained on the reference solver's own
pairs; all VALIDATION still uses ``reference_tract_transfer`` directly.

Usage:  python train_kan_a2.py [--steps 1200] [--seeds 6] [--seed 7]
"""
import argparse
import os
import sys
import time

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dss_kan import DSSKANResp
from dss_kan.targets_a2 import frac_deriv_gl, make_proxy_corpus
from verify_kan_a1 import SpectralDecoder


def gl_torch(x, alpha, dt):
    """Grunwald-Letnikov fractional derivative along the LAST axis (torch)."""
    T = x.shape[-1]
    kmax = T - 1
    c = torch.empty(kmax + 1, dtype=x.dtype)
    c[0] = 1.0
    for k in range(1, kmax + 1):
        c[k] = c[k - 1] * (k - 1 - alpha) / k
    pref = dt ** (-alpha)
    out = torch.empty_like(x)
    for k in range(T):
        coeff = c[:k + 1].flip(0)
        out[..., k] = pref * (x[..., :k + 1] * coeff).sum(-1)
    return out


def _zstats(corpus):
    tr = corpus["train"]
    F = corpus["feats96"][tr].reshape(-1, corpus["feats96"].shape[-1])
    m = F.mean(0)
    s = F.std(0) + 1e-8
    return m, s


def _encoder_pairs(corpus):
    tr = corpus["train"]
    Xf = corpus["area19"][tr].reshape(-1, 19)
    Yf = corpus["feats96_raw"][tr].reshape(-1, corpus["feats96_raw"].shape[-1])
    X = np.log10(np.clip(Xf, 1e-6, None))
    return X, Yf


def fit_kan_a2(corpus, steps, seed, hidden=96, spectral_w=0.35, hib_w=4.0,
               cm2_w=0.25, frac_w=0.05, frac_geo_w=None, frac_alpha=0.5,
               pres_w=0.5, flow_w=0.25,
               cons_w=0.10, dec_hidden=192, dec_its=1500, batch=16, lr=3e-3,
               refine_steps=0, refine_spectral_w=1.0, refine_hib_w=15.0):
    if frac_geo_w is None:
        frac_geo_w = frac_w
    torch.manual_seed(seed)
    model = DSSKANResp(in_dim=96, hidden=hidden, n_cells=8)
    opt = torch.optim.Adam(model.parameters(), lr=lr)

    mz, sz = _zstats(corpus)
    mz = torch.as_tensor(mz, dtype=torch.float32)
    sz = torch.as_tensor(sz, dtype=torch.float32)

    loga = np.log10(np.clip(corpus["area19"], 1e-6, None))
    cshift = np.asarray(model.y_shift, dtype=np.float64)
    cscale = np.clip(np.asarray(model.y_scale, dtype=np.float64), 1e-6, None)
    yn_target = (loga - np.tile(cshift, (*loga.shape[:-1], 1))) / \
        np.tile(cscale, (*loga.shape[:-1], 1))
    P = torch.as_tensor(corpus["p"], dtype=torch.float32)
    U = torch.as_tensor(corpus["u"], dtype=torch.float32)
    A_cm2 = torch.as_tensor(corpus["area19"] * 1e4, dtype=torch.float32)

    dec = None
    xmu = xsd = None
    if spectral_w > 0:
        Xd, Yd = _encoder_pairs(corpus)
        fg_ = np.asarray(corpus["f_grid"], dtype=np.float64)
        xmu = Xd.astype(np.float32).mean(0)
        xsd = Xd.astype(np.float32).std(0) + 1e-8
        dec = SpectralDecoder(hidden=dec_hidden)
        o = torch.optim.Adam(dec.parameters(), lr=3e-3)
        Xdt = torch.tensor((Xd - xmu) / xsd, dtype=torch.float32)
        Ydt = torch.tensor(Yd, dtype=torch.float32)
        wb = torch.ones_like(Ydt)
        if hib_w > 0:
            wb = torch.where(torch.tensor(fg_ >= 2000.0).unsqueeze(0),
                             torch.full_like(Ydt, float(hib_w)), wb)
        nD = Xdt.shape[0]
        for _ in range(dec_its):
            ids = torch.randperm(nD)[:256]
            o.zero_grad()
            l = ((dec(Xdt[ids]) - Ydt[ids]) * wb[ids]).abs().mean()
            l.backward()
            o.step()
        xmu = torch.as_tensor(xmu)
        xsd = torch.as_tensor(xsd)

    tr = corpus["train"]
    ns = tr.stop - tr.start
    T = corpus["T"]
    Xn = torch.as_tensor(corpus["feats96"], dtype=torch.float32)
    dt = 0.01
    ysc = torch.as_tensor(model.y_scale, dtype=torch.float32)
    ysh = torch.as_tensor(model.y_shift, dtype=torch.float32)
    fgrid = torch.as_tensor(np.asarray(corpus["f_grid"], dtype=np.float64) >= 2000.0)

    t0 = time.time()
    for step in range(steps):
        ids = torch.randperm(ns)[:batch] + tr.start
        xb = ((Xn[ids] - mz.unsqueeze(0)) / sz.unsqueeze(0)).clip(-3, 3)
        yn_raw = model.normalized(xb)         # (B,T,19) normalized log10-area
        y_raw = yn_raw * ysc.unsqueeze(0) + ysh.unsqueeze(0)
        # clamp into the physical log10(area) window BEFORE any exp chain so
        # the wide-random-init tail (y up to O(100)) can never overflow 10**y.
        # Losses NEVER backprop through model.area() (its 10**y path is
        # non-gradable when y overflows).
        yc = torch.clamp(y_raw, min=-6.0, max=-0.9)
        yn = (yc - ysh.unsqueeze(0)) / ysc.unsqueeze(0)
        u, p = model.respiration(xb)          # separate head, NO 10**y path
        loss = torch.nn.functional.mse_loss(yn, torch.as_tensor(
            yn_target[ids], dtype=torch.float32))
        loss = loss + cm2_w * (10.0 ** yc * 1e4 - A_cm2[ids]).abs().mean()
        if dec is not None:
            lmag = (yc - xmu.unsqueeze(0).unsqueeze(0)) / \
                xsd.unsqueeze(0).unsqueeze(0)
            pred_s = dec(lmag)
            wband = torch.where(fgrid.unsqueeze(0).unsqueeze(0),
                                torch.ones_like(pred_s) * float(hib_w),
                                torch.ones_like(pred_s))
            loss = loss + spectral_w * ((pred_s - torch.as_tensor(
                corpus["feats96_raw"][ids], dtype=torch.float32))
                * wband).abs().mean()
        if frac_w > 0:
            if frac_geo_w > 0:
                dg = gl_torch(yn, frac_alpha, dt)[..., 4:, :]
                loss = loss + frac_geo_w * dg.abs().mean()
            dp = gl_torch(p[:, :, None], 0.9, dt)[..., 4:, :]
            loss = loss + frac_w * 0.5 * dp.abs().mean()
        loss = loss + pres_w * torch.nn.functional.mse_loss(
            p, P[ids].float())
        loss = loss + flow_w * torch.nn.functional.mse_loss(u, U[ids].float())
        loss = loss + cons_w * (p - (0.25 + u ** 2)).abs().mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    # geometry-only spectral refinement (defaults: stronger wave-equation
    # residual, no resp/frac head) to tighten the independent-solver LSD
    for rstep in range(refine_steps):
        ids = torch.randperm(ns)[:batch] + tr.start
        xb = ((Xn[ids] - mz.unsqueeze(0)) / sz.unsqueeze(0)).clip(-3, 3)
        yn_raw = model.normalized(xb)
        y_raw = yn_raw * ysc.unsqueeze(0) + ysh.unsqueeze(0)
        yc = torch.clamp(y_raw, min=-6.0, max=-0.9)
        yn = (yc - ysh.unsqueeze(0)) / ysc.unsqueeze(0)
        loss = torch.nn.functional.mse_loss(
            yn, torch.as_tensor(yn_target[ids], dtype=torch.float32))
        if dec is not None:
            lmag = (yc - xmu.unsqueeze(0).unsqueeze(0)) / \
                xsd.unsqueeze(0).unsqueeze(0)
            pred_s = dec(lmag)
            wband = torch.where(fgrid.unsqueeze(0).unsqueeze(0),
                                torch.ones_like(pred_s) * float(refine_hib_w),
                                torch.ones_like(pred_s))
            loss = loss + refine_spectral_w * ((pred_s - torch.as_tensor(
                corpus["feats96_raw"][ids], dtype=torch.float32))
                * wband).abs().mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    return model, (time.time() - t0)


class EnsembledKANResp:
    """Multi-seed DSSKANResp ensemble: geometric-mean area, mean resp channels."""

    def __init__(self, members):
        self.members = list(members)
        self.y_scale = self.members[0].y_scale
        self.y_shift = self.members[0].y_shift

    def area(self, x):
        # KAN-INV-P1 adoption (2026-09-18, kan_p1_out.json): members are
        # averaged in A-SPACE (arithmetic mean) with the TRAIN clamp
        # [-6, -0.9] unified into eval. The previous log-space mean is a
        # geometric mean in A (Jensen pull ~9%, member sigma 0.266) and the
        # old eval clamp [-4, -1] flattened deep constrictions (3.6% of
        # entries). Production-val A/B: MAE19 1.235 -> 1.111 cm^2,
        # independent-FD LSD 2.580 -> 2.037 dB, validity 100%. The
        # variance-corrected log-mean (lncorr) and its clamp-unified
        # combination were tested and REJECTED (comb overshoots: +31.6%).
        ys = []
        for m in self.members:
            y = m.normalized(x) * self.y_scale + self.y_shift
            ys.append(torch.clamp(y, min=-6.0, max=-0.9))
        return torch.clamp((10.0 ** torch.stack(ys)).mean(0),
                           min=1e-6, max=2e-3)

    def respiration(self, x):
        us, ps = [], []
        for m in self.members:
            u, p = m.respiration(x)
            us.append(u)
            ps.append(p)
        return torch.stack(us).mean(0), torch.stack(ps).mean(0)


def fit_kan_a2_ensemble(corpus, seeds, steps_per, **kw):
    members = []
    stats = []
    for seed in seeds:
        m, secs = fit_kan_a2(corpus, steps_per, seed, **kw)
        members.append(m)
        stats.append(secs)
    return EnsembledKANResp(members), stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=1200)
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--nseq", type=int, default=400)
    ap.add_argument("--out", type=str, default="")
    args = ap.parse_args()
    corpus = make_proxy_corpus(n_seq_train=args.nseq, n_seq_val=24)
    seeds = list(range(args.seed, args.seed + args.seeds))
    t0 = time.time()
    ens, stats = fit_kan_a2_ensemble(corpus, seeds, args.steps)
    print(f"corpus: {args.nseq} train seqs x {corpus['T']} frames; "
          f"ensemble {len(seeds)} seeds x {args.steps} steps "
          f"({np.mean(stats):.0f}s/seed) in {time.time()-t0:.0f}s total")
    if args.out:
        torch.save({"ens": ens, "seeds": seeds, "steps": args.steps},
                   args.out)


if __name__ == "__main__":
    main()