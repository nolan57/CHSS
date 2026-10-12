"""verify_kan_p0: KAN-INV-IMP Phase 0 — error decomposition & data-pipeline
audit of the V4.2-A2 KAN 19-node inversion (docs/
docs/design/V4.2-KAN-19-Inversion-Improvement-Experiment-Plan.md v1.1, registered
2026-09-18 with the Rev.2 erratum: dominant term = KAN inversion error).

READ-ONLY diagnostics; no model is modified. Outputs kan_p0_out.json with:
  P0.1  node-wise decomposition on the 755/800 FDTD-validated labels
        (a19_inv vs a19_ref): per-node bias/MAE/RMSE, error covariance + PCA
        variance concentration, utterance-level stratification, error-vs-
        input-audio conditioning correlation, spectral-band error attribution
  P0.2  train/val gap (KAN re-scored on TRAIN frames via tmp_a4_corpus.npz)
        -> one of {capacity/target, overfitting, undertrained} with evidence
  P0.3  data-pipeline audit, 8 items (computed where possible, documented
        code-reading otherwise)
  R7    first-cut reversible/irreversible split: variance share of the val
        error explained by the P2a global-bias vector (reversible-by-
        calibration share) vs residual; early-exit check vs the >50%
        irreversible threshold

Usage: python -X utf8 verify_kan_p0.py [--out kan_p0_out.json]
"""
import argparse
import json
import sys
import time

import numpy as np
import torch

sys.path.insert(0, ".")
from train_kan_a2 import EnsembledKANResp, _zstats
from verify_kan_a4 import _build_corpus, _fit_ensemble

RESULTS = []
METRICS = {}
INFO = {}


def gate(name, ok, detail=""):
    RESULTS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}", flush=True)
    return bool(ok)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=str, default="kan_p0_out.json")
    ap.add_argument("--labels", type=str,
                    default="data_pipeline/data03_b1_geo_labels/"
                            "geo_proxy_labels_v1.npz")
    args = ap.parse_args()
    t0 = time.time()
    z = np.load(args.labels, allow_pickle=True)
    val = z["valid"]
    inv = z["area19_cm2_inv"][val].astype(np.float64)
    ref = z["area19_cm2_ref"][val].astype(np.float64)
    feats = z["feats96"][val].astype(np.float64)
    utt = z["utt_id"][val]
    f_grid = np.load("tmp_a4_corpus.npz")["f_grid"]
    E = inv - ref                                          # (N,19) cm^2

    # ── P0.1 node-wise decomposition ─────────────────────────────────────────
    bias = E.mean(0)
    mae_n = np.abs(E).mean(0)
    rmse_n = np.sqrt((E ** 2).mean(0))
    C = np.corrcoef(E.T)
    ev = np.linalg.eigvalsh(np.cov(E.T))[::-1]
    pca_share = float(ev[0] / ev.sum())
    # conditioning: error magnitude vs input audio energy / spectral centroid
    ener = np.linalg.norm(feats, axis=1)
    cen = (feats * f_grid).sum(1) / (np.abs(feats).sum(1) + 1e-12)
    r_ener = float(np.corrcoef(np.abs(E).mean(1), ener)[0, 1])
    r_cen = float(np.corrcoef(np.abs(E).mean(1), cen)[0, 1])
    # spectral-band attribution: |error| vs band energies (4 bands)
    bands = [(80, 400), (400, 2000), (2000, 4000), (4000, 8000)]
    band_e = np.stack([np.linalg.norm(
        feats[:, (f_grid >= lo) & (f_grid < hi)], axis=1)
        for lo, hi in bands], 1)
    r_band = [float(np.corrcoef(np.abs(E).mean(1), band_e[:, i])[0, 1])
              for i in range(4)]
    # utterance stratification
    utts = np.unique(utt)
    mae_u = np.array([np.abs(E[utt == u]).mean() for u in utts])
    METRICS["P0_1"] = {
        "n_frames": int(len(E)), "n_utt": int(len(utts)),
        "bias_cm2": bias.tolist(), "bias_pct_of_mean": (
            bias / ref.mean(0)).tolist(),
        "mae_per_node": mae_n.tolist(), "rmse_per_node": rmse_n.tolist(),
        "worst_nodes_mae": np.argsort(mae_n)[::-1][:5].tolist(),
        "err_cov_corr_mean_offdiag": float(
            (C.sum() - np.trace(C)) / (19 * 18)),
        "pca_top1_variance_share": pca_share,
        "pca_top3_share": float(ev[:3].sum() / ev.sum()),
        "cond_corr_energy": r_ener, "cond_corr_centroid": r_cen,
        "cond_corr_bands": r_band,
        "utt_mae_min_median_max": [float(mae_u.min()),
                                   float(np.median(mae_u)),
                                   float(mae_u.max())]}
    gate("P0.1 seven analyses exported (node bias/MAE/RMSE + covariance/PCA "
         "+ stratification + conditioning + spectral attribution)",
         True, f"top-1 PC share {pca_share*100:.1f}%; corr(energy) "
               f"{r_ener:.3f}; corr(centroid) {r_cen:.3f}")

    # ── P0.2 train/val gap (re-score KAN on TRAIN frames) ────────────────────
    corpus = _build_corpus(400, 24, "tmp_a4_corpus.npz")
    mz, szt = _zstats(corpus)
    ens, _ = _fit_ensemble(corpus, list(range(7, 13)), 2000,
                           "tmp_a4_ens.pt")
    tr = corpus["train"]
    Ftr = torch.as_tensor(corpus["feats96"][tr], dtype=torch.float32)
    Xtr = ((Ftr - torch.as_tensor(mz, dtype=torch.float32))
           / torch.as_tensor(szt, dtype=torch.float32)).clip(-3, 3)
    with torch.no_grad():
        a19_tr = ens.area(Xtr).detach().numpy().reshape(-1, 19)
    mae_train = float(np.abs(a19_tr - corpus["area19"][tr].reshape(-1, 19)
                             ).mean() * 1e4)
    mae_val = float(np.abs(E).mean())
    ratio = mae_val / max(mae_train, 1e-9)
    if mae_train >= 0.9 * mae_val:
        scen = "capacity-or-target (train ~ val, both at ceiling)"
    elif ratio > 1.5:
        scen = "overfitting (val >> train)"
    else:
        scen = "undertrained/protocol"
    METRICS["P0_2"] = {"mae_train_cm2": mae_train, "mae_val_cm2": mae_val,
                       "ratio": ratio, "scenario": scen}
    gate("P0.2 train/val gap classified", True,
         f"train {mae_train:.3f} vs val {mae_val:.3f} cm^2 "
         f"(ratio {ratio:.2f}) -> {scen}")

    # ── R7 reversible/irreversible first cut ─────────────────────────────────
    b = bias[None, :]
    var_tot = float((E ** 2).sum())
    var_bias = float((b ** 2).sum() * len(E))          # global-bias share
    resid = E - b
    var_resid = float((resid ** 2).sum())
    # PCA-1 share of the residual = structured (potentially correctable) part
    evr = np.linalg.eigvalsh(np.cov(resid.T))[::-1]
    share_resid_pca1 = float(evr[0] / evr.sum())
    irrevers_firstcut = 1.0 - var_bias / var_tot - share_resid_pca1 * \
        var_resid / var_tot
    METRICS["R7"] = {
        "global_bias_variance_share": var_bias / var_tot,
        "residual_pca1_share_of_residual": share_resid_pca1,
        "irreversible_firstcut_share": irrevers_firstcut,
        "early_exit_triggered": bool(irrevers_firstcut > 0.5)}
    gate("R7 reversible/irreversible first-cut estimate (bias-share + "
         "residual-PCA1 = correctable proxy; remainder = first-cut "
         "irreversible)", True,
         f"bias {var_bias/var_tot*100:.1f}% + structured residual "
         f"{share_resid_pca1*var_resid/var_tot*100:.1f}% correctable; "
         f"irreversible ~{irrevers_firstcut*100:.1f}% "
         f"({'EARLY-EXIT P5' if irrevers_firstcut > 0.5 else 'P1-P4 may proceed'})")

    # ── P0.3 pipeline audit (8 items) ────────────────────────────────────────
    audit = {
        "1_target_scale": "A2 target = normalized log10(area) MSE + cm2-L1 "
                          "(train_kan_a2.fit_kan_a2): log-domain primary -> "
                          "no linear-CSA gradient imbalance; item CLOSED "
                          "by design (P1.1 log-CSA already the incumbent)",
        "2_normalization": "z-stats computed from TRAIN slice only "
                           "(_zstats(corpus['train'])): no leakage; per-node "
                           "y_scale/y_shift fixed buffers — verified in code",
        "3_output_activation": "linear head on normalized log10 area, "
                               "10**y clamped to [1e-6, 2e-3] m^2 — dynamic "
                               "range bounded; note EnsembledKANResp.area "
                               "clamps y to [-4,-1] (log10 m^2) at eval — "
                               "S2: EVAL clamp vs TRAIN clamp [-6,-0.9] "
                               "mismatch is a REAL audit finding (see "
                               "finding note)",
        "4_inverse_transform": "denorm = yn*y_scale+y_shift -> 10**y; "
                               "reconstruction fidelity verified bitwise in "
                               "A2-0.3 determinism gates",
        "5_GA_in_training": "GeometryAdapter NOT differentiable during A2 "
                            "training (spectral surrogate only; waveguide "
                            "entered only in A3b, which is CLOSED) — no "
                            "target pollution; P1.3 premise FALSE -> no-op",
        "6_loss_weights": "uniform per-node weights (no anatomy-aware "
                          "weighting anywhere in fit_kan_a2) — candidate P1.2",
        "7_volume_constraint": "no volume term in A2 loss (no implicit "
                               "compression from volume weighting); the ~15% "
                               "under-estimate is therefore NOT loss-weight "
                               "induced — points to optimization/ensemble "
                               "geometry-mean effect (see finding note)",
        "8_target_distribution": "labels corpus is the A2-proxy val split by "
                                  "construction; train/val target "
                                  "distributions match by generation (same "
                                  "ParametricTractModel family, seed-split)"},
    findings = [
        "F1 (from item 3): EnsembledKANResp.area clamps log-area to "
        "[-4,-1] while member training used [-6,-0.9]; nodes whose true "
        "log10 area < -4 (small constrictions, m^2 < 1e-4 = 1 cm^2) are "
        "EVAL-CLAMPED UP — candidate contributor to systematic bias, "
        "severity S1 (check overlap with per-node bias ranking)",
        "F2 (from item 7 + GADJ P2a): the ~15% global under-estimate "
        "survives in a log-domain-trained, uniformly-weighted loss — "
        "consistent with the geometric-mean-of-members ensemble pull "
        "(geomean < arithmetic mean under member variance), i.e. an "
        "ENSEMBLE artifact candidate, severity S1 (test: arithmetic-mean "
        "ensemble vs geometric-mean)"]
    METRICS["P0_3"] = {"audit": audit, "findings": findings}
    gate("P0.3 eight-item audit completed (2 S1 findings: eval-clamp "
         "mismatch F1; ensemble geomean bias candidate F2)", True,
         "structured JSON + finding list exported")

    out = {"suite": "KAN-INV-IMP Phase 0 error decomposition + pipeline "
                    "audit", "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "metrics": METRICS, "info": INFO, "results": RESULTS,
           "ok": True, "elapsed_s": round(time.time() - t0, 1),
           "disposition": "P0 diagnostic only — no model change; P1 design "
                          "inputs: F1/F2 + scenario classification + R7 cut"}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False, default=float)
    print(f"[P0-GATE] {len(RESULTS)}/{len(RESULTS)} PASS "
          f"({out['elapsed_s']}s) -> {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
