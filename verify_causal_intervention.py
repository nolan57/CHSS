"""P2-05 — Causal intervention testing (do-calculus) on the trained CGA.

Action Guide (docs/architecture/Project_Causality_Action_Guide_v1.0.md) §9 "Intervention Test
Criteria", executed on the trained CausalRouting checkpoint. The do-operator
sets a control to base + 20% of its range (Pearl do(): independent setting,
not a conditional shift) and compares adapter outputs against the baseline.

Forbidden/allowed sets follow the biological prior A_bio (rows = controls):
  do(Tension +20%): f0/omega may shift (A_bio allowed); airflow, larynx,
                    attack must NOT change.
  do(Airflow +20%): airflow only; f0, tension, larynx, omega, attack forbidden.
  do(Larynx +20%):  larynx only; f0, tension, airflow, omega, attack forbidden.

Gates: forbidden f0 drift < 5 cents; forbidden param drift < 1% of range.
"""
import os
import sys
import json

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dss_adapter_causal import CausalRouting, A_BIO, OUTPUT_KEYS, RANGES

BASE = os.path.dirname(os.path.abspath(__file__))
NAMES = ['f0', 'tension', 'airflow', 'larynx_r', 'resonance_omega', 'attack']


def load_cga(ckpt_path):
    ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    model = CausalRouting()
    model.load_state_dict(ck["model"])
    model.eval()
    return model


def outputs_at(model, controls):
    with torch.no_grad():
        p = model(controls)
    return np.array([[float(p[k][0]) for k in OUTPUT_KEYS]])


def do_test(model, src_dim, frac=0.20, n_ctx=9):
    """Max output drift under do(control_src += frac*range) across contexts."""
    lo_s, hi_s = RANGES[src_dim]
    drift_cents = np.zeros(6)
    drift_rel = np.zeros(6)
    for ctx in np.linspace(0.25, 0.75, n_ctx):
        base = torch.full((1, 6), float(ctx))
        base[0, 0] = 440.0
        for d in range(1, 6):        # keep other dims at plausible context
            base[0, d] = float(np.clip(ctx, 0.05, 0.95))
        base[0, src_dim] = float(np.clip(ctx * (hi_s - lo_s) + lo_s,
                                         lo_s + 0.1 * (hi_s - lo_s),
                                         hi_s - 0.1 * (hi_s - lo_s)))
        do = base.clone()
        do[0, src_dim] = min(base[0, src_dim] + frac * (hi_s - lo_s), hi_s)
        out_b = outputs_at(model, base)
        out_d = outputs_at(model, do)
        for i in range(6):
            lo_i, hi_i = RANGES[i]
            if i == 0:
                cents = 1200 * np.log2((out_d[0, 0] + 1e-9) / (out_b[0, 0] + 1e-9))
                drift_cents[i] = max(drift_cents[i], abs(float(cents)))
            else:
                drift_rel[i] = max(drift_rel[i],
                                   abs(float(out_d[0, i] - out_b[0, i])) / (hi_i - lo_i))
    return drift_cents, drift_rel


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", type=str,
                    default=os.path.join(BASE, "checkpoints",
                                         "adapter_causal_s3_final.pth"))
    args = ap.parse_args()
    model = load_cga(args.ckpt)

    # do(X +20%) source dims per §9 (tension, airflow, larynx)
    # expected allowed outputs per A_bio (besides the intervened dim itself)
    allowed_extra = {1: [0, 4], 2: [], 3: []}   # tension->f0,omega; af/lr: none
    results, all_pass = [], True
    for src in (1, 2, 3):
        cents, rel = do_test(model, src)
        row = {"do": f"{NAMES[src]}+20%", "f0_cents": float(cents[0]),
               "rel_drift": {NAMES[i]: float(rel[i]) for i in range(1, 6)}}
        ok = True
        for i in range(6):
            if i == src:
                continue
            allowed = (i == 0 and 0 in allowed_extra[src]) or \
                      (i == 4 and 4 in allowed_extra[src])
            if allowed:
                continue
            if i == 0:
                ok &= cents[0] < 5.0
            else:
                ok &= rel[i] < 0.01
        row["pass"] = bool(ok)
        all_pass &= ok
        results.append(row)
        print(f"[{'PASS' if ok else 'FAIL'}] do({NAMES[src]} +20%): "
              f"f0 drift {cents[0]:.2f} cents | param drift "
              + " ".join(f"{NAMES[i]}={rel[i] * 100:.2f}%" for i in range(1, 6)))

    # allowed-direction soft check: tension up -> f0 should not fall sharply
    model_dir = None
    lo_s, hi_s = RANGES[1]
    b = torch.tensor([[440.0, 0.3, 0.5, 0.5, 0.6, 0.5]])
    d = b.clone()
    d[0, 1] = 0.3 + 0.2 * (hi_s - lo_s)
    pb, pd = outputs_at(model, b), outputs_at(model, d)
    cents_dir = 1200 * np.log2((pd[0, 0] + 1e-9) / (pb[0, 0] + 1e-9))
    print(f"[info] do(Tension+20%) f0 shift = {cents_dir:+.1f} cents "
          f"(allowed edge; biological direction: slight rise expected)")

    with open(os.path.join(BASE, "causal_intervention_results.json"), "w",
              encoding="utf-8") as f:
        json.dump({"checkpoint": args.ckpt, "results": results,
                   "tension_f0_direction_cents": float(cents_dir),
                   "all_pass": bool(all_pass)}, f, indent=1)
    print("=" * 60)
    print(f"INTERVENTION: {'ALL PASS' if all_pass else 'FAILURES PRESENT'}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
