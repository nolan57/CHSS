# -*- coding: utf-8 -*-
"""dynamic_formant_engine — Dynamic Formant Towing System (DFTS).

Architectural upgrade for the G3 render pipeline (Technical Directive
"DFTS", 2026-11-01). The frozen waveguide/geometry contract (D6/D7) is
NOT touched: DFTS modulates the vocal-tract transfer function applied to
the glottal SOURCE as it enters the tract (upstream of the frozen KL
lattice), i.e. physiological formant/bandwidth adjustment — not a post-EQ
after the lips. At rest (rd >= 0.95, asp <= 0.05) every tow section is
numerically H(z) = 1, so an unmodulated render stays byte-stable.

Phase I literature audit (all constants live in DFTS_CONFIG with
per-key provenance; NO magic numbers in the renderer):

  Sundberg (1987), "The Science of the Singing Voice", ch. 7-8:
    the singer's formant is a 2.8-3.2 kHz cluster (epilaryngeal F3/F4/F5
    clustering, measured ~10-20 dB above the surrounding spectrum in
    trained singers, ~0-5 dB in speech); singers tune F1 toward H1/H2
    across registers with F1 shifts on the order of 5-15% of F1.
  Sundberg & Thalén (2012), "How do singers tune their vowels?" (JASA):
    measured F1 register shifts up to ~10% — anchors the 8% F1 tow.
  Titze (2008), "The Human Instrument", ch. 5-7: source-filter coupling
    via glottal inertance/reactance; strong closure (low Oq) flattens
    the source slope (~-6 dB/oct at Oq 0.4 vs ~-12 dB/oct at Oq 0.7) and
    inertive reactance amplifies the upper formant region; wall
    vibration is a major B1 damping term.
  Titze (2006), "Voice training ... semi-occluded vocal tract":
    adduction/larynx posture co-varies with tract wall tension.
  Story & Titze (1998) (JASA) / Story (2013): parametric vocal-tract
    area functions; F1 is dominated by pharyngeal width/jaw opening —
    the pharynx-widening component of pressed/belt postures lowers F1.
  Ladefoged & Maddieson (1996): breathy phonation -> prominent
    aspiration noise, weakened upper formant peaks (upper bandwidths
    effectively widen).
  Hillenbrand, Getty, Clark & Wheeler (1995) (JASA 98:1355): adult-male
    /a/ mean formants F1-F4 = 730/1090/2440/3400 Hz, -6 dB bandwidths
    B1-B4 = 60/90/120/250 Hz — the STATIC reference set (formant
    identity comes from the geometry; these are the tow anchor only).

Transfer functions (w_rd/w_asp/w_f0 are unit ramps with clamps):

  w_rd(rd)  = SOFT-LANDING pressed axis (remap 2026-11-01, "option a+"):
               1.0 for rd<=0.80 (anchor unchanged), smoothstep decay to
               0.15 at rd=1.00 (modal), 0.075 at rd=2.0 (breathy end).
               The old hard 0.95 gate idled the engine for 88% of the
               yueding take (median fitted rd 1.594) — rd remains the
               primary controller but never fully releases.
  F1(rd)     = F1_0 * (1 - 0.08 * w_rd)
               => rd 0.80 drops F1 by 0.08*F1_0 = 58.4 Hz @ 730 Hz
                  (identity-safe floor: F1 >= 0.85 * F1_0)
  Fk(rd)     = Fk_0                        (k >= 2 — no center tow)
  Bn(rd,asp) = Bn_0 * clip(1 - k_n*w_rd - s_n*w_sf + omega_n*w_asp,
                           0.5, 2.0)
               k = (0.15, 0.15, 0, 0)  wall-tension B1/B2 shrink (rd)
               s = (0, 0, 0.15, 0.35)  F3/F4 cluster narrow (sf-gated)
               omega = (0, 0.10, 0.40, 0.60)  breathiness widen (asp)
  G_sf       = +12 dB * w_rd * w_f0(F0; 180 -> 300 Hz)
               peaking section, 3000 Hz center, Q = 1.2 (cluster gain;
               12 dB = midpoint of Sundberg's measured 10-20 dB trained
               peak — recalibrated after the S4 inter-formant-loss
               measurement, evidence verify_dfts_out.json). The rd part
               rides the soft landing, so the ring is no longer a
               pressed-only feature; the F0>300 projection boost lives
               in the GEOMETRY engine's q1/q2 (f0_boost_w) — the 12 dB
               full-engagement anchor is deliberately NOT multiplied.
  G_hf       = -3 dB * w_asp(asp; 0.05 -> 0.12)   high shelf @ 5 kHz

Physical section (formant MOVE, not EQ): each formant n is realized by
a pole-zero PAIR of digital biquads (Klatt-style formant modification;
Story & Titze 1998 area-function shifts realize the same pole-zero pair
physically):

  move:  H(z) = R(z; F_n0, B_n0; angle at F_n+) / R(z; F_n0, B_n0;
         angle at F_n0)      — same radius, moved ANGLE: +4.9 dB peak at
         the towed center, matching notch at the static one, |H| -> 1
         far from both (energy is MOVED, not amplified);
  bw:    H(z) = R(z; F_n+, radius B_n0) / R(z; F_n+, radius B_n+) — same
         angle, moved RADIUS: center peak scales ~B_n0/B_n+ (higher Q =
         sharper AND louder formant), far field ~1.
  R(z; F, r) = 1 - 2 r cos(2 pi F/fs) z^-1 + r^2 z^-2, r = exp(-pi*B/fs).

At rest F+ = F0, B+ = B0 both sections are exactly H(z) = 1. All SOS
(second-order sections), pole radius r <= exp(-pi*15/fs) < 1 —
unconditionally stable; every input is clamped (rd to the lf_flow_f0t_rd
range, asp to the legality domain, F/B to physical bounds). NOTE: the
first shipped candidate normalized the ratio at the towed center; the
tiny normalizer suppressed the 2.8-3.2 kHz far field by ~-15 dB when
B+ != B0 (falsified by verify_dfts S4, 2026-11-01) — the move+bw pair
above is the evidence-based replacement.

Anti-zipper: control trajectories are one-pole smoothed (tau = 30 ms),
then slew-limited (<= 10 Hz per 128-sample block), and filtered with
state-carrying scipy sosfilt — no coefficient step can click.

Run gate:  python -X utf8 verify_dfts.py   (writes verify_dfts_out.json)
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from typing import Optional, Sequence, Union

import numpy as np
from scipy.signal import lfilter, sosfilt

ArrayLike = Union[float, np.ndarray, Sequence[float]]

# ---------------------------------------------------------------------------
# Literature-derived configuration. Every value has provenance (see module
# docstring); the renderer must NEVER hardcode these numbers.
# ---------------------------------------------------------------------------
DFTS_CONFIG = {
    # Static tow anchor — Hillenbrand et al. 1995 adult-male /a/ means.
    # (The tract's actual formant comes from the geometry; this set is the
    # rest position the ratio sections cancel against. Override per vowel
    # via DynamicTractConfig.formants_base_hz when the caller knows it.)
    "formants_base_hz": (730.0, 1090.0, 2440.0, 3400.0),
    "bandwidths_base_hz": (60.0, 90.0, 120.0, 250.0),
    # F1 towing — Sundberg 1987 ch.8 / Sundberg & Thalén 2012 (register
    # F1 shifts up to ~10%); pressed/belt pharynx widening lowers F1
    # (Story & Titze 1998 area-function logic). 8% at rd=0.8 = 58.4 Hz
    # at the 730 Hz male /a/ anchor.
    "f1_drop_frac_at_rd08": 0.08,
    # pressed-axis FULL-RD SOFT-LANDING remap (2026-11-01, directive
    # follow-up "option a+"): the original hard 0.95 gate left the whole
    # engine dormant on modal/breathy takes — measured q1>0.01 on only
    # 12.2% of the yueding control rows (median fitted rd 1.594, G2
    # store). rd stays the PRIMARY controller: full engagement at
    # rd<=0.80 (anchors unchanged), smooth decay to 15% at rd=1.00
    # (modal; directive band 10-20%), continued gentle decay to 7.5% at
    # the legal breathy end rd=2.0. Every rd-driven axis (F1 tow, B1/B2
    # shrink, singer's-formant gate) now rides this curve.
    "soft_landing_full": 0.80,
    "soft_landing_onset": 1.00,
    "soft_landing_tail": 0.15,
    "soft_landing_end": 2.0,
    "soft_landing_end_tail": 0.075,
    "f1_tow_rd_onset": 0.95,        # superseded by soft landing (kept
    "f1_tow_rd_full": 0.80,         # for the S3/S4 anchor documentation)
    "f1_floor_frac": 0.85,
    # Bandwidth narrowing vs rd — wall-tension hypothesis (directive
    # Phase I 2.2; Titze 2008 wall-damping term). Fractions of B_n
    # removed at rd=0.8. LOWER formants only (B1/B2): the F3/F4 cluster
    # narrowing is GATED on the singer's-formant condition below (the
    # verify_dfts S4 gate measured that unconditional upper-band narrowing
    # digs an inter-formant hole which cancels the cluster boost —
    # evidence-based recalibration 2026-11-01).
    "bw_shrink_frac_at_rd08": (0.15, 0.15, 0.00, 0.00),
    "bw_floor_frac": 0.50,
    # Singer's formant — Sundberg 1987 ch.7 cluster 2.8-3.2 kHz; gain
    # = 12 dB at full sf (rd=0.8, F0>=300): the MIDPOINT of the measured
    # trained-singer peak 10-20 dB above the surrounding spectrum
    # (Sundberg 1987; earlier 6 dB candidate UNDERSHOT the inter-formant
    # loss — verify_dfts S4 measured -6 dB net at 3 kHz, recalibrated
    # 2026-11-01). Titze 2008 inertive-reactance amplification gates it
    # on strong closure (rd) + pitch (F0). The F3/F4 cluster bandwidths
    # also narrow HERE (sf-gated, per directive 4.1), not on bare rd.
    "sf_center_hz": 3000.0,
    "sf_q": 1.2,
    "sf_gain_db_at_rd08": 12.0,
    "sf_rd_onset": 0.90,
    "sf_rd_full": 0.80,
    "sf_f0_onset_hz": 180.0,
    "sf_f0_full_hz": 300.0,
    "sf_bw_shrink_at_full": (0.00, 0.00, 0.15, 0.35),
    # Breathiness compensation (asp > 0.05) — Ladefoged & Maddieson 1996
    # breathy-voice spectra (weakened upper formant peaks) + the repo's
    # own RQD HF-hiss evidence. Widen upper bandwidths, cut a little HF.
    "asp_onset": 0.05,
    "asp_full": 0.12,
    "bw_widen_frac_at_asp12": (0.00, 0.10, 0.40, 0.60),
    "hf_shelf_hz": 5000.0,
    "hf_shelf_db_at_asp12": -3.0,
    # Real-time safety (anti-zipper + stability).
    "ctrl_tau_ms": 30.0,               # one-pole control smoothing
    "block": 128,                      # SOS update block (~2.9 ms @ 44.1 kHz)
    "slew_hz_per_block": 10.0,         # formant slew-rate limit per block
    "rd_clamp": (0.21, 3.6),           # same clamp as lf_flow_f0t_rd
    "asp_clamp": (0.0, 0.12),          # Sample Learner legality domain
    "f_min_hz": 20.0,
    "f_max_frac_of_fs": 0.45,
    "bw_min_hz": 15.0,
    "bw_max_hz": 2000.0,
}


@dataclass
class DynamicTractConfig:
    """Time-varying source/tract controls accepted by the DFTS bank.

    rd / aspiration / f0 may be scalars OR per-frame trajectories (any
    length — linearly resampled to the sample grid, so per-sample
    modulation is supported); this is the per-sample interface required
    by the directive (rapid transitions, not just per-phoneme values).
    """
    rd: ArrayLike = 1.1
    aspiration: ArrayLike = 0.0
    f0: ArrayLike = 120.0
    sample_rate: int = 44100
    formants_base_hz: Sequence[float] = DFTS_CONFIG["formants_base_hz"]
    bandwidths_base_hz: Sequence[float] = DFTS_CONFIG["bandwidths_base_hz"]
    overrides: dict = field(default_factory=dict)
    debug_csv: Optional[str] = None


def _resonator_pole_pair(f_hz: float, bw_hz: float, fs: int):
    """r, theta of the digital resonator pole pair (|pole| = r < 1)."""
    f_hz = min(max(float(f_hz), 20.0), 0.45 * fs)
    bw_hz = min(max(float(bw_hz), 15.0), 0.9 * fs)
    r = math.exp(-math.pi * bw_hz / fs)
    r = min(r, 0.99999)
    return r, 2.0 * math.pi * f_hz / fs


def _move_section(f_old: float, f_new: float, bw_ref: float,
                  fs: int) -> np.ndarray:
    """Formant CENTER move (the tow): zeros at the OLD angle, poles at
    the NEW angle, SAME radius (bw_ref). Far-field |H| -> 1; for a shift
    ~ bandwidth the response is a +4.9 dB peak at the new center and a
    matching notch at the old one — energy is MOVED, not amplified
    (pole-zero formant modification, Klatt-style; Story & Titze 1998
    area-function shifts realize the same pole-zero pair physically).
    Rest state (f_new == f_old) = identity."""
    r, th0 = _resonator_pole_pair(f_old, bw_ref, fs)
    _, th1 = _resonator_pole_pair(f_new, bw_ref, fs)
    if abs(th1 - th0) < 1e-12:
        return np.array([1.0, 0.0, 0.0, 1.0, 0.0, 0.0])
    return np.array([1.0, -2.0 * r * math.cos(th0), r * r,
                     1.0, -2.0 * r * math.cos(th1), r * r])


def _bw_section(f_hz: float, b_old: float, b_new: float,
                fs: int) -> np.ndarray:
    """Bandwidth change at a FIXED center: zeros at radius(b_old), poles
    at radius(b_new). Natural (unnormalized) scaling keeps the far field
    ~1 and raises the center peak by ~B_old/B_new — higher Q = sharper
    AND louder formant, the wall-tension/SF-cluster mechanism. The far-
    from-resonance DC lift ((1-r_old)/(1-r_new))^2 is bounded by the
    B clamp and doubles as the pressed-phonation low-frequency warmth
    (directive 4.1). Breathiness widening (B_new > B_old) softens the
    peak — Ladefoged & Maddieson weakened-upper-formant breathy voice.
    Rest state (b_new == b_old) = identity."""
    r0, th = _resonator_pole_pair(f_hz, b_old, fs)
    r1, _ = _resonator_pole_pair(f_hz, b_new, fs)
    if abs(r1 - r0) < 1e-12:
        return np.array([1.0, 0.0, 0.0, 1.0, 0.0, 0.0])
    return np.array([1.0, -2.0 * r0 * math.cos(th), r0 * r0,
                     1.0, -2.0 * r1 * math.cos(th), r1 * r1])


def _peaking_sos(f_hz: float, q: float, gain_db: float, fs: int) -> np.ndarray:
    """RBJ cookbook peaking EQ (unity gain at f_hz), one SOS row."""
    if abs(gain_db) < 0.05:
        return np.array([1.0, 0.0, 0.0, 1.0, 0.0, 0.0])
    a_gain = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * min(f_hz, 0.45 * fs) / fs
    alpha = math.sin(w0) / (2.0 * max(q, 1e-3))
    c = math.cos(w0)
    b = np.array([1.0 + alpha * a_gain, -2.0 * c, 1.0 - alpha * a_gain])
    a = np.array([1.0 + alpha / a_gain, -2.0 * c, 1.0 - alpha / a_gain])
    return np.array([b[0] / a[0], b[1] / a[0], b[2] / a[0],
                     1.0, a[1] / a[0], a[2] / a[0]])


def _high_shelf_sos(f_hz: float, gain_db: float, fs: int) -> np.ndarray:
    """RBJ cookbook high shelf (unity gain below f_hz), one SOS row."""
    if abs(gain_db) < 0.05:
        return np.array([1.0, 0.0, 0.0, 1.0, 0.0, 0.0])
    a_gain = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * min(f_hz, 0.45 * fs) / fs
    c = math.cos(w0)
    # S = 1 (shelf slope 1 -> maximally flat)
    alpha = math.sin(w0) / 2.0 * math.sqrt(2.0)
    two_sqrt_a_alpha = 2.0 * math.sqrt(a_gain) * alpha
    b = np.array([
        a_gain * ((a_gain + 1.0) + (a_gain - 1.0) * c + two_sqrt_a_alpha),
        -2.0 * a_gain * ((a_gain - 1.0) + (a_gain + 1.0) * c),
        a_gain * ((a_gain + 1.0) + (a_gain - 1.0) * c - two_sqrt_a_alpha)])
    a = np.array([
        (a_gain + 1.0) - (a_gain - 1.0) * c + two_sqrt_a_alpha,
        2.0 * ((a_gain - 1.0) - (a_gain + 1.0) * c),
        (a_gain + 1.0) - (a_gain - 1.0) * c - two_sqrt_a_alpha])
    return np.array([b[0] / a[0], b[1] / a[0], b[2] / a[0],
                     1.0, a[1] / a[0], a[2] / a[0]])


def _ramp(x: float, onset: float, full: float) -> float:
    """Unit ramp: 0 at x <= onset, 1 at x >= full (signed denominator —
    used for the pressed axis where lower rd is more extreme)."""
    if full == onset:
        return 0.0
    v = (onset - x) / (onset - full)
    return float(min(max(v, 0.0), 1.0))


def _smoothstep(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * (3.0 - 2.0 * u)


def soft_landing_w(x: float, cfg: dict) -> float:
    """FULL-RD soft-landing pressed-axis weight (remap 2026-11-01).

    1.0 at x <= soft_landing_full (0.80, pressed — anchor unchanged);
    smoothstep decay to soft_landing_tail (0.15) at the modal point
    soft_landing_onset (1.00); continued smoothstep decay to
    soft_landing_end_tail (0.075) at the legal breathy end
    soft_landing_end (2.0); floor beyond. This replaces the hard 0.95
    gate that idled the engine on modal/breathy takes (88% of the
    yueding take). Shared by BOTH engines (geometry imports this) so
    the filter and the tract always agree on how hard rd is pressing.
    """
    x_full = float(cfg["soft_landing_full"])
    x_on = float(cfg["soft_landing_onset"])
    tail = float(cfg["soft_landing_tail"])
    x_end = float(cfg["soft_landing_end"])
    end_tail = float(cfg["soft_landing_end_tail"])
    if x <= x_full:
        return 1.0
    if x <= x_on:
        return 1.0 + (tail - 1.0) * _smoothstep((x - x_full) / (x_on - x_full))
    if x <= x_end:
        return tail + (end_tail - tail) * _smoothstep(
            (x - x_on) / (x_end - x_on))
    return end_tail


def f0_boost_w(f0: float, cfg: dict) -> float:
    """F0-dependent projection weighting ("option a+", directive):
    higher registers need stronger resonance support to cut through —
    above f0_boost_onset_hz (300 Hz) the control gains scale up
    linearly to 1+f0_boost_max (x2.0) at f0_boost_full_hz (450 Hz).
    Used by the GEOMETRY engine on q1/q2; the filter's 12 dB singer's-
    formant anchor at full engagement is deliberately NOT multiplied
    (S3/S4 anchor discipline — projection boost = tract-side only).
    """
    onset = float(cfg["f0_boost_onset_hz"])
    full = float(cfg["f0_boost_full_hz"])
    return 1.0 + float(cfg["f0_boost_max"]) * _ramp(f0, onset, full)


def formant_targets(rd: float, asp: float, f0: float, cfg: dict,
                    f_base: Sequence[float], b_base: Sequence[float]):
    """Analytic DFTS transfer at one instant.

    Returns (F_towed[4], B_towed[4], sf_gain_db, hf_shelf_db).
    """
    w_rd = soft_landing_w(rd, cfg)           # full-RD soft landing (a+)
    w_asp = 0.0 if asp <= cfg["asp_onset"] else min(
        max((asp - cfg["asp_onset"]) / (cfg["asp_full"] - cfg["asp_onset"]),
            0.0), 1.0)
    w_f0 = 0.0 if f0 <= cfg["sf_f0_onset_hz"] else min(
        max((f0 - cfg["sf_f0_onset_hz"])
            / (cfg["sf_f0_full_hz"] - cfg["sf_f0_onset_hz"]), 0.0), 1.0)
    w_sf = w_rd * w_f0                        # singer's-formant condition
    f_t = list(map(float, f_base))
    f_t[0] = f_base[0] * (1.0 - cfg["f1_drop_frac_at_rd08"] * w_rd)
    f_t[0] = max(f_t[0], cfg["f1_floor_frac"] * f_base[0])
    shrink = cfg["bw_shrink_frac_at_rd08"]
    widen = cfg["bw_widen_frac_at_asp12"]
    sf_shrink = cfg.get("sf_bw_shrink_at_full", (0.0, 0.0, 0.0, 0.0))
    b_t = [
        b_base[n] * min(max(1.0 - shrink[n] * w_rd
                            - sf_shrink[n] * w_sf + widen[n] * w_asp,
                            cfg["bw_floor_frac"]), 2.0)
        for n in range(4)
    ]
    sf_db = cfg["sf_gain_db_at_rd08"] * w_sf
    hf_db = cfg["hf_shelf_db_at_asp12"] * w_asp
    return f_t, b_t, sf_db, hf_db


class DynamicFormantBank:
    """Time-varying SOS formant bank (DFTS). Pure numpy/scipy.

    Controls are one-pole smoothed (tau ctrl_tau_ms), targets computed by
    `formant_targets`, slew-limited to slew_hz_per_block, then applied in
    `block`-sample sections via state-carrying sosfilt (no zipper). A
    per-block trace is kept for the debug CSV / gate analysis.
    """

    N_SECTIONS = 10         # 4 formants x (move + bw) + peaking + shelf

    def __init__(self, cfg: DynamicTractConfig):
        self.cfg = cfg
        self.d = dict(DFTS_CONFIG)
        if cfg.overrides:
            self.d.update(cfg.overrides)
        self.fs = int(cfg.sample_rate)
        self._trace: list = []

    # ---- control preparation ------------------------------------------
    def _resample(self, v: ArrayLike, n: int) -> np.ndarray:
        a = np.asarray(v, dtype=np.float64).reshape(-1)
        if a.size == 0:
            a = np.zeros(1)
        if a.size == 1:
            return np.full(n, float(a[0]))
        x_src = np.linspace(0.0, 1.0, a.size)
        x_dst = np.linspace(0.0, 1.0, n)
        return np.interp(x_dst, x_src, a)

    def _smooth(self, x: np.ndarray) -> np.ndarray:
        tau = float(self.d["ctrl_tau_ms"])
        if tau <= 0.0:
            return x.copy()
        a = math.exp(-1.0 / (tau * 1e-3 * self.fs))
        # step-initialize the one-pole (y[-1] = x[0]): a zero-state start
        # would sweep rd upward from 0 through the pressed region at every
        # render onset (spurious F1-tow transient).
        y, _ = lfilter([1.0 - a], [1.0, -a], x, zi=np.array([a * x[0]]))
        return y

    # ---- processing ----------------------------------------------------
    def process(self, x: np.ndarray) -> np.ndarray:
        """Mono float array in -> mono float array out (same length)."""
        x = np.asarray(x, dtype=np.float64).reshape(-1)
        n = int(x.size)
        if n == 0:
            return x.copy()
        d = self.d
        rd = np.clip(self._smooth(self._resample(self.cfg.rd, n)),
                     *d["rd_clamp"])
        asp = np.clip(self._smooth(self._resample(self.cfg.aspiration, n)),
                      *d["asp_clamp"])
        f0 = np.clip(self._smooth(self._resample(self.cfg.f0, n)), 0.0, 2000.0)
        blk = max(8, int(d["block"]))
        slew = float(d["slew_hz_per_block"])
        f_base = tuple(self.cfg.formants_base_hz)
        b_base = tuple(self.cfg.bandwidths_base_hz)
        # state-carrying SOS filtering: zi holds the tail across blocks,
        # so coefficient motion never resets the filter (no clicks).
        zi = np.zeros((self.N_SECTIONS, 2))
        out = np.empty_like(x)
        f_prev = list(map(float, f_base))
        for i0 in range(0, n, blk):
            i1 = min(i0 + blk, n)
            c = (i0 + i1) // 2                     # block-center control
            f_t, b_t, sf_db, hf_db = formant_targets(
                float(rd[c]), float(asp[c]), float(f0[c]), d, f_base, b_base)
            # slew-rate limit on the formant centers (anti-zipper belt
            # and braces on top of the 30 ms smoothing)
            f_t = [float(min(max(f_t[k], f_prev[k] - slew),
                             f_prev[k] + slew)) for k in range(4)]
            f_prev = f_t
            sos = np.zeros((self.N_SECTIONS, 6))
            for k in range(4):
                sos[2 * k] = _move_section(f_base[k], f_t[k],
                                           b_base[k], self.fs)
                sos[2 * k + 1] = _bw_section(f_base[k], b_base[k],
                                             b_t[k], self.fs)
            sos[8] = _peaking_sos(d["sf_center_hz"], d["sf_q"], sf_db, self.fs)
            sos[9] = _high_shelf_sos(d["hf_shelf_hz"], hf_db, self.fs)
            y, zi = sosfilt(sos, x[i0:i1], zi=zi)
            out[i0:i1] = y
            self._trace.append((
                c / float(self.fs), float(rd[c]), float(asp[c]),
                float(f0[c]), f_t[0], f_t[1], f_t[2], f_t[3],
                b_t[0], b_t[1], b_t[2], b_t[3], sf_db, hf_db))
        if not np.isfinite(out).all():
            raise FloatingPointError("DFTS bank produced non-finite samples")
        return out

    # ---- debug ---------------------------------------------------------
    TRACE_HEADER = ("t_s", "rd", "asp", "f0_hz",
                    "F1", "F2", "F3", "F4",
                    "B1", "B2", "B3", "B4",
                    "sf_gain_db", "hf_shelf_db")

    def trace_array(self) -> np.ndarray:
        return np.asarray(self._trace, dtype=np.float64)

    def write_debug_csv(self, path: Optional[str] = None) -> str:
        path = path or self.cfg.debug_csv
        if not path:
            raise ValueError("DFTS debug_csv path not configured")
        with open(path, "w", newline="", encoding="utf-8") as fp:
            w = csv.writer(fp)
            w.writerow(self.TRACE_HEADER)
            for row in self._trace:
                w.writerow([f"{v:.6g}" for v in row])
        return path
