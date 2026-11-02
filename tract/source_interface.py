"""LF glottal source -> lattice-waveguide interface (V4.0-A5).

The DSS v6 LF source is `differentiable.diff_glottal.DifferentiableGlottalModel`
(16 kHz sample-level API, volume-velocity-like normalized waveform). The tract
lattice runs at ~86.5 kHz (one sample per 44-segment/17.5 cm tube). A5 bridges
the two without touching the LF model itself (the WBS keeps the glottal
authority chart locked to v6/B-spline control):

  1. synthesize U_g at the engine rate (16 kHz) with the v6 LF model,
  2. resample linearly to the lattice rate and scale to physical m^3/s,
  3. drive `TractWaveguide.forward` at the lattice rate,
  4. resample the radiated pressure back to the 16 kHz engine timeline.

Acceptance (WBS V4.0-A5, see verify_v40_a5_interface.py):
    G1   voiced render keeps f0 within +-1 cent of the target,
    G2   no reflection blow-up over 2 s (finite, bounded amplification),
    G3   engine-timeline round trip (16k) is finite and near-identical to the
         lattice signal (relative LSD < 1% over [80, 7000] Hz).
"""
import math

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from .waveguide import TractWaveguide

ENGINE_RATE = 16000
# nominal peak glottal flow at A0 = 1 (voice-source authority chart): a
# relaxed singer produces ~0.4-0.6 L/s peak flow -> 5e-4 m^3/s.
GLOTTAL_FLOW_GAIN = 5e-4


def lf_flow(f0, tension, airflow, omega, larynx_r, attack, n_16k,
            sample_rate=ENGINE_RATE, device="cpu",
            noise_bias=0.0, harmonic_bias=0.0):
    """v6 LF volume-velocity at 16 kHz (scalar controls, (B,) each).

    `noise_bias`/`harmonic_bias` adjust the harmonic-vs-breath-noise mix
    weights before synthesis (e.g. 0.0 keeps the v6 default; -6 pulls the
    breath-noise floor to ~0% for a clean modal vowel).
    """
    from differentiable.diff_glottal import DifferentiableGlottalModel
    dev = torch.device(device)
    controls = {
        "f0": torch.as_tensor(f0, device=dev).float().reshape(-1),
        "tension": torch.as_tensor(tension, device=dev).float().reshape(-1),
        "airflow": torch.as_tensor(airflow, device=dev).float().reshape(-1),
        "omega": torch.as_tensor(omega, device=dev).float().reshape(-1),
        "larynx_r": torch.as_tensor(larynx_r, device=dev).float().reshape(-1),
        "attack": torch.as_tensor(attack, device=dev).float().reshape(-1),
    }
    B = controls["f0"].shape[0]
    for k in ("tension", "airflow", "omega", "larynx_r", "attack"):
        if controls[k].numel() == 1:
            controls[k] = controls[k].expand(B)
    gl = DifferentiableGlottalModel(sample_rate=sample_rate)
    gl.noise_generator = torch.Generator().manual_seed(123)
    if noise_bias:
        gl.noise_bias = torch.nn.Parameter(torch.tensor(
            float(noise_bias), device=dev, dtype=torch.float32))
    if harmonic_bias:
        gl.harmonic_bias = torch.nn.Parameter(torch.tensor(
            float(harmonic_bias), device=dev, dtype=torch.float32))
    u_g = gl(**controls, n_samples=n_16k)          # (B, 16k) normalized
    return u_g, gl


def lf_flow_f0t_rd(f0_t_hz, n_out, sample_rate=ENGINE_RATE,
                   airflow=0.4, rd=1.0, noise_seed=123,
                   aspiration=None, aspiration_seed=123,
                   asp_oq_mod=0.0, asp_gate_peak=1.0, asp_gate_width=0.30,
                   jitter=0.0, jitter_seed=130,
                   shimmer=0.0, shimmer_seed=134,
                   te_step_legacy=False):
    """LF-family glottal FLOW keyed to the global waveshape parameter Rd
    (Fant 1995, "The LF-model revisited") — the pressed(-low Rd) to
    breathy(-high Rd) axis, the 声带发紧/费力 counter-knob.

    Rd -> (open quotient, Ta) mapping: the candidate Fant-1995 relation
        f(Rd) = (3 - 2 Rd + sqrt(4 Rd^2 - 2 Rd + 5)) / (6 (1 + Rd))
    is used INVERTED for the open quotient (Oq = 1 - f(Rd), clamped
    [0.40, 0.85]) so that HIGHER Rd = MORE open = breathier, and the
    return-phase fraction grows with Rd (Ta_frac = 0.02 + 0.06 (Rd-0.8),
    clamped [0.02, 0.25]: pressed = sharp exponential closure, breathy =
    soft). The mapping direction is validated EMPIRICALLY by the scan
    (scan_lf_rd.py: H1-H2 monotonic in Rd) — a documented candidate
    mapping, not a certified reproduction of Fant's tables (relation
    web-retrieved, cross-checked against Fant 1995 / Perrotin 2021,
    2026-11-01).

    Flow structure: LF-FAMILY FLOW — smooth sin^2 opening over the open
    phase + exponential Ta return that CONTINUES DOWNWARD from the
    hold-end value at te (te-continuity repair, Hypopharynx DR §9
    2026-11-02: the pre-repair flow restarted the return at 1.0 — a
    per-period upward step of ~0.64*peak at rd=1.1, a fundamental-rate
    broadband spike train = buzz/压喉; forensics
    pressed_axis_forensics_out.json §A) plus a half-cosine cycle-wrap
    fade over the final 4% (kills the high-rd wrap step). The
    exponential's sharpness remains the H1-H2 authority the Rosenberg
    cosines lack. F0(t)-faithful via the integrated phase,
    phase-continuous, deterministic. NOTE: this repair re-bases the
    rd->spectral authority (scan_lf_rd rerun records the new mapping)
    and nominally dates the G2 store thetas (not refitted this DR).

    Aperiodic realism knobs (2026-11-02, Hypopharynx+Aperiodic DR —
    ALL default 0.0 / inert so every gated path stays byte-identical):

    `asp_oq_mod` ∈ [0, 1]: per-cycle OPEN-QUOTIENT aspiration gating.
    0.0 = the shipped frame-flat aspiration level (untouched); 1.0 = the
    aspiration noise is fully gated by a per-cycle bump so the turbulence
    concentrates where the vocal-tract coupling is strongest instead of
    smearing uniformly over the period (WORLD-style open-phase noise
    modulation — a reference implementation, NOT a physical law; the
    bump shape is deliberately parameterized, see the two knobs below).

    `asp_gate_peak` ∈ (0, 1]: bump-peak POSITION as a fraction of the open
    quotient (0.5 = mid-open phase, 1.0 = at the closing instant te —
    physiologically plausible: flow velocity high, glottal gap narrow).
    `asp_gate_width` ∈ (0, 1]: bump WIDTH as a fraction of the open
    quotient (0.15 = sharp rolloff, 0.35 = wide). The gate is a Gaussian
    on the within-cycle phase x = t_cyc/T0 at mu = peak*OQ, sigma =
    width*OQ. Two registered presets: "open"  = (peak=0.5, width=0.35),
    "closure" = (peak=1.0, width=0.15). Calibration renders both,
    3-8 kHz aperiodic-energy distribution + listening decide the DR value.

    `jitter` ∈ [0, 0.03]: relative F0 perturbation (fraction). Slow
    smoothed white drift (30 ms moving average, std-normalized, seeded)
    multiplies f0 BEFORE the phase integration — continuous, no cycle
    segmentation, same smoothing convention as `shimmer`. Seeded
    (jitter_seed=130) for determinism.

    `shimmer` ∈ [0, 0.12]: cycle-scale amplitude perturbation as an
    AMPLITUDE RATIO (u *= 1 + shimmer*w; ±shimmer fraction, NOT dB —
    same caliber as lf_flow_f0t's shimmer and the R6 voice-distance
    evidence). 30 ms MA smoothed white drift, seeded (shimmer_seed=134).
    Ported from the Rosenberg path per the R6 finding (render 6.6% vs
    real singer 11.9% — flat amplitude reads as pressed delivery).

    RNG CONVENTION (Phase A DR §fit): in the differentiable twin
    (differentiable/diff_glottal_f0t.py, LBFGS Sample Learner path)
    jitter/shimmer MUST stay 0 during fitting — a true-random term would
    inject gradient noise and make fits unreproducible. Noise here is
    only enabled at final render, always from fixed seeds.

    Returns (B=1, n_out) tensor at `sample_rate`.
    """
    f0 = np.asarray(f0_t_hz, dtype=np.float64).reshape(-1)
    if f0.size == 0:
        return torch.zeros(1, max(1, int(n_out)))
    if f0.size == 1:
        f0 = np.full(max(2, int(n_out)), float(f0[0]))
    x_src = np.linspace(0.0, 1.0, f0.size)
    x_dst = np.linspace(0.0, 1.0, int(n_out))
    f0_n = np.interp(x_dst, x_src, f0)
    f0_n = np.clip(f0_n, 40.0, 2000.0)
    rd = np.asarray(rd, dtype=np.float64)
    if rd.ndim == 0:
        rd = rd.reshape(1)
    rd = np.clip(rd, 0.21, 3.6)
    if rd.size == 1:
        rd = np.full(f0_n.shape, float(rd[0]))
    else:
        x_src = np.linspace(0.0, 1.0, rd.size)
        rd = np.interp(x_dst, x_src, rd)          # per-sample Rd trajectory
    if jitter > 0.0:
        # per-cycle-scale F0 perturbation (Phase A DR): 30 ms MA smoothed
        # white, applied BEFORE the phase integration so the perturbation
        # is a true frequency modulation (phase-continuous). Seeded.
        rng_j = np.random.default_rng(int(jitter_seed))
        w = rng_j.standard_normal(f0_n.shape[0])
        k_j = max(3, int(0.030 * float(sample_rate)))
        w = np.convolve(w, np.ones(k_j) / k_j, mode="same")
        w = w / (w.std() + 1e-12)
        f0_n = f0_n * (1.0 + float(jitter) * w)
    fx = (3.0 - 2.0 * rd + np.sqrt(4.0 * rd * rd - 2.0 * rd + 5.0)) \
        / (6.0 * (1.0 + rd))
    oq = np.clip(1.0 - fx, 0.40, 0.85)
    # LF-family FLOW with THREE independent phases (the 2026-11-01
    # harmonic-comb evidence: the real singer's H2/H3 sit +3/+6 dB ABOVE
    # H1 — a formant-magnified, harmonics-rich source; the whole rendered
    # comb runs 15-30 dB starved, and the limiter is a LONG SMOOTH
    # OPENING (sin^2 spanning the full open phase kills everything above
    # ~1/te), NOT the closure sharpness). Phases:
    #   tp  rise (sin^2) — SHORT at low Rd (pressed = fast opening)
    #   te  open end (oq·T0)
    #   tau exponential return — SHORT at low Rd (sharp closure)
    ta_frac = np.clip(0.02 + 0.06 * (rd - 0.8), 0.02, 0.25)
    tp_frac = np.clip(0.35 - 0.10 * rd, 0.15, 0.35)
    T0_n = 1.0 / f0_n
    tp_n = tp_frac * T0_n
    te_n = oq * T0_n
    tau_n = ta_frac * T0_n
    phase = np.cumsum(2.0 * np.pi * f0_n / float(sample_rate))
    t_cyc = (phase / (2.0 * np.pi) % 1.0) * T0_n
    u = np.zeros_like(t_cyc)
    m_rise = t_cyc < tp_n
    m_hold = (~m_rise) & (t_cyc < te_n)
    m_ret = t_cyc >= te_n
    u[m_rise] = np.sin(0.5 * np.pi * t_cyc[m_rise] / tp_n[m_rise]) ** 2
    u[m_hold] = np.exp(-(t_cyc[m_hold] - tp_n[m_hold])
                       / (0.30 * T0_n[m_hold]))
    # te-CONTINUITY REPAIR (Hypopharynx DR §9, 2026-11-02): the return
    # phase previously RESTARTED at 1.0 — a per-period UPWARD step of
    # ~0.64*peak at rd=1.1 (forensics: pressed_axis_forensics_out.json
    # §A) — a fundamental-rate broadband spike train (buzz/压喉). The LF
    # return must CONTINUE DOWNWARD from the hold-end value.
    # `te_step_legacy=True` renders the PRE-REPAIR flow — A/B arm switch
    # for the pressed-axis blind package ONLY (removed after the ruling).
    if te_step_legacy:
        u[m_ret] = np.exp(-(t_cyc[m_ret] - te_n[m_ret]) / tau_n[m_ret])
    else:
        u_te = np.exp(-(te_n - tp_n) / (0.30 * T0_n))
        u[m_ret] = u_te[m_ret] * np.exp(-(t_cyc[m_ret] - te_n[m_ret])
                                        / tau_n[m_ret])
    # cycle-wrap smooth: the return tail may still hold residual flow at
    # x->1 (large at high rd: exp(-(1-oq)/tau) = 0.15 at rd 2.0) and the
    # next rise starts at 0 — a half-cosine fade over the last 4% of the
    # cycle removes the wrap step without touching the open phase (the
    # rise is 0 at x=0, and at rd<=1.1 the tail is already <1e-3 there).
    x_norm = t_cyc / T0_n
    fade = np.ones_like(u)
    m_fade = x_norm >= 0.96
    fade[m_fade] = 0.5 * (1.0 + np.cos(np.pi * (x_norm[m_fade] - 0.96)
                                       / 0.04))
    u = u * fade
    u = u * float(0.5 + 0.5 * airflow)
    if shimmer > 0.0:
        # AMPLITUDE-RATIO shimmer (±shimmer fraction, NOT dB — same caliber
        # as lf_flow_f0t): slow smoothed white amplitude drift, seeded.
        # Applied to the harmonic flow BEFORE aspiration is added, so the
        # perturbation rides the periodic carrier only.
        rng_s = np.random.default_rng(int(shimmer_seed))
        w = rng_s.standard_normal(u.shape[0])
        k_s = max(3, int(0.030 * float(sample_rate)))
        w = np.convolve(w, np.ones(k_s) / k_s, mode="same")
        w = w / (w.std() + 1e-12)
        u = u * (1.0 + float(shimmer) * w)
    if aspiration is not None:
        # source-layer aspiration (Sample Learner G3): per-sample level
        # trajectory (fitted per word), FIR-lowpassed noise, seeded.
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
            if asp_oq_mod > 0.0:
                # per-cycle open-quotient gate (Phase A DR): Gaussian bump
                # on the within-cycle phase x = t_cyc/T0 at mu = peak*OQ,
                # sigma = width*OQ. Blended against the frame-flat level
                # so asp_oq_mod interpolates [flat .. fully gated].
                x_cyc = t_cyc / T0_n
                mu = float(asp_gate_peak) * oq
                sig = np.maximum(float(asp_gate_width) * oq,
                                 2.0 / T0_n / float(sample_rate) + 1e-12)
                gate = np.exp(-0.5 * ((x_cyc - mu) / sig) ** 2)
                gate = (1.0 - float(asp_oq_mod)) + float(asp_oq_mod) * gate
                lp = lp * gate
            u = u + asp * lp * (u.std() + 1e-9)
    return torch.from_numpy(u.astype(np.float32)).unsqueeze(0)


def lf_flow_f0t_rd_dfts(f0_t_hz, n_out, sample_rate=ENGINE_RATE,
                        airflow=0.4, rd=1.0, aspiration=None,
                        aspiration_seed=123,
                        formants_base_hz=None, dfts_overrides=None,
                        debug_csv=None):
    """rd-keyed LF flow + Dynamic Formant Towing (DFTS) on the source
    entering the tract (Technical Directive DFTS 2026-11-01).

    Thin source-interface upgrade over `lf_flow_f0t_rd`: the glottal flow
    is shaped by the time-varying SOS formant bank of
    `dynamic_formant_engine.DynamicFormantBank` BEFORE it drives the
    waveguide — i.e. the modulation is part of the vocal-tract transfer
    (source enters the tract already towed), not a post-lip EQ. The
    frozen waveguide / geometry contract (D6/D7) is untouched; at rest
    (rd >= 0.95, asp <= 0.05) the bank is numerically H(z) = 1.

    `rd`/`aspiration` accept scalars or per-frame trajectories (the
    per-sample modulation interface). `formants_base_hz` overrides the
    static tow anchor (Hillenbrand male /a/ default). Returns (B=1,
    n_out) tensor at `sample_rate`, same shape contract as
    `lf_flow_f0t_rd`.
    """
    u = lf_flow_f0t_rd(f0_t_hz, n_out, sample_rate=sample_rate,
                       airflow=airflow, rd=rd, aspiration=aspiration,
                       aspiration_seed=aspiration_seed)
    from dynamic_formant_engine import (
        DynamicFormantBank, DynamicTractConfig)
    f0 = np.asarray(f0_t_hz, dtype=np.float64).reshape(-1)
    if f0.size == 0:
        f0 = np.zeros(1)
    cfg = DynamicTractConfig(
        rd=rd, aspiration=(0.0 if aspiration is None else aspiration),
        f0=f0, sample_rate=int(sample_rate),
        overrides=dict(dfts_overrides or {}),
        debug_csv=debug_csv)
    if formants_base_hz is not None:
        cfg.formants_base_hz = tuple(formants_base_hz)
    bank = DynamicFormantBank(cfg)
    y = bank.process(u.squeeze(0).detach().cpu().numpy().astype(np.float64))
    if debug_csv:
        bank.write_debug_csv(debug_csv)
    return torch.from_numpy(y.astype(np.float32)).unsqueeze(0)


def lf_flow_f0t(f0_t_hz, n_out, sample_rate=ENGINE_RATE,
                tension=0.5, airflow=0.4, omega=0.5, larynx_r=0.5, attack=0.3,
                aspiration=0.0, noise_seed=123,
                tp=0.55, tn=0.15, shimmer=0.0):
    """Phase-continuous glottal flow from F0(t) — no period reset.

    Used for continuous glide (Engineering F0(t) gate). Rosenberg-like pulse
    keyed by integrated phase; F0(t) linearly resampled to n_out samples.

    `aspiration` (default 0.0 — bit-identical to the gated path): adds a
    band-limited breath-noise floor on the voiced parts of the pulse train
    (std-matched white noise scaled by `aspiration`; seeded for determinism).
    Closes the registered open item "F0(t) glide noise parameter" without
    touching the default behaviour of verify_eng_f0.

    `tp`/`tn` (defaults 0.55/0.15 — the shipped Rosenberg skew): opening /
    closing phase fractions. The closed-loop voice tuner
    (tune_female_voice_loop.py, 2026-10-31) may LOOSEN `tn` — slower glottal
    closure = warmer source, the "声带发紧" (pressed) counter-knob. The
    plosive-DR BLOCK covers only TIGHTENING (tn 0.04-0.14 tripping HPS
    octave-ups in the frozen GLIDE gate); defaults keep every gated path
    byte-identical.

    `shimmer` (default 0.0 — inert): cycle-to-cycle amplitude perturbation.
    Per-cycle seeded gain, C0-continuous (linear ramp across each cycle, so
    no step at the cycle boundary). R6 voice-distance evidence: render
    shimmer 6.6% vs the real singer's 11.9% — a flat-amplitude tone reads
    as pressed/strained delivery.

    Returns (B=1, n_out) tensor at `sample_rate`.
    """
    f0 = np.asarray(f0_t_hz, dtype=np.float64).reshape(-1)
    if f0.size == 0:
        return torch.zeros(1, max(1, int(n_out)))
    if f0.size == 1:
        f0 = np.full(max(2, int(n_out)), float(f0[0]))
    # resample f0 trajectory to n_out
    x_src = np.linspace(0.0, 1.0, f0.size)
    x_dst = np.linspace(0.0, 1.0, int(n_out))
    f0_n = np.interp(x_dst, x_src, f0)
    voiced_m = f0_n > 0.0                # pre-clip: 0 Hz = unvoiced marker
    f0_n = np.clip(f0_n, 40.0, 2000.0)
    # integrated phase (continuous — no reset)
    phase = np.cumsum(2.0 * np.pi * f0_n / float(sample_rate))
    phase = np.mod(phase, 2.0 * np.pi)
    # Rosenberg pulse in phase domain (2026-10-31 source-quality fix): the
    # original shape spent 40 % of the period on the CLOSING cosine —
    # measured against the calibrated v6 LF at 210 Hz it was -9 dB down at
    # 500-1500 Hz, -24 dB at 1.5-4 kHz, -44 dB at 4-10 kHz (a dull hum —
    # the principal's 吃力/失真 report). Rosenberg's model closes the
    # glottis RAPIDLY: slow opening (tp) + fast closing (tn), tn/tp ~ 0.27,
    # same total open quotient. This is the standard Rosenberg skew, not a
    # listening-tuned value.
    # LF-sharpening BLOCKED (DR docs/design/DSS_Plosive_Deployment_Retune_DR_
    # 2026-10-31.md §变更2-BLOCKED): every tightening tested (tn 0.04-0.14,
    # OQ 0.70/0.85 grids, plus a 3-segment plateau family) meets the band
    # acceptance but trips single-frame HPS octave-up errors in the frozen
    # verify_eng_f0 GLIDE gate (isolation-tested; sweep_lf_closing_out.json,
    # sweep_lf_shape2_out.json). Reverted to the shipped skew pending the
    # owner's gate-instrument decision.
    tp = float(tp)          # opening phase (fraction of period)
    tn = float(tn)          # closing phase (rapid — generates the HF band)
    t = phase / (2.0 * np.pi)
    u = np.zeros_like(t)
    open_m = t < tp
    close_m = (~open_m) & (t < tp + tn)
    u[open_m] = 0.5 * (1.0 - np.cos(np.pi * t[open_m] / tp))
    u[close_m] = 0.5 * (1.0 + np.cos(np.pi * (t[close_m] - tp) / tn))
    # light amplitude from controls (keep scale similar to lf_flow output)
    u = u * float(0.5 + 0.5 * airflow)
    if shimmer:
        # SLOW amplitude drift (2026-10-31 audit fix): the real singer's
        # ~12% frame-level shimmer is slow vibrato-coupled swell, NOT
        # cycle-to-cycle white noise — the R7 per-cycle white version only
        # added broadband sidebands (roughness/strain). Smoothed white
        # (~30 ms moving average, std-normalized) drifts ±shimmer without
        # spectral contamination; seeded for determinism.
        rng = np.random.RandomState(int(noise_seed) + 1)
        w = rng.standard_normal(u.shape)
        k = max(3, int(0.030 * float(sample_rate)))
        w = np.convolve(w, np.ones(k) / k, mode="same")
        w = w / (w.std() + 1e-12)
        u = u * (1.0 + float(shimmer) * w)
    if aspiration:
        rng = np.random.RandomState(int(noise_seed))
        noise = rng.standard_normal(u.shape)
        # high-pass-ish: difference of successive samples (~+6 dB/oct tilt)
        noise = np.diff(noise, prepend=noise[:1])
        noise = noise / (noise.std() + 1e-12)
        u = np.where(voiced_m, u + float(aspiration) * noise * (u.std() + 1e-12), u)
    return torch.from_numpy(u.astype(np.float32)).unsqueeze(0)


def resample_linear(x_chw, dst_len):
    """(B, 1, S) -> (B, 1, dst_len) linear resampling (Band-limited-STFT-free)."""
    return F.interpolate(x_chw, size=dst_len, mode="linear", align_corners=False)


def lf_to_lattice(u_g_16k, lattice_rate, duration_s=None, gain=GLOTTAL_FLOW_GAIN):
    """Resample 16 kHz LF flow to the lattice and scale to physical m^3/s."""
    B, n = u_g_16k.shape
    if duration_s is None:
        duration_s = n / float(ENGINE_RATE)
    n_lat = int(round(duration_s * lattice_rate))
    u_lat = resample_linear(u_g_16k.unsqueeze(1), n_lat).squeeze(1)
    return u_lat * gain          # (B, n_lat) m^3/s


def render_voiced(areas, f0=200.0, duration=2.0, nasal_areas=None, velum_idx=22,
                  controls=None, wg=None, return_glottal=False):
    """End-to-end voiced render: LF -> lattice -> radiated pressure (B, S).

    areas: (B, N) m^2 (or (N,) 1D, batch = 1). A5 default controls target a
    neutral modal voice: Ra=Re=Rk=0.5, airflow=0.4, attack=0.3.
    """
    if wg is None:
        wg = TractWaveguide()
    if controls is None:
        controls = {}
    tension = controls.get("tension", 0.5)
    omega = controls.get("omega", 0.5)
    larynx_r = controls.get("larynx_r", 0.5)
    airflow = controls.get("airflow", 0.4)
    attack = controls.get("attack", 0.3)

    dev = areas.device if isinstance(areas, torch.Tensor) else torch.device("cpu")
    f0 = torch.as_tensor(f0, device=dev).float()
    n_16k = int(round(duration * ENGINE_RATE))
    u_g, gl = lf_flow(f0, tension, airflow, omega, larynx_r, attack, n_16k,
                      device=str(dev))
    u_lat = lf_to_lattice(u_g, wg.sample_rate)
    if areas.dim() == 1:
        areas = areas.unsqueeze(0)
    p_lat = wg(areas, u_lat, nasal_areas=nasal_areas, velum_idx=velum_idx)
    if return_glottal:
        return p_lat, u_lat, gl
    return p_lat


def render_engine_16k(areas, f0=200.0, duration=2.0, nasal_areas=None,
                      velum_idx=22, controls=None, wg=None):
    """Lattice render downsampled to the 16 kHz engine timeline.

    Returns (p_16k, p_lat, u_16k): engine-rate pressure, lattice pressure,
    and the engine-rate glottal flow (for pitch cross-checks at 16 kHz).
    """
    if wg is None:
        wg = TractWaveguide()
    p_lat, u_lat, _ = render_voiced(areas, f0=f0, duration=duration,
                                    nasal_areas=nasal_areas,
                                    velum_idx=velum_idx, controls=controls,
                                    wg=wg, return_glottal=True)
    n16 = int(round(duration * ENGINE_RATE))
    p_16k = resample_linear(p_lat.unsqueeze(1), n16).squeeze(1)
    u_16k = resample_linear(u_lat.unsqueeze(1), n16).squeeze(1)
    return p_16k, p_lat, u_16k


def estimate_f0(y, sample_rate, f0_lo=60.0, f0_hi=600.0):
    """Autocorrelation-based f0 estimate (Hz) with parabolic refinement.

    Works on the radiated acoustics time series (either 16k or lattice rate).
    """
    import numpy as np
    x = y if isinstance(y, torch.Tensor) else torch.from_numpy(y)
    x = x.double().squeeze()
    x = x - x.mean()
    lo = int(round(sample_rate / f0_hi))
    hi = int(round(sample_rate / f0_lo))
    n = x.shape[0]
    # AC peak search per window; ac index `L-1+t` == lag t (conv of seg with itself)
    best, best_lag, best_ac = -1.0, 0, None
    wins = np.linspace(0, max(n - 2 * hi, 0), 6).astype(int)
    for s in wins:
        seg_np = x[s:s + min(2 * hi, n - s - 1)].numpy()
        seg_np = seg_np - seg_np.mean()
        e = float(np.dot(seg_np, seg_np)) + 1e-12
        # linear autocorrelation via FFT (zero-padded to 2L-1)
        L = seg_np.shape[0]
        sp = np.fft.rfft(seg_np, n=2 * L)
        ac = np.fft.irfft(sp * np.conj(sp), n=2 * L)[:L] / e
        peak = float(ac[lo:hi].max())
        arg = int(np.argmax(ac[lo:hi]))
        lag = lo + arg
        if peak > best:
            best, best_lag, best_ac = peak, lag, ac
    # parabolic refinement around the lag
    ac = best_ac
    f = np.asarray([ac[best_lag - 1], ac[best_lag], ac[best_lag + 1]], dtype=np.float64)
    denom = f[0] + f[2] - 2.0 * f[1]
    shift = 0.5 * (f[0] - f[2]) / denom if abs(denom) > 1e-12 else 0.0
    return float(torch.as_tensor(sample_rate / (best_lag + shift)).item())


def hps_f0(y, sample_rate, f0_lo=60.0, f0_hi=600.0, n_harm=8, max_hz=8000.0):
    """Harmonic-summing f0 estimator (Hz) with parabolic refinement.

    More robust than plain autocorrelation when a single tract resonance
    dominates the spectrum (A5 G1 measures the SOURCE->TRACT interface, so the
    estimate must track the glottal fundamental, not the formant ring).
    """
    import numpy as np
    x = y if isinstance(y, torch.Tensor) else torch.from_numpy(y)
    x = x.double().squeeze().numpy()
    Y = np.abs(np.fft.rfft(x))
    f = np.fft.rfftfreq(x.shape[0], d=1.0 / sample_rate)
    cands = np.linspace(f0_lo, f0_hi, 600)
    best, best_i = -1.0, 0
    for i, c in enumerate(cands):
        s = 0.0
        for k in range(1, n_harm + 1):
            hz = k * c
            if hz > max_hz:
                break
            idx = int(round(hz / (sample_rate / 2) * (f.shape[0] - 1)))
            s += Y[min(idx, f.shape[0] - 1)]
        if s > best:
            best, best_i = s, i
    c0 = cands[best_i]
    if 0 < best_i < len(cands) - 1:
        s = np.asarray([cands[best_i - 1], c0, cands[best_i + 1]])
    else:
        return float(c0)
    # parabolic refinement
    denom = s[0] + s[2] - 2.0 * s[1]
    shift = 0.5 * (s[0] - s[2]) / denom if abs(denom) > 1e-12 else 0.0
    return float(c0 + shift * (cands[1] - cands[0]))


def cep_f0(y, sample_rate, f0_lo=60.0, f0_hi=600.0):
    """Cepstral f0 estimate (Hz) with parabolic refinement.

    Cepstral analysis looks for the pitch-period peak in the quefrency domain,
    which is invariant to strong formant resonances -- the right tool for the
    A5 gate, where the LF fundamental must be recovered from a signal that the
    tract colours with a dominant F1 resonance.
    """
    import numpy as np
    x = y if isinstance(y, torch.Tensor) else torch.from_numpy(y)
    x = x.double().squeeze().numpy()
    S = np.abs(np.fft.rfft(x)) + 1e-12
    ceptrum = np.real(np.fft.irfft(np.log(S)))
    lo = int(round(sample_rate / f0_hi))
    hi = int(round(sample_rate / f0_lo))
    seg = ceptrum[lo:hi]
    arg = int(np.argmax(seg))
    lag = lo + arg
    f = np.asarray([ceptrum[lag - 1], ceptrum[lag], ceptrum[lag + 1]])
    denom = f[0] + f[2] - 2.0 * f[1]
    shift = 0.5 * (f[0] - f[2]) / denom if abs(denom) > 1e-12 else 0.0
    return float(sample_rate / (lag + shift))


def harmonic_f0(x, sample_rate, f0_lo=60.0, f0_hi=600.0, max_hz=4000.0,
                n_pad=16):
    """Harmonic-comb f0 estimator (Hz), parabolic-refined, sub-cent accuracy.

    Scores each candidate f0 by the sum of |FFT| at its harmonics (k*f0).
    Designed for clean periodic sources (the LF glottal flow), where the comb
    is exact even when a later harmonic dominates a single formant.
    """
    import numpy as np
    y = x if isinstance(x, torch.Tensor) else torch.from_numpy(x)
    y = y.double().squeeze().numpy()
    X = np.abs(np.fft.rfft(y, n=max(len(y) * n_pad, 1024)))
    f = np.fft.rfftfreq(len(y) * n_pad, d=1.0 / sample_rate)
    grid = np.arange(f0_lo, f0_hi, 0.5)
    best, best_i = -1.0, 0
    for i, c in enumerate(grid):
        # geometric-mean comb score: log per-harmonic power, normalized by the
        # number of terms. True comb = lines at EVERY term (high average);
        # a sub-octave comb hits only alternating lines, so its average stays
        # at the noise floor. This kills the classic HPS octave error.
        s = 0.0
        n_h = 0
        k = 1
        while k * c <= max_hz:
            ix = k * c / f[1]
            i0, i1 = int(ix), min(int(ix) + 1, f.shape[0] - 1)
            frac = ix - i0
            s += np.log(max(X[i0] * (1.0 - frac) + X[i1] * frac, 1e-20))
            n_h += 1
            k += 1
        s = s / max(n_h, 1)
        if s > best:
            best, best_i = s, i
    c0 = grid[best_i]
    if 0 < best_i < len(grid) - 1:
        s = np.asarray([grid[best_i - 1], c0, grid[best_i + 1]])
        denom = s[0] + s[2] - 2.0 * s[1]
        if abs(denom) > 1e-12:
            shift = 0.5 * (s[0] - s[2]) / denom
            c0 = c0 + shift * (grid[1] - grid[0])
    return float(c0)


def epoch_f0(x, sample_rate, thresh_frac=0.25):
    """Glottal closing-edge pitch estimate (Hz): mean inter-epoch period.

    An LF volume-velocity waveform has a sharp closing edge each glottal
    period. The period is the mean spacing of those epochs (length/count is
    sub-sample-accurate over ~2 s -> well under +-1 cent), so this is the
    cleanest pitch measurement for the SOURCE-side A5 gates. Noise-floor
    edges are rejected by a peak threshold and a median out-lier filter.
    """
    import numpy as np
    y = x if isinstance(x, torch.Tensor) else torch.from_numpy(x)
    y = y.double().squeeze().numpy()
    d = np.diff(y)
    thr = thresh_frac * float(np.min(d))          # strong negative edge level
    mask = d < thr
    # cluster contiguous mask into edges; epoch = argmin(d) inside each run
    idx = np.flatnonzero(mask)
    if idx.size < 4:
        return None
    runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
    epochs = []
    for r in runs:
        i0, i1 = int(r[0]), int(r[-1]) + 1
        epochs.append(int(i0 + int(np.argmin(d[i0:i1]))))
    periods = np.diff(np.asarray(epochs, dtype=np.float64))
    med = float(np.median(periods))
    periods = periods[(periods > 0.5 * med) & (periods < 1.5 * med)]
    if periods.size == 0:
        return None
    return float(sample_rate / float(periods.mean()))


def lf_pulse_period_f0(f0, duration=2.0, sample_rate=ENGINE_RATE, controls=None):
    """f0 of the v6 LF core pulse (no breath noise), by closing-edge epochs.

    Synthesized by the SAME `DifferentiableGlottalModel` that the engine uses;
    the breath-noise mix is a linearly-added aperiodic component and cannot
    change the periodic carrier's period. Deterministic to ~0.1 cent.
    """
    from differentiable.diff_glottal import DifferentiableGlottalModel
    ctl = controls or {}
    tension = ctl.get("tension", 0.5)
    omega = ctl.get("omega", 0.5)
    larynx_r = ctl.get("larynx_r", 0.5)
    airflow = ctl.get("airflow", 0.4)
    dev = torch.device("cpu")
    gl = DifferentiableGlottalModel(sample_rate=sample_rate)
    gl.noise_generator = torch.Generator().manual_seed(123)
    n = int(round(duration * sample_rate))
    u_h = gl._lf_pulse(
        gl._clamp_f0(torch.as_tensor([float(f0)], device=dev)),
        gl._map_tension_to_ra(torch.as_tensor([tension], device=dev)),
        gl._map_omega_to_re(torch.as_tensor([omega], device=dev)),
        gl._map_larynx_to_rk(torch.as_tensor([larynx_r], device=dev)),
        gl._map_airflow_to_amplitude(torch.as_tensor([airflow], device=dev)),
        n)
    return epoch_f0(u_h.squeeze(0).detach(), sample_rate)


def lsd_db(reference, candidate, sample_rate, f_lo=80.0, f_hi=7000.0,
           half_band_hz=120.0):
    """Smoothed-envelope LSD between two (equal-length) signals (dB)."""
    import numpy as np
    r = np.array(reference, dtype=np.float64)
    c = np.array(candidate, dtype=np.float64)
    R = np.abs(np.fft.rfft(r)) + 1e-12
    C = np.abs(np.fft.rfft(c)) + 1e-12
    f = np.fft.rfftfreq(len(r), d=1.0 / sample_rate)
    m = (f >= f_lo) & (f <= f_hi)
    f, R, C = f[m], R[m], C[m]
    R = 20.0 * np.log10(R); C = 20.0 * np.log10(C)
    half = max(4, int(round(half_band_hz / (f[1] - f[0]) / 2.0)))
    win = np.hanning(2 * half + 1); win /= win.sum()
    R = np.convolve(R - R.mean(), win, mode="same")
    C = np.convolve(C - C.mean(), win, mode="same")
    return float(np.sqrt(np.mean((R - C) ** 2)))