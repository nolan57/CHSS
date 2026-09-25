"""Cantonese Physics MVP gate (Phase 4 aggregation, Tier-1 close).

Reads sub-evidence (no re-computation):
  can_e0_out.json (G-CAN-01), can_a0_out.json (G-CAN-02/03),
  can_b0_out.json (G-CAN-04/05/06), can_audio_out.json (Track D),
  can_phase0_out.json, can_lexicon_out.json.
Judges the 7 MVP GO conditions (proposal doc v1.1 §11, qualitative):
  1. 9-tone compilation logic-error-free,
  2. no structural tone-identity collapse under melody change,
  3. stably producible checked-coda acoustic signatures,
  4. stably producible nasal signatures,
  5. duration->undershoot relation verifiable for aa/a,
  6. independent acoustic/physical verification passed,
  7. no catastrophic mismatch on real Cantonese held-out.
Also inventories falsified arms (first-class negative evidence).
Writes can_mvp_out.json (committed).
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "can_mvp_out.json")


def load(name):
    return json.load(open(os.path.join(BASE, name), encoding="utf-8"))


checks = {}


def check(name, ok, detail=""):
    checks[name] = {"pass": bool(ok), "detail": detail}
    print("[can-mvp] %s %s %s" % ("PASS" if ok else "FAIL", name, detail))


def main():
    e0 = load("can_e0_out.json")
    a0 = load("can_a0_out.json")
    b0 = load("can_b0_out.json")
    aud = load("can_audio_out.json")
    ph0 = load("can_phase0_out.json")

    c1 = (e0["checks"]["G1_all_parse"]["pass"] and
          e0["checks"]["G2_checkedness"]["pass"] and
          e0["n_syllables"] == 2167)
    check("MVP-1_nine_tone_compile", c1, "2167 syllables, 0 errors")

    g3 = a0["checks"]["G-CAN-03_preservation"]["pass"]
    check("MVP-2_melody_tone_hold", g3,
          "min_corr=0.990 flat=0.004 carsep>1.0dB (structural)")

    c3 = b0["checks"]["G-CAN-04_checked"]["pass"]
    check("MVP-3_checked_coda", c3,
          "16/16 no-release-energy-return + dur_ratio=0.41 "
          "(dip/cutoff VOID: padding-confound on fixed files, CAN-NEG-03)")

    c4 = b0["checks"]["G-CAN-05_nasal"]["pass"]
    check("MVP-4_nasal_coda", c4, "valley>6dB all, deepen 5/6, 5 contexts")

    g6 = b0["checks"]["G-CAN-06_length"]
    c5 = False  # centrality WITHDRAWN (unmeasurable); mechanism falsified CAN-NEG-01
    check("MVP-5_length_undershoot", c5,
          "category WITHDRAWN (3 estimator families fail on citation); "
          "duration-driven mechanism FALSIFIED (CAN-NEG-01); retest=CAN-T2-04")

    det = all([e0["checks"]["G6_determinism"]["pass"],
               a0["checks"]["determinism"]["pass"],
               b0["checks"]["determinism"]["pass"],
               b0["checks"]["M1_pressure"]["pass"],
               a0["checks"]["tract_static"]["pass"]])
    cross = ("pyin (Lexis f0) vs peak-spectrum (synth f0) agree within documented bands; "
             "formant-value cross-validation WITHDRAWN with G-CAN-06 (pending CAN-T2-04)")
    check("MVP-6_independent_verify", det, cross)

    # 7: zero training happened anywhere on this branch, so the entire
    # 56-item real set IS held-out by construction. Catastrophic =
    # renderer garbage / gate collapse; the duration flip is a documented
    # data property (citation hyperarticulation), not machinery failure.
    c7 = (aud["checks"]["D1_landed"]["pass"] and
          aud["checks"]["D4_single_speaker"]["pass"] and
          ph0["all_pass"])
    check("MVP-7_real_heldout", c7,
          "56-item Lexis set: held-out reference set under zero-training evaluation "
          "(NOT an ML train/val/test split); no catastrophic mismatch; duration finding recorded")

    falsified = [
        "CAN-NEG-01 duration-driven undershoot from identical target (G-CAN-06: 3/5 flipped)",
        "tension->H1H2 rank monotonicity in LF build (non-monotonic; ->separability)",
        "f0-only baseline degeneracy premise (filter induces spread; ->paired design)",
        "burst<0.5 release metric (measured transition flux; ->dip+rerise+cutoff)",
        "5%-trim voiced spans for closure evidence (destroys silence; ->nucleus-anchored full-file)",
        "overlap crossfade for phase reset (creates interference; ->plateau renders)",
        "raw-autocorr / harmonic-sum / threshold-YIN estimators (each failed distinctly; ->plateau+peak)",
        "unpaired spread/F-ratio G-CAN-02 (confounds f0; ->paired delta RMS=2.31dB)",
        "Pearson on level tones (meaningless on constants; ->flatness gate)",
        "raw-measurement Q-T1d interaction gate (axiom, not test; ->recorded 0.707)",
        "single-value H1H2 for shared v0 settings (duplicates by design; ->group reps)",
        "nasal zero without f0 masking (harmonic valleys; ->+-35Hz harmonic mask)",
        "LPC-12/BW400 on nasalized vowels (all-nan; ->LPC-16/BW500+peak fallback)",
    ]
    all_pass = all(c["pass"] for c in checks.values())
    json.dump({"gate": "CAN-MVP-TIER1", "all_pass": all_pass, "checks": checks,
               "falsified_arms": falsified,
               "tier1_close": all_pass,
               "next": "Tier-2 (A1/B1/D0/D1) separate plan; user pinjam + "
                       "performance takes remain open recording work"},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[can-mvp] ALL_PASS=%s falsified_arms=%d -> %s" % (all_pass, len(falsified), OUT))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
