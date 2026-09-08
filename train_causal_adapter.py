"""Project Causality — Causal Graph Adapter training (P1-06 / P1-07).

Three-phase curriculum per Action Guide §6 (D-03: the model must learn "how
to sing" before "how to decouple"):

  Phase I   Warm-up     graph FROZEN at soft A_bio, lambda_J=0, lambda_p=1.0,
                        Jacobian OFF            -> learn vocal mapping
  Phase II  Discovery   graph trainable, lambda_J=0.01, lambda_p 0.5->0.1
                        (linear decay), Jacobian every 5 batches
                                                -> learn causal structure
  Phase III Constraint   lambda_J=1.0, lambda_p=0.05, Jacobian every batch
                                                -> remove leakage
  Phase IV  Fine-tune    LR x0.1, lambda_J=0.1, lambda_p=0.01, every batch
                                                -> preserve biology

Default boundaries are the guide's epoch numbers (100/300/600) applied to
optimizer steps (1 batch per step, prototype §6 convention). --scale
multiplies all boundaries for longer compute-adapted runs (v2 needed ~1700
steps on CPU for identity+decouple).

GradNorm-lite (A4 mandate): each loss term is backpropagated separately and
its gradient normalized to unit norm, then scaled by the SCHEDULED weight,
so relative curriculum weighting is preserved while raw loss magnitudes
cannot starve any term via the global clip.

Dynamic Jacobian frequency (P1-07, D-04): Phase I computes no Jacobian at
all; Phase II every 5th step; Phase III/IV every step — the penalty is a
constraint-refinement term, not a feature-learning term.

Usage:
  python train_causal_adapter.py --smoke          # 40-step all-phase pipeline check
  python train_causal_adapter.py                  # guide schedule, 600 steps
  python train_causal_adapter.py --scale 3 --steps 1700   # compute-adapted run
"""
import os
import sys
import json
import math
import argparse

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dss_adapter_causal import (CausalRouting, OUTPUT_KEYS, RANGES, A_BIO,
                               causal_jacobian_penalty,
                               graph_regularization_components)
from dss_config import F0_MIN, F0_MAX, OMEGA_MIN, OMEGA_MAX

BASE = os.path.dirname(os.path.abspath(__file__))
B = 32


# ---------------------------------------------------------------- data
def sample_controls(n, rng):
    """Physical-scale 6D controls — OpenSinger-derived distribution
    (f0 N(440, 50) matches v1.0-Control-Core.tag.json stats; engine v6
    convention: airflow in [0,1], larynx in [0,1], omega in [0.0785, 1.1781])."""
    f0 = torch.clamp(torch.randn(n) * 50.0 + 440.0, F0_MIN, F0_MAX)
    t = torch.rand(n)
    af = torch.rand(n)
    r = torch.rand(n)
    w = torch.rand(n) * (1.1781 - 0.0785) + 0.0785
    at = torch.rand(n)
    return torch.stack([f0, t, af, r, w, at], dim=-1)


# ---------------------------------------------------------------- P1-06
class CausalPhaseScheduler:
    """Guide §6 schedule. lambda_p for a phase given as 'a:b' decays
    linearly across the phase (appendix-F exponential decay available via
    decay='exp': lambda_p(t) = 0.5*exp(-t/200) + 0.05 in phase II)."""

    NAMES = ["I-warmup", "II-discovery", "III-constraint", "IV-finetune"]

    def __init__(self, boundaries=(100, 300, 600),
                 lambda_j=(0.0, 0.01, 1.0, 0.1),
                 lambda_p=("1.0", "0.5:0.1", "0.05", "0.01"),
                 jac_every=(0, 5, 1, 1),
                 lr_scale=(1.0, 1.0, 1.0, 0.1),
                 freeze_graph=(True, False, False, False),
                 decay="linear"):
        assert len(lambda_j) == len(lambda_p) == len(jac_every) == 4
        self.b = tuple(boundaries)
        self.lambda_j = tuple(lambda_j)
        self.lambda_p = tuple(lambda_p)
        self.jac_every = tuple(jac_every)
        self.lr_scale = tuple(lr_scale)
        self.freeze_graph = tuple(freeze_graph)
        self.decay = decay

    def phase(self, step: int) -> int:
        if step < self.b[0]:
            return 0
        if step < self.b[1]:
            return 1
        if step < self.b[2]:
            return 2
        return 3

    def config(self, step: int) -> dict:
        ph = self.phase(step)
        lp = self.lambda_p[ph]
        if ":" in str(lp):
            a, z = (float(x) for x in str(lp).split(":"))
            lo, hi = (self.b[ph - 1], self.b[ph]) if ph > 0 else (0, self.b[0])
            if self.decay == "exp":
                t = step - lo
                lp = 0.5 * math.exp(-t / 200.0) + 0.05
            else:
                frac = (step - lo) / max(hi - lo, 1)
                lp = a + (z - a) * frac
        else:
            lp = float(lp)
        return {"phase": ph, "name": self.NAMES[ph],
                "lambda_j": self.lambda_j[ph], "lambda_p": lp,
                "jac_every": self.jac_every[ph],
                "lr_scale": self.lr_scale[ph],
                "freeze_graph": self.freeze_graph[ph]}


def apply_phase(adapter: CausalRouting, optimizer, cfg: dict, base_lr: float):
    """Freeze/unfreeze the CausalGraph and set the phase LR scale."""
    for p in adapter.graph.parameters():
        p.requires_grad = not cfg["freeze_graph"]
    for g in optimizer.param_groups:
        g["lr"] = base_lr * cfg["lr_scale"]


# ---------------------------------------------------------------- eval
def measure_cross_talk(adapter, n_pts=21, contexts=(0.3, 0.5, 0.7)):
    """Max cross-dim leakage: f0 row in cents, others as fraction of range.
    (Same protocol as train_adapter_v2.measure_cross_talk / M3.2 sweep.)"""
    was_training = adapter.training
    adapter.eval()
    f0_cents = np.zeros(6)
    rel = np.zeros((6, 6))
    for ctx in contexts:
        for j in range(6):
            lo, hi = RANGES[j]
            outs = []
            for v in np.linspace(lo, hi, n_pts):
                c = torch.full((1, 6), float(ctx) if j != 0 else 0.5)
                c[0, j] = float(v)
                with torch.no_grad():
                    p = adapter(c)
                outs.append([float(p[k]) for k in OUTPUT_KEYS])
            outs = np.asarray(outs)
            for i in range(6):
                if i == j:
                    continue
                drift = np.abs(outs[:, i] - outs[0, i]).max()
                if i == 0:
                    cents = 1200 * np.log2((outs[:, 0] + 1e-9) / (outs[0, 0] + 1e-9))
                    f0_cents[j] = max(f0_cents[j], float(np.abs(cents).max()))
                else:
                    rel[i, j] = max(rel[i, j], float(drift / (RANGES[i][1] - RANGES[i][0])))
    if was_training:
        adapter.train()
    return {"f0_cents_by_source": f0_cents.tolist(), "rel_matrix": rel.tolist()}


def identity_metrics(adapter, n=200, seed=9):
    was_training = adapter.training
    adapter.eval()
    rng = np.random.RandomState(seed)
    c = sample_controls(n, rng).numpy().astype(np.float64)
    P = []
    with torch.no_grad():
        for i in range(0, n, 32):
            y = adapter.forward_matrix(
                torch.from_numpy(c[i:i + 32].astype(np.float32)))
            P.append(y.numpy())
    P = np.concatenate(P)
    rows = {}
    for i, name in enumerate(OUTPUT_KEYS):
        corr = abs(float(np.corrcoef(P[:, i], c[:, i])[0, 1]))
        gain = float(P[:, i].std() / (c[:, i].std() + 1e-12))
        rows[name] = {"corr": round(corr, 4), "gain": round(gain, 4)}
    if was_training:
        adapter.train()
    return rows


# ---------------------------------------------------------------- trainer
def gradnorm_step(terms, params, weights):
    """GradNorm-lite (A4): per-term gradients normalized to unit norm, then
    scaled by the scheduled weight, accumulated into p.grad."""
    for p in params:
        p.grad = torch.zeros_like(p)
    for Lt, w in zip(terms, weights):
        if not isinstance(Lt, torch.Tensor) or not Lt.requires_grad or w == 0.0:
            continue
        gs = torch.autograd.grad(Lt, params, retain_graph=True,
                                 allow_unused=True)
        nrm = math.sqrt(sum((g ** 2).sum().item() for g in gs if g is not None))
        if not math.isfinite(nrm) or nrm < 1e-12:
            continue
        sc = w / nrm
        for p, g in zip(params, gs):
            if g is not None:
                p.grad += g * sc


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--steps", type=int, default=600)
    ap.add_argument("--batch", type=int, default=B)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--boundaries", type=str, default="100,300,600",
                    help="phase boundary steps for I/II/III end")
    ap.add_argument("--scale", type=float, default=1.0,
                    help="multiply boundaries (compute-adapted runs)")
    ap.add_argument("--lambda-g", type=float, default=0.001)
    ap.add_argument("--gradnorm", type=int, default=1,
                    help="1: per-term gradient balancing (A4 mandate)")
    ap.add_argument("--clip", type=float, default=5.0)
    ap.add_argument("--log-every", type=int, default=100)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--smoke", action="store_true",
                    help="40-step pipeline check across all 4 phases")
    ap.add_argument("--out-prefix", type=str, default="adapter_causal")
    args = ap.parse_args()

    if args.smoke:
        args.steps, args.boundaries, args.log_every = 40, "10,20,30", 10

    bnd = tuple(float(x) * args.scale for x in
                (int(v) for v in args.boundaries.split(",")))
    sched = CausalPhaseScheduler(boundaries=bnd)
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    adapter = CausalRouting()
    adapter.train()
    opt = torch.optim.Adam(adapter.parameters(), lr=args.lr)
    params = [p for p in adapter.parameters() if p.requires_grad]
    ranges = RANGES
    scale = torch.tensor([(hi - lo) / 2 for lo, hi in ranges])
    rng = np.random.RandomState(0)
    log = []
    print(f"[CGA] steps={args.steps} boundaries={sched.b} "
          f"gradnorm={args.gradnorm} lambda_g={args.lambda_g}", flush=True)

    for step in range(args.steps):
        cfg = sched.config(step)
        apply_phase(adapter, opt, cfg, args.lr)
        params = [p for p in adapter.parameters() if p.requires_grad]

        c = sample_controls(args.batch, rng).float()
        use_jac = cfg["jac_every"] > 0 and (step % cfg["jac_every"] == 0)
        c_req = c.clone().requires_grad_(True)
        pred = adapter.forward_matrix(c_req)
        A = adapter.graph()

        l_id = (((pred - c) / scale) ** 2).mean()
        if use_jac:
            l_jac = causal_jacobian_penalty(c_req, pred, A, ranges=ranges)
        else:
            l_jac = torch.tensor(0.0)
        gcomp = graph_regularization_components(A, A_BIO)
        l_graph = (gcomp["sparsity"] + cfg["lambda_p"] * gcomp["prior"])

        terms = [l_id, l_jac, l_graph]
        weights = [1.0, cfg["lambda_j"], args.lambda_g]
        if args.gradnorm:
            gradnorm_step(terms, params, weights)
            gn = 0.0
        else:
            loss = sum(w * t for w, t in zip(weights, terms))
            if not torch.isfinite(loss):
                print(f"[CGA] {step:5d} non-finite loss -> skipped", flush=True)
                continue
            opt.zero_grad()
            loss.backward()
            gn = float(torch.nn.utils.clip_grad_norm_(params, args.clip))
            if not math.isfinite(gn):
                opt.zero_grad()
                print(f"[CGA] {step:5d} non-finite grad -> skipped", flush=True)
                continue
        opt.step()

        if step % args.log_every == 0 or step == args.steps - 1:
            ct = measure_cross_talk(adapter)
            f0_row = ct["f0_cents_by_source"]
            ident = identity_metrics(adapter)
            worst = min(v["corr"] for v in ident.values())
            print(f"[{cfg['name']:>14} {step:5d}] "
                  f"id={float(l_id.detach()):.5f} "
                  f"jac={float(l_jac.detach() if isinstance(l_jac, torch.Tensor) and l_jac.requires_grad else l_jac):.6f} "
                  f"graph={float(l_graph):.4f} (lp={cfg['lambda_p']:.3f}) "
                  f"lj={cfg['lambda_j']} | X->f0 cents "
                  f"tn={f0_row[1]:.1f} af={f0_row[2]:.1f} lr={f0_row[3]:.1f} "
                  f"om={f0_row[4]:.1f} at={f0_row[5]:.1f} | worst corr "
                  f"{worst:.3f}", flush=True)
            log.append({"step": step, "phase": cfg["name"],
                        "identity": float(l_id), "jacobian": float(l_jac),
                        "graph": float(l_graph), "lambda_j": cfg["lambda_j"],
                        "lambda_p": cfg["lambda_p"],
                        "lambda_g": args.lambda_g,
                        "A": A.detach().numpy().tolist(),
                        "xtalk_f0_cents": f0_row,
                        "xtalk_rel_matrix": ct["rel_matrix"],
                        "identity_metrics": ident})

    # final artifact: checkpoint + graph snapshot + log
    ckpt = {"model": adapter.state_dict(),
            "A": adapter.graph().detach().numpy().tolist(),
            "A_bio": A_BIO.numpy().tolist(),
            "A_hard": adapter.graph.hard().numpy().tolist(),
            "args": vars(args), "boundaries": list(sched.b)}
    torch.save(ckpt, os.path.join(BASE, "checkpoints",
                                  f"{args.out_prefix}_final.pth"))
    with open(os.path.join(BASE, f"{args.out_prefix}_train_log.json"), "w",
              encoding="utf-8") as f:
        json.dump(log, f, indent=1, default=float)

    ct = measure_cross_talk(adapter)
    ident = identity_metrics(adapter)
    print("\n[CGA] FINAL cross-talk ->f0 (cents):",
          {OUTPUT_KEYS[i + 1]: round(v, 1)
           for i, v in enumerate(ct["f0_cents_by_source"][1:])}, flush=True)
    print("[CGA] FINAL identity:", ident, flush=True)
    print("[CGA] FINAL A (soft):")
    for r, name in enumerate(["f0", "tn", "af", "lr", "om", "at"]):
        print("   ", name, [round(float(x), 3) for x in adapter.graph().detach().numpy()[r]])


if __name__ == "__main__":
    main()
