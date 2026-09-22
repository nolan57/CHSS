# -*- coding: utf-8 -*-
"""Stage-2 holdout-singer geometry gate (CLOUD or LOCAL). SELF-CONTAINED:
torch + numpy + json only. Reruns the learned core on the HELDOUT singers
(16, 17) that were excluded from training, reproduces bit-deterministic
A_19 predictions, and records the gate numbers (L1/MSE vs the train-free
reference geometry).

Determinism contract: two identical forward passes MUST return identical
A_19 (seed fixed). THIS IS THE ONLY cloud-side gate; L3 waveform + FDTD
physics re-verification STAYS LOCAL per decision-record B-b-04 Q3.

Usage:
    python gate_stg2_holdout.py --corpus /root/stg2_run/stg2_corpus.npz \
        --ckpt /root/stg2_run/stg2_core.pt --out /root/stg2_run/
"""
import argparse
import json

import numpy as np

import torch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--out", default=".")
    args = ap.parse_args()

    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    z = np.load(args.corpus)
    phn, f0 = z["phn"], z["f0"]
    singer, a19 = z["singer"], z["a19"]
    ck = torch.load(args.ckpt, map_location="cpu")

    from train_stg2_core import Core          # reused model definition
    model = Core(ck["phn_dim"], singer_dim=18)
    model.load_state_dict(ck["state"])
    model.eval().to(dev)

    torch.manual_seed(20260920)
    heldout = (16, 17)
    ho = [i for i in range(len(singer)) if singer[i] in heldout]

    with torch.no_grad():
        xp = torch.from_numpy(phn[ho]).float().to(dev)
        xf = torch.from_numpy(f0[ho]).float().to(dev).reshape(-1, 1)
        xs = torch.from_numpy(singer[ho]).long().to(dev)
        p1 = model(xp, xf, xs)
        p2 = model(xp, xf, xs)  # determinism rerun
        tgt = torch.from_numpy(a19[ho]).float().to(dev)

    det = bool(torch.equal(p1, p2))
    l1 = float((p1 - tgt).abs().mean())
    mse = float(((p1 - tgt) ** 2).mean())
    finite = bool(torch.isfinite(p1).all())
    # geometric sanity: area positivity (reference geometry is positive)
    pos = bool(torch.min(p1) > 0)

    report = {
        "component": "Stage-2 holdout-singer geometry gate (cloud-ready)",
        "holdout_singers": list(heldout),
        "n_holdout_utterances": len(ho),
        "deterministic_passes": det,
        "finite": finite,
        "min_A19_pos": pos,
        "L1_vs_ref_geometry": round(l1, 6),
        "MSE_vs_ref_geometry": round(mse, 8),
        "note": "L3 waveform + FDTD physical re-verify stays LOCAL "
                "(decision-record B-b-04 Q3)",
    }
    with open(f"{args.out}/gate_holdout.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return


if __name__ == "__main__":
    main()