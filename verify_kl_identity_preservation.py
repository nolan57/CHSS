# -*- coding: utf-8 -*-
"""verify_kl_identity_preservation: EP-07 (rev 2 — H-family unified).

Run:  python -X utf8 verify_kl_identity_preservation.py   (needs torch)
Out:  kl_identity_preservation_out.json

Three transfers on one grid:
  H_ref_webster  — EP-06 primary (ABCD chain)
  H_kl_ss        — KL lattice state-space (same recurrence as waveguide)
  H_wg           — LIVE TractWaveguide impulse (true renderer path)

Identity gate (same family):  H_wg ≈ H_kl_ss
Cross-family (diagnostic):    H_wg / H_kl_ss ≈ H_webster after gain+tilt bridge
Source knobs are OUT of all H comparisons.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from identity_factory import sha16_file, sha16_obj  # noqa: E402
from reference_acoustic import ReferenceAcousticSolver  # noqa: E402
from reference_acoustic.h_family import (  # noqa: E402
    compare_pair, kl_statespace_H, waveguide_H, webster_H,
)

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
OUT = os.path.join(BASE, "kl_identity_preservation_out.json")
VOWELS = ("a", "i", "u", "e", "o")

# Same-family identity bars (H_wg vs H_kl_ss)
BAR_SAME_LSD = 2.0
BAR_SAME_BAND = 3.0
# Cross-family after bridge (H_wg vs H_webster)
BAR_BRIDGE_RESID = 3.0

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


def main() -> int:
    pcf1_sha = sha16_file(PCF1) if os.path.isfile(PCF1) else None
    raw = json.load(open(PCF1, encoding="utf-8"))
    solver = ReferenceAcousticSolver()
    freqs = solver.freqs

    rows = {}
    same_ok = True
    bridge_ok = True

    for v in VOWELS:
        a44 = [float(x) for x in raw["components"][v]["geometry"]["a44_cm2"]]
        h_web = np.abs(webster_H(a44, freqs))
        h_ss = np.abs(kl_statespace_H(a44, freqs))
        try:
            h_wg = np.abs(waveguide_H(a44, freqs))
            wg_ok = bool(np.isfinite(h_wg).all() and h_wg.max() > 0)
        except Exception as exc:  # noqa: BLE001
            h_wg = np.full_like(freqs, np.nan)
            wg_ok = False
            wg_err = repr(exc)

        c_same = compare_pair(freqs, h_wg, h_ss, "H_wg_vs_H_kl_ss") if wg_ok else None
        c_wg_web = compare_pair(freqs, h_wg, h_web, "H_wg_vs_H_webster") if wg_ok else None
        c_ss_web = compare_pair(freqs, h_ss, h_web, "H_kl_ss_vs_H_webster")

        if c_same:
            if (c_same["raw_shape_lsd_db"] > BAR_SAME_LSD
                    or max(c_same["multi_band_shape_db"].values()) > BAR_SAME_BAND):
                same_ok = False
        else:
            same_ok = False
        if c_wg_web:
            resid = c_wg_web["bridge"]["residual_shape_lsd_db"]
            if resid > BAR_BRIDGE_RESID:
                bridge_ok = False

        # spectral / formant diagnostics
        from reference_acoustic.solver import _formants
        rows[v] = {
            "waveguide_ok": wg_ok,
            "waveguide_error": None if wg_ok else locals().get("wg_err"),
            "H_wg_vs_H_kl_ss": c_same,
            "H_wg_vs_H_webster": c_wg_web,
            "H_kl_ss_vs_H_webster": c_ss_web,
            "formants_webster": _formants(freqs, 20 * np.log10(h_web + 1e-12)),
            "formants_kl_ss": _formants(freqs, 20 * np.log10(h_ss + 1e-12)),
            "formants_wg": _formants(freqs, 20 * np.log10(h_wg + 1e-12)) if wg_ok else [],
            "sha": {
                "webster": sha16_obj(list(np.round(_shape_log(h_web), 6))),
                "kl_ss": sha16_obj(list(np.round(_shape_log(h_ss), 6))),
                "wg": sha16_obj(list(np.round(_shape_log(h_wg), 6))) if wg_ok else None,
            },
        }

    src_sep = {
        "VocalTractTransfer": "geometry → H(f) only (this gate)",
        "SourceModel": "F0/LF/aspiration/noise — RealizationState, excluded",
        "RadiationModel": "lip terminal in H; not identity",
        "source_cannot_modify_identity": True,
    }

    # EP-07-5 (source/track separation) is an architectural declaration
    # (src_sep above) with no measurement in this suite — recorded as an
    # ASSERTION entry, excluded from the verdict computation (audit R10).
    # EP-07-3 / EP-07-4 are now computed from the per-vowel rows (audit R10).
    assertions = [
        {
            "id": "EP-07-5",
            "claim": "source/track separation",
            "type": "ASSERTION",
            "evidence": "architectural",
            "detail": ("architectural contract: VocalTractTransfer = geometry "
                       "→ H(f) only; SourceModel (F0/LF/aspiration) excluded "
                       "from all H comparisons; source_cannot_modify_identity."),
        },
    ]

    gates = {
        "EP-07-1 H_wg live TractWaveguide wired": all(rows[v]["waveguide_ok"] for v in VOWELS),
        "EP-07-2 same-family H_wg ≈ H_kl_ss": bool(same_ok),
        "EP-07-3 multi-band + bridge residual computed": all(
            rows[v]["H_wg_vs_H_kl_ss"] and rows[v]["H_wg_vs_H_webster"]
            for v in VOWELS),
        "EP-07-4 formant peaks recorded": all(
            rows[v]["formants_webster"] and rows[v]["formants_kl_ss"]
            and rows[v]["formants_wg"] for v in VOWELS),
        "EP-07-G01 identity non-rewrite": bool(
            pcf1_sha == PCF1_SHA16_FREEZE) if pcf1_sha else False,
    }
    identity_preserving = bool(same_ok)
    all_pass = all(gates.values())

    findings = {
        "identity_preservation": "PASS" if identity_preserving else "FAIL",
        "same_family_bars": {"lsd_db": BAR_SAME_LSD, "band_db": BAR_SAME_BAND},
        "cross_family_bridge_bar": BAR_BRIDGE_RESID,
        "classification": (
            "H_wg ≈ H_kl_ss within bar → KL family is self-consistent (renderer path "
            "matches independent resolvent). Webster cross-family residual is a "
            "model-family gap, not identity failure."
            if identity_preserving else
            "H_wg vs H_kl_ss exceeded same-family bars → waveguide/lattice "
            "implementation gap; fix before claiming identity restoration."
        ),
    }

    out = {
        "phase": "EP-07-rev2",
        "gate": "EP-07 Identity Preservation (unified H family + live waveguide)",
        "verdict": "PASS" if all_pass else "FAIL",
        "identity_preservation": findings["identity_preservation"],
        "gates": {k: bool(v) for k, v in gates.items()},
        "assertions": assertions,
        "findings": findings,
        "per_vowel": rows,
        "source_separation": src_sep,
        "pcf1_sha16": pcf1_sha,
        "summary": (
            f"EP-07-rev2 {'PASS' if all_pass else 'FAIL'}; "
            f"identity_preservation={findings['identity_preservation']}"
        ),
        "h_family": {
            "H_ref_webster": "EP-06 ReferenceAcousticSolver",
            "H_kl_ss": "reference_acoustic.solver._kl_state_space_h",
            "H_wg": "tract.waveguide.TractWaveguide.impulse_response → rFFT",
            "bridge": "gain + tilt (dB vs log10 f) fitted out of cross-family residual",
        },
        "next": [
            "If same-family PASS and Webster bridge residual high: keep dual H_ref; "
            "certify KLRenderer against KL-family reference",
            "Wire full kl_renderer.render path H via impulse if needed",
        ],
        "refs": [
            "docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md Phase 7",
            "reference_acoustic/h_family.py",
        ],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    print(f"verdict={out['verdict']}  identity={out['identity_preservation']}")
    for k, v in out["gates"].items():
        print(f"  {'PASS' if v else 'FAIL'} {k}")
    for a in out["assertions"]:
        print(f"  ASSERT {a['id']} {a['claim']} ({a['evidence']})")
    for v in VOWELS:
        r = rows[v]
        s = r["H_wg_vs_H_kl_ss"]
        b = r["H_wg_vs_H_webster"]
        print(f"  {v}: wg_ok={r['waveguide_ok']} "
              f"sameLSD={s['raw_shape_lsd_db'] if s else None} "
              f"bridgeResid={b['bridge']['residual_shape_lsd_db'] if b else None}")
    print(f"wrote {OUT}")
    return 0 if all_pass else 1


def _shape_log(mag: np.ndarray) -> np.ndarray:
    m = np.asarray(mag, dtype=np.float64)
    m = m / (np.mean(m) + 1e-12)
    return 20 * np.log10(np.abs(m) + 1e-12)


if __name__ == "__main__":
    raise SystemExit(main())
