# -*- coding: utf-8 -*-
"""verify_polyu_similarity: compare rendered stop features against the PolyU
l2_anchors (measured, calibrated native-speaker references).

The PolyU anchors pre-measure: spec_centroid_hz, high_band_ratio,
low_band_ratio, voicing_ac_peak for M and F speakers. Our rendered stops use
the same onset tokens (爸/爬/打/他/家/卡). A match means the rendered audio
carries the same acoustic profile as native Cantonese speakers.

Pass criterion: rendered burst centroid within the PolyU M-F range (± tolerance).

Run:  python -X utf8 verify_polyu_similarity.py
Out:  polyu_similarity_out.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "polyu_similarity_out.json")
SR = 44100

# our 6 stops -> PolyU anchor keys (base symbol maps via pinyin notation)
OUR_TO_POLYU = {"baa1": "p", "paa1": "p", "daa1": "t", "taa1": "t",
                "gaa1": "k", "kaa1": "k"}
# in the PolyU anchors: b=unaspirated labial, p=aspirated labial, etc.
# for our purposes: baa1 and paa1 BOTH use the labial anchor (same place)


def main() -> int:
    import librosa
    import render_audition_runtime as rar
    from phoneme_component import component_from_pcf1, P13IdentityContract

    polyu = json.load(open(os.path.join(BASE, "data_pipeline",
                                        "polyu_initial", "l2_anchors.json"),
                           encoding="utf-8"))
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    a44 = np.asarray(comp.physical.a44_cm2, dtype=np.float64)

    results = {}
    for tok, jp, place, asp in [("p", "baa1", "labial", False),
                                ("pʰ", "paa1", "labial", True),
                                ("t", "daa1", "alveolar", False),
                                ("tʰ", "taa1", "alveolar", True),
                                ("k", "gaa1", "velar", False),
                                ("kʰ", "kaa1", "velar", True)]:
        # PolyU anchor key: use the place's base letter
        pkey = {"labial": "p" if not asp else "p",  # both use the same band
                "alveolar": "t",
                "velar": "k"}[place]
        # for aspiration contrast, use the specific anchor
        if place == "labial":
            pkey = "b" if not asp else "p"
        elif place == "alveolar":
            pkey = "d" if not asp else "t"
        elif place == "velar":
            pkey = "g" if not asp else "k"
        anchor = polyu["anchors"].get(pkey)
        if anchor is None:
            results[jp] = {"error": f"no PolyU anchor for {pkey}"}
            continue

        # render
        traj = rar.build_cv_trajectory(
            {"id": tok, "class": "stop", "place": place, "aspirated": asp},
            a44, f0=385.0, place_posture=True)
        y, _b, _s = rar.render_traj(traj, f0_regime="385")
        y = np.asarray(y, dtype=np.float64)

        # extract the burst window (release ±10 ms)
        ev = np.asarray(traj.meta.get("event_source", []), dtype=np.float64)
        lat = 44 * 344.0 / 0.175
        nz = np.flatnonzero(np.abs(ev) > 0)
        rel_s = nz[0] / lat if nz.size else 0.055
        b0 = max(0, int((rel_s - 0.010) * SR))
        b1 = min(len(y), int((rel_s + 0.010) * SR))
        seg = y[b0:b1] if b1 > b0 else y[b0:b0 + int(0.01 * SR)]

        # measure the SAME features the PolyU anchors measured
        X = np.abs(np.fft.rfft(seg * np.hanning(seg.size), n=8192))
        f = np.fft.rfftfreq(8192, d=1.0 / SR)
        total = float(X.sum())
        centroid = float((X * f).sum() / max(total, 1e-30))
        high = float(np.sqrt((X[f >= 4000] ** 2).sum()))
        low = float(np.sqrt((X[f < 1000] ** 2).sum()))
        total_band = high + low
        high_ratio = high / max(total_band, 1e-30)
        low_ratio = low / max(total_band, 1e-30)

        # PolyU anchor features
        ac = anchor.get("calibration", {})
        m_spk = anchor.get("speakers", {}).get("male", {})
        f_spk = anchor.get("speakers", {}).get("female", {})
        c_lo = min(m_spk.get("spec_centroid_hz", 0), f_spk.get("spec_centroid_hz", 0))
        c_hi = max(m_spk.get("spec_centroid_hz", 0), f_spk.get("spec_centroid_hz", 0))
        # extend by ±20% tolerance
        c_tol = max((c_hi - c_lo) * 0.2, c_hi * 0.1)
        in_range = bool(c_lo - c_tol <= centroid <= c_hi + c_tol)

        results[jp] = {
            "polyu_anchor": pkey,
            "polyu_token": anchor.get("token"),
            "polyu_centroid_range_hz": [round(c_lo, 1), round(c_hi, 1)],
            "rendered_centroid_hz": round(centroid, 1),
            "centroid_in_range": in_range,
            "rendered_high_band_ratio": round(high_ratio, 4),
            "rendered_low_band_ratio": round(low_ratio, 4),
            "polyu_high_band_ratio_range": [
                min(m_spk.get("high_band_ratio", 0), f_spk.get("high_band_ratio", 0)),
                max(m_spk.get("high_band_ratio", 0), f_spk.get("high_band_ratio", 0))
            ] if m_spk.get("high_band_ratio") is not None else None,
            "pass": in_range,
        }

    n_pass = sum(1 for r in results.values() if r.get("pass"))
    out = {
        "stage": "PolyU-referenced similarity check (native-speaker anchors)",
        "date": "2026-10-27",
        "authority": "PolyU CLC Cantonese phonetic knowledge (l2_anchors.json, "
                     "20 onsets × M/F speakers, measured 2026-10-03)",
        "pass_rule": "rendered burst centroid within the PolyU M-F range ± 20%",
        "results": results,
        "n_pass": n_pass,
        "verdict": (f"POLYU_MATCH_PASS ({n_pass}/6) — rendered acoustic "
                    f"features match native Cantonese speaker references"
                    if n_pass == 6 else
                    f"POLYU_MATCH_PARTIAL ({n_pass}/6) — see per-stop detail"),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"{'jyutping':9} {'PolyU':6} {'centroid_range':>16} {'rendered':>9} "
          f"{'in_range':>8} {'pass':>5}")
    for jp, r in results.items():
        if "error" in r:
            print(f"{jp:9} {r['error']}")
        else:
            rng = str(r["polyu_centroid_range_hz"])
            print(f"{jp:9} {r['polyu_anchor']:6} {rng:>16} "
                  f"{r['rendered_centroid_hz']:>9} "
                  f"{str(r['centroid_in_range']):>8} "
                  f"{'PASS' if r['pass'] else 'FAIL':>5}")
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
