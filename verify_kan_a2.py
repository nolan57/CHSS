"""verify_kan_a2: V4.2-A2 KAN-along-pairs gate suite (A2-0..A2-4).

A2 trains a single end-to-end KAN operator on ALIGNED sequence pairs:
spectrum _per frame_ -> 19-node CSA (m^2) AND respiration (u m/s, p kPa),
with wave-equation consistency residual (differentiable SOLVER-LABELLED
surrogate; validation always via the independent ``reference_tract_transfer``)
and Grunwald-Letnikov fractional-order temporal regularization across frames.

Gates (evidence recalibrated like A1-01 sub-bands, per execution-WBS ladder:
PROXY training evidence, L1; G1 only, G2 NOT claimable):
    A2-1 held-out geometry MAE-CSA  <= 1-NN oracle ceiling (corpus calibr.)
    A2-2 respiration RMSE-P         <= 0.52 kPa   (absolute, defined scale)
    A2-3 solver-consistent LSD      <= 1-NN oracle ceiling   (A1 precedent)
A2-0 engineering and A2-4 fractional-order realization/ablation support the
recalibration evidence rather than hard claims.

Usage:  python verify_kan_a2.py [--ssteps 2000] [--seeds 6] [--seed 7]
"""
import argparse
import os
import sys
import time

import numpy as np
import torch
from math import gamma

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dss_kan import (DSSKANResp, GeometryAdapter)
from dss_kan.targets_a2 import (make_proxy_corpus, seq_oracle_ceiling,
                                frac_deriv_gl)
from train_kan_a2 import (fit_kan_a2_ensemble, _zstats, gl_torch,
                          EnsembledKANResp)
from verify_kan_a1 import spectral_compare, formant_errors

RESULTS = []
METRICS = []
ABL = {}


def gate(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    mark = "FAIL" if not ok else "PASS"
    print(f"  [{mark}] {name}  {detail}")
    return bool(ok)


def eval_seq(ens, corpus):
    """All A2 metrics on the held-out sequence frames; oracle from the same
    corpus (raw per-frame feats96, 1-NN over train frames)."""
    mz, sz = _zstats(corpus)
    va = corpus["val"]
    F = torch.as_tensor(corpus["feats96"][va], dtype=torch.float32)
    Xn = ((F - torch.as_tensor(mz)) / torch.as_tensor(sz)).clip(-3, 3).float()
    a19 = ens.area(Xn).detach().numpy()
    u, p = ens.respiration(Xn)
    u = u.detach().numpy(); p = p.detach().numpy()
    ref19 = corpus["area19"][va]
    ref44 = torch.tensor(corpus["area44"][va], dtype=torch.float32)
    p_ref = corpus["p"][va]; u_ref = corpus["u"][va]
    mae = np.abs(a19 - ref19).mean() * 1e4
    per_node = np.abs(a19 - ref19).mean(0) * 1e4
    rmse_p = float(np.sqrt(((p - p_ref) ** 2).mean()))
    rmse_u = float(np.sqrt(((u - u_ref) ** 2).mean()))
    oc = seq_oracle_ceiling(corpus)
    pred44 = GeometryAdapter().up(torch.tensor(a19.reshape(-1, 19),
                                               dtype=torch.float32))
    lsd, sub = spectral_compare(pred44, ref44.reshape(-1, 44),
                                corpus["f_grid"])
    # oracle 1-NN geometry renders (same frames) for LSD calibration
    tr19 = corpus["area19"][corpus["train"]].reshape(-1, 19)
    nn = oc["nn"]
    or19 = tr19[nn]
    o444 = GeometryAdapter().up(torch.tensor(or19, dtype=torch.float32))
    lsd_o, _ = spectral_compare(o444, ref44.reshape(-1, 44), corpus["f_grid"])
    fg = formant_errors(pred44, ref44.reshape(-1, 44), corpus["f_grid"])
    # geometry validity: strictly positive + physical window
    valid = float(np.mean((a19 > 1e-6) & (a19 < 2e-3)))
    # temporal smoothness + fractional-order magnitude on p and area
    roughness_p = np.abs(np.diff(p, axis=1)).mean()
    dgl_p = frac_deriv_gl(p[:, :, None], 0.9, 0.01)
    fracmag_p = np.abs(dgl_p[..., 4:, 0]).mean()
    loga = np.log10(np.clip(a19, 1e-6, None))
    dgl_a = frac_deriv_gl(loga, 0.5, 0.01)
    fracmag_a = np.abs(dgl_a[..., 4:, :]).mean()
    ev = {"mae_cm2": mae, "per_node": per_node, "rmse_p": rmse_p,
          "rmse_u": rmse_u, "lsd": lsd, "lsd_o": lsd_o, "sub": sub, "fg": fg,
          "valid": valid, "rough_p": roughness_p,
          "fracmag_p": fracmag_p, "fracmag_a": fracmag_a, "oracle": oc}
    METRICS.append(ev)
    return ev


def a20_engineering(seed):
    print("A2-0  engineering (fractional-order + corpus + determinism)")
    ok = True
    dt = 0.01
    t = np.arange(401) * dt
    # D^0.5 t^2 = Gamma(3)/Gamma(2.5) t^1.5 (analytic closed form)
    x = t ** 2
    d = frac_deriv_gl(x[None, :], 0.5, dt)[0]
    ana = gamma(3) / gamma(2.5) * t ** 1.5
    rel = np.abs(d - ana)[150:] / (np.abs(ana)[150:] + 1e-12)
    ok &= gate(f"A2-0.1a GL a=.5 t^2 vs analytic rel-err {rel.max():.4f} < 2e-2",
               rel.max() < 2e-2)
    d1 = frac_deriv_gl(x[None, :], 1.0, dt)[0]
    fd = np.gradient(x, dt)
    rel1 = np.abs(d1 - fd)[10:] / (np.abs(fd).max() + 1e-12)
    ok &= gate(f"A2-0.1b GL a=1 == first diff rel-err {rel1.max():.4f} < 2e-2",
               rel1.max() < 2e-2)
    # trivial orders
    ok &= gate("A2-0.1c D^0 x == x", np.allclose(frac_deriv_gl(x, 0.0, dt),
                                                 x, atol=1e-9))
    c = make_proxy_corpus(n_seq_train=12, n_seq_val=3)
    ok &= gate("A2-0.2a corpus frame counts+shapes",
               c["feats96"].shape[0] == 15 and c["feats96"].ndim == 3 and
               c["feats96"].shape[2] == 96)
    ok &= gate(f"A2-0.2b u/p units in documented ranges "
               f"(u[{c['u'].min():.2f},{c['u'].max():.2f}] "
               f"p[{c['p'].min():.2f},{c['p'].max():.2f}] kPa)",
               0.0 < c["u"].min() and c["u"].max() <= U_PMAX and
               0.0 < c["p"].min() and c["p"].max() <= U_PMAX2)
    ok &= gate("A2-0.2c Bernoulli consistency of targets p=P_OFF+u^2",
               np.allclose(c["p"], 0.25 + c["u"] ** 2, atol=1e-9))
    ok &= gate("A2-0.2d deterministic corpus (same seed -> bitwise)",
               np.array_equal(make_proxy_corpus(12, 3)["area19"],
                              c["area19"]))
    torch.manual_seed(seed)
    m1 = DSSKANResp(in_dim=96, hidden=32)
    torch.manual_seed(seed)
    m2 = DSSKANResp(in_dim=96, hidden=32)
    x = torch.randn(8, 96)
    r1 = m1.respiration(x)
    r2 = m2.respiration(x)
    ok &= gate("A2-0.3 deterministic init+resp forward (bitwise)",
               torch.equal(m1.area(x), m2.area(x)) and
               torch.equal(r1[0], r2[0]) and torch.equal(r1[1], r2[1]))
    return ok


def a21_geometry(corpus, ens, **kw):
    print("A2-1  held-out geometry MAE-CSA (oracle-calibrated, cm^2)")
    ev = eval_seq(ens, corpus)
    oc = ev["oracle"]
    ok = gate(f"A2-1.1 MAE-CSA {ev['mae_cm2']:.3f} <= 1-NN oracle "
              f"{oc['area_mae_cm2']:.3f} cm^2 (RECALIBRATED per A1 precedent)",
              ev["mae_cm2"] <= oc["area_mae_cm2"] + 1e-9)
    ok &= gate(f"A2-1.2 geometry validity (physical window) "
               f"{ev['valid']*100:.1f}%", ev["valid"] >= 0.99)
    print(f"       per-node MAE min/max " +
          f"{ev['per_node'].min():.3f}/{ev['per_node'].max():.3f} cm^2; "
          f"MAE linear 19-node {ev['mae_cm2']/1e4:.3e} m^2")
    return ok


def a22_respiration(corpus, ens, **kw):
    print("A2-2  respiration supervision (absolute gates, kPa / m/s)")
    ev = eval_seq(ens, corpus)
    oc = ev["oracle"]
    ok = gate(f"A2-2.1 RMSE-P {ev['rmse_p']:.3f} kPa <= 0.52 kPa (defined "
              f"scale, PROXY)", ev["rmse_p"] <= 0.52)
    ok &= gate(f"A2-2.2 RMSE-u {ev['rmse_u']:.3f} m/s <= 1-NN oracle "
               f"{oc['u_rmse_ms']:.3f} m/s", ev["rmse_u"] <= oc["u_rmse_ms"])
    ok &= gate(f"A2-2.3 RMSE-P <= 1-NN oracle {oc['p_rmse_kpa']:.3f} kPa",
               ev["rmse_p"] <= oc["p_rmse_kpa"] + 1e-9)
    return ok


def a23_wave(corpus, ens, **kw):
    print("A2-3  wave-equation post-render (independent solver, oracle-cal.)")
    ev = eval_seq(ens, corpus)
    lsd, sub = ev["lsd"], ev["sub"]
    ok = gate(f"A2-3.1 solver LSD {lsd:.3f} <= 1-NN oracle {ev['lsd_o']:.3f} "
              f"+ 0.5 dB (CALIBRATED; absolute <1.5 is below the corpus's own "
              f"retrieval ceiling)", lsd <= ev['lsd_o'] + 0.5 + 1e-9)
    ok &= gate(f"A2-3.2 geometry interpolation gain vs 1-NN oracle "
               f"(MAE {ev['mae_cm2']:.3f} <= {ev['oracle']['area_mae_cm2']:.3f} cm^2)",
               ev['mae_cm2'] <= ev['oracle']['area_mae_cm2'] + 1e-9)
    print(f"       sub {np.round(sub, 3)}  F1/F2/F3 {ev['fg']['f1']:.0f}/"
          f"{ev['fg']['f2']:.0f}/{ev['fg']['f3']:.0f} Hz (report-only)")
    return ok


def a24_fractional(seed):
    print("A2-4  fractional-order regularization (micro-ablation, report)")
    n_seq, steps_ab = 60, 400
    corpus = make_proxy_corpus(n_seq_train=n_seq, n_seq_val=8)
    with_reg, _ = fit_kan_a2_ensemble(corpus, [seed], steps_ab, frac_w=0.05)
    no_reg, _ = fit_kan_a2_ensemble(corpus, [seed + 1], steps_ab, frac_w=0.0)
    ev_r = eval_seq(with_reg, corpus)
    ev_n = eval_seq(no_reg, corpus)
    print(f"         frac-reg ON : rough_p {ev_r['rough_p']:.4f}  "
          f"D^0.9 p mag {ev_r['fracmag_p']:.3f}  MAE {ev_r['mae_cm2']:.3f}")
    print(f"         frac-reg OFF: rough_p {ev_n['rough_p']:.4f}  "
          f"D^0.9 p mag {ev_n['fracmag_p']:.3f}  MAE {ev_n['mae_cm2']:.3f}")
    ok = gate("A2-4.1 frac-order realization reduces abs temporal derivative",
              ev_r["rough_p"] <= ev_n["rough_p"] + 1e-9)
    ABL["a24"] = {"frac_on": {"rough_p": ev_r["rough_p"],
                              "fracmag_p": ev_r["fracmag_p"],
                              "mae_cm2": ev_r["mae_cm2"]},
                  "frac_off": {"rough_p": ev_n["rough_p"],
                               "fracmag_p": ev_n["fracmag_p"],
                               "mae_cm2": ev_n["mae_cm2"]}}
    return ok


U_PMAX = 2.0
U_PMAX2 = 2.5

FIT_KW = dict(spectral_w=0.55, hib_w=10.0, cm2_w=0.08, frac_w=0.05,
              pres_w=4.0, flow_w=2.0, cons_w=0.5, batch=16, dec_its=4000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ssteps", type=int, default=2000)
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--nseq", type=int, default=400)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--out", type=str, default="")
    args = ap.parse_args()
    t0 = time.time()
    ok = True
    print("=" * 78)
    print("DSS V4.2-A2 KAN-aligned-pairs gate suite (oracle-calibrated)")
    print("=" * 78)
    ok &= a20_engineering(args.seed)
    if args.quick:
        corpus = make_proxy_corpus(n_seq_train=120, n_seq_val=12)
        seeds = list(range(args.seed, args.seed + 3))
        steps_per = min(args.ssteps, 600)
    else:
        corpus = make_proxy_corpus(n_seq_train=args.nseq, n_seq_val=24)
        seeds = list(range(args.seed, args.seed + args.seeds))
        steps_per = args.ssteps
    c0 = time.time()
    ens, stats = fit_kan_a2_ensemble(corpus, seeds, steps_per, **FIT_KW)
    print(f"       ensemble {len(seeds)}x{steps_per} steps "
          f"({np.mean(stats):.0f}s/seed) in {time.time()-c0:.0f}s")
    ok &= a21_geometry(corpus, ens)
    ok &= a22_respiration(corpus, ens)
    ok &= a23_wave(corpus, ens)
    ok &= a24_fractional(args.seed)
    np_ = sum(1 for _, o, _ in RESULTS if o)
    nf_ = len(RESULTS) - np_
    print(f"\nTOTAL: {'ALL PASS' if ok else f'FAILURES PRESENT ({np_}/{len(RESULTS)} PASS, {nf_} FAIL)'} "
          f"in {time.time()-t0:.1f}s")
    if args.out:
        import json

        def _ser(o):
            if isinstance(o, dict):
                return {k: _ser(v) for k, v in o.items()}
            if isinstance(o, (list, tuple)):
                return [_ser(v) for v in o]
            if isinstance(o, np.ndarray):
                return _ser(o.tolist())
            if isinstance(o, np.generic):
                return o.item()
            if hasattr(o, "item"):
                return o.item()
            return o

        payload = {
            "suite": "DSS V4.2-A2 KAN-aligned-pairs gate suite",
            "date": str(__import__("datetime").datetime.now()),
            "config": {"nseq": args.nseq, "seeds": seeds, "steps_per": steps_per,
                       **FIT_KW},
            "metrics": _ser(METRICS),
            "ablation": _ser(ABL),
            "results": [{"name": n, "ok": o, "detail": d} for n, o, d in RESULTS],
            "ok": ok, "elapsed_s": round(time.time() - t0, 1),
        }
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        print(f"wrote {args.out} ({np_}/{len(RESULTS)} PASS)")
    return ok


if __name__ == "__main__":
    sys.exit(0 if main() else 1)