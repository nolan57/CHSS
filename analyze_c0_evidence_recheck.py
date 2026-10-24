# -*- coding: utf-8 -*-
"""analyze_c0_evidence_recheck: arm C step C0 — freeze baseline + evidence
re-verification (measurement only; renderer untouched; no thresholds).

Principal ruling 2026-10-24, item 4 (docs/design/
DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md, section
"Principal Ruling ... Arm C protocol"): C0 = pin the current render
commit/config/input samples/measurement scripts; re-confirm spectral tilt &
envelope distance exist ON FRESH RENDERS; per-sample records.

What is re-verified (the A1 claims, stated as numbers, from
a1_acoustic_baseline_out.json):
  * tilt deficit  — A1 current_dss per-vowel LTS slope (500-4000 Hz) was a
    uniform steep rolloff, range [-7.84, -6.63] dB/kHz across the 5 vowels
    (a -7.84 / i -6.70 / u -6.63 / e -7.21 / o -7.44), with per-vowel deltas
    vs natural of -1.7 .. -7.5 dB/kHz;
  * envelope distance — A1 current_dss vs natural mean envelope per vowel was
    7.55 .. 13.23 dB (a 10.34 / i 13.23 / u 7.55 / e 13.16 / o 11.10);
    CAVEAT (carried from A1): natural references are a DIFFERENT singer —
    cross-speaker confound is inherent in this metric.

CAVEAT on the A1 current_dss group (registered in the DR s12.2/s12.3): A1's
renders had STALE provenance (pre-d53fe2b aspiration F0-regime map).  C0's
question is exactly whether those two deficits REPRODUCE on fresh current-
path renders (as HNR did not).

Renders: identical frozen standard path as the /u/ ledger (analyze_u_hnr_ledger.py):
pcf1_canonical_phonemes.json -> ExecutablePhoneme(450 ms) -> render_traj
(kl44, DEFAULT_PARAMS, LF) -> interior [0.08, 0.40] s -> RMS 0.10.
Units: the 5 PCF-1 vowels @385 Hz (the registered first-round class) PLUS
natF0-matched holds at the A1 natural-span F0s (a@288.7, i@235.9, i@324.1,
e@290.4, u@370.1; flagged spans u@394.4 / o@264.8 excluded per DR s11).
Each unit rendered twice; bit-identity checked.

Natural references: RE-MEASURED from the SAME spans A1 used (sf_audit_a1/
nat_*.wav, sha256-pinned below, provenance in the A1 evidence); instrument
chain verified by recomputing the A1 WORLD envelope distances from the same
wavs and comparing against the committed A1 values.

Reading rules (pre-coded here, computed from the numbers):
  TILT   per-vowel in_claim_range = [fresh-unc, fresh+unc] overlaps
         [-7.84, -6.63] dB/kHz; per-vowel delta_reproduced =
         fresh - natural_mean_vowel <= -1.0 dB/kHz (A1's smallest delta was
         -1.7).  DEFICIT_REPRODUCED if >=4/5 vowels on BOTH criteria;
         NOT_REPRODUCED if <=1/5 on both; else PARTIAL.
  ENV    per-vowel in_claim_range = fresh interval overlaps [7.55, 13.23] dB.
         DEFICIT_REPRODUCED if >=4/5; NOT_REPRODUCED if <=1/5; else PARTIAL.
Uncertainty = half-range over interior-window variants [0.08,0.40] /
[0.10,0.38] / [0.06,0.40] (measurement-side only).

If either metric does NOT reproduce -> arm C premise needs re-registration;
C1 is NOT started this turn (registered hard stop of this execution).

Run:  python -X utf8 analyze_c0_evidence_recheck.py
Out:  c0_baseline_freeze.json (manifest, written first)
      c0_evidence_recheck_out.json (+ sf_audit_c0/ listening wavs, local only)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import analyze_a1_acoustic_baseline as a1m  # noqa: E402 (A1 instrument)
from phoneme_component import component_from_pcf1, P13IdentityContract  # noqa: E402
from phoneme_executable import ExecutionContext, ExecutablePhoneme  # noqa: E402
from render_audition_runtime import render_traj, LF, TARGET_SR  # noqa: E402
from kl_renderer import DEFAULT_PARAMS  # noqa: E402

FREEZE_JSON = os.path.join(BASE, "c0_baseline_freeze.json")
OUT_JSON = os.path.join(BASE, "c0_evidence_recheck_out.json")
STIM_DIR = os.path.join(BASE, "sf_audit_c0")
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
A1_JSON = os.path.join(BASE, "a1_acoustic_baseline_out.json")
NAT_DIR = os.path.join(BASE, "sf_audit_a1")
SR = a1m.SR
RMS_TARGET = a1m.RMS_TARGET
DUR_MS = 450.0
WIN_VARIANTS = [(0.08, 0.40), (0.10, 0.38), (0.06, 0.40)]
WIN_STD = WIN_VARIANTS[0]
VOWELS = ["a", "i", "u", "e", "o"]
NAT_F0_UNITS = [("a", 288.7), ("i", 235.9), ("i", 324.1),
                ("e", 290.4), ("u", 370.1)]          # DR s11 (non-flagged)
EXCLUDED_FLAGGED = ["u@394.4", "o@264.8"]
# A1 claim numbers (from a1_acoustic_baseline_out.json; restated for pinning)
A1_TILT_DSS = {"a": -0.00784, "i": -0.00670, "u": -0.00663,
               "e": -0.00721, "o": -0.00744}          # dB/Hz
TILT_CLAIM_RANGE = [min(A1_TILT_DSS.values()), max(A1_TILT_DSS.values())]
A1_ENV_DSS = {"a": 10.337, "i": 13.227, "u": 7.547,
              "e": 13.163, "o": 11.099}               # dB
ENV_CLAIM_RANGE = [min(A1_ENV_DSS.values()), max(A1_ENV_DSS.values())]
TILT_DELTA_MIN_DBKHZ = -1.0   # vowel-level relative-deficit criterion


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def sha16_file(p: str) -> str:
    return sha16(open(p, "rb").read())


def git_head() -> str:
    h = open(os.path.join(BASE, ".git", "HEAD"), encoding="utf-8").read().strip()
    if h.startswith("ref:"):
        ref = h[4:].strip()
        p = os.path.join(BASE, ".git", ref)
        if os.path.exists(p):
            return open(p, encoding="utf-8").read().strip()
        for line in open(os.path.join(BASE, ".git", "packed-refs"),
                         encoding="utf-8"):
            parts = line.split()
            if len(parts) == 2 and parts[1] == ref:
                return parts[0]
    return h


def render_final(v: str, f0: float):
    pkg = json.load(open(PCF1, encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][v],
                               identity_contract=P13IdentityContract())
    return ExecutablePhoneme(comp).execute(
        ExecutionContext(f0=float(f0), duration_ms=DUR_MS))


def render_arm_a(traj, f0: float) -> np.ndarray:
    _, buf, _ = render_traj(traj, f0_regime=str(int(round(f0))))
    return np.asarray(buf.data, dtype=np.float64)


def interior(y, lo, hi):
    return y[int(lo * SR): int(hi * SR)]


def hnr_cc(y):
    snd = a1m.parselmouth.Sound(y, SR)
    h = a1m.parselmouth.praat.call(snd, "To Harmonicity (cc)",
                                   0.01, 75.0, 0.1, 4.5)
    mat = h.values[0]
    vals = mat[np.isfinite(mat) & (mat > -100)]
    return float(vals.mean()) if vals.size else None


def half_range(vals):
    v = [x for x in vals if x is not None and np.isfinite(x)]
    return (max(v) - min(v)) / 2.0


def write_freeze(head: str, a1ev: dict) -> dict:
    import glob
    path_files = {
        "pcf1_canonical_phonemes.json": None,   # PCF-1 certified inputs
        "kl_renderer.py": None,
        "render_audition_runtime.py": None,
        "phoneme_executable.py": None,
        "phoneme_component.py": None,
        "dss_runtime.py": None,
        "tract/source_interface.py": None,
        "analyze_a1_acoustic_baseline.py": None,  # A1 instrument (authority)
        "analyze_c0_evidence_recheck.py": None,   # this script
    }
    for f in path_files:
        p = os.path.join(BASE, f)
        path_files[f] = sha16_file(p) if os.path.exists(p) else None
    nat_wavs = sorted(glob.glob(os.path.join(NAT_DIR, "nat_*.wav")))
    nat_sha = {os.path.relpath(p, BASE).replace("\\", "/"): sha16_file(p)
               for p in nat_wavs}
    nat_spans = [{"stim": s["stim"], "vowel": s["vowel"],
                  "f0_pyin_hz": s.get("f0_pyin_hz"),
                  "dur_s": s.get("dur_s"),
                  "source": s.get("source_clip"), "wav": f"sf_audit_a1/{s['stim']}.wav"}
                 for s in a1ev["stimuli"] if s["group"] == "natural"]
    freeze = {
        "stage": "arm C C0 — baseline freeze manifest (pinned BEFORE measurement)",
        "study_dr": ("docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md "
                     "(Principal Ruling 2026-10-24, item 4, arm C protocol C0)"),
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "repo_head": head,
        "render_commit_meaning": ("fresh renders of the frozen path AT this head; "
                                  "the A1 current_dss group was rendered pre-d53fe2b "
                                  "(stale provenance, DR s12.2)"),
        "renderer_state": "FROZEN, untouched (no source configuration; default path)",
        "render_path": {
            "trajectory": (f"ExecutablePhoneme(component_from_pcf1("
                           f"pcf1_canonical_phonemes.json[v], P13IdentityContract))"
                           f".execute(ExecutionContext(f0, duration_ms={DUR_MS}))"),
            "renderer": "render_traj (render_audition_runtime.py): KLRenderer "
                        "renderer_id=kl44, sample_rate 44100",
            "renderer_params": dict(DEFAULT_PARAMS),
            "lf_controls": dict(LF),
            "release_fade_ms": 35.0,
            "interior_window_s": list(WIN_STD),
            "rms_target": RMS_TARGET,
            "f0_regime": "str(int(round(f0))) per unit (aspiration map key)",
            "path_file_sha256_16": path_files,
        },
        "input_unit_set": {
            "f0385_vowels": VOWELS,
            "natf0_matched_holds": [f"{v}@{f}" for v, f in NAT_F0_UNITS],
            "excluded_flagged_spans": EXCLUDED_FLAGGED,
            "template": f"450 ms sustained final, register modal, speaker canonical",
            "provenance": ("DR s11 unit set (lf_estimation_out.json non-flagged "
                           "natural-span F0s); identical to render_a2_arm_b.py"),
        },
        "measurement_scripts": {
            "authority": "analyze_a1_acoustic_baseline.py (the A1 instrument)",
            "functions": ["rms_match", "mean_logspec (2048 hamming, hop 1024)",
                          "spectral_tilt (OLS slope 500-4000 Hz, dB/Hz)",
                          "envelope_distance (smoothed 120 Hz half-band, "
                          "mean-subtracted RMS over 200-5000 Hz)",
                          "praat_hnr (cc 0.01/75/0.1/4.5)", "pyin_f0 (120-700 Hz)"],
            "uncertainty": {"window_variants_s": [list(w) for w in WIN_VARIANTS],
                            "statistic": "half-range (max-min)/2"},
            "sha256_16": {k: v for k, v in path_files.items()
                          if k.endswith(".py")},
        },
        "natural_reference": {
            "spans": nat_spans,
            "wav_sha256_16": nat_sha,
            "provenance": a1ev["natural_span_provenance"],
            "natural_hnr_band_db": [10.7, 24.4],
            "cross_speaker_confound": ("natural references are a DIFFERENT singer "
                                       "than the DSS canonical voice (registered in "
                                       "A1); envelope distance vs natural mean "
                                       "carries this confound — carried as caveat "
                                       "on every envelope number"),
        },
        "a1_claims_being_reverified": {
            "tilt_dss_db_per_hz": A1_TILT_DSS,
            "tilt_claim_range_db_per_khz": [round(TILT_CLAIM_RANGE[0] * 1000, 2),
                                            round(TILT_CLAIM_RANGE[1] * 1000, 2)],
            "envelope_distance_dss_db": A1_ENV_DSS,
            "envelope_claim_range_db": [round(ENV_CLAIM_RANGE[0], 2),
                                        round(ENV_CLAIM_RANGE[1], 2)],
        },
    }
    with open(FREEZE_JSON, "w", encoding="utf-8") as fp:
        json.dump(freeze, fp, indent=1, ensure_ascii=False)
    return freeze


def main() -> int:
    os.makedirs(STIM_DIR, exist_ok=True)
    head = git_head()
    a1ev = json.load(open(A1_JSON, encoding="utf-8"))
    freeze = write_freeze(head, a1ev)
    print("wrote", FREEZE_JSON)

    evidence = {
        "stage": "arm C C0 — freeze baseline & evidence re-verification "
                 "(measurement only; tilt/envelope on fresh current-path renders)",
        "study_dr": freeze["study_dr"],
        "date": freeze["date"],
        "repo_head": head,
        "freeze_manifest": "c0_baseline_freeze.json",
        "renderer_state": "FROZEN, untouched",
        "a1_claims": freeze["a1_claims_being_reverified"],
        "instrument_settings": freeze["measurement_scripts"]["functions"],
        "registered_deviations": [],
    }

    # ---------------- natural references (SAME spans A1 used) --------------
    import glob
    nat_specs, f_axis = {}, None
    nat_tilt_rows = []
    for p in sorted(glob.glob(os.path.join(NAT_DIR, "nat_*.wav"))):
        v = os.path.basename(p)[4]
        y, sr = a1m.read_wav(p)
        assert sr == SR
        y, _ = a1m.rms_match(y)
        f_axis, S = a1m.mean_logspec(y)
        nat_specs.setdefault(v, []).append(S)
        nat_tilt_rows.append({"stim": os.path.basename(p)[:-4], "vowel": v,
                              "tilt_db_per_khz": round(a1m.spectral_tilt(y, SR) * 1000, 3)})
    nat_mean_spec = {v: np.mean(ss, axis=0) for v, ss in nat_specs.items()}
    nat_mean_tilt = {}
    for v in VOWELS:
        rows = [r for r in nat_tilt_rows if r["vowel"] == v]
        vals = [r["tilt_db_per_khz"] for r in rows]
        nat_mean_tilt[v] = {"mean_db_per_khz": round(float(np.mean(vals)), 3),
                            "per_span": vals,
                            "spread_db_per_khz": round(max(vals) - min(vals), 3)}
    # instrument-chain verification: recompute A1 WORLD envelope distances
    chain_check = {}
    for v in VOWELS:
        wspecs = [a1m.mean_logspec(a1m.read_wav(p)[0])[1]
                  for p in sorted(glob.glob(os.path.join(NAT_DIR, f"world_{v}_*.wav")))]
        if not wspecs:
            continue
        d_now = a1m.envelope_distance(np.mean(wspecs, axis=0), nat_mean_spec[v], f_axis)
        d_a1 = a1ev["envelope_distance_db"][v].get("world")
        chain_check[v] = {"world_env_now_db": round(d_now, 4),
                          "world_env_a1_db": round(d_a1, 4),
                          "abs_diff": round(abs(d_now - d_a1), 4)}
    chain_ok = all(c["abs_diff"] < 0.05 for c in chain_check.values())
    evidence["natural_reference"] = {
        "tilt_per_span": nat_tilt_rows,
        "tilt_per_vowel": nat_mean_tilt,
        "a1_natural_tilt_db_per_khz": {v: round(a1ev["group_summary"]["natural"][v]
                                                ["tilt_db_per_hz"]["mean"] * 1000, 3)
                                       for v in VOWELS},
        "instrument_chain_check_world_env": chain_check,
        "instrument_chain_verified": bool(chain_ok),
        "cross_speaker_confound": freeze["natural_reference"]["cross_speaker_confound"],
    }
    print("instrument chain (world env reproduction) ok:", chain_ok, chain_check)

    # ---------------- fresh renders + per-sample measurement ---------------
    units = [(f"final_{v}_f0385", v, 385.0) for v in VOWELS] + \
            [(f"final_{v}_f0{int(round(f0))}", v, f0) for v, f0 in NAT_F0_UNITS]
    rows = []
    for name, v, f0 in units:
        traj = render_final(v, f0)
        y1 = render_arm_a(traj, f0)
        y2 = render_arm_a(traj, f0)
        sh1, sh2 = sha16(y1.tobytes()), sha16(y2.tobytes())
        bitid = bool(sh1 == sh2)
        if not bitid:
            evidence["registered_deviations"].append(
                f"{name}: two renders NOT bit-identical ({sh1} vs {sh2})")
        seg = interior(y1, *WIN_STD)
        ym, rms_raw = a1m.rms_match(seg)
        f0_pyin = a1m.pyin_f0(ym, SR)
        tilt_std = a1m.spectral_tilt(ym, SR) * 1000.0        # dB/kHz
        spec_std = a1m.mean_logspec(ym)[1]
        env_std = a1m.envelope_distance(spec_std, nat_mean_spec[v], f_axis)
        tilts, envs = [tilt_std], [env_std]
        for (lo, hi) in WIN_VARIANTS[1:]:
            yw = a1m.rms_match(interior(y1, lo, hi))[0]
            tilts.append(a1m.spectral_tilt(yw, SR) * 1000.0)
            envs.append(a1m.envelope_distance(a1m.mean_logspec(yw)[1],
                                              nat_mean_spec[v], f_axis))
        row = {
            "unit": name, "vowel": v, "f0_target_hz": f0,
            "f0_regime": str(int(round(f0))),
            "render_sha256_16": {"rep1": sh1, "rep2": sh2},
            "bit_identical_renders": bitid,
            "comparability": {
                "f0_pyin_hz": None if f0_pyin is None else round(f0_pyin, 2),
                "rms_raw": round(rms_raw, 5), "rms_target": RMS_TARGET,
                "analysis_window_s": list(WIN_STD),
                "window_variants_s": [list(w) for w in WIN_VARIANTS],
            },
            "tilt_db_per_khz": round(tilt_std, 3),
            "tilt_uncertainty_db_per_khz": round(half_range(tilts), 3),
            "tilt_window_spread_values": [round(t, 3) for t in tilts],
            "envelope_distance_db": round(env_std, 3),
            "envelope_uncertainty_db": round(half_range(envs), 3),
            "envelope_window_spread_values": [round(e, 3) for e in envs],
            "hnr_db_auxiliary": (None if hnr_cc(ym) is None else round(hnr_cc(ym), 3)),
            "natural_mean_tilt_db_per_khz": nat_mean_tilt[v]["mean_db_per_khz"],
            "tilt_delta_vs_natural_db_per_khz": round(
                tilt_std - nat_mean_tilt[v]["mean_db_per_khz"], 3),
        }
        rows.append(row)
        a1m.write_wav(os.path.join(STIM_DIR, f"c0_{name}.wav"), ym)
        print(f"{name}: bitid={bitid} tilt={row['tilt_db_per_khz']} "
              f"+-{row['tilt_uncertainty_db_per_khz']} dB/kHz "
              f"(d_nat {row['tilt_delta_vs_natural_db_per_khz']}) "
              f"env={row['envelope_distance_db']} +-{row['envelope_uncertainty_db']} dB")
    evidence["fresh_renders"] = rows

    # ---------------- readings vs the A1 claims (f0385 set) -----------------
    f385 = {r["vowel"]: r for r in rows if r["unit"].endswith("f0385")}
    tilt_read = {}
    n_range = n_delta = 0
    for v in VOWELS:
        r = f385[v]
        lo, hi = r["tilt_db_per_khz"] - r["tilt_uncertainty_db_per_khz"], \
                 r["tilt_db_per_khz"] + r["tilt_uncertainty_db_per_khz"]
        in_range = bool(hi >= TILT_CLAIM_RANGE[0] * 1000 and
                        lo <= TILT_CLAIM_RANGE[1] * 1000)
        delta_ok = bool(r["tilt_delta_vs_natural_db_per_khz"] <= TILT_DELTA_MIN_DBKHZ)
        n_range += in_range
        n_delta += delta_ok
        tilt_read[v] = {"fresh_tilt": r["tilt_db_per_khz"],
                        "fresh_interval": [round(lo, 2), round(hi, 2)],
                        "claim_range": [round(TILT_CLAIM_RANGE[0] * 1000, 2),
                                        round(TILT_CLAIM_RANGE[1] * 1000, 2)],
                        "in_claim_range": in_range,
                        "a1_tilt": round(A1_TILT_DSS[v] * 1000, 2),
                        "delta_vs_natural": r["tilt_delta_vs_natural_db_per_khz"],
                        "delta_criterion_db_per_khz": TILT_DELTA_MIN_DBKHZ,
                        "delta_reproduced": delta_ok}
    tilt_verdict = ("DEFICIT_REPRODUCED" if (n_range >= 4 and n_delta >= 4)
                    else "NOT_REPRODUCED" if (n_range <= 1 and n_delta <= 1)
                    else "PARTIAL")
    env_read = {}
    n_env = 0
    for v in VOWELS:
        r = f385[v]
        lo, hi = r["envelope_distance_db"] - r["envelope_uncertainty_db"], \
                 r["envelope_distance_db"] + r["envelope_uncertainty_db"]
        in_range = bool(hi >= ENV_CLAIM_RANGE[0] and lo <= ENV_CLAIM_RANGE[1])
        n_env += in_range
        env_read[v] = {"fresh_env_db": r["envelope_distance_db"],
                       "fresh_interval": [round(lo, 2), round(hi, 2)],
                       "claim_range": [round(ENV_CLAIM_RANGE[0], 2),
                                       round(ENV_CLAIM_RANGE[1], 2)],
                       "in_claim_range": in_range,
                       "a1_env_db": A1_ENV_DSS[v]}
    env_verdict = ("DEFICIT_REPRODUCED" if n_env >= 4
                   else "NOT_REPRODUCED" if n_env <= 1 else "PARTIAL")
    evidence["readings"] = {
        "tilt": {"verdict": tilt_verdict,
                 "n_in_claim_range": n_range, "n_delta_reproduced": n_delta,
                 "rule": ("DEFICIT_REPRODUCED if >=4/5 vowels' fresh tilt intervals "
                          "overlap the A1 claim range [-7.84,-6.63] dB/kHz AND "
                          ">=4/5 are >=1 dB/kHz steeper than the per-vowel natural "
                          "mean tilt; NOT_REPRODUCED if <=1/5 on both; else PARTIAL"),
                 "per_vowel": tilt_read},
        "envelope": {"verdict": env_verdict,
                     "n_in_claim_range": n_env,
                     "rule": ("DEFICIT_REPRODUCED if >=4/5 vowels' fresh envelope "
                              "distances (with uncertainty) overlap the A1 claim "
                              "range [7.55,13.23] dB; NOT_REPRODUCED if <=1/5; "
                              "else PARTIAL"),
                     "per_vowel": env_read,
                     "caveat": ("cross-speaker confound (natural references are a "
                                "different singer; registered in A1) — distance "
                                "magnitude is not attributable to renderer defect "
                                "without that confound")},
        "arm_c_premise": {
            "tilt_deficit_reproduced": tilt_verdict == "DEFICIT_REPRODUCED",
            "envelope_deficit_reproduced": env_verdict == "DEFICIT_REPRODUCED",
            "re_registration_needed": bool(
                tilt_verdict == "NOT_REPRODUCED" or env_verdict == "NOT_REPRODUCED"),
            "c1_started_this_turn": False,
            "note": ("per the execution instruction: if either deficit does NOT "
                     "reproduce, arm C's premise needs re-registration and C1 is "
                     "not started; no C1 design in this turn regardless"),
        },
    }

    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(evidence, fp, indent=1, ensure_ascii=False)
    print("wrote", OUT_JSON)
    print("TILT:", tilt_verdict, f"(in-range {n_range}/5, delta {n_delta}/5)")
    print("ENVELOPE:", env_verdict, f"({n_env}/5)")
    print("arm_c_premise.re_registration_needed:",
          evidence["readings"]["arm_c_premise"]["re_registration_needed"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
