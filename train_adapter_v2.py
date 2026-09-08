"""Phase 1 — Adapter v2 training (causal decoupling, param-space only).

Three-stage schedule per roadmap 1.5 (adapted: adapter-only param losses make
each stage minutes on CPU — no DSP rendering needed for the identity and
decoupling objectives):
  Stage 1 (1000): L_id + L_ortho (hidden orthogonality)
  Stage 2 (500):  + L_jac (input-Jacobian off-diagonal penalty, weight ramp)
  Stage 3 (200):  + strong L_jac (adversarial debiasing seat reserved)

Acceptance (roadmap 1.3): tension->f0 < 5 cents; larynx->f0 < 30 cents;
all-dim identity corr >= 0.99, gain in [0.95, 1.05].
"""
import os, sys, json, math
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = ["x", "--engine", "v6"]
from dss_adapter_v2 import ControlAdapterV2, jac_offdiag_penalty, ortho_penalty
from run_phase1 import sample_controls
from dss_config import SAMPLE_RATE

BASE = os.path.dirname(os.path.abspath(__file__))
B = 32
NAMES = ['f0', 'tension', 'airflow', 'larynx_r', 'resonance_omega', 'attack']
RANGES = [(60.0, 1200.0), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0),
          (0.0785, 1.1781), (0.0, 1.0)]
HALF = torch.tensor([(hi - lo) / 2 for lo, hi in RANGES])


def measure_cross_talk(adapter, n_pts=21, contexts=(0.3, 0.5, 0.7)):
    """max cross-dim leakage: f0 row in cents, others as fraction of range."""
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
                outs.append([float(p[k]) for k in NAMES])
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
    adapter.train()
    return {"f0_cents_by_source": f0_cents.tolist(), "rel_matrix": rel.tolist()}


def identity_metrics(adapter, n=200):
    adapter.eval()
    rng = np.random.RandomState(9)
    c = sample_controls(n, rng).detach().cpu().numpy().astype(np.float64)
    P = []
    with torch.no_grad():
        for i in range(0, n, 32):
            p = adapter(torch.from_numpy(c[i:i+32].astype(np.float32)))
            P.append(torch.stack([p[k] for k in NAMES], dim=1).numpy())
    P = np.concatenate(P)
    rows = {}
    for i, n_ in enumerate(NAMES):
        corr = abs(float(np.corrcoef(P[:, i], c[:, i])[0, 1]))
        gain = float(P[:, i].std() / (c[:, i].std() + 1e-12))
        rows[n_] = {"corr": corr, "gain": gain}
    adapter.train()
    return rows


def main():
    torch.manual_seed(42); np.random.seed(42)
    adapter = ControlAdapterV2()
    adapter.train()
    opt = optim.Adam(adapter.parameters(), lr=1e-3)
    mse = torch.nn.MSELoss()
    rng = np.random.RandomState(0)
    log = []

    def id_loss(c):
        p = adapter(c)
        return (sum(mse(p[k], c[:, i]) for i, k in enumerate(NAMES)) / 6,
              {k: float(mse(p[k], c[:, i])) for i, k in enumerate(NAMES)})

    stages = [("S1", 1000, dict(l_ortho=0.1, l_jac=0.0, freeze_backbone=True)),
              ("S2", 500, dict(l_ortho=0.05, l_jac=0.01, freeze_backbone=False)),
              ("S3", 200, dict(l_ortho=0.0, l_jac=0.05, freeze_backbone=False))]
    step = 0
    for stage, n_st, cfg in stages:
        bb_params = [p for n, p in adapter.backbone.named_parameters()]
        for p in adapter.parameters():
            p.requires_grad = True
        if cfg["freeze_backbone"]:
            for p in bb_params:
                p.requires_grad = False
        for s in range(1, n_st + 1):
            step += 1
            c = sample_controls(B, rng).float()
            loss_id, parts = id_loss(c)
            h = adapter.hidden(c)
            l_or = ortho_penalty(h)
            c_ = c.clone().requires_grad_(True)
            p2 = adapter(c_)
            l_jac = jac_offdiag_penalty(adapter, c_, RANGES) \
                if cfg["l_jac"] > 0 else torch.tensor(0.0)
            loss = loss_id + cfg["l_ortho"] * l_or + cfg["l_jac"] * l_jac
            opt.zero_grad(); loss.backward()
            torch.nn.utils.clip_grad_norm_(adapter.parameters(), 5.0)
            opt.step()
            if s % 200 == 0 or s == 1:
                ct = measure_cross_talk(adapter)
                ident = identity_metrics(adapter)
                f0_row = ct["f0_cents_by_source"]
                print(f"[{stage} {s:4d}] id={loss_id.item():.5f} "
                      f"orth={float(l_or):.4f} jac={float(l_jac):.5f} | "
                      f"Xtalk->f0(cents) tn={f0_row[1]:.1f} af={f0_row[2]:.1f} "
                      f"lr={f0_row[3]:.1f} om={f0_row[4]:.1f} at={f0_row[5]:.1f} | "
                      f"worst corr={min(v['corr'] for v in ident.values()):.3f}",
                      flush=True)
                log.append({"stage": stage, "step_in_stage": s,
                            "id_loss": float(loss_id), "ortho": float(l_or),
                            "jac": float(l_jac), "xtalk_f0_cents": f0_row,
                            "identity": ident})

    json.dump(log, open(os.path.join(BASE, "adapter_v2_train_log.json"), "w"),
              indent=1, default=float)
    torch.save({"adapter": adapter.state_dict()}, 
               os.path.join(BASE, "checkpoints", "adapter_v2_decoupled.pth"))
    ct = measure_cross_talk(adapter)
    ident = identity_metrics(adapter)
    print("\nFINAL cross-talk ->f0 (cents):",
          {NAMES[i+1]: round(v, 1) for i, v in enumerate(ct["f0_cents_by_source"][1:])})
    print("FINAL identity:", ident)


if __name__ == '__main__':
    main()
