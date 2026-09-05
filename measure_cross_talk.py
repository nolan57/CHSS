"""Phase 0.5 — measure the 6x6 cross-talk matrix of the trained v6 adapter.

For each source dim j: sweep x_j over its range (21 pts) at 4 random contexts;
CT(i,j) = max |param_i drift|, expressed in cents for f0 and relative fraction
of range for the other dims. Also emits the matrix in the API-schema units.
"""
import os, sys, json
import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = ["x", "--engine", "v6"]
from run_phase1 import sample_controls
from dss_model_v6 import DSSEngine

BASE = os.path.dirname(os.path.abspath(__file__))
NAMES = ['f0', 'tension', 'airflow', 'larynx_r', 'resonance_omega', 'attack']
RANGES = [(60.0, 1200.0), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0),
          (0.0785, 1.1781), (0.0, 1.0)]

m = DSSEngine()
ck = torch.load(os.path.join(BASE, "checkpoints", "dss_phase1_v6_best.pth"),
                map_location="cpu")
m.load_state_dict(ck["model_state"], strict=False); m.eval()

CTX_SEEDS = [11, 22, 33, 44]
matrix_cents = np.zeros((6, 6))      # row=target i, col=source j (f0 row in cents)
matrix_rel = np.zeros((6, 6))        # non-f0 dims: max drift / range

for seed in CTX_SEEDS:
    base_ctx = sample_controls(1, np.random.RandomState(seed)).numpy()[0]
    for j in range(6):
        lo, hi = RANGES[j]
        outs = []
        for v in np.linspace(lo, hi, 21):
            c = base_ctx.copy().astype(np.float32)
            c[j] = np.clip(v, *RANGES[j]) if j != 0 else float(
                np.clip(v, 60, 1200))
            with torch.no_grad():
                p = m.adapter(torch.from_numpy(c))
            outs.append([float(p[k]) for k in
                         ['f0', 'tension', 'airflow', 'larynx_r',
                          'resonance_omega', 'attack']])
        outs = np.asarray(outs)
        for i in range(6):
            if i == j:
                continue
            drift = np.abs(outs[:, i] - outs[0, i]).max()
            if i == 0:
                cents = 1200 * np.log2((outs[:, 0] + 1e-9) / (outs[0, 0] + 1e-9))
                matrix_cents[i, j] = max(matrix_cents[i, j],
                                         float(np.abs(cents).max()))
            else:
                rng = RANGES[i][1] - RANGES[i][0]
                matrix_rel[i, j] = max(matrix_rel[i, j],
                                       float(drift / rng))

print("cross-talk matrix (f0 row in cents; others as fraction of range):")
hdr = "        " + " ".join(f"{n:>8s}" for n in NAMES)
print(hdr)
for i, n in enumerate(NAMES):
    if i == 0:
        row = " ".join(f"{matrix_cents[0, j]:8.1f}" for j in range(6))
        print(f"{'f0(c)':>8s} {row}")
    else:
        row = " ".join(f"{matrix_rel[i, j]:8.3f}" for j in range(6))
        print(f"{n:>8s} {row}")

res = {"names": NAMES,
       "f0_cents_row": matrix_cents[0].tolist(),
       "rel_matrix_rows_tension_onward": matrix_rel[1:].tolist(),
       "contexts": CTX_SEEDS}
json.dump(res, open(os.path.join(BASE, "cross_talk_matrix.json"), "w"),
          indent=2, default=float)
print("saved cross_talk_matrix.json")
