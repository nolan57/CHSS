# -*- coding: utf-8 -*-
"""SRC-B arm gate -- S1.2/S1.3/S1.4 (build-time, no listening).

Authority:
  * docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md (rev2, APPROVED)
  * docs/checklists/Source_Layer_Unfreeze_SRC-2026-12_Checklist.md S1.2-S1.4

Checks
  G-SRC-B-1  registration: `src_b_temporal` known, NOT active; activation is
             explicit and reversible; default source unchanged (S1.2)
  G-SRC-B-2  single mechanism: jitter / shimmer / asp_oq_mod / te_step_legacy
             / unknown controls / out-of-bounds depths all fail closed (S1.3)
  G-SRC-B-3  zero-modulation identity: closure=steep=peak=0 reproduces
             `lf_flow_f0t_rd` BIT-EXACT, aspiration and rd trajectory included
             (S1.3 -- proves pulse family + noise law untouched)
  G-SRC-B-4  each permitted knob acts: closure / steep / peak individually move
             the waveform, and F0 (closing-edge period) is unchanged (S1.3)
  G-SRC-B-5  determinism: two calls are bit-identical (S1.4 / G-SRC-6 preview)
  G-SRC-B-6  renderer untouched: the arm does not import `kl_renderer`; its
             file hash is recorded unchanged for the record (S1.4)
  G-SRC-B-7  envelope physics report (not a pass/fail gate): measured E range,
             local-level p95, 2-8 kHz share and tilt delta vs canonical on the
             Phase-B constant-385 material -- the stimulus-strength record the
             DR asks for (SIGNAL only; G-SRC-12 applies)

This gate does NOT listen and does NOT decide. S1.5-S1.13 are the measurement
phase; the verdict is the owner's (PERCEPTUAL AUTHORITY).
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

from tract.source_interface import epoch_f0, lf_flow_f0t_rd  # noqa: E402
import tract.source_model as sm  # noqa: E402
from differentiable.source_arms_temporal import (  # noqa: E402
    ARM_BOUNDS, ARM_DEFAULTS, NAME, effort_envelope, register, src_b_temporal)

OUT = ROOT / "verify_src_b_arm_out.json"
RENDERER = ROOT / "kl_renderer.py"

N = 16000
SR = 16000
F0_CONST = np.full(N, 340.0)
F0_GLIDE = np.linspace(300.0, 380.0, N)

ZERO = {"closure_depth": 0.0, "steep_depth": 0.0, "peak_depth": 0.0}

MATRIX = [
    ("const340_rd1.1", F0_CONST, N, SR, {"rd": 1.1}),
    ("glide_rd1.1", F0_GLIDE, N, SR, {"rd": 1.1}),
    ("glide_asp0.02", F0_GLIDE, N, SR, {"rd": 1.1, "aspiration": 0.02}),
    ("rd_trajectory", F0_GLIDE, N, SR,
     {"rd": np.linspace(1.0, 1.4, N), "airflow": 0.3}),
    ("default_rd1.0", F0_CONST, N, SR, {}),
    ("sr_44100", F0_CONST, 44100, 44100, {"rd": 1.1}),
]


def sha16_tensor(u) -> str:
    arr = np.ascontiguousarray(sm.to_float64(u))
    return hashlib.sha256(arr.tobytes()).hexdigest()[:16]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frame_rms_db(y: np.ndarray, sr: int, win_s=0.10, hop_s=0.05):
    w = max(2, int(round(win_s * sr)))
    h = max(1, int(round(hop_s * sr)))
    y = np.asarray(y, dtype=np.float64)
    if y.size < w:
        return np.array([20.0 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-20)])
    frames = [y[i:i + w] for i in range(0, y.size - w + 1, h)]
    return np.array([20.0 * np.log10(np.sqrt(np.mean(f ** 2)) + 1e-20)
                     for f in frames])


def band_share_db(y: np.ndarray, sr: int, lo: float, hi: float) -> float:
    """Fraction of total power in [lo, hi] Hz, dB re total (2048/512 STFT)."""
    nfft, hop = 2048, 512
    win = np.hanning(nfft)
    y = np.asarray(y, dtype=np.float64)
    if y.size < nfft:
        y = np.pad(y, (0, nfft - y.size))
    acc = np.zeros(nfft // 2 + 1)
    cnt = 0
    for i in range(0, y.size - nfft + 1, hop):
        spec = np.abs(np.fft.rfft(y[i:i + nfft] * win)) ** 2
        acc += spec
        cnt += 1
    if cnt == 0:
        return float("nan")
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    m = (f >= lo) & (f < hi)
    tot = acc.sum() + 1e-30
    return float(10.0 * np.log10(acc[m].sum() / tot + 1e-30))


def tilt_db_per_khz(y: np.ndarray, sr: int) -> float:
    """LTS slope 500-4000 Hz, dB/kHz (the registered C0 chain family)."""
    nfft = min(4096, max(1024, 1 << int(np.ceil(np.log2(max(y.size, 2))))))
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    Y = 20.0 * np.log10(np.abs(np.fft.rfft(y, n=nfft)) + 1e-12)
    m = (f >= 500.0) & (f <= 4000.0)
    if m.sum() < 8:
        return float("nan")
    k = np.polyfit(f[m] / 1000.0, Y[m], 1)[0]
    return float(k)


def main() -> int:
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "pass": bool(ok), "detail": detail})

    # --- G-SRC-B-1: registration -----------------------------------------
    register()
    known = sm.known_sources()
    active = sm.active_sources()
    spec = sm.SourceSpec(f0_t_hz=F0_CONST, n_out=N, controls={"rd": 1.1})
    inactive_raises = False
    try:
        sm.get_source(NAME)
    except KeyError:
        inactive_raises = True
    sm.activate_source(NAME)
    selectable = sm.get_source(NAME).name == NAME
    sm.deactivate_source(NAME)
    default_still = sm.render_source(spec).shape == (1, N)
    ok1 = (NAME in known and active == ("if_rd",) and inactive_raises
           and selectable and sm.active_sources() == ("if_rd",) and default_still)
    add("G-SRC-B-1_registration_not_active", ok1, {
        "known": list(known), "active_before": list(active),
        "inactive_raises": inactive_raises, "explicit_activation": selectable,
        "active_after": list(sm.active_sources()),
        "default_renders": default_still,
    })

    # --- G-SRC-B-2: single mechanism / fail closed ------------------------
    cases = []
    bad = [
        ("jitter", {"jitter": 0.01}),
        ("shimmer", {"shimmer": 0.05}),
        ("asp_oq_mod", {"asp_oq_mod": 1.0}),
        ("asp_gate_peak", {"asp_gate_peak": 0.5}),
        ("te_step_legacy", {"te_step_legacy": True}),
        ("unknown_control", {"harmonic_bias": 0.5}),
        ("closure_out_of_bounds", {"closure_depth": 0.5}),
        ("steep_out_of_bounds", {"steep_depth": -0.1}),
        ("peak_out_of_bounds", {"peak_depth": 0.9}),
        ("drift_out_of_bounds", {"drift_hz": 5.0}),
    ]
    for label, ctrl in bad:
        try:
            src_b_temporal(F0_CONST, N, **ctrl)
            cases.append({"case": label, "raised": False})
        except (ValueError, TypeError) as exc:
            cases.append({"case": label, "raised": True,
                          "exc": type(exc).__name__})
    ok2 = all(c["raised"] for c in cases)
    add("G-SRC-B-2_single_mechanism_fail_closed", ok2, {"cases": cases})

    # --- G-SRC-B-3: zero-modulation identity -----------------------------
    rows, ok3 = [], True
    for label, f0, n, sr, ctrl in MATRIX:
        direct = lf_flow_f0t_rd(f0, n, sample_rate=sr, **ctrl)
        arm = src_b_temporal(f0, n, sample_rate=sr, **ZERO, **ctrl)
        eq = (direct.shape == arm.shape and torch.equal(direct, arm))
        ok3 = ok3 and eq
        rows.append({"case": label, "bit_identical": eq,
                     "sha16_direct": sha16_tensor(direct),
                     "sha16_arm": sha16_tensor(arm)})
    add("G-SRC-B-3_zero_depth_bit_identical", ok3, {"cases": rows})

    # --- G-SRC-B-4: each knob acts, F0 untouched -------------------------
    # Phase-B style material: 3 x 450 ms vowel units, constant 385 Hz.
    n_pb = int(round(1.35 * SR))
    f0_pb = np.full(n_pb, 385.0)
    base = src_b_temporal(f0_pb, n_pb, rd=1.1, **ZERO)
    f0_base = epoch_f0(base, SR)
    knob = []
    ok4 = True
    for label, ctrl, expect_move in (
            ("closure_only", {**ZERO, "closure_depth": ARM_DEFAULTS["closure_depth"]}, True),
            ("steep_only", {**ZERO, "steep_depth": ARM_DEFAULTS["steep_depth"]}, True),
            ("peak_only", {**ZERO, "peak_depth": ARM_DEFAULTS["peak_depth"]}, True),
            ("all_default", dict(ARM_DEFAULTS), True)):
        y = src_b_temporal(f0_pb, n_pb, rd=1.1, **ctrl)
        diff = float(np.max(np.abs(sm.to_float64(y) - sm.to_float64(base))))
        moved = diff > 1e-9
        f0_y = epoch_f0(y, SR)
        cents = (None if (f0_y is None or f0_base is None)
                 else float(1200.0 * np.log2(f0_y / f0_base)))
        ok4 = ok4 and (moved == expect_move) and (cents is None or abs(cents) <= 0.5)
        knob.append({"case": label, "max_abs_diff": diff, "moved": moved,
                     "epoch_f0_base_hz": f0_base, "epoch_f0_arm_hz": f0_y,
                     "f0_delta_cents": cents})
    add("G-SRC-B-4_knobs_act_f0_untouched", ok4, {"cases": knob})

    # --- G-SRC-B-5: determinism -------------------------------------------
    a = src_b_temporal(f0_pb, n_pb, rd=1.1, **ARM_DEFAULTS)
    b = src_b_temporal(f0_pb, n_pb, rd=1.1, **ARM_DEFAULTS)
    ok5 = torch.equal(a, b)
    add("G-SRC-B-5_determinism", ok5,
        {"sha16": sha16_tensor(a), "sha16_rep2": sha16_tensor(b)})

    # --- G-SRC-B-6: renderer untouched ------------------------------------
    ok6 = "kl_renderer" not in sys.modules
    add("G-SRC-B-6_renderer_not_imported", ok6, {
        "kl_renderer_imported": not ok6,
        "kl_renderer_sha256": sha256_file(RENDERER) if RENDERER.exists() else None,
        "arm_modules": sorted(m for m in sys.modules
                              if "source_arms_temporal" in m),
    })

    # --- G-SRC-B-7: envelope report (SIGNAL, informational) ---------------
    arm_pb = src_b_temporal(f0_pb, n_pb, rd=1.1, **ARM_DEFAULTS)
    y_arm = sm.to_float64(arm_pb).reshape(-1)
    y_base = sm.to_float64(base).reshape(-1)
    f0n = np.clip(np.interp(np.linspace(0, 1, n_pb),
                            np.linspace(0, 1, f0_pb.size), f0_pb), 40, 2000)
    env = effort_envelope(f0n, SR, ARM_DEFAULTS)
    e = env["effort_k"]
    d_loc = frame_rms_db(y_arm, SR) - frame_rms_db(y_base, SR)
    report = {
        "material": "Phase-B style: 1.35 s constant 385 Hz, rd=1.1",
        "n_cycles": int(env["n_cycles"]),
        "effort_range": [float(e.min()), float(e.max())],
        "effort_abs_p95": float(np.percentile(np.abs(e), 95)),
        "oop_factor_range": [float((1 - ARM_DEFAULTS["closure_depth"] * e).min()),
                             float((1 - ARM_DEFAULTS["closure_depth"] * e).max())],
        "tau_factor_range": [float((1 - ARM_DEFAULTS["steep_depth"] * e).min()),
                             float((1 - ARM_DEFAULTS["steep_depth"] * e).max())],
        "peak_factor_range": [float((1 + ARM_DEFAULTS["peak_depth"] * e).min()),
                              float((1 + ARM_DEFAULTS["peak_depth"] * e).max())],
        "local_level_delta_p95_db": float(np.percentile(np.abs(d_loc), 95)),
        "local_level_delta_max_db": float(np.max(np.abs(d_loc))),
        "share_2_8k_delta_db": band_share_db(y_arm, SR, 2000, 8000)
        - band_share_db(y_base, SR, 2000, 8000),
        "tilt_delta_db_per_khz": tilt_db_per_khz(y_arm, SR)
        - tilt_db_per_khz(y_base, SR),
        "note": "SIGNAL only. Per G-SRC-12 this report may not be cited as "
                "support for 'no difference' if it inverts against the owner.",
    }
    add("G-SRC-B-7_envelope_report", True, report)

    n_pass = sum(1 for c in checks if c["pass"])
    evidence = {
        "gate": "verify_src_b_arm",
        "date": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "dr": "docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md (rev2)",
        "experiment_identity": "SRC-2026-12 Phase 1 (S1.2-S1.4)",
        "arm": NAME,
        "arm_defaults": dict(ARM_DEFAULTS),
        "arm_bounds": {k: list(v) for k, v in ARM_BOUNDS.items()},
        "arm_defaults_sha256": hashlib.sha256(
            json.dumps(ARM_DEFAULTS, sort_keys=True).encode()).hexdigest(),
        "all_pass": n_pass == len(checks),
        "n_checks": len(checks),
        "n_pass": n_pass,
        "checks": checks,
    }
    Path(OUT).write_text(json.dumps(evidence, indent=1, ensure_ascii=False),
                   encoding="utf-8")

    for c in checks:
        print("%s %s" % ("PASS" if c["pass"] else "FAIL", c["check"]))
        if not c["pass"]:
            print("     ", json.dumps(c["detail"], ensure_ascii=False)[:1200])
    print("%d/%d" % (n_pass, len(checks)))
    print("envelope report:", json.dumps(report, ensure_ascii=False)[:600])
    return 0 if n_pass == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
