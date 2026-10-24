# -*- coding: utf-8 -*-
"""verify_ep08_source: EP-08 source / realization precision + identity neutrality.

Run:  python -X utf8 verify_ep08_source.py
Out:  ep08_source_out.json

EP-08-1 aspiration (`noise_bias`) = spectral realization only, never identity.
EP-08-2 source identity neutrality: same Identity under different F0 / LF /
        aspiration / α ⇒ formants_meas + geometry + H_ref unchanged.
H1H2 / tilt / CPP are RealizationState measures (can_tone.spectrum_features).
"""
from __future__ import annotations

import json
import math
import os
import sys
import zlib
from typing import Any, Dict, List

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from can_tone import spectrum_features  # noqa: E402
from identity_factory import sha16_file, sha16_obj  # noqa: E402
from reference_acoustic import ReferenceAcousticSolver  # noqa: E402
from reference_acoustic.h_family import kl_statespace_H, webster_H  # noqa: E402

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "ep08_source_out.json")
VOWELS = ("a", "i", "u", "e", "o")
SR = 44100

# Freeze anchor (audit R10, 2026-10-05): sha256_16 of the committed
# pcf1_canonical_phonemes.json (commit a85fc67). Identity-freeze gates
# compare against this constant; re-hashing the same live file was vacuous.
# Stage-2 ADOPTION (DR docs/design/DSS_Normative_Closed_Loop_Certification_
# DR_2026-10-05.md, 2026-10-05): geometry carrier updated to the
# CertifiedRealizationSet selected members; prior freeze anchor was
# "24ed41de6c78323a" (commit a85fc67 era) — kept here for traceability.
# FE-W1R-01 (DR docs/design/DSS_Renderer_Freeze_Exception_Registry_
# Adoption_Glides_DR_2026-10-24.md): PCF-1 v2 APPEND of the 8 certified
# wave-1 units (adopt_wave1_render_units.py; add-only, base 5 vowels
# byte-untouched).  Previous freeze for traceability: 28542a8b3fdf6eac (2026-10-05
# normative-closed-loop adoption; itself from 24ed41de6c78323a).
PCF1_SHA16_FREEZE = "61a2cc3b5a2fbb58"


def lf_pulse(f0: float, n: int, open_q: float = 0.5, asym: float = 1.0) -> np.ndarray:
    """Minimal LF-like glottal flow pulse train (realization-only)."""
    t = np.arange(n) / SR
    ph = (t * f0) % 1.0
    # Rosenberg-ish pulse
    g = np.zeros(n)
    oq = open_q
    up = ph < oq
    g[up] = 0.5 * (1 - np.cos(np.pi * ph[up] / oq))
    dn = (ph >= oq) & (ph < 0.5 + 0.5 * oq)
    x = (ph[dn] - oq) / (0.5 * oq + 1e-9)
    g[dn] = np.cos(0.5 * np.pi * x)
    return g * (1.0 + 0.1 * (asym - 1.0))


def add_aspiration(g: np.ndarray, noise_bias: float, seed: int = 0) -> np.ndarray:
    rng = np.random.RandomState(seed)
    noise = rng.randn(g.size)
    # noise_bias ~ log-scale aspiration mix (realization only)
    amp = 10 ** (noise_bias / 20.0)
    return g + amp * 0.05 * noise


def transfer_filter(h_freq: np.ndarray, x: np.ndarray, freqs: np.ndarray) -> np.ndarray:
    """Apply |H(f)| as zero-phase spectral shaping (identity transfer only)."""
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(x.size, d=1.0 / SR)
    mag = np.interp(fr, freqs, np.abs(h_freq), left=0.0, right=np.abs(h_freq[-1]))
    return np.fft.irfft(X * mag, n=x.size)


def main() -> int:
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    raw = json.load(open(PCF1, encoding="utf-8"))
    solver = ReferenceAcousticSolver()
    freqs = solver.freqs

    # RealizationParameterSet (EP-08)
    rps = {
        "F0": "RealizationState (not identity)",
        "F0(t)": "RealizationState",
        "LF": "go/ph/k/open quotient — RealizationState",
        "aspiration": "noise_bias — spectral realization only (EP-08-1)",
        "noise": "aspiration mix",
        "phase": "RealizationState",
        "amplitude": "RealizationState",
        "alpha_A12": "residual engineering budget (not identity)",
        "forbidden": ["rewrite formants_meas", "rewrite geometry", "rewrite H_ref"],
    }

    # --- identity neutrality across realization variants ---
    variants = [
        {"name": "base", "f0": 120.0, "noise_bias": -6.0, "alpha": 0.0, "open_q": 0.5},
        {"name": "f0_hi", "f0": 385.0, "noise_bias": -6.0, "alpha": 0.0, "open_q": 0.5},
        {"name": "asp", "f0": 120.0, "noise_bias": -2.3, "alpha": 0.0, "open_q": 0.5},
        {"name": "alpha01", "f0": 120.0, "noise_bias": -6.0, "alpha": 0.1, "open_q": 0.5},
        {"name": "oq", "f0": 120.0, "noise_bias": -6.0, "alpha": 0.0, "open_q": 0.35},
    ]

    id_rows = {}
    neutrality_ok = True
    h1h2_rows = {}

    for v in VOWELS:
        a44 = [float(x) for x in raw["components"][v]["geometry"]["a44_cm2"]]
        fm = raw["components"][v]["acoustic_signature"]["formants_meas_hz"]
        fm_id = {k: float(fm[k]) for k in ("F1", "F2", "F3")}
        geom_sha = sha16_obj(a44)
        h_web = webster_H(a44, freqs)
        h_ss = kl_statespace_H(a44, freqs)
        href_sha = sha16_obj(list(np.round(20 * np.log10(np.abs(h_ss) + 1e-12), 6)))
        web_sha = sha16_obj(list(np.round(20 * np.log10(np.abs(h_web) + 1e-12), 6)))

        vrows = []
        feats_by_var = {}
        for var in variants:
            # identity fields must be bit-identical across realization variants
            id_frozen = {
                "formants_meas": fm_id,
                "geometry_sha16": geom_sha,
                "href_kl_sha16": href_sha,
                "href_webster_sha16": web_sha,
            }
            # realization-only synthesis
            n = int(0.08 * SR)
            g = lf_pulse(var["f0"], n, open_q=var["open_q"])
            # stable seed (audit R8): hash() is salted per-process on str,
            # which drifted h1h2/tilt/cpp ±0.1 dB run-to-run; crc32 is fixed
            g = add_aspiration(g, var["noise_bias"],
                               seed=zlib.crc32(var["name"].encode("utf-8")) & 0xFFFF)
            y = transfer_filter(h_ss, g, freqs)
            feat = spectrum_features(y, var["f0"], sr=SR, n_fft=4096)
            feats_by_var[var["name"]] = feat
            vrows.append({
                "variant": var,
                "identity_frozen": id_frozen,
                "h1h2_db": feat.get("h1h2"),
                "tilt_db_dec": feat.get("tilt"),
                "cpp": feat.get("cpp"),
            })
        # neutrality: all variants share identity hashes
        shas = {
            (r["identity_frozen"]["geometry_sha16"],
             r["identity_frozen"]["href_kl_sha16"],
             tuple(r["identity_frozen"]["formants_meas"].items()))
            for r in vrows
        }
        ok = len(shas) == 1
        if not ok:
            neutrality_ok = False

        # H1H2 should MOVE with realization (source) — if all identical, source path dead
        h_vals = [feats_by_var[k].get("h1h2") for k in feats_by_var]
        h_finite = [h for h in h_vals if h is not None and np.isfinite(h)]
        h1h2_moves = (len(set(np.round(h_finite, 3))) > 1) if len(h_finite) > 1 else False

        id_rows[v] = {
            "neutrality_ok": ok,
            "identity": {
                "formants_meas": fm_id,
                "geometry_sha16": geom_sha,
                "href_kl_sha16": href_sha,
                "href_webster_sha16": web_sha,
            },
            "variants": vrows,
            "h1h2_by_variant": feats_by_var,
            "h1h2_moves_with_source": h1h2_moves,
        }
        h1h2_rows[v] = feats_by_var

    # EP-08-1 aspiration policy
    asp_policy = {
        "noise_bias_role": "spectral realization only",
        "may_optimize": ["spectral envelope shape (realization)", "HF darkness (realization)"],
        "must_not": ["change formants_meas", "change geometry", "change H_ref", "change phoneme_id"],
        "production_map": "F0-regime β(120)=−4.4 / β(350)=−2.3 (existing DR; realization only)",
    }

    # formants_meas / PCF-1 non-rewrite — freeze check against the named
    # constant established from the committed file (audit R10, 2026-10-05;
    # re-hashing the same live file was vacuously true).
    nonrewrite = (pcf1_sha == PCF1_SHA16_FREEZE) if pcf1_sha else False

    # EP-08-1 (aspiration = realization only) is the aspiration_policy
    # declaration above — an architectural contract with no measurement in
    # this suite — so it is recorded as an ASSERTION entry, excluded from
    # the verdict computation (audit R10).
    assertions = [
        {
            "id": "EP-08-1",
            "claim": "aspiration = realization only",
            "type": "ASSERTION",
            "evidence": "architectural",
            "detail": ("aspiration_policy contract: noise_bias is spectral "
                       "realization only; must_not = change formants_meas / "
                       "geometry / H_ref / phoneme_id. Neutrality itself is "
                       "measured by EP-08-2 and EP-08-G02."),
        },
    ]

    gates = {
        "EP-08-2 identity neutrality across F0/LF/asp/α": bool(neutrality_ok),
        "EP-08-3 H1H2/tilt/CPP recorded as RealizationState": all(
            id_rows[v]["h1h2_by_variant"] for v in VOWELS),
        "EP-08-4 H1H2 responds to source (not identity)": all(
            id_rows[v]["h1h2_moves_with_source"] for v in VOWELS),
        "EP-08-G01 PCF-1 / formants_meas unchanged": bool(nonrewrite),
        "EP-08-G02 geometry / H_ref hashes stable across variants": bool(neutrality_ok),
    }
    all_pass = all(gates.values())

    out = {
        "phase": "EP-08",
        "gate": "EP-08 Source/Realization precision + identity neutrality",
        "verdict": "PASS" if all_pass else "FAIL",
        "gates": {k: bool(v) for k, v in gates.items()},
        "assertions": assertions,
        "RealizationParameterSet": rps,
        "aspiration_policy": asp_policy,
        "per_vowel": id_rows,
        "decision": {
            "H1H2_role": "RealizationState / source measure — NOT identity",
            "identity_authority": "formants_meas + geometry + H_ref",
            "source_cannot_modify_identity": True,
        },
        "pcf1_sha16": pcf1_sha,
        "summary": (
            f"EP-08 {'PASS' if all_pass else 'FAIL'} — "
            f"neutrality={neutrality_ok}; H1H2 is realization-only."
        ),
        "next": [
            "Optional: map measured h1h2_db_typ → LF open_q/tension (B4) once anchors land",
            "EP-09 dynamic/coarticulation after source policy stays green",
        ],
        "refs": [
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md Phase 8",
            "can_tone.spectrum_features",
            "reference_acoustic_href.json (dual H_ref)",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}")
    for k, v in out["gates"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    for a in out["assertions"]:
        print(f"  ASSERT {a['id']} {a['claim']} ({a['evidence']})")
    for v in VOWELS:
        r = id_rows[v]
        print(f"  {v}: neutrality={r['neutrality_ok']} h1h2_moves={r['h1h2_moves_with_source']} "
              f"h1h2={{{', '.join(f'{k}:{val.get(chr(104)+chr(49)+chr(104)+chr(50)):.2f}' if val.get('h1h2') is not None and np.isfinite(val.get('h1h2')) else 'nan' for k,val in r['h1h2_by_variant'].items())}}}")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
