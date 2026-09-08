"""Train the Diagonal Adapter (per-dim independent calibration MLPs)."""
import os, sys, json
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = ["x", "--engine", "v6"]
from run_phase1 import sample_controls
from dss_adapter_diag import DiagonalAdapter

RANGES_MAP = dict(zip(['f0', 'tension', 'airflow', 'larynx_r',
                       'resonance_omega', 'attack'],
                      [(60.0, 1200.0), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0),
                       (0.0785, 1.1781), (0.0, 1.0)]))
from dss_config import SAMPLE_RATE

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_KEYS = ['f0', 'tension', 'airflow', 'larynx_r', 'resonance_omega', 'attack']

torch.manual_seed(42); np.random.seed(42)
ad = DiagonalAdapter(); ad.train()
opt = optim.Adam(ad.parameters(), lr=1e-3)
mse = torch.nn.MSELoss()
rng = np.random.RandomState(0)

# per-dim RANGE-NORMALIZED identity loss (A4 final form): with fully
# independent per-dim heads there is no cross-head gradient interference, so
# each head sees only its own O(1) normalized loss -> stable convergence.

for step in range(1, 1001):
    c = sample_controls(32, rng).float()
    p = ad(c)
    losses = []
    for i, n in enumerate(OUT_KEYS):
        lo, hi = RANGES_MAP[n]
        losses.append(mse((p[n] - lo) / (hi - lo),
                          (c[:, i] - lo) / (hi - lo)))
    loss = sum(losses) / 6
    opt.zero_grad(); loss.backward(); opt.step()
    if step % 250 == 0:
        print(f"step {step}: loss {float(loss):.5f}", flush=True)

torch.save({"adapter": ad.state_dict(), "step": 1000},
           os.path.join(BASE, "checkpoints", "adapter_diag_1000.pth"))

# identity + cross-talk verification (n=200)
ctrls = sample_controls(200, np.random.RandomState(321)).detach().cpu().numpy().astype(np.float64)
ad.eval()
P = []
with torch.no_grad():
    for i in range(0, 200, 50):
        P.append(ad(torch.from_numpy(ctrls[i:i+50].astype(np.float32))))
P = {k: torch.cat([q[k] for q in P]).detach().cpu().numpy() for k in OUT_KEYS}
rows = {}
for i, n in enumerate(OUT_KEYS):
    p = P[n]
    corr = abs(float(np.corrcoef(p, ctrls[:, i])[0, 1]))
    gain = float(p.std() / (ctrls[:, i].std() + 1e-12))
    rows[n] = {"corr": round(corr, 4), "gain": round(gain, 3)}
    print(f"  {n:>16s}: corr={corr:.4f} gain={gain:.3f}")
json.dump(rows, open(os.path.join(BASE, "adapter_diag_identity.json"), "w"),
          indent=2)
print("NOTE: cross-dim Jacobian EXACTLY 0 by construction (independent heads)")
