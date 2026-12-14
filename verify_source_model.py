# -*- coding: utf-8 -*-
"""G-SRC-0 gate -- the source-layer seam changes nothing.

Authority: docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md (rev2, APPROVED)
  * G-SRC-0a  default source is sample-identical to the canonical call
  * G-SRC-0b  default routing resolves to `if_rd`, no arm active
  * G-SRC-0c  unknown / unactivated names fail closed (no silent fallback)
  * G-SRC-0d  canonical source waveform pin (sha256_16)
  * G-SRC-0e  the seam does not import the renderer
  * G-SRC-0f  the golden render baseline was not re-blessed
  * G-SRC-0g  determinism: same spec, twice, bit-identical

This gate does NOT cover the canonical render itself; that is
verify_render_golden.py (also G-SRC-0e of the DR).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tract.source_interface import lf_flow_f0t_rd  # noqa: E402
import tract.source_model as sm  # noqa: E402

OUT = ROOT / "verify_source_model_out.json"
GOLDEN = ROOT / "golden" / "render_baseline.json"

#: sha256_float32 of the canonical render, as blessed 2026-12-06 (do not edit
#: without an intended-sound change and a `--bless` re-run of
#: verify_render_golden.py).
#: History: 29ca1635... (2026-12-06, pre D-YUE-03) -> df02d6d4... (2026-12-12,
#: D-YUE-03 female L3 carriers; the canonical sentence path, not the source).
GOLDEN_SHA256 = "df02d6d4485a6872e0386b143728ef486883826f5aeaf4a7207fdd71e467e722"

#: Pinned canonical source waveforms (FE-SRC-01 / SRC-2026-12 Phase 0).
PINS = {
    "const340_rd1.1": "d8b0cd758baaf05a",
    "glide300_380_rd1.1_asp0.02": "d7f9d82581c7129b",
}

N = 16000
F0_CONST = np.full(N, 340.0)
F0_GLIDE = np.linspace(300.0, 380.0, N)

#: (label, f0, n_out, sample_rate, controls) -- covers every canonical branch
MATRIX = [
    ("default_rd1.0", F0_CONST, N, 16000, {}),
    ("canonical_rd1.1", F0_CONST, N, 16000, {"rd": 1.1}),
    ("glide_rd1.1", F0_GLIDE, N, 16000, {"rd": 1.1}),
    ("glide_aspiration", F0_GLIDE, N, 16000, {"rd": 1.1, "aspiration": 0.02}),
    ("asp_oq_mod_open", F0_CONST, N, 16000,
     {"rd": 1.1, "asp_oq_mod": 1.0, "asp_gate_peak": 0.5, "asp_gate_width": 0.35}),
    ("cycle_variation", F0_CONST, N, 16000, {"rd": 1.1, "jitter": 0.01, "shimmer": 0.05}),
    ("te_step_legacy", F0_CONST, N, 16000, {"rd": 1.1, "te_step_legacy": True}),
    ("sr_44100", F0_CONST, 44100, 44100, {"rd": 1.1, "airflow": 0.3}),
]


def bytes16(u) -> str:
    return hashlib.sha256(sm.to_float64(u).tobytes()).hexdigest()[:16]


def same(a, b) -> bool:
    if isinstance(a, torch.Tensor) and isinstance(b, torch.Tensor):
        return a.shape == b.shape and torch.equal(a, b)
    return sm.to_float64(a).tobytes() == sm.to_float64(b).tobytes()


def main() -> int:
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "pass": bool(ok), "detail": detail})

    # --- G-SRC-0a: sample identity across the whole matrix -------------------
    rows, ok_a = [], True
    for label, f0, n, sr, ctrl in MATRIX:
        direct = lf_flow_f0t_rd(f0, n, sample_rate=sr, **ctrl)
        via = sm.render_source(sm.SourceSpec(f0_t_hz=f0, n_out=n,
                                             sample_rate=sr, controls=ctrl,
                                             label=label))
        eq = same(direct, via)
        ok_a = ok_a and eq
        rows.append({"case": label, "identical": eq,
                     "sha16_direct": bytes16(direct), "sha16_via_seam": bytes16(via),
                     "dtype": str(getattr(via, "dtype", type(via).__name__)),
                     "shape": list(getattr(via, "shape", ()))})
    add("G-SRC-0a_default_sample_identical", ok_a, {"n_cases": len(rows), "cases": rows})

    # --- G-SRC-0b: default routing -----------------------------------------
    spec = sm.SourceSpec(f0_t_hz=F0_CONST, n_out=N, controls={"rd": 1.1})
    implicit = sm.render_source(spec)
    explicit = sm.render_source(spec, "if_rd")
    ok_b = (sm.default_source_name() == "if_rd"
            and same(implicit, explicit)
            and sm.active_sources() == ("if_rd",)
            and isinstance(sm.get_source(), sm.LFRDSource))
    add("G-SRC-0b_default_route", ok_b,
        {"default": sm.default_source_name(), "active": list(sm.active_sources()),
         "known": list(sm.known_sources()),
         "implicit_matches_explicit": same(implicit, explicit)})

    # --- G-SRC-0c: fail closed ---------------------------------------------
    cases = []
    try:
        sm.render_source(spec, "src_b_temporal")
        cases.append({"case": "unregistered_arm", "raised": False})
    except KeyError as exc:
        cases.append({"case": "unregistered_arm", "raised": True,
                      "exc": type(exc).__name__})
    try:
        sm.activate_source("src_c_noise")
        cases.append({"case": "activate_unknown", "raised": False})
    except KeyError as exc:
        cases.append({"case": "activate_unknown", "raised": True,
                      "exc": type(exc).__name__})
    try:
        sm.render_source(spec, "singer_config")  # known but NOT active
        cases.append({"case": "known_but_inactive", "raised": False})
    except KeyError as exc:
        cases.append({"case": "known_but_inactive", "raised": True,
                      "exc": type(exc).__name__})
    try:
        sm.SourceSpec(f0_t_hz=F0_CONST, n_out=N, controls={"sample_rate": 22050})
        cases.append({"case": "reserved_control_key", "raised": False})
    except ValueError as exc:
        cases.append({"case": "reserved_control_key", "raised": True,
                      "exc": type(exc).__name__})
    try:
        sm.SourceSpec(f0_t_hz=F0_CONST, n_out=0)
        cases.append({"case": "bad_n_out", "raised": False})
    except ValueError as exc:
        cases.append({"case": "bad_n_out", "raised": True,
                      "exc": type(exc).__name__})
    ok_c = all(c["raised"] for c in cases)
    add("G-SRC-0c_fail_closed", ok_c, {"cases": cases})

    # --- G-SRC-0d: source pin ----------------------------------------------
    pin_rows = []
    for key, expected in PINS.items():
        if key == "const340_rd1.1":
            got = bytes16(sm.render_source(sm.SourceSpec(
                f0_t_hz=F0_CONST, n_out=N, controls={"rd": 1.1})))
        else:
            got = bytes16(sm.render_source(sm.SourceSpec(
                f0_t_hz=F0_GLIDE, n_out=N,
                controls={"rd": 1.1, "aspiration": 0.02})))
        pin_rows.append({"pin": key, "expected": expected, "got": got,
                         "match": got == expected})
    ok_d = all(r["match"] for r in pin_rows)
    add("G-SRC-0d_source_pin", ok_d, {"pins": pin_rows})

    # --- G-SRC-0e: no renderer import --------------------------------------
    ok_e = "kl_renderer" not in sys.modules
    add("G-SRC-0e_no_renderer_import", ok_e,
        {"kl_renderer_imported": not ok_e,
         "seam_modules": sorted(m for m in sys.modules
                                if m.startswith("tract.source_"))})

    # --- G-SRC-0f: golden not re-blessed -----------------------------------
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    got_sha = golden.get("sha256_float32")
    ok_f = got_sha == GOLDEN_SHA256
    add("G-SRC-0f_golden_unchanged", ok_f,
        {"golden_sha256": got_sha, "expected": GOLDEN_SHA256,
         "blessed_utc": golden.get("blessed_utc")})

    # --- G-SRC-0g: determinism ---------------------------------------------
    a = sm.render_source(spec)
    b = sm.render_source(spec)
    ok_g = same(a, b) and bytes16(a) == bytes16(b)
    add("G-SRC-0g_determinism", ok_g, {"sha16": bytes16(a), "sha16_rep2": bytes16(b)})

    n_pass = sum(1 for c in checks if c["pass"])
    evidence = {
        "gate": "verify_source_model",
        "date": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "dr": "docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md (rev2)",
        "experiment_identity": "SRC-2026-12 Phase 0",
        "all_pass": n_pass == len(checks),
        "n_checks": len(checks),
        "n_pass": n_pass,
        "checks": checks,
    }
    Path(OUT).write_text(json.dumps(evidence, indent=1, ensure_ascii=False), encoding="utf-8")

    for c in checks:
        print("%s %s" % ("PASS" if c["pass"] else "FAIL", c["check"]))
        if not c["pass"]:
            print("     ", json.dumps(c["detail"], ensure_ascii=False)[:900])
    print("%d/%d" % (n_pass, len(checks)))
    return 0 if n_pass == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())