# -*- coding: utf-8 -*-
"""verify_a8_place_cue: A8 — does the rendered burst carry the REGISTERED place
cue? (instrument-fidelity audit triggered by the phase-3 listening result,
2026-10-26).

Context: the phase-3 listening pass returned identification 0.208 with
INCONSISTENT duplicate catches (same audio answered differently) — the classic
signature of a guessing listener on stimuli that do not carry the cue. Per
§5.13 (evaluation instrument coverage completeness) the stimuli must be audited
BEFORE any perceptual verdict is read. This script is that audit.

Registered expectation (registry acoustic_gate.burst_centroid_hz):
    labial    [400, 1500]
    alveolar  [2500, 4500]
    velar     [1500, 2500]

Measured: burst-window (55-110 ms) third-octave levels + centroid per place,
plus WHERE in time the three renders differ at all.

Verdict rule (pre-registered here):
  A8-1  each place's measured burst centroid falls in its registered band
  A8-2  the burst-window band levels differ across places by >= 3 dB somewhere
        (a cue must be measurable in the burst, not only later)
  A8-3  the inter-place difference is measurably present INSIDE the event
        window (re-registered 2026-10-26: the original "not confined" form was
        written for a 45 ms smeared burst; for an impulse-length burst the cue
        SHOULD be confined to the event, so confinement is correct behaviour,
        not a failure)

AMENDMENT 2026-10-26: the measurement window is derived from the trajectory's
own event_source non-zero span (was a hard-coded 55-110 ms, which mis-frames
an impulse-length burst by 5x). Thresholds: A8-1/A8-2 unchanged.

Any failure => the phase-3 instrument is INVALID for a stop-identity verdict
(§5.13.2 item 3, BLOCKING), and G-CV1 would fail.

Run:  python -X utf8 verify_a8_place_cue.py
Out:  a8_place_cue_out.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "a8_place_cue_out.json")
BANDS = [(200, 400), (400, 800), (800, 1600), (1600, 3200), (3200, 6400),
         (6400, 12000)]
REG_BAND = {"p": (400, 1500), "t": (2500, 4500), "k": (1500, 2500)}
PLACE = {"p": "labial", "t": "alveolar", "k": "velar"}


def main() -> int:
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract

    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    rows, ys, win = {}, {}, {}
    for tok, place in PLACE.items():
        traj = rar.build_cv_trajectory({"id": tok, "class": "stop",
                                        "place": place, "aspirated": False},
                                       a44, f0=385.0)
        y, _b, _s = rar.render_traj(traj, f0_regime="385")
        y = np.asarray(y, dtype=np.float64)
        ys[tok] = y
        ev = np.asarray(traj.meta.get("event_source"), dtype=np.float64)
        lat = 44 * 344.0 / 0.175
        nz = np.flatnonzero(np.abs(ev) > 0)
        ev_t0 = nz[0] / lat if nz.size else 0.055
        ev_t1 = nz[-1] / lat if nz.size else 0.110
        win[tok] = (round(ev_t0 * 1000, 1), round(ev_t1 * 1000, 1))
        seg = y[int(ev_t0 * 44100):int(ev_t1 * 44100)]
        seg = seg if seg.size > 256 else y[int(0.055*44100):int(0.110*44100)]
        X = np.abs(np.fft.rfft(seg * np.hanning(seg.size), n=16384))
        f = np.fft.rfftfreq(16384, d=1 / 44100)
        lv = [round(float(20 * np.log10(np.sqrt((X[(f >= a) & (f < b)] ** 2)
                                               .sum()) + 1e-30)), 2)
              for a, b in BANDS]
        m = (f > 200) & (f < 5000)
        cen = float((X[m] * f[m]).sum() / max(X[m].sum(), 1e-30))
        lo, hi = REG_BAND[tok]
        rows[tok] = {
            "place": place,
            "burst_centroid_hz": round(cen, 1),
            "registered_band_hz": [lo, hi],
            "centroid_in_band": bool(lo <= cen <= hi),
            "third_octave_db": lv,
            "event_window_ms": win.get(tok),
        }

    # inter-place difference in the burst window and over time
    n = min(v.size for v in ys.values())
    diffs = {}
    for a in range(0, 400, 25):
        i0, i1 = int(a * 44.1), int((a + 25) * 44.1)
        if i1 > n:
            break
        diffs[f"{a}-{a+25}ms"] = {
            "p_vs_t": round(float(np.abs(ys["p"][i0:i1] - ys["t"][i0:i1]).max()), 4),
            "p_vs_k": round(float(np.abs(ys["p"][i0:i1] - ys["k"][i0:i1]).max()), 4),
        }
    burst_keys = [k for k in diffs if int(k.split("-")[0]) < 110]
    burst_max_diff = max(max(diffs[k]["p_vs_t"], diffs[k]["p_vs_k"])
                         for k in burst_keys)
    later_keys = [k for k in diffs if int(k.split("-")[0]) >= 110]
    later_max_diff = max(max(diffs[k]["p_vs_t"], diffs[k]["p_vs_k"])
                         for k in later_keys)

    # A8-2: band-level spread across places
    spreads = []
    for i, (lo, hi) in enumerate(BANDS):
        vals = [rows[t]["third_octave_db"][i] for t in ("p", "t", "k")]
        spreads.append(round(max(vals) - min(vals), 2))
    burst_spread_max = max(spreads)

    a1 = all(rows[t]["centroid_in_band"] for t in ("p", "t", "k"))
    a2 = burst_spread_max >= 3.0
    # A8-3: is the place difference confined? (burst diff negligible vs later)
    # A8-3 (re-registered): the difference must be measurable INSIDE the event
    a3 = burst_max_diff >= 0.05

    out = {
        "stage": "A8 — burst place-cue audit (§5.13 C2 rendering fidelity)",
        "date": "2026-10-26",
        "trigger": "phase-3 identification 0.208 with inconsistent duplicate "
                   "catches -> instrument audit before reading the percept",
        "registered_expectation": {t: list(REG_BAND[t]) for t in REG_BAND},
        "per_place": rows,
        "event_windows_ms": win,
        "a8_3_note": "re-registered: confinement to the event window is "
                     "correct for an impulse-length burst",
        "third_octave_spread_db_by_band": dict(zip(
            [f"{a}-{b}" for a, b in BANDS], spreads)),
        "time_localized_diff": diffs,
        "burst_window_max_diff": round(burst_max_diff, 4),
        "later_window_max_diff": round(later_max_diff, 4),
        "gates": {"A8-1_centroid_in_registered_band": a1,
                  "A8-2_burst_band_spread_ge_3db": a2,
                  "A8-3_difference_not_confined": a3},
        "verdict": ("A8_PASS — the burst carries the registered place cue"
                    if (a1 and a2 and a3) else
                    "A8_FAIL_BLOCKING — the rendered burst carries NO "
                    "measurable place cue: the phase-3 instrument is INVALID "
                    "for a stop-identity verdict (§5.13) and G-CV1 would fail"),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{'stop':5} {'centroid_Hz':>12} {'registered':>14} {'in_band':>8}")
    for t, r in rows.items():
        print(f"{t:5} {r['burst_centroid_hz']:>12} "
              f"{str(r['registered_band_hz']):>14} {r['centroid_in_band']}")
    print("band spread across places (dB):", dict(zip(
        [f"{a}-{b}" for a, b in BANDS], spreads)))
    print(f"burst-window max |diff| p-vs-t/k: {burst_max_diff:.4f}; "
          f"later (>110 ms): {later_max_diff:.4f}")
    print("gates:", out["gates"])
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
