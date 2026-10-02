# -*- coding: utf-8 -*-
"""Stage-2 holdout-singer geometry gate (CLOUD or LOCAL). SELF-CONTAINED:
torch + numpy + json only. Reruns the learned core on the HELD-OUT singers
excluded from training (pre-registered stg2_d5_holdout.json — SHARED default
with train_stg2_core.py; legacy OpenCPOP {16,17} only if the file is
absent), reproduces bit-deterministic A_19 predictions, and records the
gate numbers (qg-weighted L1/MSE on T-masked frames).

D5 protocol (pre-registered): held-out singers are evaluated with the MEAN
of the TRAINED singer embeddings — a singer-agnostic shared-core test
(their own embeddings are untrained). Per-singer adaptation is B-b-05
scope, never generation-time reference audio.

Leakage audit (decision D5-hardening, 2026-10-02): the checkpoint is
required to carry training meta (holdout_file / holdout_sha16 /
train_singer_ids — written by train_stg2_core.py since the hardening).
If present, the gate asserts the holdout file hash matches and the held-out
singers are disjoint from the checkpoint's train singer list. If absent
(pre-hardening checkpoints), the audit is reported as UNVERIFIABLE and the
run still proceeds — do not cite such a run as a D5 confirmation.

Determinism contract: two identical forward passes MUST return identical
A_19. THIS IS THE ONLY cloud-side gate; L3 waveform + FDTD physics
re-verification STAYS LOCAL per decision-record B-b-04 Q3.

Usage:
    python gate_stg2_holdout.py \
        --corpus /root/stg2_run/stg2_corpus_merged.npz \
        --ckpt /root/stg2_run/stg2_core.pt \
        --holdout-file stg2_d5_holdout.json --split both --out /root/stg2_run/
"""
import argparse
import hashlib
import json
import os

import numpy as np

import torch


def resolve_holdout(path):
    """shared default with the trainer; legacy fallback only if absent."""
    if path and os.path.exists(path):
        with open(path, "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()[:16]
        hcfg = json.load(open(path, encoding="utf-8"))
        return path, tuple(hcfg["heldout_merged_ids"]), sha
    if path:
        print(f"[gate] WARNING: holdout file {path!r} missing — legacy")
    return "", (16, 17), ""


def pack(z, singer, T, qg, ids):
    phn, f0, a19 = z["phn"], z["f0"], z["a19"]
    fr = {"phn": [], "f0": [], "singer": [], "a19": [], "w": []}
    for i in range(len(singer)):
        if ids is not None and singer[i] not in ids:
            continue
        t = int(T[i])
        fr["phn"].append(phn[i][:t])
        fr["f0"].append(f0[i][:t])
        fr["singer"].append(np.full(t, singer[i]))
        fr["a19"].append(a19[i][:t])
        fr["w"].append(qg[i][:t] if qg is not None
                       else np.ones(t, dtype=np.float32))
    return (np.concatenate(fr["phn"]), np.concatenate(fr["f0"]),
            np.concatenate(fr["singer"]), np.concatenate(fr["a19"]),
            np.concatenate(fr["w"]).astype(np.float32))


def eval_split(model, dev, packed, emb_override=None):
    fp_, ff_, fs_, fy_, fw_ = packed
    torch.manual_seed(20260920)
    with torch.no_grad():
        xp = torch.from_numpy(fp_).float().to(dev)
        xf = torch.from_numpy(ff_).float().to(dev).reshape(-1, 1)
        sid = torch.from_numpy(fs_).long().to(dev)
        tgt = torch.from_numpy(fy_).float().to(dev)
        w = torch.from_numpy(fw_).float().to(dev)
        kw = ({"singer_emb_override": emb_override}
              if emb_override is not None else {})
        p1 = model(xp, xf, sid, **kw)
        p2 = model(xp, xf, sid, **kw)      # determinism rerun
    det = bool(torch.equal(p1, p2))
    l1 = float((p1 - tgt).abs().mean())
    mse = float(((p1 - tgt) ** 2).mean())
    l1w = float((((p1 - tgt).abs().mean(-1)) * w).sum() / w.sum())
    return {"n_frames": int(len(fy_)),
            "qg_mass": round(float(fw_.sum()), 1),
            "deterministic_passes": det,
            "finite": bool(torch.isfinite(p1).all()),
            "min_A19_pos": bool(torch.min(p1) > 0),
            "L1_vs_ref_geometry": round(l1, 6),
            "L1_qg_weighted": round(l1w, 6),
            "MSE_vs_ref_geometry": round(mse, 8)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--holdout-file", default="stg2_d5_holdout.json",
                    help="stg2_d5_holdout.json (SHARED default with "
                         "train_stg2_core.py)")
    ap.add_argument("--split", default="holdout",
                    choices=("holdout", "train", "both"))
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

    hf, heldout, h_sha = resolve_holdout(args.holdout_file)
    ck_held = tuple(ck.get("heldout_ids", ())) or None

    # ---- leakage audit (decision D5-hardening) ----
    if "holdout_sha16" in ck and ck["holdout_sha16"]:
        ok_sha = (ck["holdout_sha16"] == h_sha)
        ck_train = set(ck.get("train_singer_ids", []))
        overlap = sorted(set(heldout) & ck_train) if ck_train else None
        audit = {
            "status": "verified" if ok_sha and not overlap else "FAILED",
            "ckpt_holdout_sha16": ck["holdout_sha16"],
            "file_holdout_sha16": h_sha,
            "sha_match": bool(ok_sha),
            "heldout_vs_train_overlap": overlap,
        }
    else:
        audit = {"status": "UNVERIFIABLE (checkpoint has no training meta "
                           "— pre-hardening artifact; do not cite as D5 "
                           "confirmation)",
                 "ckpt_heldout_ids": list(ck_held) if ck_held else None,
                 "file_heldout_ids": list(heldout),
                 "file_matches_ckpt_ids": bool(ck_held == heldout)
                 if ck_held else None}

    trained_ids = sorted(set(int(s) for s in singer) - set(heldout))
    mean_emb = model.singer_emb(
        torch.tensor(trained_ids, device=dev)).mean(0).detach()

    report = {
        "component": "Stage-2 holdout-singer geometry gate (D5/R-B3)",
        "holdout_file": hf or "legacy (16,17)",
        "holdout_singers": list(heldout),
        "n_holdout_speakers": len(heldout),
        "eval_protocol_holdout": "mean-trained-singer-embedding "
                                 "(singer-agnostic shared core)",
        "leakage_audit": audit,
        "split_requested": args.split,
        "note": "L3 waveform + FDTD physical re-verify stays LOCAL "
                "(decision-record B-b-04 Q3)",
    }

    if args.split in ("holdout", "both"):
        ids = set(heldout)
        packed = pack(z, singer, T, qg, ids)
        report["n_holdout_utterances"] = int(sum(
            1 for i in range(len(singer)) if singer[i] in ids))
        report["holdout"] = eval_split(model, dev, packed, mean_emb)
        report["L1_qg_weighted"] = report["holdout"]["L1_qg_weighted"]
        report["L1_vs_ref_geometry"] = report["holdout"]["L1_vs_ref_geometry"]
        report["MSE_vs_ref_geometry"] = report["holdout"]["MSE_vs_ref_geometry"]
        report["n_holdout_frames"] = report["holdout"]["n_frames"]
        report["qg_mass"] = report["holdout"]["qg_mass"]
        report["deterministic_passes"] = report["holdout"]["deterministic_passes"]
        report["finite"] = report["holdout"]["finite"]
        report["min_A19_pos"] = report["holdout"]["min_A19_pos"]

    if args.split in ("train", "both"):
        tr_ids = set(trained_ids)
        packed = pack(z, singer, T, qg, tr_ids)
        # D5-comparable: same mean-trained-embedding protocol as holdout
        tr_mean = eval_split(model, dev, packed, mean_emb)
        # trainer-protocol reference: per-singer embeddings
        tr_persp = eval_split(model, dev, packed, None)
        report["train"] = {
            "protocol_mean_emb": tr_mean,
            "protocol_per_singer_emb": tr_persp,
            "n_train_speakers": len(tr_ids),
        }
        if args.split == "both":
            report["generalization_gap"] = {
                "holdout_qg_L1": report["holdout"]["L1_qg_weighted"],
                "train_qg_L1_mean_emb": tr_mean["L1_qg_weighted"],
                "ratio_holdout_over_train": round(
                    report["holdout"]["L1_qg_weighted"]
                    / max(1e-12, tr_mean["L1_qg_weighted"]), 4),
                "protocol": "both sides mean-trained-singer-embedding "
                            "(fair D5 comparison)",
            }

    with open(f"{args.out}/gate_holdout.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return


if __name__ == "__main__":
    main()
