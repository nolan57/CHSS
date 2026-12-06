# -*- coding: utf-8 -*-
"""SRC-B arm -- per-cycle closure / energy envelope (SRC-2026-12, Phase 1).

Authority:
  * docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md (rev2, APPROVED)
    s3.2 (SRC-B: the ONLY change is per-cycle closure instant / closing
    steepness / cycle-peak envelope; pulse family and noise law unchanged),
    s3.3 (no fit), s2.2 (prohibited: LF refit, simultaneous LF + cycle
    variation + noise, renderer changes)
  * docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md
    principal ruling item 4 (no simultaneous new LF + cycle-variation + noise)
  * checklist S1.2-S1.4

What this arm is:
  The canonical LF-family flow (`tract.source_interface.lf_flow_f0t_rd`) with
  ONE additional mechanism: a scalar *per-cycle effort envelope* E_k that
  modulates the three quantities SRC-B is allowed to touch:

      te_k  = oq_k * T0_k     with  oq_k  = oq  * (1 - closure_depth * E_k)
      tau_k = ta_k * T0_k     with  ta_k  = ta  * (1 - steep_depth   * E_k)
      peak_k                  with  gain_k = 1 + peak_depth * E_k

  i.e. higher effort -> earlier closure instant (smaller open quotient),
  sharper closing return, larger cycle peak. The rd -> (oq, ta) MAP ITSELF is
  not re-fitted; it is only scaled per cycle. The LF pulse family (sin^2 rise,
  exponential hold, te-continuous return, cycle-wrap fade) and the aspiration
  noise law (same FIR-shaped noise, same seeds) are copied verbatim from
  `lf_flow_f0t_rd`, so the only difference is the three per-cycle factors.

How E_k is formed (deterministic; no random numbers):
      E_k = clip(drift_weight * sin(2*pi*drift_hz*t_k)
                 + motion_weight * tanh( (d log2 f0 / dt)_k / motion_ref ), -1, 1)

  * drift  -- a slow effort/breath-support undulation. This is what gives
    even a perfectly level, constant-F0 note a per-cycle envelope; that is
    the material that produced the "uniform sustained vowel" percept
    (DR-2 s12 P2, baseline 0/7).
  * motion -- vocal-fold tension / subglottal pressure follows pitch motion.
    On tone contours, glides and vibrato the pulse shape co-varies with F0;
    on a static F0 this term is exactly zero.

  Both terms act through the SAME envelope, so this stays one mechanism
  (ruling item 4). Nothing here is jitter or shimmer: no RNG, no per-cycle
  random draw, and the canonical `jitter` / `shimmer` / `asp_oq_mod` /
  `te_step_legacy` controls are REJECTED rather than forwarded.

Guarantees (checked by verify_src_b_arm.py):
  * ``closure_depth == steep_depth == peak_depth == 0`` reproduces
    `lf_flow_f0t_rd` bit-for-bit, aspiration included.
  * F0 ownership is untouched: the phase integral is the canonical one, so
    the closing-edge F0 of the arm equals the canonical F0 (the arm changes
    pulse shape, not period).
  * registration is explicit and the arm is never active by default.

Known limitation (registered, not hidden): ``drift_hz`` is a fixed rate, so
the arm is a *local* per-cycle mechanism (no look-ahead, no note/phrase
segmentation). It is intended for phrase-length renders; a song-level
breath model would be a different mechanism and a different DR.
"""
from __future__ import annotations

import numpy as np
import torch

from tract.source_model import SourceModel, register_source

NAME = "src_b_temporal"

#: Registered arm parameterisation (frozen before any render; see S1.1).
#:
#: Depth rationale (physics, NOT a fit to any audio -- DR s3.3):
#:   * Subglottal pressure in sustained singing fluctuates by roughly 5-10 %
#:     over a phrase (respiratory support), and glottal open quotient and
#:     closing return co-vary with it. Radiation + tract pass the pressure
#:     swing through at ~1-3 dB SPL peak-to-peak, which is the audible but
#:     not tremolo-wobble band.
#:   * peak_depth 0.25 -> +-1.1 dB (2.2 dB p-p) at |E| = 1
#:   * closure_depth 0.12 -> oq moves ~6 % p-p at |E| = 1 (harmonic tilt /
#:     H1-H2 co-motion; the part a level-only envelope cannot give)
#:   * steep_depth 0.14  -> closing return time moves ~14 % relative
#: Both drift rates below 0.5 Hz so the envelope reads as support, not vibrato.
ARM_DEFAULTS = {
    "closure_depth": 0.12,        # open-quotient relative modulation at |E|=1
    "steep_depth": 0.14,          # closing return (tau) relative modulation
    "peak_depth": 0.25,           # cycle peak relative modulation (approx +-1.1 dB)
    "drift_hz": 0.35,             # slow effort/breath-support undulation
    "drift_weight": 0.55,
    "motion_weight": 0.45,
    "motion_ref_st_per_s": 12.0,  # semitones/s that maps to |tanh| ~ 0.76
    "motion_smooth_s": 0.040,     # ~13 cycles at 340 Hz
}

#: Hard bounds. Outside these the arm is not the registered experiment.
ARM_BOUNDS = {
    "closure_depth": (0.0, 0.30),
    "steep_depth": (0.0, 0.30),
    "peak_depth": (0.0, 0.35),
    "drift_hz": (0.0, 2.0),
    "drift_weight": (0.0, 1.0),
    "motion_weight": (0.0, 1.0),
}

#: Controls the canonical source owns that SRC-B must NOT use (they are
#: other mechanisms: random period/amplitude perturbation, noise gating,
#: legacy pulse shape).
REJECTED_CONTROLS = ("jitter", "shimmer", "asp_oq_mod",
                     "asp_gate_peak", "asp_gate_width", "te_step_legacy")

_ALLOWED = frozenset({
    "airflow", "rd", "noise_seed", "aspiration", "aspiration_seed",
    "closure_depth", "steep_depth", "peak_depth", "drift_hz",
    "drift_weight", "motion_weight", "motion_ref_st_per_s",
    "motion_smooth_s",
})


def _validate(controls: dict) -> dict:
    unknown = set(controls) - _ALLOWED
    if unknown:
        raise ValueError(
            "src_b_temporal: unsupported control(s) %s -- this arm is one "
            "mechanism; use if_rd for anything else" % ", ".join(sorted(unknown)))
    for key in REJECTED_CONTROLS:
        val = controls.get(key)
        if val is None:
            continue
        if key == "te_step_legacy":
            bad = bool(val)
        else:
            bad = float(val) != 0.0
        if bad:
            raise ValueError(
                "src_b_temporal: %s=%r is a different mechanism and is not "
                "permitted in SRC-B" % (key, val))
    p = dict(ARM_DEFAULTS)
    for key in ARM_DEFAULTS:
        if key in controls:
            p[key] = float(controls[key])
    for key, (lo, hi) in ARM_BOUNDS.items():
        if not (lo <= p[key] <= hi):
            raise ValueError("src_b_temporal: %s=%r outside registered bounds "
                             "[%g, %g]" % (key, p[key], lo, hi))
    if p["motion_ref_st_per_s"] <= 0.0:
        raise ValueError("src_b_temporal: motion_ref_st_per_s must be > 0")
    if p["motion_smooth_s"] < 0.0:
        raise ValueError("src_b_temporal: motion_smooth_s must be >= 0")
    return p


def effort_envelope(f0_n: np.ndarray, sample_rate: int, p: dict) -> dict:
    """Per-cycle effort envelope E_k and its per-sample expansion.

    Returns a dict with the per-cycle diagnostic arrays so evidence can show
    what the mechanism actually did (E range, oq/tau/gain factors).
    """
    sr = float(sample_rate)
    phase = np.cumsum(2.0 * np.pi * f0_n / sr)      # the canonical phase
    cyc = np.floor(phase / (2.0 * np.pi)).astype(np.int64)
    n_cyc = int(cyc[-1]) + 1
    starts = np.searchsorted(cyc, np.arange(n_cyc), side="left")
    lens = np.diff(np.r_[starts, f0_n.size]).astype(np.float64)
    lens = np.maximum(lens, 1.0)
    period = lens / sr
    if n_cyc > 1:
        period[-1] = period[-2]                     # truncated final cycle
    t_k = (starts + 0.5 * lens) / sr
    f0_k = 1.0 / period

    drift = np.sin(2.0 * np.pi * p["drift_hz"] * t_k)

    # Pitch motion is measured on the INPUT F0 trajectory, not on the
    # cycle-length estimate: at 340 Hz the integer period alternates 47/48
    # samples, which reads as ~7 Hz / ~11 st/s of false slope if differenced.
    # Units are semitones per second.
    l2_n = 12.0 * np.log2(np.maximum(f0_n, 1e-9))
    half = max(1, int(round(0.5 * p["motion_smooth_s"] * sr)))
    idx = np.arange(f0_n.size)
    lo_i = np.clip(idx - half, 0, f0_n.size - 1)
    hi_i = np.clip(idx + half, 0, f0_n.size - 1)
    slope_n = (l2_n[hi_i] - l2_n[lo_i]) / (np.maximum(hi_i - lo_i, 1) / sr)
    slope = np.add.reduceat(slope_n, starts) / lens
    motion = np.tanh(slope / p["motion_ref_st_per_s"])

    effort = p["drift_weight"] * drift + p["motion_weight"] * motion
    effort = np.clip(effort, -1.0, 1.0)

    return {
        "cycle_index": cyc,
        "n_cycles": n_cyc,
        "t_k": t_k,
        "f0_k": f0_k,
        "effort_k": effort,
        "effort_n": effort[cyc],
        "drift_k": drift,
        "motion_k": motion,
    }


def src_b_temporal(f0_t_hz, n_out, sample_rate=16000, airflow=0.4, rd=1.0,
                   noise_seed=123, aspiration=None, aspiration_seed=123,
                   **arm_controls):
    """SRC-B flow: canonical LF pulse + per-cycle effort envelope.

    Returns (B=1, n_out) torch.float32, same shape contract as
    ``tract.source_interface.lf_flow_f0t_rd``.
    """
    p = _validate(dict(arm_controls))
    f0 = np.asarray(f0_t_hz, dtype=np.float64).reshape(-1)
    n_out = int(n_out)
    if f0.size == 0:
        return torch.zeros(1, max(1, n_out))
    if f0.size == 1:
        f0 = np.full(max(2, n_out), float(f0[0]))
    x_src = np.linspace(0.0, 1.0, f0.size)
    x_dst = np.linspace(0.0, 1.0, n_out)
    f0_n = np.interp(x_dst, x_src, f0)
    f0_n = np.clip(f0_n, 40.0, 2000.0)

    rd_arr = np.asarray(rd, dtype=np.float64)
    if rd_arr.ndim == 0:
        rd_arr = rd_arr.reshape(1)
    rd_arr = np.clip(rd_arr, 0.21, 3.6)
    if rd_arr.size == 1:
        rd_n = np.full(f0_n.shape, float(rd_arr[0]))
    else:
        rd_n = np.interp(x_dst, np.linspace(0.0, 1.0, rd_arr.size), rd_arr)

    # ---- per-cycle effort envelope (the only new mechanism) --------------
    env = effort_envelope(f0_n, sample_rate, p)
    e_n = env["effort_n"]

    fx = (3.0 - 2.0 * rd_n + np.sqrt(4.0 * rd_n * rd_n
                                     - 2.0 * rd_n + 5.0)) \
        / (6.0 * (1.0 + rd_n))
    oq = np.clip(1.0 - fx, 0.40, 0.85)
    ta_frac = np.clip(0.02 + 0.06 * (rd_n - 0.8), 0.02, 0.25)
    tp_frac = np.clip(0.35 - 0.10 * rd_n, 0.15, 0.35)

    # ---- the three permitted per-cycle modifications ---------------------
    oq_k = np.clip(oq * (1.0 - p["closure_depth"] * e_n), 0.40, 0.85)
    ta_k = np.clip(ta_frac * (1.0 - p["steep_depth"] * e_n), 0.02, 0.25)
    gain_n = 1.0 + p["peak_depth"] * e_n

    T0_n = 1.0 / f0_n
    tp_n = tp_frac * T0_n
    te_n = oq_k * T0_n
    tau_n = ta_k * T0_n

    phase = np.cumsum(2.0 * np.pi * f0_n / float(sample_rate))
    t_cyc = (phase / (2.0 * np.pi) % 1.0) * T0_n
    u = np.zeros_like(t_cyc)
    m_rise = t_cyc < tp_n
    m_hold = (~m_rise) & (t_cyc < te_n)
    m_ret = t_cyc >= te_n
    u[m_rise] = np.sin(0.5 * np.pi * t_cyc[m_rise] / tp_n[m_rise]) ** 2
    u[m_hold] = np.exp(-(t_cyc[m_hold] - tp_n[m_hold])
                       / (0.30 * T0_n[m_hold]))
    u_te = np.exp(-(te_n - tp_n) / (0.30 * T0_n))
    u[m_ret] = u_te[m_ret] * np.exp(-(t_cyc[m_ret] - te_n[m_ret])
                                    / tau_n[m_ret])

    x_norm = t_cyc / T0_n
    fade = np.ones_like(u)
    m_fade = x_norm >= 0.96
    fade[m_fade] = 0.5 * (1.0 + np.cos(np.pi * (x_norm[m_fade] - 0.96)
                                       / 0.04))
    u = u * fade
    u = u * float(0.5 + 0.5 * airflow)
    u = u * gain_n

    # ---- aspiration noise: the canonical law, verbatim -------------------
    if aspiration is not None:
        asp = np.clip(np.asarray(aspiration, dtype=np.float64), 0.0, 0.12)
        if asp.ndim == 0:
            asp = np.full(u.shape, float(asp))
        else:
            asp = np.interp(x_dst, np.linspace(0.0, 1.0, asp.size), asp)
        if float(asp.max()) > 1e-6:
            rng = np.random.default_rng(int(aspiration_seed))
            noise = rng.standard_normal(u.shape[0])
            n_f = 31
            m = np.arange(n_f) - (n_f - 1) / 2
            kern = np.sinc(2.0 * 3500.0 / float(sample_rate) * m) \
                * np.hanning(n_f)
            kern = kern / kern.sum()
            lp = np.convolve(noise, kern, mode="same")
            lp = lp / (lp.std() + 1e-9)
            u = u + asp * lp * (u.std() + 1e-9)
    return torch.from_numpy(u.astype(np.float32)).unsqueeze(0)


class TemporalSource(SourceModel):
    """Registered `src_b_temporal` implementation (never active by default)."""

    name = NAME

    def __call__(self, spec):
        return src_b_temporal(
            spec.f0_t_hz, spec.n_out, sample_rate=spec.sample_rate,
            **dict(spec.controls))


def register() -> str:
    """Idempotently register the arm. Registration does NOT activate it."""
    return register_source(TemporalSource())


# Import-time registration is the S1.2 contract: importing the arm module is
# what makes the name known; selecting it still requires activate_source().
register()
