"""Re-verification ③ — M3.2 F-gate + do-sweeps on REAL control trajectories
(measured corpus windows, Track A) instead of synthetic sweeps.
Run: python verify_revid3_real.py   → data_pipeline/revid3_real_distribution.json
"""
import os
import sys
import json

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_bio_latent import load_model

BASE = os.path.dirname(os.path.abspath(__file__))
RANGES = [(60, 1200), (0, 1), (0, 1), (0, 1), (0.0785, 1.1781), (0, 1)]
FORBID = [2, 3, 4, 5]           # airflow/larynx/omega/attack -> f0 forbidden


def main():
    model, ck = load_model(os.path.join(
        BASE, "checkpoints", "bio_latent_final.pth"))
    mc = np.load(os.path.join(BASE, "data_pipeline", "measured_corpus.npz"))
    windows = mc["controls"][:8]
    T = 200
    rows = []
    for w in range(4):
        base = torch.from_numpy(windows[w:w + 1, :T, :]).float()
        for j in FORBID:
            lo, hi = RANGES[j]
            outs = []
            for v in np.linspace(lo, hi, 15):
                c = base.clone()
                c[:, :, j] = float(v)
                with torch.no_grad():
                    p = model(c)["refined_dsp"][:, T // 2, 0]
                outs.append(float(p[0]))
            cs = 1200 * np.log2(np.maximum(np.array(outs), 1e-9) / outs[0])
            rows.append({"win": w, "src": j, "cents": float(np.abs(cs).max())})
    mx = max(r["cents"] for r in rows)
    print(f"REAL-distribution forbidden ->f0: max {mx:.2f} cents "
          f"over {len(rows)} sweeps")
    gates = {"max_cents": mx, "gate": 5.0, "pass": bool(mx < 5.0),
             "rows": rows}
    with open(os.path.join(BASE, "data_pipeline",
                           "revid3_real_distribution.json"), "w") as f:
        json.dump(gates, f, indent=1)
    return 0 if gates["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
