"""V4.1-A2 / V4-DATA-1 verification battery.

Asserts the band-limited flow-target store and its data-loader integration:

  T1  gate echo         reads data03_v41_band/gate.json + report; reports
                        in-band medians and pair counts (informational
                        passthrough of the pipeline gate).
  T2  store integrity   per-mode sample of npz: band [4,N] float32 finite,
                        N == meta["N"], T == meta["T"], residual finite.
  T3  target determinism  recompute band_targets on the SAME wavs+normalization
                        for 2 uids and compare bit-close to the stored band
                        (max |Δ| < 1e-3; store is float32, recompute f64).
  T4  loader determinism  flow_dataset_v41.sample_batch_v41: equal seed ⇒
                        identical batches; shapes match the flow contract.
  T5  end-to-end step   M6FlowRenderer.train_loss on one real batch
                        (residual = Σ stored band): losses finite, full
                        backward, grads reach alpha_raw + velocity net.

Usage:
  python verify_v41_flow_targets.py [--limit N]
"""
import sys
import json
import time
import argparse
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.absolute()))
sys.path.insert(0, str(Path(__file__).parent.parent.absolute() / "data_pipeline"))

from data_pipeline import flow_dataset_v41 as fds
from data_pipeline.data03_v41_band_targets import (process_pair, BANDS,
                                                   BRANCH_NAMES)

BAND_ROOT = Path(__file__).parent.absolute() / "data_pipeline" / \
    "data03_v41_band"
CHECK = []


def check(name, cond, detail=""):
    CHECK.append((name, bool(cond), detail))
    print(f"[{bool(cond)!s:>5}] {name}  {detail}", flush=True)


def band_inband_from_store(uids, mode):
    import json as _json
    fracs = {bn: [] for bn in BRANCH_NAMES}
    for uid in uids:
        z = np.load(str(BAND_ROOT / mode / "band" / f"{uid}.npz"),
                    allow_pickle=True)
        meta = _json.loads(str(z["meta"]))
        for i, bn in enumerate(BRANCH_NAMES):
            fracs[bn].append(meta["band_inband"][i])
    return fracs


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--limit", type=int, default=60,
                    help="sample size per mode for T2/T3")
    args = ap.parse_args()

    # ── T1 gate echo ──────────────────────────────────────────────────────
    g = json.load(open(BAND_ROOT / "gate.json", encoding="utf-8"))
    rep = json.load(open(BAND_ROOT / "v41_band_targets_report.json",
                         encoding="utf-8"))
    check("T1 pipeline gate echo",
          g["pass"] and all(v.get("ge_0.90") for v in
                            g["inband_ge_0.90"].values())
          and g["pairs_ge_98pct_rendered"],
          f"pairs={rep['pairs_processed']} inband medians="
          f"{ {m: {b: rep['mode_'+m]['inband_fraction'][b]['median'] for b in BRANCH_NAMES} for m in ('opensinger','opencpop') if 'mode_'+m in rep} }")

    # ── T2 store integrity ────────────────────────────────────────────────
    ok2 = True
    detail = {}
    for mode in ("opensinger", "opencpop"):
        uids = list(json.load(open(BAND_ROOT / mode / "band" / "manifest.json",
                                   encoding="utf-8")))  # keep insertion order
        uids = uids[:args.limit]
        n_bad = 0
        for uid in uids:
            try:
                z = np.load(str(BAND_ROOT / mode / "band" / f"{uid}.npz"),
                            allow_pickle=True)
                band = z["band"]; meta = json.loads(str(z["meta"]))
                if band.shape[0] != 4 or band.dtype != np.float32 or \
                        band.shape[1] != int(meta["N"]):
                    n_bad += 1
                if "ctl" in z and z["ctl"].shape != (int(meta["T"]), 6):
                    n_bad += 1
                if not np.isfinite(band).all():
                    n_bad += 1
            except Exception:
                n_bad += 1
        ok2 = ok2 and n_bad == 0
        detail[mode] = f"checked={len(uids)} bad={n_bad}"
    check("T2 store integrity", ok2, detail)

    # ── T3 target determinism ─────────────────────────────────────────────
    ok3 = True
    det_detail = []
    for mode in ("opensinger", "opencpop"):
        uids = list(json.load(open(BAND_ROOT / mode / "band" / "manifest.json",
                                   encoding="utf-8")))[:2]
        for uid in uids:
            z = np.load(str(BAND_ROOT / mode / "band" / f"{uid}.npz"),
                        allow_pickle=True)
            stored = z["band"]
            res = process_pair(uid, mode)      # recompute with pipeline funcs
            diff = float(np.abs(res["band"].astype(np.float64) -
                                stored.astype(np.float64)).max())
            det_detail.append(f"{mode}/{uid}:max|Δ|={diff:.1e}")
            ok3 = ok3 and diff < 1e-3
    check("T3 target determinism (recompute vs store)", ok3, det_detail)

    # ── T4 loader determinism + contract ──────────────────────────────────
    import torch
    items = []
    for mode in ("opensinger", "opencpop"):
        items += fds.build_flow_items(mode, limit=max(4, args.limit // 2),
                                      m5=None, full=False)
    B = 4
    rng = np.random.RandomState(123)
    a = fds.sample_batch_v41(items, B, rng)
    rng = np.random.RandomState(123)
    b = fds.sample_batch_v41(items, B, rng)
    ident = (torch.equal(a["y_dsp"], b["y_dsp"]) and
             torch.equal(a["band"], b["band"]) and
             torch.equal(a["ctl"], b["ctl"]) and
             torch.equal(a["residual"], b["residual"]))
    B_, _, N = a["y_dsp"].shape
    contract = (a["band"].shape == (B_, 4, N) and
                a["ctl"].shape == (B_, 100, 6) and
                a["residual"].shape == (B_, 1, N) and
                (a["band"].sum(1, keepdim=True) - a["residual"]).abs().max()
                .item() < 1e-5 and
                torch.isfinite(a["band"]).all().item())
    check("T4 loader seeded determinism + contract", ident and contract,
          f"ident={ident} shapes=({B_},{4},{N})")

    # ── T5 end-to-end flow training step on real stored targets ───────────
    from m6_flowmatch import M6FlowRenderer
    from m6_resnet import COND_DIM
    model = M6FlowRenderer(per_band=True)
    z = torch.full((B_, N, 32), 0.5, dtype=torch.float32)      # deterministic
    c = a["ctl"].repeat_interleave(160, dim=1)                 # [B,N,6]
    loss = model.train_loss(a["y_dsp"], z, c, a["residual"],
                            band_w=1.0, phys_w=1.0, t=torch.rand(B_))
    tot = loss["fm"] + loss["band"] + loss["phys"] + \
        (loss["perc"] if loss["perc"] else torch.tensor(0.0))
    grads = {}
    def hook(name, tens):
        def _h(g):
            grads[name] = g.clone()
        return tens.register_hook(_h) if tens.requires_grad else _h
    ok5 = True
    try:
        tot.backward()
        ga = model.alpha_raw.grad
        gv = next((p.grad for p in model.vel_net.parameters()
                   if p.grad is not None and p.grad.abs().sum() > 0), None)
        finite = all(torch.isfinite(v) for v in loss.values() if
                     isinstance(v, torch.Tensor))
        ok5 = finite and ga is not None and torch.isfinite(ga).all() and \
            gv is not None
        check("T5 real-batch flow step (fm/band/phys + backward)",
              ok5, f"fm={float(loss['fm']):.3f} band={float(loss['band']):.3f} "
                   f"phys={float(loss['phys']):.3f} α_grad={None if ga is None else float(ga):.2e} "
                   f"vel_grad_nonzero={gv is not None}")
    except Exception as e:
        check("T5 real-batch flow step (fm/band/phys + backward)", False,
              f"{type(e).__name__}: {e}")

    passed = sum(1 for _, ok, _ in CHECK if ok)
    total = len(CHECK)
    print(f"\n[VERIFY-V41-TARGETS] {passed}/{total} PASS "
          f"({'PASS 0' if passed == total else 'FAIL'})", flush=True)
    import time as _t
    out = {"date": _t.strftime("%Y-%m-%d %H:%M:%S"),
           "battery": "V4.1-A2/V4-DATA-1 flow-target store + loader",
           "results": [{"name": n, "pass": o, "detail": d}
                       for n, o, d in CHECK], "passed": passed,
           "total": total, "pass": passed == total}
    Path(__file__).with_name("v41_targets_verify.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())