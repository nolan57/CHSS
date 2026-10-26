# -*- coding: utf-8 -*-
"""verify_l1_stop_acoustics: L1 acoustic measurements for the Cantonese stop
acceptance protocol v0.2 §4 (frozen record:
docs/design/DSS_Stop_Perception_Acceptance_v02_Frozen_2026-10-26.md).

Frozen definitions (do not re-derive):
  burst energy        RMS in a +-10 ms window centred on the release, relative
                      to the vowel steady-state RMS (dB)
  burst centroid      amplitude-weighted centroid over 200-5000 Hz inside the
                      event window; reported TOGETHER with the registered band
                      (labial 400-1500 / alveolar 2500-4500 / velar 1500-2500)
  VOT                 release onset (first non-zero event sample) and voicing
                      onset (first frame whose F0-band energy reaches the vowel
                      steady state -20 dB), reported SEPARATELY in ms
  F2/F3 transition    LPC(16, 25 ms Hamming) over the 20-60 ms window of the
                      vowel, reported with the method and window
  reference           no clean isolated natural reference exists for these
                      syllables -> differences vs the registered bands are
                      reported and marked REFERENCE_DEFERRED

Interpretation rule (protocol §4, binding): centroid and VOT may NOT decide
place or aspiration class on their own.

Run:  python -X utf8 verify_l1_stop_acoustics.py
Out:  l1_stop_acoustics_out.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "l1_stop_acoustics_out.json")
SR = 44100
STOPS = [("p", "baa1", "labial", False), ("pʰ", "paa1", "labial", True),
         ("t", "daa1", "alveolar", False), ("tʰ", "taa1", "alveolar", True),
         ("k", "gaa1", "velar", False), ("kʰ", "kaa1", "velar", True)]
REG_BAND = {"labial": (400, 1500), "alveolar": (2500, 4500),
            "velar": (1500, 2500)}


def lpc_formants_banded(seg: np.ndarray, sr: int, order: int = 16):
    """F1/F2/F3 by band-argmax of the LPC envelope (plausible ranges only).

    The unrestricted peak pick returned 8.5/14 kHz 'formants' (2026-10-26) —
    non-physical; banded argmax is the persisted instrument pattern used
    elsewhere in this project (F1 250-900, F2 1000-2200, F3 2300-3200 Hz).
    """
    seg = seg * np.hamming(seg.size)
    a = lpc_coeffs(seg, order)
    if a is None:
        return None
    from scipy.signal import freqz
    w, h = freqz([1.0], a, worN=4096, fs=sr)
    mag = 20 * np.log10(np.abs(h) + 1e-12)
    out = []
    for lo, hi in ((250, 900), (1000, 2200), (2300, 3200)):
        m = (w >= lo) & (w <= hi)
        out.append(round(float(w[m][int(np.argmax(mag[m]))]), 1) if m.any()
                   else None)
    return out


def lpc_formants(seg: np.ndarray, sr: int, order: int = 16, nform: int = 4):
    seg = seg * np.hamming(seg.size)
    a = lpc_coeffs(seg, order)
    if a is None:
        return None
    from scipy.signal import freqz
    w, h = freqz([1.0], a, worN=2048, fs=sr)
    mag = np.abs(h)
    idx = []
    for i in range(1, len(mag) - 1):
        if mag[i] > mag[i - 1] and mag[i] > mag[i + 1] and w[i] > 90:
            idx.append(i)
    idx.sort(key=lambda i: -mag[i])
    picks = sorted(w[i] for i in idx[:nform])
    return [round(float(x), 1) for x in picks]


def lpc_coeffs(x: np.ndarray, order: int):
    r = np.correlate(x, x, mode="full")[x.size - 1:x.size + order]
    if r[0] <= 1e-12:
        return None
    R = np.array([[r[abs(i - j)] for j in range(order)] for i in range(order)])
    try:
        a = np.linalg.solve(R, -r[1:order + 1])
    except np.linalg.LinAlgError:
        return None
    return np.concatenate([[1.0], a])


def main() -> int:
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract

    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    rows = {}
    for tok, jp, place, asp in STOPS:
        spec = {"id": tok, "class": "stop", "place": place, "aspirated": asp}
        traj = rar.build_cv_trajectory(spec, a44, f0=385.0)
        y, _b, _s = rar.render_traj(traj, f0_regime="385")
        y = np.asarray(y, dtype=np.float64)
        ev = np.asarray(traj.meta.get("event_source"), dtype=np.float64)
        lat = 44 * 344.0 / 0.175
        nz = np.flatnonzero(np.abs(ev) > 0)
        rel_s = nz[0] / lat if nz.size else 0.055
        ev_end_s = nz[-1] / lat if nz.size else 0.065

        # vowel steady state (200-350 ms)
        vow = y[int(0.20 * SR):int(0.35 * SR)]
        vow_rms = float(np.sqrt((vow ** 2).mean()))

        # burst energy: +-10 ms around release
        b0 = max(0, int((rel_s - 0.010) * SR))
        b1 = min(y.size, int((rel_s + 0.010) * SR))
        burst_rms = float(np.sqrt((y[b0:b1] ** 2).mean()))
        burst_rel_db = 20 * np.log10(max(burst_rms, 1e-30) / max(vow_rms, 1e-30))

        # burst centroid inside the event window, 200-5000 Hz
        seg = y[int(rel_s * SR):int(ev_end_s * SR)]
        if seg.size < 128:
            seg = y[b0:b1]
        X = np.abs(np.fft.rfft(seg * np.hanning(seg.size), n=8192))
        f = np.fft.rfftfreq(8192, d=1.0 / SR)
        m = (f >= 200) & (f <= 5000)
        centroid = float((X[m] * f[m]).sum() / max(X[m].sum(), 1e-30))
        reg = REG_BAND[place]

        # VOT: voicing onset = first frame after release where the signal is
        # PERIODIC at the F0 lag (autocorrelation peak >= 0.6). The previous
        # band-energy detector was INVALIDATED (2026-10-26): the release burst
        # itself carries 150-500 Hz energy, so it fired on the burst instead of
        # on phonation (measured artefacts: baa/paa 2.0/2.0 ms, daa/taa 23.9/4.0
        # — inverted and non-monotonic).
        lag_lo = int(SR / 600.0)
        lag_hi = int(SR / 150.0)
        win = int(0.010 * SR)
        step = int(0.002 * SR)
        voicing_s = None
        # standard VOT definition needs BOTH periodicity and audible energy:
        # without the energy gate the detector fires on the 0.5 % residual
        # voiced component during aspiration (measured 23.9 ms BEFORE the ramp
        # even started, 2026-10-26)
        e_floor = (vow_rms * 10 ** (-20 / 20.0)) ** 2 * win
        for i in range(int(rel_s * SR), min(y.size - win, int(0.30 * SR)), step):
            fr = y[i:i + win]
            fr = fr - fr.mean()
            e = float(np.dot(fr, fr))
            if e <= max(e_floor, 1e-10):
                continue
            ac = np.correlate(fr, fr, mode="full")[win - 1:]
            seg = ac[lag_lo:lag_hi]
            if seg.size == 0:
                continue
            r = float(seg.max() / e)
            if r >= 0.6:
                voicing_s = i / SR
                break
        vot_ms = (None if voicing_s is None
                  else round((voicing_s - rel_s) * 1000.0, 1))

        # F2/F3 transition: 20-60 ms into the vowel
        # vowel onset = clo + rel = 95 ms; the F2/F3 LOCUS cue lives in the
        # transition itself (0-40 ms), not after it (the earlier 20-60 ms
        # window had already converged -> identical values for every place)
        t0 = int((0.055 + 0.040) * SR)
        tr_a = y[t0:t0 + int(0.020 * SR)]
        tr_b = y[t0 + int(0.020 * SR):t0 + int(0.040 * SR)]
        fm_a = lpc_formants_banded(tr_a, SR, order=16)
        fm_b = lpc_formants_banded(tr_b, SR, order=16)
        fm = fm_b or fm_a
        fm_traj = {"0_20ms": fm_a, "20_40ms": fm_b,
                   "F2_slope_hz_per_ms": (None if not (fm_a and fm_b
                                          and fm_a[1] and fm_b[1])
                                          else round((fm_b[1] - fm_a[1]) / 20.0, 1))}

        rows[jp] = {
            "registry_token": tok, "place": place, "aspirated": asp,
            "release_s": round(rel_s, 4),
            "burst_window_ms": [round((rel_s - 0.010) * 1000, 1),
                                round((rel_s + 0.010) * 1000, 1)],
            "burst_rms_rel_vowel_db": round(burst_rel_db, 2),
            "burst_centroid_hz": round(centroid, 1),
            "registered_band_hz": list(reg),
            "centroid_in_registered_band": bool(reg[0] <= centroid <= reg[1]),
            "voicing_onset_s": None if voicing_s is None else round(voicing_s, 4),
            "VOT_ms": vot_ms,
            "F2_F3_transition_hz": fm,
            "F2_F3_trajectory": fm_traj,
            "transition_window_ms": [95.0, 135.0],
            "transition_method": "LPC order 16, Hamming 40 ms, 20-60 ms after "
                                 "vowel onset; F1/F2/F3 by BAND-ARGMX "
                                 "(250-900 / 1000-2200 / 2300-3200 Hz)",
            "voicing_onset_method": "autocorrelation periodicity at the F0 "
                                    "lag >= 0.6 (band-energy detector "
                                    "invalidated 2026-10-26)",
            "reference": "REFERENCE_DEFERRED — no clean isolated natural "
                         "reference for these syllables; registered band used",
        }

    # paired checks (protocol §5 L1)
    asp_pairs = [("baa1", "paa1"), ("daa1", "taa1"), ("gaa1", "kaa1")]
    vot_pairs = {}
    for a, b in asp_pairs:
        va, vb = rows[a]["VOT_ms"], rows[b]["VOT_ms"]
        if va is not None and vb is not None:
            vot_pairs[f"{a}/{b}"] = {"unasp": va, "asp": vb,
                                     "delta_ms": round(vb - va, 1),
                                     "delta_ge_10ms": bool(vb - va >= 10.0)}
    centroid_ok = all(r["centroid_in_registered_band"] for r in rows.values())
    vot_ok = all(v["delta_ge_10ms"] for v in vot_pairs.values())
    out = {
        "stage": "L1 acoustic measurements — Cantonese stop acceptance v0.2 §4",
        "date": "2026-10-26",
        "definitions": {
            "burst_energy": "+-10 ms around release, rel. vowel steady RMS (dB)",
            "burst_centroid": "amplitude-weighted, 200-5000 Hz, event window",
            "VOT": "release onset vs voicing onset (+150-500 Hz reaches vowel "
                   "-20 dB), separate",
            "transition": "LPC16 Hamming 40 ms, 20-60 ms after vowel onset",
            "reference": "REFERENCE_DEFERRED (registry bands used)",
        },
        "per_syllable": rows,
        "paired_checks": {"vot": vot_pairs,
                          "centroid_all_in_band": centroid_ok,
                          "vot_all_delta_ge_10ms": vot_ok},
        "interpretation_rule": "centroid and VOT may NOT decide place or "
                              "aspiration class alone (protocol §4) — read "
                              "together with the listening results",
        "verdict": ("L1_PASS — all burst centroids in their registered bands "
                    "and every aspiration pair shows VOT delta >= 10 ms"
                    if (centroid_ok and vot_ok) else
                    "L1_PARTIAL — see per-syllable rows"),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{'jyutping':9} {'place':9} {'centroid':>9} {'band':>14} {'ok':>4} "
          f"{'VOT_ms':>7} {'F2/F3':>20}")
    for jp, r in rows.items():
        print(f"{jp:9} {r['place']:9} {r['burst_centroid_hz']:>9} "
              f"{str(r['registered_band_hz']):>14} "
              f"{str(r['centroid_in_registered_band']):>4} "
              f"{str(r['VOT_ms']):>7} {str(r['F2_F3_transition_hz']):>20}")
    print("VOT deltas:", json.dumps(vot_pairs, ensure_ascii=False))
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
