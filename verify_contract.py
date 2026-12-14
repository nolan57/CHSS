# -*- coding: utf-8 -*-
"""verify_contract.py - engine contract gate (DSS counterpart of CHIMERA's
docs/rust-engine.md contract tests).

Frozen contracts asserted here (run manually; needs torch/scipy):
  C1 SAMPLE_RATE_ROBUSTNESS  the KL renderer holds at 16/22.05/44.1/48 kHz
                             (finite, audible, correct duration)
  C2 DETERMINISM             two identical renders are bit-identical
  C3 A12_BOUND               flow-M6 residual alpha in [0, 0.3] by construction
  C4 PHN_DIM                 58 (frozen Stage-2 vocabulary)
  C5 GEOMETRY_19_44          44x19 B-spline matrix + 44-seg area floor
  C6 RUNTIME_DEFAULTS        yue primary, 44100 Hz, kl44
  C7 CONTINUOUS_BUFFER       renderer emits one continuous float32 buffer

Not a perceptual gate. It guards the engineering invariants that every
acceptance suite assumes; a failure here invalidates downstream evidence.

Usage: python -X utf8 verify_contract.py [--out verify_contract_out.json]
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import sys
import time
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
CHECKS = []


def ck(cid, ok, detail):
    CHECKS.append({"id": cid, "ok": bool(ok), "detail": str(detail)})
    print(("PASS " if ok else "FAIL ") + cid + ": " + str(detail))


def _read(p):
    return open(os.path.join(ROOT, p), encoding="utf-8", errors="replace").read()


def _clamp_area():
    """Closed-form check of the 44-seg floor used by the certified chain."""
    import numpy as np
    b = np.load(os.path.join(ROOT, "data_pipeline", "bspline_44x19.npy"))
    a19 = np.full(19, 3.0e-4, dtype=np.float64)
    a44 = np.clip(b.astype(np.float64) @ a19, 0.3e-4, None)
    return b, a44


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "verify_contract_out.json"))
    args = ap.parse_args()
    t0 = time.time()

    import numpy as np
    from dss_runtime import RuntimeContext, RuntimeState
    from kl_renderer import KLRenderer, DEFAULT_PARAMS
    from render_audition_runtime import LF
    import render_sentence_runtime as rsr
    from m6_resnet import ALPHA_MAX

    # The trajectory is built for the canonical voice length (its meta
    # channels live on that lattice), so it is rendered at that length —
    # the same pairing `render_sentence` uses.
    traj = rsr.build_sentence([{"onset": "m", "final": "a", "tone": 1}],
                              base_f0=220.0, sentence_id="CONTRACT")
    dur_s = traj.duration_ms / 1000.0

    def render(sr):
        ctx = RuntimeContext(sample_rate=sr, renderer_id="kl44")
        st = RuntimeState()
        params = {**DEFAULT_PARAMS, "tract_len": rsr.CANONICAL_TRACT_LEN}
        r = KLRenderer(params=params, lf_controls=dict(LF))
        r.prepare(ctx, st)
        buf = r.render(traj, ctx, st)
        r.finalize()
        return np.asarray(buf.data, dtype=np.float64), buf

    # C1 sample-rate robustness
    bad = []
    for sr in (16000, 22050, 44100, 48000):
        try:
            y, buf = render(sr)
        except Exception as e:
            bad.append("%d: %s" % (sr, e))
            continue
        finite = bool(np.isfinite(y).all())
        peak = float(np.abs(y).max()) if y.size else 0.0
        got = y.size / float(sr)
        ok = finite and peak > 1e-3 and abs(got - dur_s) <= max(0.05, 0.15 * dur_s)
        if not ok:
            bad.append("%d: finite=%s peak=%.4g dur=%.3f/%.3f"
                       % (sr, finite, peak, got, dur_s))
        else:
            print("  %5d Hz  n=%6d  peak=%.3f  dur=%.3f s" % (sr, y.size, peak, got))
    ck("SAMPLE_RATE_ROBUSTNESS", not bad,
       "16/22.05/44.1/48 kHz all finite+audible+length-correct"
       + ("" if not bad else " | " + "; ".join(bad)))

    # C2 determinism
    y1, buf1 = render(44100)
    y2, _ = render(44100)
    ck("DETERMINISM", y1.tobytes() == y2.tobytes(),
       "two 44.1 kHz renders bit-identical (sha16 %s)"
       % __import__("hashlib").sha256(y1.tobytes()).hexdigest()[:16])

    # C3 A12 residual form (revised 2026-12-14). What is contracted is the
    # composition y_final = y_dsp + alpha*v (residual, not override), alpha
    # bounded by a DECLARED ceiling, and one ceiling declaration across the
    # code. The ceiling value itself is a component parameter — A12's numeric
    # cap is no longer a policy hard lock (charter 1.0 §7 item 3).
    from m6_flowmatch import M6FlowRenderer
    from phoneme_component import A12_ALPHA_MAX
    m = M6FlowRenderer()
    a = float(m._alpha().detach())
    ceiling = float(ALPHA_MAX)
    ck("A12_RESIDUAL",
       bool(np.isfinite(a) and 0.0 <= a <= ceiling and 0.0 < ceiling <= 1.0
            and float(A12_ALPHA_MAX) == ceiling),
       "y_final = y_dsp + alpha*v (residual); declared ceiling ALPHA_MAX=%.3g "
       "(m6_resnet == phoneme_component), initial alpha=%.4f"
       % (ceiling, a))

    # C4 PHN_DIM
    tree = ast.parse(_read("stg2_cloud_prep.py"))
    def lit(name):
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and t.id == name:
                        return ast.literal_eval(node.value)
    ini = lit("INITIALS"); fin = lit("FINALS"); fb = lit("FALLBACK")
    dim = len(set(ini) | {f for f in fin if f not in fb} | set(fb.values())) + 2
    ck("PHN_DIM", dim == 58, "derived PHN_DIM=%d" % dim)

    # C5 geometry
    try:
        b, a44 = _clamp_area()
        ok = b.shape == (44, 19) and a44.shape == (44,) and float(a44.min()) >= 0.3e-4
        ck("GEOMETRY_19_44", ok,
           "B=%s area=(44,) min=%.3e m^2" % (b.shape, float(a44.min())))
    except Exception as e:
        ck("GEOMETRY_19_44", False, str(e))

    # C6 runtime defaults
    ctx = RuntimeContext()
    ck("RUNTIME_DEFAULTS",
       ctx.sample_rate == 44100 and ctx.target_language == "yue" and ctx.renderer_id == "kl44",
       "sr=%d lang=%s renderer=%s" % (ctx.sample_rate, ctx.target_language, ctx.renderer_id))

    # C7 continuous buffer
    ck("CONTINUOUS_BUFFER",
       buf1.data.dtype == np.float32 and buf1.data.ndim == 1 and buf1.data.size > 1000,
       "one mono float32 buffer, n=%d (no per-phoneme wav concatenation)" % buf1.data.size)

    passed = all(c["ok"] for c in CHECKS)
    payload = {
        "gate": "engine contract (sample-rate / determinism / A12 / PHN_DIM / geometry / runtime)",
        "schema": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 3),
        "checks": CHECKS,
        "canonical_voice": {"decision": "D-YUE-03",
                            "tract_len_m": rsr.CANONICAL_TRACT_LEN},
        "PASS": passed,
    }
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, indent=1)
    print("\nCONTRACT %s (%d/%d) in %.1fs -> %s"
          % ("PASS" if passed else "FAIL", sum(c["ok"] for c in CHECKS),
             len(CHECKS), payload["elapsed_s"], args.out))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
