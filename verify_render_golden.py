# -*- coding: utf-8 -*-
"""verify_render_golden.py - golden render baseline (DSS counterpart of
CHIMERA's golden tests + CHIMERA_BLESS=1 re-bless workflow).

Any change to the canonical render chain must change this hash. If a change
is INTENDED (a new canonical source, geometry, or envelope), re-bless with:

    python -X utf8 verify_render_golden.py --bless

Blessing renders TWICE and refuses to write unless both runs are bit-identical
(the same two-run rule CHIMERA uses for cargo test re-blessing). A normal run
renders once and compares against golden/render_baseline.json; the wav itself
is not committed (git policy: *.wav stays local).

Usage:
  python -X utf8 verify_render_golden.py
  python -X utf8 verify_render_golden.py --bless
Exit 0 = PASS / blessed, 1 = FAIL. Writes verify_render_golden_out.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
GOLDEN = os.path.join(ROOT, "golden", "render_baseline.json")

# The canonical script: Cantonese syllables through the yueding/012 constraint
# render stack (m onset + ei rising + h + ou). Fixed seed, fixed base F0.
SCRIPT = [
    {"onset": "m", "final": "a", "tone": 1},
    {"onset": "n", "final": "ei", "tone": 5},
    {"onset": "h", "final": "ou", "tone": 2},
]
BASE_F0 = 340.0
SENTENCE_ID = "GOLDEN_CANONICAL"


def _canonical_voice():
    """The voice the baseline blesses, named so that a re-bless states its
    intended change (D-YUE-03: female L3 carriers, identity tract 0.145 m)."""
    import hashlib
    from pathlib import Path
    import render_sentence_runtime as R
    carrier = Path(ROOT) / R.L3F_CARRIER
    return {
        "decision": "D-YUE-03",
        "tract_len_m": R.CANONICAL_TRACT_LEN,
        "carrier": R.L3F_CARRIER,
        "carrier_sha16": (hashlib.sha256(carrier.read_bytes()).hexdigest()[:16]
                          if carrier.exists() else None),
    }


def render_once():
    from render_sentence_runtime import build_sentence, render_sentence
    import numpy as np
    traj = build_sentence(SCRIPT, base_f0=BASE_F0, sentence_id=SENTENCE_ID)
    y, buf, _state = render_sentence(traj)
    y = np.asarray(y, dtype=np.float64).reshape(-1)
    y32 = y.astype(np.float32)
    sha = hashlib.sha256(y32.tobytes()).hexdigest()
    stats = {
        "sha256_float32": sha,
        "n_samples": int(y32.size),
        "sample_rate": int(buf.sample_rate),
        "duration_s": round(float(y32.size) / float(buf.sample_rate), 6),
        "peak": round(float(abs(y32).max()), 6),
        "rms": round(float((y32.astype(np.float64) ** 2).mean() ** 0.5), 6),
    }
    return stats, y32


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bless", action="store_true",
                    help="re-bless the baseline (renders twice, requires bit-identical)")
    ap.add_argument("--out", default=os.path.join(ROOT, "verify_render_golden_out.json"))
    args = ap.parse_args()
    t0 = time.time()
    os.makedirs(os.path.dirname(GOLDEN), exist_ok=True)

    if args.bless:
        s1, y1 = render_once()
        s2, y2 = render_once()
        if s1["sha256_float32"] != s2["sha256_float32"]:
            print("FAIL BLESS: two runs differ -> engine is not deterministic")
            print("  run1", s1["sha256_float32"])
            print("  run2", s2["sha256_float32"])
            return 1
        payload = {
            "schema": 1,
            "gate": "canonical render golden baseline",
            "blessed_utc": datetime.now(timezone.utc).isoformat(),
            "script": SCRIPT,
            "base_f0": BASE_F0,
            "sentence_id": SENTENCE_ID,
            "determinism": "two-run bit-identical at bless time",
            "canonical_voice": _canonical_voice(),
            "sound_change": ("C1 compound-final dynamic trajectories "
                             "(R-10 owner ACCEPT 2026-12-16; ei/ou in this "
                             "script; 8-final declaration in "
                             "render_sentence_runtime.C1_COMPOUND_FINALS)"),
            **s1,
        }
        with open(GOLDEN, "w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, indent=1)
        ok, detail = True, "blessed %s" % s1["sha256_float32"][:16]
    else:
        if not os.path.exists(GOLDEN):
            print("FAIL: %s missing; run --bless first" % GOLDEN)
            return 1
        base = json.load(open(GOLDEN, encoding="utf-8"))
        got, _ = render_once()
        ok = got["sha256_float32"] == base["sha256_float32"]
        detail = ("%s vs golden %s" % (got["sha256_float32"][:16],
                                       base["sha256_float32"][:16]))
        voice_live = _canonical_voice()
        voice_named = base.get("canonical_voice") == voice_live
        payload = {
            "schema": 1,
            "gate": "canonical render golden baseline",
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "golden_blessed_utc": base.get("blessed_utc"),
            "expected": base,
            "got": got,
            "canonical_voice_live": voice_live,
            "canonical_voice_matches_blessed": voice_named,
            "PASS": ok,
        }
        if not voice_named:
            detail += (" | canonical voice differs from the blessed one "
                       "(carrier or length changed)")
        if not ok:
            detail += " | intended change? re-bless with --bless and say why in the commit"

    payload.setdefault("elapsed_s", round(time.time() - t0, 3))
    if args.bless:
        payload["PASS"] = True
        payload["detail"] = detail
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, indent=1)
    print(("PASS " if ok else "FAIL ") + detail)
    print("evidence ->", args.out)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
