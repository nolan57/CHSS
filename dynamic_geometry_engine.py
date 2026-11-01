# -*- coding: utf-8 -*-
"""dynamic_geometry_engine — D6/D7 geometry modulation layer (DFTS phase 2).

Technical Directive follow-up (2026-11-01): DFTS v1 modulated only the
filter response entering the frozen KL waveguide, so chain-level F1
bending stayed partial near F0 ~ 300 Hz (verify_dfts S5: -7.8 Hz; the
frozen tract resonance anchors the stripe). This module lets `rd`
ACTUALLY RESHAPE the tract: the 44-seg area series is multiplied by a
two-mode log-area deformation driven by the SAME control signals as the
DFTS filter (rd_t / asp_t / f0_t from trajectory meta).

Contract note (D6/D7): the frozen 19-node B-spline -> GeometryAdapter ->
44-seg pipeline is UNTOUCHED. This modulation is an opt-in
realization-layer warp applied to the FINAL 44-seg frame geometry
(downstream of the adapter), default-off byte-identical. Identity
(AcousticState / formants_meas / geo-lib) is never rewritten.

Deformation model (Story & Titze 1998; Story 2005 "Modeling area
functions" — 2-3 principal modes capture the vowel-transition variance
of vocal-tract area functions):

    A[i, t] = A0[i] * exp(q1[t] * phi1[i] + q2[t] * phi2[i])

  A0[i]   per-frame neutral geometry (the certified PCF-1 a44 of the
          current frame — for a steady vowel A0 IS that vowel's neutral
          area vector, so the formula holds literally)
  phi1/2  PCA deformation modes (see load_pca_modes; PLACEHOLDER
          provenance: PCA over the log-area functions of the five
          certified PCF-1 vowels a/i/u/e/o — deterministic, identity-
          sourced. TODO: replace with speaker-specific MRI/CT-derived
          modes (Story 2005 corpus) under a new decision record.)
  q1(t)   front/back constriction — FULL-RD SOFT-LANDING ("option a+",
          remap 2026-11-01): q1 = Q1 * w_soft(rd) * (1 + sf_strengthen *
          w_sf) * f0_boost(F0). w_soft = 1.0 at rd<=0.80, smoothstep to
          0.15 at modal rd=1.00, 0.075 at breathy rd=2.0 — the old hard
          0.95 gate idled the tract for 88% of the yueding take (median
          fitted rd 1.594), which defeats engineering deployment. rd
          stays the primary controller (smaller rd -> tighter closure ->
          larger q1 -> more F1 lowering) but never fully releases.
          f0_boost scales q1/q2 up to x2.0 above F0=300 Hz so the upper
          register keeps projection. w_sf = the singer's-formant gate
          (rd soft-landing x F0 180-300 ramp) adds extra q1 stiffening.
  q2(t)   breathy widening: asp (> 0.05) widens the lip region, also
          f0_boost-scaled; with a 2-mode vowel PCA the lip axis carries
          a slight pharyngeal narrowing component (documented).

KL integration (tract/waveguide.py refresh()): the waveguide derives
junction reflections r = (A[:-1]-A[1:])/(A[:-1]+A[1:]) from the area
rows every `update_every=64` lattice samples. The modulator therefore
works on the CONTROL grid (hop = 64 lattice samples = the waveguide's
own coefficient cadence) and hands back a full-rate area series:

    A_mod   = base * exp(q1*phi1 + q2*phi2)     (clamped, logged)
    dk_raw  = jacobi(A_mod) - jacobi(base)      (deformation ONLY)
    dk      -> one-pole smooth (30 ms, step-init) -> slew-limit
    k_total = jacobi(base) + dk                 (base articulation
             untouched; clamp |k_total| <= 1-K_EPS, log events)
    A_rec   = reconstruct(k_total, A_mod[:,0])  -> clamp [A_MIN, A_MAX]
            -> linear upsample to the lattice grid

The anti-zipper therefore acts ONLY on the rd/asp-driven movement; the
certified articulation gestures (frame-rate closures/releases, already
smooth ramps in the neutral series) pass through exactly — smoothing
the TOTAL k would smear a stop closure over ~0.5 s (measured in the
first prototype, discarded). Stability is structural: A in [A_MIN,
A_MAX] implies |jacobi(A)| <= (hi-lo)/(hi+lo) < 1, and k_total is
clamped regardless.

Run gate:  python -X utf8 verify_dfts_geometry.py
"""
from __future__ import annotations

import csv
import math
import os
from dataclasses import dataclass, field
from typing import Optional, Sequence, Union

import numpy as np
from scipy.signal import lfilter

from dynamic_formant_engine import f0_boost_w, soft_landing_w

BASE = os.path.dirname(os.path.abspath(__file__))

ArrayLike = Union[float, np.ndarray, Sequence[float]]


# ---------------------------------------------------------------------------
# Configuration — literature-anchored, no magic numbers (per-key provenance).
# ---------------------------------------------------------------------------
DGEOM_CONFIG = {
    # Deformation amplitudes = fractional log-area at the mode's extreme
    # segment at full engagement. Q1 0.15 -> up to e^0.15-1 = +16% area at
    # the mode extremes at rd=0.8 (Story & Titze 1998 vowel area shifts are
    # of this order between adjacent vowels; realized F1 effect gated
    # empirically in verify_dfts_geometry G3).
    "q1_at_rd08": 0.15,
    # full-RD SOFT-LANDING pressed axis (remap 2026-11-01, "option a+") —
    # shared semantics with the DFTS filter (soft_landing_w is imported
    # from dynamic_formant_engine; ONE definition, both engines). Full
    # engagement rd<=0.80 (anchors unchanged), 15% at modal rd=1.00,
    # 7.5% at the breathy legal end rd=2.0.
    "soft_landing_full": 0.80,
    "soft_landing_onset": 1.00,
    "soft_landing_tail": 0.15,
    "soft_landing_end": 2.0,
    "soft_landing_end_tail": 0.075,
    # F0-dependent projection weighting ("option a+", directive): above
    # 300 Hz the q1/q2 gains scale up to x2.0 at 450 Hz — higher
    # registers need stronger resonance support to cut through. Applied
    # ONLY here (tract side); the filter's 12 dB sf anchor is untouched.
    "f0_boost_onset_hz": 300.0,
    "f0_boost_full_hz": 450.0,
    "f0_boost_max": 1.0,
    "q1_tow_rd_onset": 0.95,        # superseded by soft landing (kept
    "q1_tow_rd_full": 0.80,         # for the S3/S4 anchor documentation)
    "q2_at_asp12": 0.10,
    "q2_widen_asp_onset": 0.05,     # same breathiness onset as DFTS
    "q2_widen_asp_full": 0.12,
    # singer's-formant strengthening: q1 gain x (1 + SF_STRENGTHEN*w_sf),
    # w_sf = w_rd(0.90->0.80) * w_f0(180->300 Hz) — identical gate to the
    # DFTS cluster boost (shared coupling by construction).
    "sf_strengthen": 0.5,
    "sf_rd_onset": 0.90,
    "sf_rd_full": 0.80,
    "sf_f0_onset_hz": 180.0,
    "sf_f0_full_hz": 300.0,
    # coefficient-domain smoothing (same discipline as DFTS: >= 30 ms
    # one-pole, step-initialized; slew = belt-and-braces on top)
    "ctrl_tau_ms": 30.0,
    "slew_k_per_step": 0.01,        # max |dk| per control step (~0.74 ms)
    "k_clamp_eps": 0.005,           # |k| <= 1 - eps (strictly inside (-1,1))
    # physical area bounds: floor = renderer/waveguide segment floor
    # (0.3e-4 m^2, kl_renderer areas_lat clip), ceiling = tract stability
    # AREA_HI (25e-4 m^2, tract/stability.py STABILITY gate)
    "area_min_m2": 0.3e-4,
    "area_max_m2": 25.0e-4,
    "ctrl_hop_lat": 64,             # control steps per lattice sample grid
                                    # (= waveguide update_every cadence)
    "pca_vowels": ("a", "i", "u", "e", "o"),
}


@dataclass
class GeometryModConfig:
    """Time-varying controls for the geometry modulator (shares the DFTS
    rd/asp/f0 signal contract; scalar or per-frame trajectories)."""
    rd: ArrayLike = 1.1
    aspiration: ArrayLike = 0.0
    f0: ArrayLike = 120.0
    sample_rate: int = 44100        # engine rate (metadata only)
    overrides: dict = field(default_factory=dict)
    debug_trace_csv: Optional[str] = None
    debug_areas_csv: Optional[str] = None
    debug_k_csv: Optional[str] = None


# ---------------------------------------------------------------------------
# Small helpers (same semantics as the DFTS engine's control ramps).
# ---------------------------------------------------------------------------
def ramp01(x: float, onset: float, full: float) -> float:
    """Unit ramp: 0 at x <= onset, 1 at x >= full (signed denominator —
    works for both axes where lower = more extreme)."""
    if full == onset:
        return 0.0
    v = (onset - x) / (onset - full)
    return float(min(max(v, 0.0), 1.0))


def q_targets(rd: float, asp: float, f0: float, cfg: dict):
    """Closed-form deformation amplitudes at one instant.

    Returns (q1, q2, sf_w): q1 = pressed front/back constriction (>= 0,
    sf-strengthened, soft-landing across the FULL rd range), q2 =
    breathy lip widening (>= 0, f0-boosted), sf_w = the singer's-formant
    gate weight actually applied.
    """
    w_rd = soft_landing_w(rd, cfg)            # full-RD soft landing (a+)
    w_sf = w_rd * ramp01(f0, cfg["sf_f0_onset_hz"], cfg["sf_f0_full_hz"])
    g_f0 = f0_boost_w(f0, cfg)                # projection boost above 300
    q1 = (cfg["q1_at_rd08"] * w_rd
          * (1.0 + cfg["sf_strengthen"] * w_sf) * g_f0)
    w_asp = ramp01(asp, cfg["q2_widen_asp_onset"], cfg["q2_widen_asp_full"])
    q2 = cfg["q2_at_asp12"] * w_asp * g_f0
    return float(q1), float(q2), float(w_sf)


# ---------------------------------------------------------------------------
# PCA deformation modes (PLACEHOLDER provenance; see module docstring).
# ---------------------------------------------------------------------------
_MODE_CACHE: Optional[dict] = None


def load_pca_modes(force_reload: bool = False) -> dict:
    """Deterministic 2-mode PCA over the certified PCF-1 vowel set.

    Returns {"phi1", "phi2" (max|.|=1, oriented), "contrast" scores,
    "singular_values", "vowels"}. Cached. Orientation rules (fixed, so
    the q1/q2 semantics are stable across runs):
      phi1 := top-|contrast| PC, sign so mean(phi1[pharyngeal third]) > 0
              (pharynx-wide positive -> q1>0 widens pharynx, narrows front)
      phi2 := the other PC, sign so phi2[last] > 0 (lip-wide positive)
    """
    global _MODE_CACHE
    if _MODE_CACHE is not None and not force_reload:
        return _MODE_CACHE
    import json as _json
    from phoneme_component import component_from_pcf1, P13IdentityContract
    pkg = _json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                          encoding="utf-8"))
    rows = []
    for v in DGEOM_CONFIG["pca_vowels"]:
        c = component_from_pcf1(pkg["components"][v],
                                identity_contract=P13IdentityContract())
        rows.append(np.clip(np.asarray(c.physical.a44_cm2, dtype=np.float64),
                            DGEOM_CONFIG["area_min_m2"], None))
    A = np.stack(rows)                          # (5, 44) m^2
    logA = np.log(A)
    X = logA - logA.mean(axis=0, keepdims=True)
    _, sv, Vt = np.linalg.svd(X, full_matrices=False)
    n_seg = A.shape[1]
    phar = slice(0, max(1, n_seg // 3))         # glottal-side third
    front = slice(2 * n_seg // 3, None)         # lip-side third

    def orient(pc, rule):
        pc = pc.copy()
        if rule == "phar":
            m = float(pc[phar].mean())
            if m < 0 or (abs(m) < 1e-12 and pc[np.argmax(np.abs(pc))] < 0):
                pc = -pc
        else:                                   # "lip"
            if pc[-1] < 0:
                pc = -pc
        return pc / float(np.abs(pc).max())     # max|phi| = 1

    pcs = [Vt[0], Vt[1]]
    contrast = [float(p[phar].mean() - p[front].mean()) for p in pcs]
    if abs(contrast[0]) >= abs(contrast[1]):
        phi1, phi2, i1 = pcs[0], pcs[1], 0
    else:
        phi1, phi2, i1 = pcs[1], pcs[0], 1
    phi1 = orient(phi1, "phar")
    phi2 = orient(phi2, "lip")
    _MODE_CACHE = {
        "phi1": phi1, "phi2": phi2,
        "contrast": contrast, "singular_values": sv[:2].tolist(),
        "vowels": list(DGEOM_CONFIG["pca_vowels"]),
        "phi1_source_pc": i1 + 1,
        "orthonormality": float(abs(np.dot(phi1, phi2))),
    }
    return _MODE_CACHE

    """Time-varying controls for the geometry modulator (shares the DFTS
    rd/asp/f0 signal contract; scalar or per-frame trajectories)."""
    rd: ArrayLike = 1.1
    aspiration: ArrayLike = 0.0
    f0: ArrayLike = 120.0
    sample_rate: int = 44100        # engine rate (metadata only)
    overrides: dict = field(default_factory=dict)
    debug_trace_csv: Optional[str] = None
    debug_areas_csv: Optional[str] = None
    debug_k_csv: Optional[str] = None



# ---------------------------------------------------------------------------
# Kelly–Lochbaum coefficient-domain utilities.
# ---------------------------------------------------------------------------
def jacobi_k(areas: np.ndarray) -> np.ndarray:
    """Junction reflection coefficients k[i] = (A[i]-A[i+1])/(A[i]+A[i+1]),
    matching tract/waveguide.py refresh() (its +eps guard is negligible at
    physical areas: eps 1e-9 vs A ~ 1e-5). areas (..., N) -> k (..., N-1)."""
    a0 = np.asarray(areas, dtype=np.float64)[..., :-1]
    a1 = np.asarray(areas, dtype=np.float64)[..., 1:]
    return (a0 - a1) / (a0 + a1)


def reconstruct_areas(k: np.ndarray, a0: np.ndarray) -> np.ndarray:
    """Exact inverse of jacobi_k given the glottal-end area: A[i+1] =
    A[i] * (1-k[i])/(1+k[i]). k (M, N-1), a0 (M,) -> areas (M, N)."""
    k = np.asarray(k, dtype=np.float64)
    M, nj = k.shape
    A = np.empty((M, nj + 1), dtype=np.float64)
    A[:, 0] = np.asarray(a0, dtype=np.float64)
    ratio = (1.0 - k) / (1.0 + k)               # |k| < 1 -> ratio > 0
    for i in range(nj):
        A[:, i + 1] = A[:, i] * ratio[:, i]
    return A


def one_pole_smooth_cols(x: np.ndarray, tau_s: float, dt_s: float) -> np.ndarray:
    """Step-initialized one-pole smoothing along axis 0 (per column), the
    same anti-zipper discipline as DynamicFormantBank._smooth."""
    if tau_s <= 0.0 or x.shape[0] < 2:
        return np.asarray(x, dtype=np.float64).copy()
    a = math.exp(-dt_s / tau_s)
    x = np.asarray(x, dtype=np.float64)
    zi = np.array([[a * x[0][j] for j in range(x.shape[1])]])  # (1, n_cols)
    y, _ = lfilter([1.0 - a], [1.0, -a], x, axis=0, zi=zi)
    return y


def slew_limit_cols(x: np.ndarray, max_step: float) -> np.ndarray:
    """Sequential slew-rate limit along axis 0: |x[c] - x[c-1]| <= max_step.
    n_ctrl ~ n_lat/64 -> a short Python loop over control rows (vector ops
    per row); returns a new array."""
    y = np.array(x, dtype=np.float64, copy=True)
    for c in range(1, y.shape[0]):
        np.clip(y[c], y[c - 1] - max_step, y[c - 1] + max_step, out=y[c])
    return y



class DynamicGeometryModulator:
    """Time-varying 44-seg area modulator (D6/D7 layer, opt-in).

    modulate(areas_lat, lattice_rate) -> (areas_mod float32, trace dict).
    areas_lat is the renderer's frame-interpolated NEUTRAL lattice series
    (n_lat, N); the modulation multiplies it by the two-mode exp warp on
    the waveguide's own coefficient cadence (hop = 64 lattice samples =
    forward_varying update_every — keep the two in sync) and returns the
    full-rate series for wg.forward_varying. Trace carries the control /
    coefficient arrays for the debug CSVs and the gate's stability checks.
    """

    def __init__(self, cfg: GeometryModConfig, modes: Optional[dict] = None):
        self.cfg = cfg
        self.d = dict(DGEOM_CONFIG)
        if cfg.overrides:
            self.d.update(cfg.overrides)
        self.modes = modes or load_pca_modes()
        self.trace: dict = {}

    # ---- control preparation ------------------------------------------
    def _resample(self, v: ArrayLike, m: int) -> np.ndarray:
        a = np.asarray(v, dtype=np.float64).reshape(-1)
        if a.size == 0:
            a = np.zeros(1)
        if a.size == 1:
            return np.full(m, float(a[0]))
        return np.interp(np.linspace(0.0, 1.0, m),
                         np.linspace(0.0, 1.0, a.size), a)

    def _smooth1(self, x: np.ndarray, dt_s: float) -> np.ndarray:
        """Step-initialized 1-D one-pole (same discipline as DFTS)."""
        tau = float(self.d["ctrl_tau_ms"])
        if tau <= 0.0 or x.size < 2:
            return x.copy()
        a = math.exp(-dt_s / (tau * 1e-3))
        y, _ = lfilter([1.0 - a], [1.0, -a], x, zi=np.array([a * x[0]]))
        return y

    # ---- modulation ----------------------------------------------------
    def modulate(self, areas_lat: np.ndarray, lattice_rate: float):
        """Areas in/out (see class docstring). Raises on non-finite result
        (stability contract); clamp events land in self.trace["stats"]."""
        d = self.d
        a0_full = np.asarray(areas_lat, dtype=np.float64)
        n_lat, n_seg = a0_full.shape
        hop = max(1, int(d["ctrl_hop_lat"]))
        ctrl_idx = np.arange(0, n_lat, hop)             # waveguide cadence
        n_ctrl = int(ctrl_idx.size)
        dt_ctrl = hop / float(lattice_rate)             # ~0.74 ms @ 86.5 kHz
        base = a0_full[ctrl_idx]                        # neutral rows

        # shared DFTS control signals -> q1/q2 (closed form, vectorized)
        rd = np.clip(self._smooth1(self._resample(self.cfg.rd, n_ctrl),
                                   dt_ctrl), 0.21, 3.6)
        asp = np.clip(self._smooth1(self._resample(self.cfg.aspiration,
                                                   n_ctrl), dt_ctrl),
                      0.0, 0.12)
        f0 = np.clip(self._smooth1(self._resample(self.cfg.f0, n_ctrl),
                                   dt_ctrl), 0.0, 2000.0)
        qt = np.array([q_targets(float(r), float(s), float(f), d)
                       for r, s, f in zip(rd, asp, f0)])
        q1, q2, sf_w = qt[:, 0], qt[:, 1], qt[:, 2]

        # log-area deformation of the neutral geometry
        phi1 = self.modes["phi1"]
        phi2 = self.modes["phi2"]
        exponent = q1[:, None] * phi1[None, :] + q2[:, None] * phi2[None, :]
        a_mod = base * np.exp(exponent)
        n_area_clamp0 = int(np.count_nonzero(
            (a_mod < d["area_min_m2"]) | (a_mod > d["area_max_m2"])))
        a_mod = np.clip(a_mod, d["area_min_m2"], d["area_max_m2"])

        # coefficient-domain anti-zipper on the DEFORMATION component only
        # (dk): the certified base articulation k_base passes through
        # untouched — smoothing the total k would smear fast closures.
        k_base = jacobi_k(base)
        dk_raw = jacobi_k(a_mod) - k_base
        dk = one_pole_smooth_cols(dk_raw, float(d["ctrl_tau_ms"]), dt_ctrl)
        dk = slew_limit_cols(dk, float(d["slew_k_per_step"]))
        k_tot = k_base + dk
        k_lim = 1.0 - float(d["k_clamp_eps"])
        k_abs0 = float(np.abs(k_tot).max()) if k_tot.size else 0.0
        n_k_clamped = int(np.count_nonzero(np.abs(k_tot) > k_lim))
        k_tot = np.clip(k_tot, -k_lim, k_lim)

        # exact reconstruction from the smoothed coefficients (glottal-end
        # area anchor preserved: the waveguide's glottal boundary reads A[0])
        a_rec = reconstruct_areas(k_tot, a_mod[:, 0])
        n_area_clamp1 = int(np.count_nonzero(
            (a_rec < d["area_min_m2"]) | (a_rec > d["area_max_m2"])))
        a_rec = np.clip(a_rec, d["area_min_m2"], d["area_max_m2"])

        # linear upsample control rows -> full lattice grid (exact sample
        # positions: the final partial block keeps the last control row)
        if ctrl_idx[-1] != n_lat - 1:
            ctrl_idx = np.append(ctrl_idx, n_lat - 1)
            a_rec = np.append(a_rec, a_rec[-1:], axis=0)
            # (final row mirrors the last control row — flat tail)
        x_full = np.arange(n_lat, dtype=np.float64)
        areas_mod = np.empty((n_lat, n_seg), dtype=np.float64)
        for j in range(n_seg):
            areas_mod[:, j] = np.interp(x_full, ctrl_idx.astype(np.float64),
                                        a_rec[:, j])
        if not np.isfinite(areas_mod).all():
            raise FloatingPointError("geometry modulation non-finite")

        self.trace = {
            "t_ctrl_s": ctrl_idx / float(lattice_rate),
            "rd": rd, "asp": asp, "f0": f0,
            "q1": q1, "q2": q2, "sf_w": sf_w,
            "k_abs_max": np.abs(k_tot).max(axis=1),
            "a_min": a_rec.min(axis=1), "a_max": a_rec.max(axis=1),
            "areas_ctrl": a_rec, "k_ctrl": k_tot,
            "stats": {
                "n_ctrl": n_ctrl, "hop_lat": hop,
                "dt_ctrl_ms": dt_ctrl * 1e3,
                "k_abs0_max": k_abs0, "n_k_clamped": n_k_clamped,
                "n_area_clamped_raw": n_area_clamp0,
                "n_area_clamped_recon": n_area_clamp1,
                "k_bound": k_lim,
            },
        }
        return areas_mod.astype(np.float32), self.trace

    # ---- debug CSVs -----------------------------------------------------
    TRACE_HEADER = ("t_s", "rd", "asp", "f0_hz", "q1", "q2", "sf_w",
                    "k_abs_max", "a_min_m2", "a_max_m2")

    def write_debug_csvs(self, trace_csv: Optional[str] = None,
                         areas_csv: Optional[str] = None,
                         k_csv: Optional[str] = None) -> list:
        """Dump control trace (cheap) + optional full A/k matrices."""
        out = []
        tr = self.trace
        if trace_csv:
            with open(trace_csv, "w", newline="", encoding="utf-8") as fp:
                w = csv.writer(fp)
                w.writerow(self.TRACE_HEADER)
                for row in zip(tr["t_ctrl_s"], tr["rd"], tr["asp"], tr["f0"],
                               tr["q1"], tr["q2"], tr["sf_w"],
                               tr["k_abs_max"], tr["a_min"], tr["a_max"]):
                    w.writerow([f"{v:.6g}" for v in row])
            out.append(trace_csv)
        if areas_csv:
            with open(areas_csv, "w", newline="", encoding="utf-8") as fp:
                w = csv.writer(fp)
                w.writerow(["t_s"] + [f"A{i}" for i in
                           range(tr["areas_ctrl"].shape[1])])
                for t, row in zip(tr["t_ctrl_s"], tr["areas_ctrl"]):
                    w.writerow([f"{t:.6g}"] + [f"{v:.6g}" for v in row])
            out.append(areas_csv)
        if k_csv:
            with open(k_csv, "w", newline="", encoding="utf-8") as fp:
                w = csv.writer(fp)
                w.writerow(["t_s"] + [f"k{i}" for i in
                           range(tr["k_ctrl"].shape[1])])
                for t, row in zip(tr["t_ctrl_s"], tr["k_ctrl"]):
                    w.writerow([f"{t:.6g}"] + [f"{v:.6g}" for v in row])
            out.append(k_csv)
        return out


