# -*- coding: utf-8 -*-
"""Stage-2 holdout-singer geometry gate (CLOUD or LOCAL). SELF-CONTAINED:
torch + numpy + json only. Reruns the learned core on the HELD-OUT singers
excluded from training (pre-registered stg2_d5_holdout.json — stratified
10-speaker D5 holdout for the merged 94-singer corpus; legacy default =
OpenCPOP {16,17}), reproduces bit-deterministic A_19 predictions, and
records the gate numbers (qg-weighted L1/MSE on T-masked frames).

D5 protocol (pre-registered): held-out singers are evaluated with the MEAN
of the TRAINED singer embeddings — a singer-agnostic shared-core test
(their own embeddings are untrained). Per-singer adaptation is B-b-05
scope, never generation-time reference audio.

Determinism contract: two identical forward passes MUST return identical
A_19. THIS IS THE ONLY cloud-side gate; L3 waveform + FDTD physics
re-verification STAYS LOCAL per decision-record B-b-04 Q3.

Usage:
    python gate_stg2_holdout.py \
        --corpus /root/stg2_run/stg2_corpus_merged.npz \
        --ckpt /root/stg2_run/stg2_core.pt \
        --holdout-file stg2_d5_holdout.json --out /root/stg2_run/
"""
import argparse
import json

import numpy as np

import torch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--holdout-file", default="",
                    help="stg2_d5_holdout.json (stratified D5 holdout)")
    ap.add_argument("--out", default=".")
    args = ap.parse_args()

    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    z = np.load(args.corpus)
    phn, f0 = z["phn"], z["f0"]
    singer, a19 = z["singer"], z["a19"]
    T = z["T"] if "T" in z.files else np.full(len(singer), phn.shape[1])
    qg = z["qg"] if "qg" in z.files else None
    ck = torch.load(args.ckpt, map_location="cpu")

    from train_stg2_core import Core          # reused model definition
    singer_dim = ck.get("singer_dim",
                        ck["state"]["singer_emb.weight"].shape[0])
    model = Core(ck["phn_dim"], singer_dim=singer_dim)
    model.load_state_dict(ck["state"])
    model.eval().to(dev)

    if args.holdout_file:
        hcfg = json.load(open(args.holdout_file, encoding="utf-8"))
        heldout = tuple(hcfg["heldout_merged_ids"])
    else:
        heldout = tuple(ck.get("heldout_ids", (16, 17)))

    # frame-pack the holdout utterances (T-masked, qg weights)
    frames = {"phn": [], "f0": [], "singer": [], "a19": [], "w": []}
    for i in range(len(singer)):
        if singer[i] not in heldout:
            continue
        t = int(T[i])
        frames["phn"].append(phn[i][:t])
        frames["f0"].append(f0[i][:t])
        frames["singer"].append(np.full(t, singer[i]))
        frames["a19"].append(a19[i][:t])
        frames["w"].append(qg[i][:t] if qg is not None
                           else np.ones(t, dtype=np.float32))
    fp_ = np.concatenate(frames["phn"])
    ff_ = np.concatenate(frames["f0"])
    fs_ = np.concatenate(frames["singer"])
    fy_ = np.concatenate(frames["a19"])
    fw_ = np.concatenate(frames["w"]).astype(np.float32)

    # mean TRAINED singer embedding (D5 protocol)
    trained_ids = sorted(set(singer.tolist()) - set(heldout))
    mean_emb = model.singer_emb(
        torch.tensor(trained_ids, device=dev)).mean(0).detach()

    torch.manual_seed(20260920)
    with torch.no_grad():
        xp = torch.from_numpy(fp_).float().to(dev)
        xf = torch.from_numpy(ff_).float().to(dev).reshape(-1, 1)
        tgt = torch.from_numpy(fy_).float().to(dev)
        w = torch.from_numpy(fw_).float().to(dev)
        p1 = model(xp, xf, torch.zeros(len(xp), dtype=torch.long,
                                       device=dev),
                   singer_emb_override=mean_emb)
        p2 = model(xp, xf, torch.zeros(len(xp), dtype=torch.long,
                                       device=dev),
                   singer_emb_override=mean_emb)  # determinism rerun

    det = bool(torch.equal(p1, p2))
    l1 = float((p1 - tgt).abs().mean())
    mse = float(((p1 - tgt) ** 2).mean())
    l1w = float((((p1 - tgt).abs().mean(-1)) * w).sum() / w.sum())
    finite = bool(torch.isfinite(p1).all())
    pos = bool(torch.min(p1) > 0)

    report = {
        "component": "Stage-2 holdout-singer geometry gate (D5/R-B3)",
        "holdout_file": args.holdout_file or "legacy (16,17)",
        "holdout_singers": list(heldout),
        "n_holdout_speakers": len(heldout),
        "n_holdout_utterances": int(sum(
            1 for i in range(len(singer)) if singer[i] in heldout)),
        "n_holdout_frames": int(len(fy_)),
        "qg_mass": round(float(fw_.sum()), 1),
        "eval_protocol": "mean-trained-singer-embedding (singer-agnostic "
                         "shared core)",
        "deterministic_passes": det,
        "finite": finite,
        "min_A19_pos": pos,
        "L1_vs_ref_geometry": round(l1, 6),
        "L1_qg_weighted": round(l1w, 6),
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
