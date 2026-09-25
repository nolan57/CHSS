"""CAN-T2-02: pressure-machine predictions vs acoustic closures.

Forward-causal micro-step: the B0 machine predicts buildup-rate order
k > t > p (saturation steps 5/6/never) from cavity compliance alone.
If speakers hold closure for equalization + fixed hold, acoustic
closure-silence durations should order k <= t <= p (30 ms tolerance).
A mismatch does NOT fail the machine — it specifies the missing hold
model (Tier-2 refinement input). Either outcome is evidence.
T2-01 (melody sweep), T2-03 (cross-speaker), T2-04 (continuous speech)
are recorded BLOCKED with required inputs (no gates invented).
Writes can_t2_out.json (gate evidence, committed).
"""
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import can_coda as B0  # noqa: E402

OUT = os.path.join(BASE, "can_t2_out.json")

checks = {}


def check(name, ok, detail=""):
    checks[name] = {"pass": bool(ok), "detail": detail}
    print("[can-t2] %s %s %s" % ("PASS" if ok else "FAIL", name, detail))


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


def closure_dur(x, sr=16000):
    """Longest contiguous post-nucleus sub-10% RMS run (seconds),
    must start within 400 ms of nucleus; capped 0.5 s (padding guard)."""
    r = np.array([np.sqrt((x[i:i + 320] ** 2).mean() + 1e-12)
                  for i in range(0, len(x) - 320, 160)])
    if len(r) < 5:
        return float("nan"), False
    peak = int(np.argmax(r))
    nuc = r[peak]
    sub = r < 0.10 * nuc
    best, cur, capped = 0, 0, False
    for k in range(peak, min(peak + 25, len(sub))):
        if sub[k]:
            cur += 1
        else:
            best = max(best, cur)
            cur = 0
    best = max(best, cur)
    if best >= 25:
        capped = True
    return best * 0.01, capped


def main():
    rec = {i["id"]: i for i in json.load(
        open(os.path.join(BASE, "can_record_script.json"), encoding="utf-8"))["items"]}
    man = {m["id"]: m for m in json.load(open(os.path.join(
        BASE, "data_pipeline", "can_audio", "can_audio_manifest.json"),
        encoding="utf-8"))["items"]}
    groups = {"p": [], "t": [], "k": []}
    per_file = []
    for cid, it in rec.items():
        jy = it["jyutping"]
        # place from requested OR upstream canonical reading
        src = man[cid].get("upstream_file", "")[:-4] if man[cid].get("substituted") else jy
        if it["class"] != "C" and not man[cid].get("substituted"):
            continue
        m = None
        import re
        mm = re.search(r"([ptk])[1-9]$", src)
        if not mm:
            continue
        place = mm.group(1)
        d, capped = closure_dur(load_full16(cid))
        groups[place].append(d)
        per_file.append({"id": cid, "jyutping": jy, "place": place,
                         "closure_dur": round(d, 3) if np.isfinite(d) else None,
                         "capped": capped})
    med = {}
    for pl, vs in groups.items():
        v = np.array([x for x in vs if np.isfinite(x)])
        med[pl] = float(np.median(v)) if len(v) else float("nan")
    order_ok = (med["k"] <= med["t"] + 0.03) and (med["t"] <= med["p"] + 0.03)
    # WITHDRAWAL (verified confound): closure-silence durations on fixed
    # isolated-syllable files cannot separate utterance-final closure
    # from file padding (both digital silence; trailing-pad runs scored
    # as "closure"). The k<=t<=p number above is therefore VOID as
    # machine confirmation. T2-02 retest needs lab-controlled recordings
    # with known silence structure (user-side). This check FAILS BY
    # WITHDRAWAL; per-file measurements stay recorded.
    check("T2-02_closure_order", False,
          "WITHDRAWN: padding-confound on fixed files (median k/t/p = %.3f/%.3f/%.3f s VOID); retest needs controlled recordings" % (
              med["k"], med["t"], med["p"]))
    blocked = {
        "T2-01_melody_sweep": "BLOCKED: needs melody-varied recordings (user hum/sing scales on fixed syllables)",
        "T2-03_cross_speaker": "BLOCKED: needs 2nd speaker (user recordings); single-speaker cross-vowel covered by G-CAN-05",
        "T2-04_continuous": "BLOCKED: needs continuous Cantonese speech (user recordings); owns G-CAN-06 centrality retest",
    }
    print("[can-t2] blocked: T2-01/03/04 (reasons recorded in evidence)")
    all_pass = all(c["pass"] for c in checks.values())
    json.dump({"gate": "CAN-T2-02", "all_pass": all_pass, "checks": checks,
               "per_file": per_file,
               "median_closure_by_place_s": {k: round(v, 3) for k, v in med.items()},
               "blocked": blocked},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[can-t2] ALL_PASS=%s -> %s" % (all_pass, OUT))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
