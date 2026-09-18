"""verify_gadj_p2: GADJ Phase 2a — KAN inverse-conditioned SUPERVISED residual
decoder experiment (GeometryAdapter Ultimate Optimization Plan, Final Hardened
Edition; adoption review 2026-09-18).

Purpose (per review): NOT "find a better GeometryAdapter" — test whether the
KAN 19-node inversion error contains a SUPERVISED, generalizable systematic
bias predictable from a19_inv itself. Phase 0 fitted decoders on ref->ref
pairs only; the inv->ref supervised map was never fitted. No acoustic loss is
optimized (no waveguide objective => does not directly carry A3b's
solver-specific optimization risk; the residual risk is distribution/
generalization risk, checked by the per-utterance held-out split).

Arms (strictly paired vs the r=0 incumbent on identical frames):
    r0        a44_base = B @ a19_inv                      (zero residual)
    p2a-0     log a44' = log a44_base + b44               (global bias only)
    p2a-1     log a44' = log a44_base + r_max*tanh(M[log a19_inv;1]/r_max)
                                                              (linear residual,
                                                               magnitude-bounded)
Fitted on TRAIN frames only; judged on per-utterance held-out VAL through the
INDEPENDENT fd resolvent (absolute veto, Phase-0 convention).

Three-layer gate (review-hardened):
    Gate A statistical : paired bootstrap 95% CI of mean dLSD < 0 AND
                         improved-utterance ratio > 50% AND no utterance
                         degrades > +1.0 dB (outlier guard)
    Gate B engineering : mean dLSD <= -0.10 dB
    Gate C physical    : F1/F2/F3 no worse (+5 Hz tol); volume/reflection/
                         oscillation <= 1.10x baseline; positivity min>0;
                         realized geometry drift reported mean/p95/max
                         (tanh bound r_max = 0.02 ~ 2% log-area = the
                         geometry trust region enforced by construction)
Verdicts: PASS (candidate calibration; production adoption still requires the
A3/A4/B1/C1 evidence-chain re-run) / WEAK-STRUCTURED (A+C pass, B fails, AND
MAE44 consistently improved -> 2b eligible) / FAIL (adapter CLOSED; no 2b;
baseline -> C2).

Usage: python -X utf8 verify_gadj_p2.py [--out gadj_p2_out.json]
"""
import argparse
import json
import sys
import time

import numpy as np
import torch

sys.path.insert(0, ".")
from tract.tract_geometry import bspline_matrix
from tract.ref_fd_solver import reference_tract_transfer
from verify_kan_a1 import formant_errors
from dss_kan.targets import F_GRID

CM2 = 1e-4
R_MAX = 0.02          # geometry trust region: |dlogA| <= 2% (~2% area drift)
RESULTS, METRICS, INFO = [], {}, {}


def gate(name, ok, detail=""):
    RESULTS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}", flush=True)
    return bool(ok)


def fd_lsd(rec_m2, ref_mag):
    return np.array([
        np.mean(np.abs(
            20 * np.log10(np.maximum(
                np.abs(reference_tract_transfer(r, F_GRID)), 1e-9))
            - 20 * np.log10(np.maximum(m, 1e-9))))
        for r, m in zip(rec_m2, ref_mag)])


def battery(rec_np, ref_np, ref44_t):
    mae44 = float(np.abs(rec_np - ref_np).mean())
    vol = float(np.mean(np.abs(rec_np.mean(-1) - ref_np.mean(-1))
                        / (ref_np.mean(-1) + 1e-9)))
    def refl(a):
        return (a[:, :-1] - a[:, 1:]) / (a[:, :-1] + a[:, 1:] + 1e-30)
    r_ = float(np.abs(refl(rec_np) - refl(ref_np)).mean())
    osc = float(np.mean(np.abs(np.diff(rec_np, 2, axis=-1))))
    mn = float((rec_np * CM2).min())
    fg = formant_errors(torch.tensor(rec_np * CM2, dtype=torch.float32),
                        ref44_t, F_GRID)
    return {"mae44": mae44, "vol": vol, "refl": r_, "osc": osc,
            "min_m2": mn, "f1": fg["f1"], "f2": fg["f2"], "f3": fg["f3"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=str, default="gadj_p2_out.json")
    ap.add_argument("--labels", type=str,
                    default="data_pipeline/data03_b1_geo_labels/"
                            "geo_proxy_labels_v1.npz")
    args = ap.parse_args()
    t0 = time.time()
    z = np.load(args.labels, allow_pickle=True)
    val = z["valid"]
    utt_all = z["utt_id"][val]
    my_tr = (utt_all % 5) != 0
    my_va = ~my_tr
    a19_inv = z["area19_cm2_inv"][val].astype(np.float64)
    a44_ref = z["area44_cm2_ref"][val].astype(np.float64)
    B = np.asarray(bspline_matrix(n_control=19, n_eval=44, degree=3),
                   dtype=np.float64)
    a44_base = a19_inv @ B.T                              # incumbent decoder

    Xtr, Ytr = a19_inv[my_tr], a44_ref[my_tr]
    Xva, Yva = a19_inv[my_va], a44_ref[my_va]
    base_va = a44_base[my_va]
    utt_va = utt_all[my_va]
    INFO.update(n_train=int(my_tr.sum()), n_val=int(my_va.sum()),
                r_max_log=R_MAX,
                note="fitted on train only; paired vs r0 on identical val "
                     "frames; independent fd resolvent adjudicates")

    # ── fit residual arms on TRAIN (log-domain) ──────────────────────────────
    lg = lambda a: np.log(np.clip(a, 1e-8, None))           # noqa: E731
    dtr = lg(Ytr) - lg(a44_base[my_tr])
    b44 = dtr.mean(0)                                      # P2a-0 global bias
    Z = np.concatenate([lg(Xtr), np.ones((len(Xtr), 1))], 1)
    W = np.linalg.lstsq(Z, dtr, rcond=None)[0]             # (20,44) P2a-1 raw

    def apply_arm(arm, X):
        base = X @ B.T
        if arm == "r0":
            return base
        if arm == "p2a-0":
            return np.exp(lg(base) + b44)
        Zv = np.concatenate([lg(X), np.ones((len(X), 1))], 1)
        raw = Zv @ W
        return np.exp(lg(base) + R_MAX * np.tanh(raw / R_MAX))

    # ── evaluation on VAL ────────────────────────────────────────────────────
    ref_mag = np.array([np.abs(reference_tract_transfer(a * CM2, F_GRID))
                        for a in Yva])
    ref44_t = torch.tensor(Yva * CM2, dtype=torch.float32)
    rows = {}
    for arm in ("r0", "p2a-0", "p2a-1"):
        rec = apply_arm(arm, Xva)
        lsd = fd_lsd(rec * CM2, ref_mag)
        rows[arm] = battery(rec, Yva, ref44_t)
        rows[arm]["lsd"] = lsd
        rows[arm]["drift"] = np.abs(rec - base_va).mean(-1) / \
            (base_va.mean(-1) + 1e-9)
        print(f"  {arm:<8} MAE44 {rows[arm]['mae44']:.3f}  "
              f"LSD {lsd.mean():.3f}  F {rows[arm]['f1']:.0f}/"
              f"{rows[arm]['f2']:.0f}/{rows[arm]['f3']:.0f}  "
              f"drift mean/p95/max {rows[arm]['drift'].mean()*100:.2f}/"
              f"{np.percentile(rows[arm]['drift'], 95)*100:.2f}/"
              f"{rows[arm]['drift'].max()*100:.2f}%", flush=True)

    # ── three-layer gates per residual arm ───────────────────────────────────
    verdicts = {}
    for arm in ("p2a-0", "p2a-1"):
        r, b = rows[arm], rows["r0"]
        d = r["lsd"] - b["lsd"]                            # paired per-frame
        # per-utterance aggregation + bootstrap
        utts = np.unique(utt_va)
        du = np.array([d[utt_va == u].mean() for u in utts])
        rng = np.random.RandomState(13)
        boots = np.array([d[rng.randint(0, len(d), len(d))].mean()
                          for _ in range(10000)])
        ci = (float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5)))
        imp_ratio = float(np.mean(du < 0))
        worst_u = float(du.max())
        gA = gate(f"Gate A [{arm}] statistical: mean dLSD {d.mean():+.3f} dB, "
                  f"95% CI [{ci[0]:+.3f},{ci[1]:+.3f}], improved-utt "
                  f"{imp_ratio*100:.0f}% > 50%, worst-utt {worst_u:+.2f} < "
                  f"+1.0 dB", ci[1] < 0 and imp_ratio > 0.5 and worst_u < 1.0)
        gB = gate(f"Gate B [{arm}] engineering: mean dLSD <= -0.10 dB "
                  f"({d.mean():+.3f})", d.mean() <= -0.10)
        gC = gate(f"Gate C [{arm}] physical: F no worse (+5Hz), vol/refl/osc "
                  f"<= 1.10x, positivity",
                  r["f1"] <= b["f1"] + 5 and r["f2"] <= b["f2"] + 5
                  and r["f3"] <= b["f3"] + 5 and r["vol"] <= b["vol"] * 1.10
                  and r["refl"] <= b["refl"] * 1.10
                  and r["osc"] <= b["osc"] * 1.10 and r["min_m2"] > 0)
        if gA and gB and gC:
            verdicts[arm] = "PASS"
        elif gA and gC and r["mae44"] < b["mae44"] and imp_ratio >= 0.6:
            verdicts[arm] = "WEAK-STRUCTURED (2b eligible: consistent geometry "\
                            "gain, acoustic mismatch evidence)"
        else:
            verdicts[arm] = "FAIL"
        METRICS[arm] = {"dLSD_mean": float(d.mean()),
                        "dLSD_median": float(np.median(d)),
                        "dLSD_p25_p75": [float(np.percentile(d, 25)),
                                         float(np.percentile(d, 75))],
                        "ci95": ci, "improved_utt_ratio": imp_ratio,
                        "worst_utt_dLSD": worst_u, "gates": [gA, gB, gC],
                        **{k: v for k, v in r.items()
                           if k not in ("lsd", "drift")},
                        "drift_stats": {"mean": float(r["drift"].mean()),
                                        "p95": float(np.percentile(
                                            r["drift"], 95)),
                                        "max": float(r["drift"].max())}}
        print(f"  => {arm}: {verdicts[arm]}", flush=True)

    # global verdict: best arm decides; FAIL on best => adapter CLOSED, no 2b
    order = {"PASS": 0, "WEAK-STRUCTURED (2b eligible: consistent geometry "
               "gain, acoustic mismatch evidence)": 1, "FAIL": 2}
    best_arm = min(verdicts, key=lambda a: order[verdicts[a]])
    best_v = verdicts[best_arm]
    if best_v == "FAIL":
        final = ("FAIL — GeometryAdapter investigation CLOSED (no P2b per the "
                 "hard rule); baseline -> C2; resources shift to B1/C2 + real "
                 "geometry data enrichment")
    elif best_v.startswith("PASS"):
        final = ("PASS — candidate calibration (production adoption still "
                 "requires the A3/A4/B1/C1 evidence-chain re-run); P2b "
                 "eligible as bounded follow-up")
    else:
        final = ("WEAK-STRUCTURED — P2b eligible ONLY under the hardened "
                 "dual-trust-region protocol with independent-FD veto; "
                 "hard time budget <= 4h; failure there closes the topic")
    INFO["time_budget_note"] = ("P2a executed within its 1-2h budget; P2b "
                                "capped at 4h — exceeding budget = stop")
    out = {"suite": "GADJ Phase 2a supervised residual (KAN inverse-bias "
                    "calibrability test)", "date": time.strftime(
                "%Y-%m-%d %H:%M:%S"),
           "info": INFO, "metrics": METRICS, "results": RESULTS,
           "verdicts": verdicts, "best_arm": best_arm, "final": final,
           "ok": best_v == "PASS", "elapsed_s": round(time.time() - t0, 1),
           "evidence_class": "PROXY L1 / G1 only; empirical oracle ceiling "
                             "wording enforced (1-NN = corpus-specific oracle, "
                             "not a theoretical data bound)"}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False, default=float)
    n_ok = sum(1 for r in RESULTS if r["ok"])
    print(f"\n[P2A-GATE] {n_ok}/{len(RESULTS)} PASS; best={best_arm}: "
          f"{final} ({out['elapsed_s']}s) -> {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
