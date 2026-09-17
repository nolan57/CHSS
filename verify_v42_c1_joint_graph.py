"""verify_v42_c1_joint_graph: V4.2-C1 joint compute-graph gate suite.

Validates the C1 integration graph built by ``joint_graph_v42.JointGraphV42``:

  * L1(frozen) -> L2 M5 -> L3 waveguide/DSP(frozen) -> L4 flow-M6 wiring;
  * the A12 residual composition ``y_final = y_dsp + alpha * v`` (identity);
  * gradient norms finite and non-None for EVERY trainable module;
  * frozen L1/L3 modules accumulate NO gradient;
  * the residual connection propagates dL/dy_dsp and backprops into M5;
  * residual-connection attribution: M5 Head A (the physical decoder) is
    reachable through the additive residual ONLY (detaching y_dsp severs it),
    while the M5 encoder remains reachable via the Zbio conditioning path;
  * determinism / no NaN-Inf.

Evidence class: structural integration gate on an UNTRAINED graph (random
init). It asserts gradient reachability and finiteness, NOT synthesis quality.

Usage:
  python -X utf8 verify_v42_c1_joint_graph.py --out verify_v42_c1_joint_graph_out.json
"""
import argparse
import json
import math
import os
import sys
import time

import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from joint_graph_v42 import JointGraphV42, N_SAMPLES                # noqa: E402
from m6_resnet import ALPHA_MAX                                     # noqa: E402

torch.set_num_threads(8)

RESULTS = []
METRICS = {}
INFO = {}

KEY_NONZERO = ["m5.encoders", "m5.head_a", "m6.vel_net", "m6.alpha"]


def gate(name, ok, detail=""):
    RESULTS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}", flush=True)
    return bool(ok)


def _grad_stats(groups):
    stats = {}
    all_none = True
    all_finite = True
    for name, ps in groups.items():
        norms = [None if p.grad is None else float(p.grad.norm()) for p in ps]
        nn = [v for v in norms if v is not None]
        finite = all(math.isfinite(v) for v in nn)
        stats[name] = {
            "n_params": len(ps),
            "n_grad": len(nn),
            "grad_norm_sum": round(sum(nn), 6),
            "grad_norm_max": round(max(nn), 6) if nn else 0.0,
            "n_nonzero": int(sum(v > 0.0 for v in nn)),
            "finite": bool(finite),
        }
        all_none = all_none and (len(nn) == 0)
        all_finite = all_finite and finite
    return stats, all_none, all_finite


def _backward(g, detach=False, retain=True):
    out = g(detach_dsp=detach, seed=0)
    if retain:
        out["y_dsp"].retain_grad()
        out["y_final"].retain_grad()
    loss = g.joint_loss(out)
    loss.backward()
    return out, float(loss.detach())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=str,
                    default="verify_v42_c1_joint_graph_out.json")
    args = ap.parse_args()

    t_start = time.time()
    print("DSS V4.2-C1 joint compute-graph gate suite", flush=True)
    ok = True

    # ── C1-0 wiring + residual identity ──────────────────────────────────────
    print("C1-0  joint graph wiring + A12 residual identity")
    t0 = time.time()
    g = JointGraphV42()
    g.eval()
    build_s = round(time.time() - t0, 1)
    ok &= gate("C1-0.1 graph builds", True, f"build={build_s}s")

    t0 = time.time()
    out = g(detach_dsp=False, seed=0)
    fwd_s = round(time.time() - t0, 2)
    fin = all(bool(torch.isfinite(out[k]).all())
              for k in ("y_dsp", "y_final", "z", "areas", "dy", "bio_aux",
                        "acoustic_pred"))
    ok &= gate("C1-0.2 all graph outputs finite", fin, f"fwd={fwd_s}s")

    alpha = out["alpha"]
    ok &= gate("C1-0.3 A12 alpha in [0, ALPHA_MAX]",
               0.0 <= float(alpha.detach()) <= ALPHA_MAX,
               f"alpha={float(alpha.detach()):.4f} max={ALPHA_MAX}")

    resid = out["y_dsp"] + alpha * out["dy"]
    exact = bool(torch.equal(resid, out["y_final"]))
    ok &= gate("C1-0.4 residual identity y_final == y_dsp + alpha*dy", exact,
               "max_absdiff=%.2e" % float(
                   (resid - out["y_final"]).abs().max().detach()))

    ok &= gate("C1-0.5 output shapes as contracted",
               tuple(out["y_dsp"].shape) == (1, 1, N_SAMPLES)
               and tuple(out["y_final"].shape) == (1, 1, N_SAMPLES)
               and tuple(out["z"].shape) == (1, 64, 32)
               and tuple(out["areas"].shape) == (1, 44),
               f"y_dsp={tuple(out['y_dsp'].shape)} z={tuple(out['z'].shape)} "
               f"areas={tuple(out['areas'].shape)}")

    # ── C1-1 per-module gradient finiteness ──────────────────────────────────
    print("C1-1  per-module gradient norms (finite + reachable)")
    g = JointGraphV42()
    g.eval()
    out, loss = _backward(g, detach=False)
    train = g.trainable_groups()
    stats, _, all_finite = _grad_stats(train)
    n_none = sum(1 for s in stats.values() if s["n_grad"] < s["n_params"])
    ok &= gate("C1-1.1 every trainable param receives a gradient",
               n_none == 0,
               f"groups={len(train)} params="
               f"{sum(s['n_params'] for s in stats.values())}")
    ok &= gate("C1-1.2 every trainable gradient is finite", all_finite,
               f"loss={loss:.6f}")
    for name in train:
        ok &= gate(f"C1-1.3 grad finite+nonzero: {name}",
                   stats[name]["n_nonzero"] > 0 and stats[name]["finite"],
                   f"sum={stats[name]['grad_norm_sum']} "
                   f"max={stats[name]['grad_norm_max']} "
                   f"nz={stats[name]['n_nonzero']}/{stats[name]['n_params']}")

    # ── C1-2 frozen modules accumulate no gradient ───────────────────────────
    print("C1-2  frozen L1/L3 modules stay gradient-free")
    frozen = g.frozen_groups()
    fstats, f_all_none, _ = _grad_stats(frozen)
    req = {n: any(p.requires_grad for p in ps) for n, ps in frozen.items()}
    ok &= gate("C1-2.1 frozen L3 params: requires_grad False", not any(req.values()),
               f"{ {n: v for n, v in req.items() if v} or 'all frozen'}")
    ok &= gate("C1-2.2 frozen L3 params: grad is None", f_all_none,
               f"{ {n: s['n_grad'] for n, s in fstats.items() if s['n_grad']} or 'no grads'}")
    ok &= gate("C1-2.3 L1 control buffer: no grad", 
               (not g.controls.requires_grad) and (g.controls.grad is None),
               f"requires_grad={g.controls.requires_grad} "
               f"grad={'None' if g.controls.grad is None else 'set'}")

    # ── C1-3 residual connection backprops to M5 ─────────────────────────────
    print("C1-3  residual connection propagates gradient into M5")
    dsp_grad = out["y_dsp"].grad
    ok &= gate("C1-3.1 dL/dy_dsp finite + nonzero",
               dsp_grad is not None and bool(torch.isfinite(dsp_grad).all())
               and float(dsp_grad.norm()) > 0.0,
               f"norm={None if dsp_grad is None else round(float(dsp_grad.norm()), 6)}")
    ha = stats["m5.head_a"]
    ok &= gate("C1-3.2 M5 Head A grad finite+nonzero via residual add",
               ha["finite"] and ha["n_nonzero"] > 0,
               f"sum={ha['grad_norm_sum']} nz={ha['n_nonzero']}/{ha['n_params']}")
    alpha_grad = g.m6.alpha_raw.grad
    ok &= gate("C1-3.3 alpha receives gradient through the residual add",
               alpha_grad is not None and float(alpha_grad.norm()) > 0.0,
               f"alpha_grad={None if alpha_grad is None else round(float(alpha_grad.norm()), 6)}")

    # ── C1-4 attribution: detach the L3 output ───────────────────────────────
    print("C1-4  residual-connection attribution (detach L3 output)")
    g_det = JointGraphV42()
    g_det.eval()
    out_det, _ = _backward(g_det, detach=True, retain=False)
    hd = [p.grad for p in g_det.m5.head_a.parameters()]
    ok &= gate("C1-4.1 detaching y_dsp severs ALL M5 Head A gradients",
               all(x is None for x in hd),
               f"head_a_with_grad={sum(x is not None for x in hd)}")
    enc = [p.grad for p in g_det.m5.encoders.parameters()]
    enc_any = any(x is not None for x in enc)
    ok &= gate("C1-4.2 M5 encoder still reachable via Zbio path (control)",
               enc_any,
               f"encoder_with_grad={sum(x is not None for x in enc)}/{len(enc)}")

    # ── C1-5 determinism + numerical hygiene ─────────────────────────────────
    print("C1-5  determinism + numerical hygiene")
    a = JointGraphV42()
    a.eval()
    b = JointGraphV42()
    b.eval()
    b.load_state_dict(a.state_dict())
    ya = a(seed=0)
    yb = b(seed=0)
    same = all(bool(torch.equal(ya[k], yb[k])) for k in ("y_dsp", "y_final"))
    ok &= gate("C1-5.1 forward is deterministic (same state + seed)", same,
               "bit-identical y_dsp/y_final")
    ok &= gate("C1-5.2 no NaN/Inf in any gradient", all_finite,
               f"loss={loss:.6f}")

    # ── metrics / info ───────────────────────────────────────────────────────
    METRICS["c1"] = {
        "build_s": build_s, "fwd_s": fwd_s, "loss": round(loss, 6),
        "alpha": round(float(alpha.detach()), 6),
        "y_dsp_grad_norm": round(float(dsp_grad.norm()), 6),
        "dL_dy_dsp_fraction": round(
            float(dsp_grad.abs().mean()) /
            (float(out["y_final"].grad.abs().mean().detach()) + 1e-12), 6),
        "trainable_grads": stats,
        "frozen_grads": fstats,
        "n_trainable_params": int(sum(s["n_params"] for s in stats.values())),
        "n_frozen_params": int(sum(s["n_params"] for s in fstats.values())),
    }
    INFO["wbs"] = "V4.2-C1"
    INFO["graph"] = "L1(frozen)->L2 M5->L3 DirectControlMap+LF+waveguide(frozen)->L4 flow-M6"
    INFO["residual_rule"] = "y_final = y_dsp + alpha * v_theta  (A12)"
    INFO["reproduce"] = ("python -X utf8 verify_v42_c1_joint_graph.py "
                         f"--out {args.out}")
    INFO["torch"] = torch.__version__

    _write(args, ok, t_start, loss)
    return 0 if ok else 1


def _write(args, ok, t_start, loss):
    n_pass = sum(1 for r in RESULTS if r["ok"])
    out = {"suite": "V4.2-C1", "ok": bool(ok),
           "elapsed_s": round(time.time() - t_start, 1),
           "passed": n_pass, "total": len(RESULTS),
           "results": RESULTS, "metrics": METRICS, "info": INFO,
           "evidence": ("Structural integration gate (ladder L1); validates "
                        "gradient reachability/finiteness on an UNTRAINED "
                        "graph, NOT synthesis quality")}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(f"[C1-GATE] {n_pass}/{len(RESULTS)} "
          f"{'PASS' if ok else 'FAIL'}, elapsed {time.time()-t_start:.1f}s "
          f"-> {args.out}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
