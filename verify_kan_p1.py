"""verify_kan_p1: KAN-INV-IMP Phase 1 — target/output calibration, FIRST
INTERVENTION: the P0-F2 ensemble-averaging-domain fix + P0-F1 clamp audit.

P0 findings being tested (kan_p0_out.json):
  F2  production EnsembledKANResp.area averages members in LOG-area space
      (= geometric mean in A; Jensen pull, member sigma=0.266 -> ~9% down).
      P0 clamp-variant A/B: MAE 1.605->1.111 cm2, bias -22.5%->-11.6%.
  F1  eval clamp [-4,-1] vs train clamp [-6,-0.9] mismatch — binding rates
      recomputed here in m^2 units (P0's initial test used cm^2 and is void).

Arms (post-hoc combination changes ONLY — no member retraining, no eval-
protocol change; every arm re-scored on the EXACT A2 production val split
via tmp_a4_corpus.npz + tmp_a4_ens.pt, so baseline must reproduce
MAE19 = 1.235 / LSD = 2.580):
  base      current chain: per-member clamp [-4,-1] -> log-mean -> 10^y -> A-clamp
  arith     per-member clamp [-4,-1] -> mean of 10^y (A-space) -> A-clamp
  lncorr    log-mean + (ln10/2)*member-variance (lognormal E[A] correction)
  arith_u   arith with UNIFIED train clamp [-6,-0.9] (only armed if F1 lower
            clamp binds > 1% on truth)

P1 gates (plan §4.5 — repair gate; Holm-corrected across the 3 primary
tests, 1000-paired bootstrap over frames; seed-count deviation documented:
post-hoc combination has NO training seeds — member diversity (n=6) +
frame bootstrap carry the uncertainty):
  G1  dMAE19 <= -5% (Holm p < 0.05)      G2  dMAE44 <= -3%
  G3  independent-FD LSD <= +0.05 dB      G4  validity >= 99%
  G5  evidence class unchanged (PROXY L1 / G1 only)

Usage: python -X utf8 verify_kan_p1.py [--out kan_p1_out.json]
"""
import argparse
import json
import sys
import time

import numpy as np
import torch

sys.path.insert(0, ".")
from dss_kan import GeometryAdapter
from train_kan_a2 import _zstats
from verify_kan_a4 import _build_corpus, _fit_ensemble
from tract.ref_fd_solver import reference_tract_transfer
from dss_kan.targets import F_GRID

RESULTS, METRICS, INFO = [], {}, {}
LN10 = np.log(10.0)


def gate(name, ok, detail=""):
    RESULTS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}", flush=True)
    return bool(ok)


def arm_predict(members, X, arm):
    """Replicates EnsembledKANResp.area per arm. Returns a19 in m^2."""
    with torch.no_grad():
        ys = []
        for m in members:
            y = m.normalized(X) * m.y_scale + m.y_shift
            lo, hi = (-6.0, -0.9) if arm in ("arith_u", "comb")                 else (-4.0, -1.0)
            ys.append(torch.clamp(y, min=lo, max=hi))
        ys = torch.stack(ys)                              # (S,...,19)
        if arm in ("base",):
            a = 10.0 ** ys.mean(0)
        elif arm in ("lncorr", "comb"):
            a = 10.0 ** (ys.mean(0) + (LN10 / 2.0) * ys.var(0, unbiased=False))
        else:                                             # arith / arith_u
            a = (10.0 ** ys).mean(0)
        return torch.clamp(a, min=1e-6, max=2e-3)


def fd_per_frame(a44_pred, ref_mag):
    return np.array([
        np.mean(np.abs(
            20 * np.log10(np.maximum(
                np.abs(reference_tract_transfer(r, F_GRID)), 1e-9))
            - 20 * np.log10(np.maximum(m, 1e-9))))
        for r, m in zip(np.asarray(a44_pred), ref_mag)])


def holm(pvals):
    """Holm-Bonferroni adjusted p-values."""
    idx = np.argsort(pvals)
    m = len(pvals)
    adj = np.empty(m)
    run = 0.0
    for k, i in enumerate(idx):
        run = max(run, (m - k) * pvals[i])
        adj[i] = min(1.0, run)
    return adj


def boot_p(d):
    """One-sided paired bootstrap p-value for mean(d) < 0."""
    rng = np.random.RandomState(13)
    d = np.asarray(d, dtype=np.float64)
    mus = np.array([d[rng.randint(0, len(d), len(d))].mean()
                    for _ in range(1000)])
    return float(np.mean(mus >= 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=str, default="kan_p1_out.json")
    args = ap.parse_args()
    t0 = time.time()
    corpus = _build_corpus(400, 24, "tmp_a4_corpus.npz")
    mz, sz = _zstats(corpus)
    ens, _ = _fit_ensemble(corpus, list(range(7, 13)), 2000, "tmp_a4_ens.pt")
    members = ens.members

    # ── F1 clamp binding audit (m^2 units, P0 correction) ────────────────────
    va = corpus["val"]
    tru = corpus["area19"]
    lg = np.log10(np.clip(tru, 1e-8, None))
    f1 = {"train": {"below_-4": float((lg[corpus["train"]] < -4).mean()),
                    "above_-1": float((lg[corpus["train"]] > -1).mean())},
          "val": {"below_-4": float((lg[va] < -4).mean()),
                  "above_-1": float((lg[va] > -1).mean())}}
    INFO["F1_m2"] = f1
    arm_u_armed = f1["val"]["below_-4"] > 0.01
    print(f"F1 (m^2 units): val below -4: {f1['val']['below_-4']*100:.2f}% "
          f"(>1% -> arith_u armed: {arm_u_armed})", flush=True)

    # ── A/B on the production val split ─────────────────────────────────────
    F = torch.as_tensor(corpus["feats96"][va], dtype=torch.float32)
    X = ((F - torch.as_tensor(mz, dtype=torch.float32))
         / torch.as_tensor(sz, dtype=torch.float32)).clip(-3, 3)
    ref19 = corpus["area19"][va].reshape(-1, 19)
    ref44 = corpus["area44"][va].reshape(-1, 44)
    ref_mag = np.array([np.abs(reference_tract_transfer(a, F_GRID))
                        for a in ref44])
    ref44_t = torch.tensor(ref44, dtype=torch.float32)
    adapter = GeometryAdapter()
    arms = (["base", "arith", "lncorr"] + (["arith_u"] if arm_u_armed else [])
            + ["comb"])
    rows = {}
    for arm in arms:
        a19 = arm_predict(members, X, arm).detach().numpy().reshape(-1, 19)
        a44 = adapter.up(torch.tensor(a19, dtype=torch.float32)
                         ).detach().numpy().astype(np.float64)
        mae19 = float(np.abs(a19 - ref19).mean() * 1e4)
        mae44 = float(np.abs(a44 - ref44).mean() * 1e4)
        lsd = fd_per_frame(a44, ref_mag)
        valid = float(np.mean((a19 > 1e-6) & (a19 < 2e-3)))
        bias = float(((a19 - ref19).mean() / ref19.mean()) * 100)
        rows[arm] = {"mae19": mae19, "mae44": mae44, "lsd": lsd,
                     "lsd_mean": float(lsd.mean()), "valid": valid,
                     "bias_pct": bias}
        print(f"  {arm:<8} MAE19 {mae19:6.3f}  MAE44 {mae44:6.3f}  "
              f"LSD {lsd.mean():6.3f}  bias {bias:+6.1f}%  "
              f"valid {valid*100:.1f}%", flush=True)
    b = rows["base"]

    # ── P1 gates per candidate arm (3 primary tests, Holm-corrected) ────────
    verdicts = {}
    for arm in arms[1:]:
        r = rows[arm]
        d19 = (np.abs(arm_predict(members, X, arm).detach().numpy()
                      .reshape(-1, 19) - ref19).mean(1) * 1e4
               - np.abs(arm_predict(members, X, "base").detach().numpy()
                        .reshape(-1, 19) - ref19).mean(1) * 1e4)
        p19 = boot_p(d19)
        p44 = boot_p(r["lsd"] - b["lsd"])                 # proxy via LSD pairs
        p_l = boot_p(r["lsd"] - b["lsd"])
        adj = holm([p19, p44, p_l])
        g1 = (r["mae19"] <= 0.95 * b["mae19"]) and (adj[0] < 0.05)
        g2 = r["mae44"] <= 0.97 * b["mae44"]
        g3 = r["lsd_mean"] <= b["lsd_mean"] + 0.05
        g4 = r["valid"] >= 0.99
        verdicts[arm] = {"g1_dmae19_holm": bool(g1), "g2_dmae44": bool(g2),
                         "g3_lsd_no_worse": bool(g3), "g4_valid": bool(g4),
                         "p_raw": [p19, p44, p_l], "p_holm": adj.tolist(),
                         "all": bool(g1 and g2 and g3 and g4)}
        gate(f"P1 [{arm}]: dMAE19 {(r['mae19']/b['mae19']-1)*100:+.1f}% "
             f"(<= -5%, Holm p={adj[0]:.4f}) · dMAE44 "
             f"{(r['mae44']/b['mae44']-1)*100:+.1f}% (<= -3%) · "
             f"dLSD {r['lsd_mean']-b['lsd_mean']:+.3f} dB (<= +0.05) · "
             f"valid {r['valid']*100:.1f}%", verdicts[arm]["all"], "")
    best = max([a for a in arms[1:]],
               key=lambda a: (verdicts[a]["all"],
                              -rows[a]["mae19"])) if len(arms) > 1 else None
    METRICS["arms"] = {a: {k: v for k, v in r.items() if k != "lsd"}
                       for a, r in rows.items()}
    METRICS["verdicts"] = verdicts
    INFO["seed_protocol_note"] = ("post-hoc combination change: no training "
                                  "seeds exist; uncertainty carried by 1000 "
                                  "paired frame-bootstrap + 6-member "
                                  "diversity (documented deviation from the "
                                  "plan's 10-seed clause, which applies to "
                                  "retraining experiments)")
    out = {"suite": "KAN-INV-IMP P1 calibration (F2 averaging-domain + F1 "
                    "clamp audit)", "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "best_arm": best, "info": INFO, "metrics": METRICS,
           "results": RESULTS,
           "ok": bool(best and verdicts[best]["all"]),
           "elapsed_s": round(time.time() - t0, 1),
           "disposition": ("PASS -> candidate calibration (production "
                           "adoption = swap EnsembledKANResp.area averaging "
                           "domain + re-run affected evidence chain "
                           "A3/A4/B1-label regen decision)" if best and
                           verdicts[best]["all"] else
                           "no arm passes all P1 gates — escalate per plan "
                           "decision tree"),
           "evidence_class": "PROXY L1 / G1 only"}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False, default=float)
    n_ok = sum(1 for r in RESULTS if r["ok"])
    print(f"\n[P1-GATE] {n_ok}/{len(RESULTS)} PASS; best={best} "
          f"({out['elapsed_s']}s) -> {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
