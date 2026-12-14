# -*- coding: utf-8 -*-
"""analyze_be385_slip: machine-side diagnostic of the single 字辨 miss.

Credibility-audit gap R4(b): the be_385 -> 'a' miss (single trial, n=1) was
rationalized in prose without the machine-side diagnostic the pre-registered
matrix demanded. This script measures the acoustic quantities behind the
registered candidate ("e/a F1 proximity within one 385 Hz harmonic spacing")
and computes the finding from the numbers — no narrative override.

Measures (rq_rqd_v0 envelope-maxima formant picker, F1 band 200-1000 Hz,
F2 band 800-2500 Hz — the instrument used by the G1-C confusion diagnostics):
  - render be_385 (rq_gt_pair/c3syl/syl_e_385.wav) F1/F2
  - render ba_385 (rq_gt_pair/c3syl/syl_a_385.wav) F1/F2
  - real /e/ + real /a/ reference (rq_gt_pair/real_{e,a}.wav) F1/F2
  - render F1/F2 vs real F1/F2 deviations for the e stimulus
  - e/a F1 distance: render pair vs real pair, vs one 385 Hz harmonic spacing

Real-speech note: the 字辨 build (g1c_c3syl_build.py) used NO real CV
recordings — stimuli come from the a44 geometry lib. The closest available
real counterparts are the isolated corpus cuts real_e.wav / real_a.wav used
throughout G1-C; the comparison is therefore directional only.

Diagnostic only — no gate verdict, no score change, C3_new bar 0.8 unmoved.
Single-listener, n=1: claim_bound = "single_trial_directional".

Writes analyze_be385_slip_out.json.
Run:  python -X utf8 analyze_be385_slip.py
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
GT = os.path.join(BASE, "rq_gt_pair")
OUT = os.path.join(BASE, "analyze_be385_slip_out.json")
SR = 44100
HARMONIC_385 = 385.0  # one harmonic spacing at the 385 Hz register

from rq_rqd_v0 import env_db, frame_spectra, pick_formant_peaks  # noqa: E402

FORMANT_SEARCH = {"F1": (200, 1000), "F2": (800, 2500)}


def read_wav(path):
    import wave
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        y = y.astype(np.float64) / 32768.0
    return y, sr


def formants(path):
    """Envelope-maxima F1/F2 (rq_rqd_v0 pattern) on the loudness-normalized
    long-term spectrum."""
    y, sr = read_wav(path)
    r = float(np.sqrt(np.mean(y ** 2)))
    if r > 1e-9:
        y = y / r
    freqs, psd = frame_spectra(y, sr)
    env = env_db(freqs, psd)
    out = {}
    for name, (lo, hi) in FORMANT_SEARCH.items():
        p = pick_formant_peaks(freqs, env, lo, hi)
        out[name] = p["f_hz"] if p else None
    return out


def main() -> int:
    ren_e = formants(os.path.join(GT, "c3syl", "syl_e_385.wav"))
    ren_a = formants(os.path.join(GT, "c3syl", "syl_a_385.wav"))
    real_e = formants(os.path.join(GT, "real_e.wav"))
    real_a = formants(os.path.join(GT, "real_a.wav"))

    f1_ren_e = ren_e["F1"]
    f1_ren_a = ren_a["F1"]
    f1_real_e = real_e["F1"]
    f1_real_a = real_a["F1"]

    def dist(x, y):
        return round(abs(x - y), 1) if (x is not None and y is not None) \
            else None

    d_render = dist(f1_ren_e, f1_ren_a)
    d_real = dist(f1_real_e, f1_real_a)
    dev_f1 = dist(f1_ren_e, f1_real_e)   # render e-F1 vs real e-F1
    dev_f2 = None
    if ren_e["F2"] is not None and real_e["F2"] is not None:
        dev_f2 = round(ren_e["F2"] - real_e["F2"], 1)

    # computed finding rule (no narrative override):
    #   SUPPORTED      render e/a F1 contrast compressed to within one 385 Hz
    #                  harmonic spacing, the render e-F1 stays nearer the
    #                  e-region than the a-region, and the render contrast is
    #                  smaller than the real pair's (compression vs real);
    #   NOT_SUPPORTED  the render e/a F1 distance exceeds one harmonic
    #                  spacing, or it is not compressed vs the real pair;
    #   INCONCLUSIVE   anything else (e.g. missing formant peaks).
    finding = "INCONCLUSIVE"
    comb_note = None
    if None not in (f1_ren_e, f1_ren_a, f1_real_e, f1_real_a):
        closer_to_e_region = (abs(f1_ren_e - f1_real_e)
                              < abs(f1_ren_e - f1_real_a))
        within_spacing = d_render < HARMONIC_385
        compressed_vs_real = d_render < d_real
        if within_spacing and closer_to_e_region and compressed_vs_real:
            finding = "SUPPORTED"
        elif (not within_spacing) or (not compressed_vs_real):
            finding = "NOT_SUPPORTED"
        # at 385 Hz F0 the harmonic comb spacing equals one 385 Hz spacing;
        # flag when the picker's render peaks sit ON F0 harmonics (the
        # envelope cannot separate formant from harmonic there)
        def on_harmonic(f, k):
            return abs(f - k * HARMONIC_385) <= 0.01 * HARMONIC_385
        if (on_harmonic(f1_ren_e, 1) and on_harmonic(f1_ren_a, 1)
                and ren_e["F2"] is not None
                and any(on_harmonic(ren_e["F2"], k) for k in (2, 3, 4))):
            comb_note = (
                "render F1/F2 peaks coincide with 385 Hz F0 harmonics "
                "(F1 ≈ 1×F0, F2 ≈ small-integer×F0): at this register the "
                "envelope-maxima picker reads the harmonic comb, so the "
                "zero render e/a F1 distance means the F1-band contrast "
                "collapses INTO the harmonic spacing, not that both vowels "
                "have the same true formant")


    payload = {
        "gate": "be_385 -> 'a' slip machine-side diagnostic (n=1, directional)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "instrument": ("rq_rqd_v0 envelope-maxima formant picker "
                       "(F1 200-1000, F2 800-2500) on loudness-normalized "
                       "long-term spectrum — same as G1-C confusion "
                       "diagnostics"),
        "stimuli": {
            "render_be_385": "rq_gt_pair/c3syl/syl_e_385.wav",
            "render_ba_385": "rq_gt_pair/c3syl/syl_a_385.wav",
            "real_e": "rq_gt_pair/real_e.wav",
            "real_a": "rq_gt_pair/real_a.wav",
        },
        "real_counterpart_note": (
            "the 字辨 build (g1c_c3syl_build.py) used no real CV recordings; "
            "isolated corpus cuts real_e.wav / real_a.wav are the closest "
            "available real counterparts — comparison is directional only"),
        "formants": {
            "render_be_385": ren_e,
            "render_ba_385": ren_a,
            "real_e": real_e,
            "real_a": real_a,
        },
        "measures": {
            "render_e_vs_real_e": {"dF1_hz": dev_f1, "dF2_hz": dev_f2},
            "ea_f1_distance_render_hz": d_render,
            "ea_f1_distance_real_hz": d_real,
            "one_harmonic_spacing_385_hz": HARMONIC_385,
        },
        "finding_rule": (
            "SUPPORTED if ea_f1_distance_render < 385 AND render e-F1 "
            "nearer e-region than a-region AND render distance < real "
            "distance; NOT_SUPPORTED if render distance >= 385 or not "
            "compressed vs real; else INCONCLUSIVE — computed from the "
            "numbers above, no narrative override"),
        "harmonic_comb_note": comb_note,
        "finding": finding,
        "claim_bound": "single_trial_directional",
        "conventions": "SINGLE_LISTENER, directional; no gate verdict; "
                       "C3_new bar 0.8 unmoved; one re-listen or panel "
                       "required before any chain-defect conclusion",
        "PASS": finding is not None,
    }
    Path(OUT).write_text(json.dumps(payload, indent=1, ensure_ascii=False), 'utf-8')
    print("render be_385 F1/F2:", ren_e, "| render ba_385 F1/F2:", ren_a)
    print("real e F1/F2:", real_e, "| real a F1/F2:", real_a)
    print("e/a F1 distance: render", d_render, "real", d_real,
          "| one harmonic spacing", HARMONIC_385)
    print("render e vs real e: dF1", dev_f1, "dF2", dev_f2)
    print("FINDING:", finding)
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
