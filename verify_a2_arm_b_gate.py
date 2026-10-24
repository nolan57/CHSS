# -*- coding: utf-8 -*-
"""verify_a2_arm_b_gate: A2 arm B seam gate — DEFAULT PATH BIT-EXACTNESS.

Study DR s11.3 (docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md):
"when no singer source configuration is loaded the renderer takes its
existing code path bit-exactly (verified against the audition manifest
buffer hashes)". The authoritative frozen-path reference is the FE-W1R-01
pre/post-adoption regression reference render_wave1_regression_prefix_ref.json
(recorded 2026-10-24T01:24:43Z at the FE-W1R-01 head; the kl_renderer.py:155
static-F0 branch was last touched by the aspiration DR commit d53fe2b, i.e.
BEFORE that reference — so the reference describes the current frozen path).
The audition_runtime/manifest.json buffer hashes are STALE (2026-10-03,
pre-d53fe2b aspiration map) — recorded here as a registered observation;
A1's current_dss wavs inherit that provenance.

Gates:
  G1  default-path bit-exactness: re-render 5 PCF-1 finals @ {385,120} +
      cv b+a @385 WITHOUT a source configuration and require buffer sha16
      == the prefix reference (proves the seam edit changed nothing when
      the config is absent).
  G2  arm-B seam active: the SAME trajectory rendered WITH the singer
      source configuration produces a DIFFERENT buffer (the seam is live),
      deterministic across two renders.
  G3  no-config determinism: two no-config renders are byte-identical.

Run:  python -X utf8 verify_a2_arm_b_gate.py
Out:  arm_b_render_gate_out.json (bit_exactness section; per-stimulus
      gate blocks are appended by render_a2_arm_b.py)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from phoneme_component import component_from_pcf1, P13IdentityContract  # noqa: E402
from phoneme_executable import ExecutionContext, ExecutablePhoneme  # noqa: E402
from render_audition_runtime import render_traj  # noqa: E402
from build_wave1_render_gate import (  # noqa: E402
    load_carriers, build_cv_trajectory, CLO_MS_T, REL_MS_T, VOT_MS_T,
    VOW_MS_T, F0_TARGET, PREFIX_REF,
)

OUT_JSON = os.path.join(BASE, "arm_b_render_gate_out.json")
CFG_PATH = os.path.join(BASE, "singer_source_configuration.json")


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def render_final(v, f0):
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][v],
                               identity_contract=P13IdentityContract())
    traj = ExecutablePhoneme(comp).execute(
        ExecutionContext(f0=float(f0), duration_ms=450.0))
    return traj


def main() -> int:
    ref = json.load(open(os.path.join(BASE, PREFIX_REF), encoding="utf-8"))
    cases = ref["cases"]

    gate = {
        "stage": "A2 arm B seam gate — default-path bit-exactness + seam activation (DR s11.3)",
        "study_dr": "docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md s11",
        "date_utc": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "reference": PREFIX_REF,
        "reference_date_utc": ref.get("date_utc"),
        "registered_observation_manifest_stale": (
            "audition_runtime/manifest.json buffer hashes are from the "
            "2026-10-03 run (pre-d53fe2b aspiration F0-regime map); the "
            "frozen-path authority for bit-exactness is the FE-W1R-01 "
            "prefix regression reference. A1's current_dss wavs inherit "
            "the stale provenance; A2 arm A renders fresh through the "
            "current frozen path for the paired comparison."),
        "G1_default_path_bit_exact": {"cases": {}, "pass": True},
        "G2_seam_active": {"pass": True},
        "G3_no_config_determinism": {"pass": True},
        "per_stimulus": {},
    }

    # ---- G1: default path bit-exactness (no config) -----------------------
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    for v in ("a", "i", "u", "e", "o"):
        for f0 in (385.0, 120.0):
            name = f"final_{v}_f0{int(f0)}"
            traj = render_final(v, f0)
            _, buf, _ = render_traj(traj, f0_regime=str(int(f0)))
            got = buf.sha16()
            want = cases[name]["buf_sha16"]
            ok = got == want
            gate["G1_default_path_bit_exact"]["cases"][name] = {
                "rendered": got, "reference": want, "match": ok}
            if not ok:
                gate["G1_default_path_bit_exact"]["pass"] = False
    _, a44_of = load_carriers()
    _, a44_a = a44_of("a")
    reg = json.load(open(os.path.join(BASE, "dA9_registry.json"),
                         encoding="utf-8"))
    spec_b = {**reg["onsets"]["b"], "id": "b"}
    traj = build_cv_trajectory(spec_b, a44_a, f0=F0_TARGET,
                               clo_ms=CLO_MS_T, rel_ms=REL_MS_T,
                               vot_ms=VOT_MS_T, vow_ms=VOW_MS_T)
    _, buf, _ = render_traj(traj, f0_regime="385")
    got = buf.sha16()
    want = cases["cv_b_a_385"]["buf_sha16"]
    ok = got == want
    gate["G1_default_path_bit_exact"]["cases"]["cv_b_a_385"] = {
        "rendered": got, "reference": want, "match": ok}
    if not ok:
        gate["G1_default_path_bit_exact"]["pass"] = False

    # ---- G2/G3: seam activation + determinism -----------------------------
    cfg = json.load(open(CFG_PATH, encoding="utf-8"))
    traj = render_final("a", 385.0)
    _, buf_a1, _ = render_traj(traj, f0_regime="385")
    traj = render_final("a", 385.0)
    _, buf_a2, _ = render_traj(traj, f0_regime="385")
    gate["G3_no_config_determinism"]["a_385"] = {
        "sha1": buf_a1.sha16(), "sha2": buf_a2.sha16(),
        "identical": buf_a1.sha16() == buf_a2.sha16()}
    gate["G3_no_config_determinism"]["pass"] = \
        buf_a1.sha16() == buf_a2.sha16()

    from kl_renderer import KLRenderer, DEFAULT_PARAMS
    from render_audition_runtime import LF, TARGET_SR
    from dss_runtime import RuntimeContext, RuntimeState

    def render_with_config(traj_, cfg_):
        rctx = RuntimeContext(sample_rate=TARGET_SR, renderer_id="kl44",
                              f0_regime="385")
        rstate = RuntimeState()
        r = KLRenderer(params=dict(DEFAULT_PARAMS), lf_controls=dict(LF),
                       source_config=cfg_)
        r.prepare(rctx, rstate)
        b = r.render(traj_, rctx, rstate)
        r.finalize()
        return b

    import copy
    cfg_a = copy.deepcopy(cfg)
    traj = render_final("a", 385.0)
    buf_b1 = render_with_config(traj, cfg_a)
    traj = render_final("a", 385.0)
    buf_b2 = render_with_config(traj, cfg_a)
    seam_active = buf_b1.sha16() != buf_a1.sha16()
    det = buf_b1.sha16() == buf_b2.sha16()
    finite = bool(np.isfinite(buf_b1.data).all()) and buf_b1.data.size > 1000
    gate["G2_seam_active"] = {
        "arm_a_sha16": buf_a1.sha16(), "arm_b_sha16": buf_b1.sha16(),
        "arm_b_sha16_repeat": buf_b2.sha16(),
        "differs_from_arm_a": seam_active, "deterministic": det,
        "finite": finite,
        "pass": bool(seam_active and det and finite)}

    gate["pass_all"] = bool(gate["G1_default_path_bit_exact"]["pass"]
                            and gate["G2_seam_active"]["pass"]
                            and gate["G3_no_config_determinism"]["pass"])
    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(gate, fp, indent=1, ensure_ascii=False)
    print("G1 default-path bit-exact:",
          "PASS" if gate["G1_default_path_bit_exact"]["pass"] else "FAIL")
    for k, c in gate["G1_default_path_bit_exact"]["cases"].items():
        print(f"  {k:20s} {c['rendered']} vs {c['reference']}",
              "OK" if c["match"] else "MISMATCH")
    print("G2 seam active:", "PASS" if gate["G2_seam_active"]["pass"] else "FAIL")
    print("G3 determinism:", "PASS" if gate["G3_no_config_determinism"]["pass"] else "FAIL")
    print("wrote", OUT_JSON)
    return 0 if gate["pass_all"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
