# -*- coding: utf-8 -*-
"""Singer source module — A2 arm B of the Source-Filter Rendering Quality
Audit & Minimal Intervention Study.

Authority:
  * Study DR (pre-registration s11, 2026-10-24):
    docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md
  * Proposal s3.2/s3.3 (source module owns LF params by register, jitter,
    band-specific aspiration; three-step estimation):
    docs/architecture/DSS_Rendering_Quality_Audit_Technical_Proposal_20261024.md
  * Singer source configuration = Layer 1/2/3 decomposition (target-voice
    fitting, NOT physiological inversion):
    docs/architecture/DSS_Speaker_Conditioned_Glottal_Source_Modeling_20261024.md

Scope (DR-1 authorized, source module ONLY):
  * fitted LF pulse parameterization (the engine's own 5 controls, same
    parameter maps as `differentiable.diff_glottal.DifferentiableGlottalModel`),
  * cycle-to-cycle variation (jitter = per-cycle period perturbation,
    shimmer = per-cycle amplitude perturbation, statistics measured from the
    reference corpus and stored in Layer 3 of the configuration),
  * band-aware aspiration: the existing EMA-lowpassed breath noise (softmax
    harmonic/noise mix law preserved, fitted per-register noise bias) plus a
    fitted-gain first-difference (HF-weighted) noise component targeting the
    measured 4-8 kHz aperiodicity band.

Everything here is config-gated: the production path NEVER calls this module
unless a singer source configuration is explicitly loaded by the renderer
(kl_renderer.KLRenderer(source_config=...)); the default path stays bit-exact
(verified by verify_a2_arm_b_gate.py against the audition manifest hashes).

Geometry, F0 targets, formant targets, phoneme boundaries, certification
criteria and duration are OUT OF SCOPE by construction: this module receives
f0/n/sample_rate and returns a normalized glottal-flow-like waveform, exactly
like the source it replaces.
"""
from __future__ import annotations

import math
from typing import Any, Dict, Mapping, Optional

import numpy as np

EPS = 1e-6
NOISE_SEED = 123  # same seeded-noise convention as the engine path
# DiffGlottalModel.noise_lowpass_cutoff default (A0 audit trace)
NOISE_LOWPASS_CUTOFF_HZ = 4000.0


# ---------------------------------------------------------------------------
# Parameter maps — IDENTICAL to differentiable/diff_glottal.py:43-55
# (the fitted deliverable must be renderable by the existing engine)
# ---------------------------------------------------------------------------
def map_tension_to_ra(tension: float) -> float:
    return 0.1 + 0.4 * min(max(float(tension), 0.0), 1.0)


def map_omega_to_re(omega: float) -> float:
    return 0.05 + 0.90 * min(max(float(omega), 0.0), 1.0)


def map_larynx_to_rk(larynx_r: float) -> float:
    return 0.1 + 0.3 * min(max(float(larynx_r), 0.0), 1.0)


def map_airflow_to_a0(airflow: float) -> float:
    return 0.5 + 0.5 * min(max(float(airflow), 0.0), 1.0)


def pulse_shape_from_controls(controls: Mapping[str, float]) -> Dict[str, float]:
    """Engine control vector -> (Ra, Re, Rk, A0, alpha) pulse parameters."""
    ra = float(np.clip(map_tension_to_ra(controls["tension"]), 0.05, 0.95))
    re = float(np.clip(map_omega_to_re(controls["omega"]), 0.01, 0.99))
    rk = float(np.clip(map_larynx_to_rk(controls["larynx_r"]), 0.01, 0.5))
    a0 = float(np.clip(map_airflow_to_a0(controls["airflow"]), 0.1, 2.0))
    alpha = re / (1.0 - re + EPS)
    return {"Ra": ra, "Re": re, "Rk": rk, "A0": a0, "alpha": alpha}


# ---------------------------------------------------------------------------
# LF pulse (numpy mirror of diff_glottal._lf_pulse, plus cycle variation)
# ---------------------------------------------------------------------------
def lf_pulse_np(f0: float, n: int, sample_rate: int, ra: float, re: float,
                rk: float, a0: float, alpha: float,
                jitter_std: float = 0.0, shimmer_std: float = 0.0,
                rng: Optional[np.random.Generator] = None) -> np.ndarray:
    """Sample-level LF-variant pulse with per-cycle jitter/shimmer.

    Mirrors `DifferentiableGlottalModel._lf_pulse` exactly when
    jitter_std == shimmer_std == 0 (same clamps, same DEV-1 continuous
    open/close branches). With jitter/shimmer > 0 the per-cycle period is
    perturbed by (1 + j_k), j_k ~ N(0, jitter_std) and the per-cycle
    amplitude by (1 + s_k), s_k ~ N(0, shimmer_std) — Layer 3 of the
    singer source configuration. Phase stays continuous (cumulative).
    """
    rng = rng or np.random.default_rng(NOISE_SEED)
    inc0 = float(f0) / float(sample_rate)
    n_cyc = int(np.ceil(n * inc0)) + 3
    jit = rng.normal(0.0, float(jitter_std), n_cyc) if jitter_std > 0 \
        else np.zeros(n_cyc)
    shim = rng.normal(0.0, float(shimmer_std), n_cyc) if shimmer_std > 0 \
        else np.zeros(n_cyc)
    # per-cycle length in samples (relative perturbation of 1/f0)
    p_k = (1.0 + jit) / inc0
    p_k = np.maximum(p_k, 2.0)  # degenerate-cycle guard
    bounds = np.cumsum(p_k)
    t = np.arange(n, dtype=np.float64)
    cyc = np.clip(np.searchsorted(bounds, t, side="right"), 0, n_cyc - 1)
    start = np.concatenate(([0.0], bounds[:-1]))[cyc]
    phase = (t - start) / p_k[cyc]
    a0_k = a0 * (1.0 + shim[cyc])
    a0_k = np.clip(a0_k, 0.1, 2.0)

    u = np.empty(n, dtype=np.float64)
    open_m = phase <= ra
    # DEV-1 continuous open phase: sin rise 0 -> A0, width ra
    ph_o = np.minimum(phase[open_m], ra)
    s = np.sin(0.5 * math.pi * ph_o / max(ra, EPS))
    u[open_m] = a0_k[open_m] * s * np.power(s + EPS, alpha)
    # DEV-1 continuous close phase: exponential decay to 0 at cycle end
    ph_c = phase[~open_m]
    tc = np.clip((ph_c - ra) / max(1.0 - ra, EPS), 0.0, 1.0)
    u[~open_m] = a0_k[~open_m] * np.exp(-rk * tc) * (1.0 - tc)
    return u


def _ema_lowpass(x: np.ndarray, cutoff_hz: float, sample_rate: int) -> np.ndarray:
    """One-pole EMA lowpass — same filter law as
    DiffGlottalModel._lowpass_alpha/_ema_filter (vectorized recursion)."""
    rc = 1.0 / (2.0 * math.pi * float(cutoff_hz))
    dt = 1.0 / float(sample_rate)
    a = dt / (rc + dt)
    try:
        from scipy.signal import lfilter
        return lfilter([a], [1.0, -(1.0 - a)], x)
    except Exception:  # pragma: no cover - scipy fallback
        y = np.empty_like(x)
        acc = 0.0
        for i, v in enumerate(x):
            acc = (1.0 - a) * acc + a * v
            y[i] = acc
        return y


def _mix_weights(attack: float, airflow: float, noise_bias: float,
                 harmonic_bias: float = 0.0):
    """Same softmax mix law as DiffGlottalModel._mix_weights (A3 offset)."""
    attack = min(max(float(attack), 0.0), 1.0)
    airflow = min(max(float(airflow), 0.0), 1.0)
    noise_logit = 2.0 * attack + 2.0 * airflow + noise_bias
    harmonic_logit = 4.0 - 2.0 * attack - 2.0 * airflow + harmonic_bias
    e_n = math.exp(min(noise_logit, 50.0))
    e_h = math.exp(min(harmonic_logit, 50.0))
    return e_h / (e_h + e_n), e_n / (e_h + e_n)


# ---------------------------------------------------------------------------
# Layer 2 resolution (F0-conditional control table)
# ---------------------------------------------------------------------------
def resolve_layer2(config: Mapping[str, Any], f0_hz: float) -> Dict[str, float]:
    """Linear interpolation of the Layer-2 register table at f0_hz,
    clamped to the fitted range (documented in the configuration)."""
    rows = config["layer2_conditional"]["rows"]
    keys = ("tension", "airflow", "omega", "larynx_r", "attack", "noise_bias")
    fs = [float(r["f0_hz"]) for r in rows]
    x = min(max(float(f0_hz), min(fs)), max(fs))
    if len(rows) == 1 or x <= fs[0]:
        lo_i = hi_i = 0 if x <= fs[0] else len(rows) - 1
    else:
        hi_i = int(np.searchsorted(fs, x))
        lo_i = max(0, hi_i - 1)
        hi_i = min(hi_i, len(rows) - 1)
        if hi_i == lo_i:
            hi_i = min(lo_i + 1, len(rows) - 1)
    if hi_i == lo_i:
        w = 0.0
    else:
        w = (x - fs[lo_i]) / (fs[hi_i] - fs[lo_i])
    out = {}
    for k in keys:
        if k not in rows[0]:
            continue
        v_lo = float(rows[lo_i][k])
        v_hi = float(rows[hi_i][k])
        out[k] = v_lo + w * (v_hi - v_lo)
    return out


# ---------------------------------------------------------------------------
# Arm-B source synthesis (renderer seam entry point)
# ---------------------------------------------------------------------------
def singer_source_u16k(f0: float, n: int, sample_rate: int,
                       config: Mapping[str, Any]) -> np.ndarray:
    """Glottal-flow-like waveform from a singer source configuration.

    Replaces `lf_flow` ONLY when the renderer has an explicit singer source
    configuration loaded. Output is normalized to unit peak-relative scale
    comparable to the engine LF output (peak ~= A0), and seeded
    deterministically (NOISE_SEED) so renders are reproducible.
    """
    l3 = config["layer3_cycle_variation"]
    asp = l3.get("aspiration", {})
    ctrl = resolve_layer2(config, f0)
    shape = pulse_shape_from_controls(ctrl)
    rng = np.random.default_rng(NOISE_SEED)
    u_h = lf_pulse_np(
        f0=f0, n=n, sample_rate=sample_rate,
        ra=shape["Ra"], re=shape["Re"], rk=shape["Rk"], a0=shape["A0"],
        alpha=shape["alpha"],
        jitter_std=float(l3.get("jitter_local_std", 0.0)),
        shimmer_std=float(l3.get("shimmer_local_std", 0.0)),
        rng=rng,
    )
    w_h, w_n = _mix_weights(ctrl.get("attack", 0.3), ctrl.get("airflow", 0.4),
                            ctrl.get("noise_bias", 0.0))
    noise = rng.standard_normal(n)
    n_lp = _ema_lowpass(noise, float(asp.get("noise_lowpass_cutoff_hz",
                                             NOISE_LOWPASS_CUTOFF_HZ)),
                        sample_rate)
    u = w_h * u_h + w_n * n_lp / (np.std(n_lp) + EPS)
    # band-aware HF aspiration: first-difference (HF-weighted) noise at a
    # fitted gain — replaces the single-beta regime map's HF deficit
    # (A1: ap_4k_8k 0.30 vs natural 0.55-0.76).
    hf_gain = float(asp.get("hf_noise_gain", 0.0))
    if hf_gain > 0.0:
        n_hf = np.diff(noise, prepend=noise[:1])
        u = u + hf_gain * n_hf / (np.std(n_hf) + EPS)
    return u
