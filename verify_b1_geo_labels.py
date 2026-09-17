"""verify_b1_geo_labels: V4.2-B1 FDTD-validated geometry label gate suite.

Validates the B1 artifact produced by
``data_pipeline/data03_b1_geometry_labels.py``:

  * schema / checksum integrity;
  * >= 500 FDTD-validated geometry annotations;
  * every validated row A16-B clean, finite, in-window, with the FDTD
    consistency rule satisfied;
  * per-utterance metadata completeness;
  * Z_resonance supervision input contract ([log10(area19), u, p] -> 21 ch);
  * independent re-render of a deterministic sample (FDTD reproducibility);
  * evidence-class declaration (PROXY, ladder L1, G1 only).

Usage:
  python -X utf8 verify_b1_geo_labels.py \
      --artifact data_pipeline/data03_b1_geo_labels/geo_proxy_labels_v1.npz \
      --manifest data_pipeline/data03_b1_geo_labels/manifest_v1.json \
      --ccache tmp_a4_corpus.npz --out verify_b1_geo_labels_out.json
"""
import argparse
import hashlib
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_pipeline.data03_b1_geometry_labels import (             # noqa: E402
    F1_MAX, F1_MIN, FDTD_CHAIN_LSD_LIMIT, GEO_WINDOW_M2,
    render_frame, sha256_16)
from verify_kan_a4 import (                                       # noqa: E402
    CHAIN_FREQS, C5_BAND, _build_corpus, _chain_env, band_lsd_c5)

RESULTS = []
METRICS = {}
INFO = {}

REQUIRED_KEYS = [
    "feats96", "area19_cm2_ref", "area19_cm2_inv", "area44_cm2_ref",
    "area44_cm2_inv", "u", "p", "a16b_ref", "a16b_inv", "fdtd_finite",
    "fdtd_f1_hz", "fdtd_lsd_c5_db", "inv_geo_mae_cm2",
    "inv_chain_lsd_c5_db", "utt_id", "utt_name", "frame_idx", "split",
    "valid", "units_area", "evidence"]
META_KEYS = ["utt_id", "utt_name", "frame_idx", "split"]
MIN_VALIDATED = 500
RERENDER_N = 8


def gate(name, ok, detail=""):
    RESULTS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(f"  [{'FAIL' if not ok else 'PASS'}] {name}  {detail}", flush=True)
    return bool(ok)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact", type=str,
                    default="data_pipeline/data03_b1_geo_labels/"
                            "geo_proxy_labels_v1.npz")
    ap.add_argument("--manifest", type=str,
                    default="data_pipeline/data03_b1_geo_labels/"
                            "manifest_v1.json")
    ap.add_argument("--ccache", type=str, default="tmp_a4_corpus.npz")
    ap.add_argument("--out", type=str, default="verify_b1_geo_labels_out.json")
    args = ap.parse_args()

    t_start = time.time()
    print("DSS V4.2-B1 FDTD-validated geometry label gate suite", flush=True)
    ok = True

    # ── B1-0 artifact integrity ──────────────────────────────────────────────
    print("B1-0  artifact + schema integrity")
    exist = os.path.isfile(args.artifact) and os.path.isfile(args.manifest)
    ok &= gate("B1-0.1 artifact + manifest exist", exist,
               f"{args.artifact} / {args.manifest}")
    if not exist:
        _write(args, ok)
        return 0 if ok else 1

    z = np.load(args.artifact, allow_pickle=True)
    with open(args.manifest, encoding="utf-8") as fh:
        man = json.load(fh)
    missing = [k for k in REQUIRED_KEYS if k not in z.files]
    ok &= gate("B1-0.2 artifact schema complete", not missing,
               f"missing={missing or 'none'}")

    sha = sha256_16(args.artifact)
    ok &= gate("B1-0.3 checksum matches manifest",
               sha == man.get("sha256_16") and
               man.get("artifact") == os.path.basename(args.artifact),
               f"recomputed={sha} manifest={man.get('sha256_16')}")

    n = int(z["area19_cm2_ref"].shape[0])
    valid = z["valid"].astype(bool)
    n_valid = int(valid.sum())
    ok &= gate("B1-0.4 >= 500 FDTD-validated annotations",
               n_valid >= MIN_VALIDATED,
               f"n_validated={n_valid} (of {n}) >= {MIN_VALIDATED}")
    ok &= gate("B1-0.5 manifest counts agree",
               int(man.get("n_validated", -1)) == n_valid and
               int(man.get("n_candidates", -1)) == n,
               f"n_candidates={n} n_validated={n_valid}")

    # ── B1-1 validation semantics ────────────────────────────────────────────
    print("B1-1  validation semantics (per validated row)")
    ref = z["area44_cm2_ref"]
    finite = np.isfinite(ref).all(axis=1)
    in_win = ((ref >= GEO_WINDOW_M2[0] * 1e4).all(axis=1)
              & (ref <= GEO_WINDOW_M2[1] * 1e4).all(axis=1))
    a16b_r = z["a16b_ref"].astype(bool)
    fdtf = z["fdtd_finite"].astype(bool)
    lsd = z["fdtd_lsd_c5_db"]
    f1h = z["fdtd_f1_hz"]
    f1_ok = np.isfinite(f1h) & (f1h >= F1_MIN) & (f1h <= F1_MAX)
    cons_ok = np.isfinite(lsd) & (lsd <= FDTD_CHAIN_LSD_LIMIT)
    rule = a16b_r & fdtf & f1_ok & cons_ok
    ok &= gate("B1-1.1 validated rows satisfy the stored rule",
               bool((rule[valid]).all()),
               f"violations={int((~rule[valid]).sum()) if valid.any() else 0}")
    ok &= gate("B1-1.2 validated rows finite + in A16-B window",
               bool(finite[valid].all() and in_win[valid].all()),
               f"finite={bool(finite[valid].all())} "
               f"in_window={bool(in_win[valid].all())}")
    ok &= gate("B1-1.3 validated FDTD LSD <= "
               f"{FDTD_CHAIN_LSD_LIMIT} dB",
               bool((lsd[valid] <= FDTD_CHAIN_LSD_LIMIT).all()),
               f"max={float(lsd[valid].max()):.2f} dB "
               f"median={float(np.median(lsd[valid])):.2f} dB")
    ok &= gate("B1-1.4 validated first formant in "
               f"[{F1_MIN:.0f},{F1_MAX:.0f}] Hz",
               bool(f1_ok[valid].all()),
               f"range=[{float(f1h[valid].min()):.0f},"
               f"{float(f1h[valid].max()):.0f}] Hz")

    # ── B1-2 metadata + contract ─────────────────────────────────────────────
    print("B1-2  metadata + Z_resonance supervision contract")
    for k in META_KEYS:
        col = z[k]
        present = all(bool(str(v).strip()) for v in col)
        ok &= gate(f"B1-2.1 metadata '{k}' complete", present,
                   f"n_missing={sum(1 for v in col if not str(v).strip())}")
    utt_ids = np.unique(z["utt_id"])
    per_utt = {int(u["utt_id"]): int(u["n_frames"])
               for u in man.get("per_utterance", [])}
    ok &= gate("B1-2.2 per-utterance manifest covers all annotations",
               set(int(u) for u in utt_ids) <= set(per_utt),
               f"n_utterances={len(utt_ids)} manifest={len(per_utt)}")
    ok &= gate("B1-2.3 utterance coverage >= 10",
               len(utt_ids) >= 10, f"n_utterances={len(utt_ids)}")

    units = str(z["units_area"])
    a19_m2 = np.clip(z["area19_cm2_ref"] / 1e4, 1e-6, None)
    u = z["u"]
    p = z["p"]
    ch21 = np.concatenate([np.log10(a19_m2), u[:, None], p[:, None]], axis=1)
    ok &= gate("B1-2.4 units declared cm^2 + 21-ch contract finite",
               units == "cm^2" and ch21.shape[1] == 21
               and bool(np.isfinite(ch21).all()),
               f"units={units} ch={ch21.shape[1]} "
               f"finite={bool(np.isfinite(ch21).all())}")

    evd = str(z["evidence"])
    ok &= gate("B1-2.5 evidence class declared PROXY/L1",
               "PROXY" in evd and "L1" in evd
               and "NEVER ground truth" in evd, evd[:64] + "...")

    inv_ok = (np.isfinite(z["inv_geo_mae_cm2"]).all()
              and np.isfinite(z["inv_chain_lsd_c5_db"]).all())
    ok &= gate("B1-2.6 inversion metadata present + finite", bool(inv_ok),
               f"a16b_inv_frac={float(z['a16b_inv'].mean()):.3f}")

    # ── B1-3 independent re-render reproducibility ───────────────────────────
    print("B1-3  independent FDTD re-render of a deterministic sample")
    vidx = np.flatnonzero(valid)
    step = max(1, len(vidx) // RERENDER_N)
    sample = vidx[::step][:RERENDER_N]
    bad = 0
    for i in sample:
        a44 = ref[i] / 1e4
        env, frq, fin, f1h2, _ = render_frame(a44)
        cenv = _chain_env(a44)
        lsd2 = (band_lsd_c5(env, frq, cenv, CHAIN_FREQS)
                if fin else float("inf"))
        if not (fin and abs(lsd2 - float(lsd[i])) <= 1e-3
                and abs(f1h2 - float(f1h[i])) <= 1e-6):
            bad += 1
    ok &= gate("B1-3.1 re-render reproduces FDTD finite+lsd+f1",
               bad == 0, f"n_sample={len(sample)} mismatches={bad}")

    # ── B1-4 corpus determinism (label geometry is reproducible) ─────────────
    print("B1-4  label geometry determinism vs A2 corpus cache")
    try:
        corpus = _build_corpus(400, 24, args.ccache)
        match = True
        for s in utt_ids:
            m = z["utt_id"] == s
            tids = z["frame_idx"][m]
            if not (np.array_equal(z["area44_cm2_ref"][m],
                                   corpus["area44"][int(s)][tids] * 1e4)
                    and np.array_equal(z["area19_cm2_ref"][m],
                                       corpus["area19"][int(s)][tids] * 1e4)):
                match = False
                break
        ok &= gate("B1-4.1 label geometry bit-matches corpus", match,
                   f"n_utterances={len(utt_ids)}")
    except Exception as exc:                          # noqa: BLE001
        ok &= gate("B1-4.1 label geometry bit-matches corpus", False,
                   f"corpus unavailable: {exc}")

    METRICS["b1"] = {
        "n_candidates": n, "n_validated": n_valid,
        "validated_fraction": round(float(valid.mean()), 4),
        "fdtd_lsd_c5_median_db": round(float(np.median(lsd[valid])), 4),
        "fdtd_lsd_c5_max_db": round(float(lsd[valid].max()), 4),
        "a16b_ref_fraction": round(float(a16b_r.mean()), 4),
        "a16b_inv_fraction": round(float(z["a16b_inv"].mean()), 4),
        "inv_geo_mae_cm2_mean": round(float(z["inv_geo_mae_cm2"].mean()), 4),
        "inv_chain_lsd_c5_db_mean": round(
            float(z["inv_chain_lsd_c5_db"].mean()), 4),
        "n_utterances": int(len(utt_ids)),
        "rerender_sample": int(len(sample)), "rerender_mismatches": int(bad),
    }
    INFO["c5_band_hz"] = list(C5_BAND)
    INFO["artifact_sha256_16"] = sha
    INFO["reproduce"] = ("python -X utf8 verify_b1_geo_labels.py "
                         f"--artifact {args.artifact} --manifest {args.manifest} "
                         f"--ccache {args.ccache} --out {args.out}")

    _write(args, ok, t_start)
    return 0 if ok else 1


def _write(args, ok, t_start=0.0):
    n_pass = sum(1 for r in RESULTS if r["ok"])
    out = {"suite": "V4.2-B1", "ok": bool(ok),
           "elapsed_s": round(time.time() - t_start, 1),
           "passed": n_pass, "total": len(RESULTS),
           "results": RESULTS, "metrics": METRICS, "info": INFO,
           "evidence": ("PROXY geometry annotation (ladder L1, G1 supporting); "
                        "consume with valid/A16-B flags; NEVER ground truth")}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(f"[B1-GATE] {n_pass}/{len(RESULTS)} "
          f"{'PASS' if ok else 'FAIL'}, elapsed {time.time()-t_start:.1f}s "
          f"-> {args.out}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
