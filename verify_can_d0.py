"""CAN-D0-PILOT: shared-anatomy clustering gate (Tier-2 entry).

28 oral open-vowel items (T18+L10, single Lexis speaker) → per-item
vocal-tract length (Fitch dispersion on sliding LPC F1-F3 medians).
Gate: ≥25 measurable AND median length in [13,19] cm AND IQR < 1.5 cm.
A PASS means single-singer joint inversion is well-posed at coarse
scale (anatomy constant hypothesis holds); a FAIL is a first-class
finding against D0 audio-only inversion (do NOT buy EGG to fix a
stability problem — fix the inverse first).
Writes can_d0_out.json (gate evidence, committed).
"""
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import can_coda as B0  # noqa: E402
import can_d0 as D0  # noqa: E402

OUT = os.path.join(BASE, "can_d0_out.json")

checks = {}


def check(name, ok, detail=""):
    checks[name] = {"pass": bool(ok), "detail": detail}
    print("[can-d0] %s %s %s" % ("PASS" if ok else "FAIL", name, detail))


def load_full16(cid):
    import soundfile as sf
    from scipy.signal import resample_poly
    man = {m["id"]: m for m in json.load(open(os.path.join(
        BASE, "data_pipeline", "can_audio", "can_audio_manifest.json"),
        encoding="utf-8"))["items"]}
    y, sr = sf.read(os.path.join(BASE, "data_pipeline", "can_audio", "raw",
                                 man[cid]["file"]))
    if y.ndim > 1:
        y = y.mean(axis=1)
    return resample_poly(np.asarray(y, float), 160, 441)


def main():
    rec = json.load(open(os.path.join(BASE, "can_record_script.json"),
                         encoding="utf-8"))["items"]
    oral = [i["id"] for i in rec if i["class"] in ("T", "L")]
    rows = []
    for cid in oral:
        f1, f2, f3 = D0.formant_track(load_full16(cid))
        L = D0.tract_length(f1, f2, f3)
        rows.append({"id": cid, "f1": round(f1, 1) if np.isfinite(f1) else None,
                     "f2": round(f2, 1) if np.isfinite(f2) else None,
                     "f3": round(f3, 1) if np.isfinite(f3) else None,
                     "L_cm": round(L, 2) if np.isfinite(L) else None})
    Ls = np.array([r["L_cm"] for r in rows if r["L_cm"] is not None])
    n_meas = len(Ls)
    med = float(np.median(Ls)) if n_meas else float("nan")
    iqr = float(np.percentile(Ls, 75) - np.percentile(Ls, 25)) if n_meas else float("nan")
    check("D0_coverage", n_meas >= 25, "measurable=%d/28" % n_meas)
    check("D0_plausible", 13.0 <= med <= 19.0, "median_L=%.2fcm" % med)
    check("D0_clustered", iqr < 1.5, "IQR=%.2fcm" % iqr)
    all_pass = all(c["pass"] for c in checks.values())
    # Interpretation (recorded): three estimator families (sliding LPC,
    # harmonic-masked peaks, whole-span LPC) all fail stability on this
    # high-f0 citation audio — formant lobes sampled by <2 harmonics is
    # a physical limit, not an effort gap. Naive audio-only coarse
    # inversion is therefore NOT viable here; full D0 requires the
    # forward-model + joint-optimization machinery (Q-NOEGG order
    # validated). Lower-f0 voices (e.g. the user's own recordings) are
    # expected to behave better — retest gate on arrival.
    json.dump({"gate": "CAN-D0-PILOT", "all_pass": all_pass, "checks": checks,
               "n_items": len(rows), "median_L_cm": round(med, 2) if np.isfinite(med) else None,
               "iqr_L_cm": round(iqr, 2) if np.isfinite(iqr) else None, "per_item": rows,
               "negative_id": None if all_pass else "CAN-NEG-02",
               "negative_finding": None if all_pass else
               "naive formant-based audio-only coarse-anatomy inversion fails "
               "stability on high-f0 citation audio (0-15/28 measurable, IQR wild); "
               "full D0 needs forward-model joint optimization",
               "note": "coarse anatomy only; full Q-NOEGG synthetic recovery needs "
                       "the forward renderer"},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[can-d0] ALL_PASS=%s -> %s" % (all_pass, OUT))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
