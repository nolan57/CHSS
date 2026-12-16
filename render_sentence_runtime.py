# -*- coding: utf-8 -*-
"""render_sentence_runtime: full-sentence rendering at the architecture's
current limit (DR DSS_Nasal_Branch_Sentence_Extension_DR_2026-10-30).

One continuous PhonemeTrajectory per sentence — no per-syllable wav concat:

  coarticulation   adjacent syllables blend ~40-60 ms through geometry
                   interpolation (restores the F2-transition-into-closure
                   channel whose absence caused the B3c labial collapse)
  nasals           m / n / ŋ onsets and codas: oral closure at the place
                   band + velum OPEN (time-varying nasal branch) + full
                   voicing (murmur) + no burst
  tone contours    Cantonese 6 tones as F0 registers relative to the
                   sentence base (meta["f0_t_hz"], existing renderer path)
  stops            closure (voiced-floor gain, log-linear release ramp)
                   + place-shaped burst at release (per-sample event node)

Frames are 5 ms PhonemeStates (same contract as build_cv_trajectory); the
renderer (KLRenderer) expands geometry / nasal / f0 / envelopes to lattice
rate.  meta carries: event_source, event_node_t, source_gain_t, f0_t_hz,
nasal_areas_t.  A channel absent from meta => the renderer path for it is
byte-identical to the pre-extension behaviour.

Canonical voice (DECISION_LOG 2026-12-12 (f), D-YUE-03): female, identity
tract 0.145 m.  Final areas come from `canonical_a44_of` — the adopted L3
carriers (pcf1_yue_l3_female.json) for a/e/i/o/u, the zh geo-lib profile for
every other final — and `render_sentence` renders them at
CANONICAL_TRACT_LEN.  `a44_of`, LAT_RATE and the KL renderer default keep the
0.175 m research length for the CV / song paths.

Usage:
  from render_sentence_runtime import build_sentence, render_sentence
  traj = build_sentence([{"onset": "m", "final": "a", "tone": 4}, ...],
                        base_f0=340.0)
  y, buf, state = render_sentence(traj)

Run smoke:  python -X utf8 render_sentence_runtime.py
"""
from __future__ import annotations

import json
import os
import sys
import zlib

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from phoneme_executable import (
    ExecutionContext, Phase, PhonemeState, PhonemeTrajectory,
)
from tract.tract_geometry import nasal_branch_areas

import render_audition_runtime as rar
from render_audition_runtime import (
    EVENT_GAIN, ONSET_SOURCE_GAIN, SOURCE_RAMP_MS,
    BURST_ATTACK_MS, BURST_HOLD_MS, BURST_START_DB, PLACE_BAND_SEED,
    PLACE_BURST_BAND_HZ, render_traj,
)
from phoneme_component import component_from_pcf1, P13IdentityContract

FRAME_MS = 5.0
# Research lattice (0.175 m, 86.5 kHz): the CV and song paths build their meta
# channels here and `kl_renderer.DEFAULT_PARAMS["tract_len"]` still renders
# here, so every stored research reference keeps its length.
LAT_RATE = 44 * 344.0 / 0.175          # 86.5 kHz lattice
# Canonical voice (owner ruling 2026-12-12 (d); adoption DECISION_LOG
# 2026-12-12 (f), D-YUE-03): female, identity tract 0.145 m. It lives on the
# sentence path. The carriers in L3F_CARRIER were solved and auditioned at
# this length, so areas and length travel together: a carrier rendered at
# another length is not the heard voice.
CANONICAL_TRACT_LEN = 0.145
CANONICAL_LAT_RATE = 44 * 344.0 / CANONICAL_TRACT_LEN
L3F_CARRIER = "pcf1_yue_l3_female.json"
N_NASAL = 28
VELUM_IDX = 22
NASAL_PORT_OPEN = 3.0e-5              # m^2 (0.3 cm^2 velar port)
NASAL_CLOSURE_FLOOR = 0.6e-4          # m^2, same floor class as non-stops

# Cantonese six tones: (start, end) F0 registers relative to the sentence
# base (approximation; no sandhi, no intonation overlay — DR §4.4).
TONE_REGISTERS = {
    1: (1.00, 0.98),   # high flat
    2: (0.72, 1.02),   # high rising
    3: (0.88, 0.86),   # mid flat
    4: (0.80, 0.58),   # low falling
    5: (0.66, 0.80),   # low rising
    6: (0.74, 0.72),   # mid-low flat
}

NASAL_PLACE = {"m": "labial", "n": "alveolar", "ŋ": "velar"}
STOP_PLACE = {"b": "labial", "p": "labial", "d": "alveolar",
              "t": "alveolar", "g": "velar", "k": "velar"}
PLACE_BAND = {"labial": [39, 43], "alveolar": [31, 36], "velar": [16, 22]}
# M4 posture (frozen formal config: 0.35 whole-tract shaping per place)
PLACE_POSTURE = {
    "labial":   {"bands": [(36, 44)], "mult": 0.35},
    "alveolar": {"bands": [(24, 36)], "mult": 0.35},
    "velar":    {"bands": [(10, 24)], "mult": 0.35},
}


def _onset_place(onset):
    """Place for posture/band purposes; None = no constriction (h/w/j/∅)."""
    if onset in STOP_PLACE:
        return STOP_PLACE[onset]
    if onset in NASAL_PLACE:
        return NASAL_PLACE[onset]
    return None


_a44_cache = {}
_PKG = None


def _pkg():
    global _PKG
    if _PKG is None:
        _PKG = json.load(open(
            os.path.join(BASE, "pcf1_canonical_phonemes.json"),
            encoding="utf-8"))
    return _PKG


def a44_of(key):
    """Certified final area profile (44,) in m^2 (raw, no posture)."""
    if key not in _a44_cache:
        c = component_from_pcf1(_pkg()["components"][key],
                                identity_contract=P13IdentityContract())
        _a44_cache[key] = np.clip(
            np.asarray(c.physical.a44_cm2, dtype=np.float64), 0.3e-4, None)
    return _a44_cache[key]


_L3F = None


def _l3f():
    global _L3F
    if _L3F is None:
        _L3F = json.load(open(os.path.join(BASE, L3F_CARRIER),
                              encoding="utf-8"))
    return _L3F


def canonical_a44_of(key):
    """Canonical sentence-path carrier (44,) in m^2 (raw, no posture).

    The female L3 member at the identity length when `key` is covered by the
    adopted carrier, else the zh geo-lib profile (`a44_of`). A value already
    in `_a44_cache` wins: the audition scripts inject the arm under test
    there. Valid only when rendered at CANONICAL_TRACT_LEN.
    """
    if key in _a44_cache:
        return _a44_cache[key]
    comps = _l3f()["components"]
    if key not in comps:
        return a44_of(key)
    _a44_cache[key] = np.clip(
        np.asarray(comps[key]["a44_cm2"], dtype=np.float64), 0.3e-4, None)
    return _a44_cache[key]

# --- C1 compound-final trajectories (R-10 owner ACCEPT, 2026-12-16) ----------
# Evidence: DSS_project/audition_compound_final_trajectory_out.json
# DR: docs/design/DSS_Compound_Final_Dynamic_Trajectory_DR_2026-12-16.md
# Two-anchor geometry trajectories over the vowel portion; no parameter sweep.
# eoi offset is a declared proxy (0.5*i_L3+0.5*u_L3), accepted as heard by owner;
# it is NOT an adopted carrier. Do not silently retune.

_EOI_L3_STATIC_M2 = np.array([
    0.00015967431383063954, 0.00018490368167832936, 0.00023505117494884755,
    0.0003637812696244795, 0.0005469201414654686, 0.00055, 0.00055, 0.00055,
    0.00055, 0.0004729085299488055, 0.0003430993041063046, 0.0002628148317657609,
    0.00024042727384210723, 0.00023637633555248486, 0.00021193646895141006,
    0.00016328734071893698, 0.00011553151294172183, 9.136015546997856e-05,
    8.766659905561433e-05, 9.124263931539224e-05, 9.23563615599612e-05,
    9.052688688707445e-05, 8.687313569118285e-05, 8.322256767559124e-05,
    8.180378304263085e-05, 8.43150223350376e-05, 9.078824613746948e-05,
    0.00010079531009678096, 0.00011309783443085852, 0.00012378553885728327,
    0.00012857516895170616, 0.00012805987411992453, 0.00012881583749810058,
    0.00013839409319690236, 0.00016902467611368326, 0.00023346377182558575,
    0.0003355336747681315, 0.0004605229468204679, 0.0005339325914722197,
    0.000459320125646188, 0.0003832802453630488, 0.00031291533394173487,
    0.0002522959419511364, 0.0002024893459753108,
], dtype=np.float64)

C1_COMPOUND_FINALS = {
    "ei":  {"onset": "e", "offset": "i", "shape": "linear", "hold_ratio": 0.0},
    "ai":  {"onset": "a", "offset": "i", "shape": "linear", "hold_ratio": 0.0},
    "au":  {"onset": "a", "offset": "u", "shape": "linear", "hold_ratio": 0.0},
    "ou":  {"onset": "o", "offset": "u", "shape": "linear", "hold_ratio": 0.0},
    "iu":  {"onset": "i", "offset": "u", "shape": "linear", "hold_ratio": 0.0},
    "ui":  {"onset": "u", "offset": "i", "shape": "linear", "hold_ratio": 0.0},
    "aau": {"onset": "a", "offset": "u", "shape": "hold_glide", "hold_ratio": 0.55},
    "eoi": {"onset": "eoi_l3_static", "offset": "iu_front_round_proxy", "shape": "linear", "hold_ratio": 0.0},
}


def _c1_anchor(name):
    if name == "eoi_l3_static":
        return _EOI_L3_STATIC_M2.copy()
    if name == "iu_front_round_proxy":
        return (0.5 * canonical_a44_of("i") + 0.5 * canonical_a44_of("u")).astype(np.float64)
    return np.asarray(canonical_a44_of(name), dtype=np.float64).copy()


def c1_final_geom(final, u):
    spec = C1_COMPOUND_FINALS.get(final)
    if spec is None:
        return None
    u = float(np.clip(u, 0.0, 1.0))
    if spec["shape"] == "hold_glide":
        hr = float(spec["hold_ratio"])
        t = 0.0 if u <= hr else (u - hr) / max(1e-9, 1.0 - hr)
    else:
        t = u
    t = float(np.clip(t, 0.0, 1.0))
    a0 = _c1_anchor(spec["onset"])
    a1 = _c1_anchor(spec["offset"])
    return (1.0 - t) * a0 + t * a1


def c1_final_endpoints(final):
    spec = C1_COMPOUND_FINALS.get(final)
    if spec is None:
        return None
    return _c1_anchor(spec["onset"]), _c1_anchor(spec["offset"])


def _vowel_frame_geom(final, a_v, u):
    """Geometry of the vowel at normalized position u in [0,1].

    Returns the declared C1 trajectory geometry for a C1 compound final, else
    the static vowel geometry `a_v`. Used by both the parametric and the
    template-driven sentence builders so the adopted sound change is
    identical on both paths.
    """
    g = c1_final_geom(final, u)
    return a_v if g is None else g



def _lat_rate_of(tract_len):
    return 44 * 344.0 / float(tract_len)


def _with_posture(geom, place):
    posture = PLACE_POSTURE.get(place) if place else None
    if posture is None:
        return geom
    g = geom.copy()
    for (b0, b1), m_ in ((b, posture["mult"]) for b in posture["bands"]):
        g[b0:b1] = g[b0:b1] * m_
    return g


def _constriction(vowel_a44, place, floor):
    a = vowel_a44.copy()
    lo, hi = PLACE_BAND[place]
    a[lo:hi + 1] = floor
    return a


def _node_of(place):
    lo, hi = PLACE_BAND[place]
    node = int(max(1, min(42, (lo + hi) // 2)))
    if node == VELUM_IDX - 1:      # 3-way junction: events never enter there
        node += 1
    return node


def _make_burst(place, aspirated, n_b, lat_rate=None):
    """Place-shaped, band-limited burst with dB-linear attack (same shaping
    law as build_cv_trajectory: deterministic seed per place, current
    registered bands). Returns (n_b,) float64 normalized to peak 1.

    lat_rate: the lattice the burst is synthesized on; None = LAT_RATE."""
    n_b = max(1, int(n_b))
    seed = PLACE_BAND_SEED.get(place, 11)
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n_b)
    band_key = place + ("_asp" if aspirated else "")
    band = PLACE_BURST_BAND_HZ.get(
        band_key, PLACE_BURST_BAND_HZ.get(place, (400.0, 3000.0)))
    return _shape_burst(noise, band, n_b, aspirated, lat_rate)


def _burst_attack(n_b, lat_rate=None):
    lr = LAT_RATE if lat_rate is None else lat_rate
    n_a = max(1, min(int(round(BURST_ATTACK_MS / 1000.0 * lr)), n_b))
    att = np.ones(n_b, dtype=np.float64)
    u = np.arange(n_a, dtype=np.float64) / max(n_a - 1, 1)
    att[:n_a] = 10.0 ** (BURST_START_DB * (1.0 - u) / 20.0)
    # silence fade-in (2026-10-31 clicks 专项 fix): the dB attack starts at
    # BURST_START_DB (-6 dB) INSTANTLY — a step from silence (own comment
    # below L185); in a near-silent closure that first sample alone trips
    # the click detector (3161/3162). One millisecond of linear fade to
    # the -6 dB start: below the perceptual floor, kills the step.
    n_f = max(1, min(int(round(0.001 * lr)), n_b // 4))
    att[:n_f] *= np.arange(n_f, dtype=np.float64) / n_f
    return att


def _shape_burst(noise, band, n_b, aspirated, lat_rate=None):
    lr = LAT_RATE if lat_rate is None else lat_rate
    nfft = 1 << int(np.ceil(np.log2(max(n_b, 16) * 4)))
    F = np.fft.rfft(noise, nfft)
    f = np.fft.rfftfreq(nfft, d=1.0 / lr)
    lo, hi = band
    gain = np.zeros_like(f)
    gain[(f >= lo) & (f <= hi)] = 1.0
    skirt_lo = (f < lo) & (f >= lo / 2.0)
    gain[skirt_lo] = 0.5 * (1.0 + np.cos(
        np.pi * np.log2(lo / np.maximum(f[skirt_lo], 1e-9))))
    skirt_hi = (f > hi) & (f <= hi * 2.0)
    gain[skirt_hi] = 0.5 * (1.0 + np.cos(
        np.pi * np.log2(np.maximum(f[skirt_hi], 1e-9) / hi)))
    shaped = np.fft.irfft(F * gain, nfft)[:n_b]
    pk = float(np.max(np.abs(shaped)))
    if pk > 1e-12:
        shaped = shaped / pk
    att = _burst_attack(n_b, lr)
    # release-open fade (2026-10-31 click fix): the registered attack starts
    # at BURST_START_DB (-6 dB) INSTANTLY — a step from silence, audible as a
    # tick in sentence context (measured at 1.605 s). A 2 ms raised-cosine
    # fade-in precedes the registered attack without touching it.
    n_f = max(1, min(int(0.002 * lr), n_b))
    att = att * np.concatenate([0.5 * (1 - np.cos(np.pi * np.arange(n_f) / n_f)),
                                np.ones(n_b - n_f)])
    burst = att * shaped
    bpk = float(np.max(np.abs(burst)))
    return burst / bpk if bpk > 1e-12 else burst


def _band_noise(noise, lo, hi, lat_rate=None):
    lr = LAT_RATE if lat_rate is None else lat_rate
    nfft = 1 << int(np.ceil(np.log2(max(noise.size, 16) * 4)))
    F = np.fft.rfft(noise, nfft)
    f = np.fft.rfftfreq(nfft, d=1.0 / lr)
    gain = ((f >= lo) & (f <= hi)).astype(np.float64)
    shaped = np.fft.irfft(F * gain, nfft)[:noise.size]
    pk = float(np.max(np.abs(shaped)))
    return shaped / pk if pk > 1e-12 else shaped


class _Timeline:
    """Accumulates 5 ms frames + per-frame F0/velum + lattice-rate meta."""

    def __init__(self, base_f0, component_id):
        self.frames = []
        self.t_ms = 0.0
        self.f0_frames = []            # per-frame F0 (Hz)
        self.energy_frames = []        # per-frame amplitude target
        self.velum_frames = []         # per-frame velar-port area (m^2)
        self.tone_spans = []           # (i0, i1, reg0, reg1) per syllable
        self.stop_segments = []        # (clo_start_ms, release_ms, asp)
        self.nasal_segments = []       # (start_ms, end_ms) murmur windows
        self.transfer_gains = []       # (t0_ms, t1_ms, transfer_db)
        self.burst_events = []         # (release_ms, place, asp, node)
        self.noise_events = []         # (ms0, ms1, place, node)   e.g. h
        self.base_f0 = float(base_f0)
        self.cid = component_id

    def nfr(self, ms):
        return max(1, int(round(ms / FRAME_MS)))

    def add(self, geom, phase, ms, energy, f0, velum_port, source="voiced"):
        n = self.nfr(ms)
        for _ in range(n):
            self.frames.append(PhonemeState(
                component_id=self.cid, phase=phase, t_ms=self.t_ms,
                geometry=tuple(float(x) for x in geom),
                f0=float(f0), energy=float(energy), source=source))
            self.t_ms += FRAME_MS
            self.f0_frames.append(float(f0))
            self.energy_frames.append(float(energy))
            self.velum_frames.append(float(velum_port))
        return n

    def add_stable_vowel(self, final, a_v, ms, energy, f0, velum_port):
        """Add the stable vowel phase: static `a_v`, or the declared C1
        trajectory for a compound final (R-10 owner ACCEPT 2026-12-16)."""
        n = self.nfr(ms)
        c1 = final in C1_COMPOUND_FINALS
        for i in range(n):
            u = (i + 1) / n
            g = c1_final_geom(final, u) if c1 else a_v
            self.add(g, Phase.STABLE, FRAME_MS, energy, f0, velum_port)
        return n

    @property
    def n_frames(self):
        return len(self.frames)

    def frames_ms(self):
        return self.t_ms


def build_sentence(syllables, base_f0=340.0, sentence_id="S",
                   template=None, tract_len=None):
    """Assemble one sentence trajectory.

    syllables: list of dicts:
      {"onset": None | "b".."k" | "m" | "n" | "ŋ" | "h" | "w" | "j",
       "aspirated": bool (stops), "final": <certified final key>,
       "tone": 1..6, "coda": None | "m" | "n" | "ŋ"}

    template (principal ruling 2026-10-30): sentence_templates.json
    entry — per-syllable spans, F0(t) and RMS envelope measured from a
    REAL native clip. When given, ALL prosody (durations, F0 contour,
    amplitude envelope) comes from the sample; base_f0/tone registers
    are ignored. Without a template the parametric path (gates) runs.

    tract_len: the identity tract length the meta channels are built for;
    None = CANONICAL_TRACT_LEN (the female voice). Render the trajectory at
    the same length (`render_sentence(traj, tract_len=...)`): the renderer
    refuses an `event_node_t` sized for another lattice.
    """
    lat_rate = (CANONICAL_LAT_RATE if tract_len is None
                else _lat_rate_of(tract_len))
    if template is not None:
        return _build_from_template(syllables, template, sentence_id,
                                    lat_rate)
    tl = _Timeline(base_f0, sentence_id)
    tl.specs = [dict(s) for s in syllables]
    prev_geom = None            # geometry of the last frame of prev syllable

    for syl in syllables:
        onset = syl.get("onset")
        final = syl["final"]
        tone = int(syl.get("tone", 1))
        coda = syl.get("coda")
        asp = bool(syl.get("aspirated", False))
        a_v_raw = canonical_a44_of(final)
        # C1 adoption (R-10): a compound final's vowel geometry is the
        # declared trajectory. The onset anchor drives incoming coarticulation
        # / closure geometry; the offset anchor drives coda coarticulation.
        _c1_on, _c1_off = (c1_final_endpoints(final)
                           if final in C1_COMPOUND_FINALS else (None, None))
        if _c1_on is not None:
            a_v_raw = _c1_on
        reg0, reg1 = TONE_REGISTERS[tone]
        i_syl0 = tl.n_frames

        if onset is None:
            a_v = a_v_raw
            if prev_geom is not None:
                n_bl = tl.nfr(40.0)
                for i in range(n_bl):
                    u = (i + 1) / n_bl
                    tl.add(prev_geom * (1.0 - u) + a_v * u,
                           Phase.TRANSITION, FRAME_MS, 0.5,
                           tl.base_f0 * reg0, 0.0)
            tl.add_stable_vowel(final, a_v, 200.0, 0.85, tl.base_f0 * reg1, 0.0)

        elif onset in STOP_PLACE:
            place = STOP_PLACE[onset]
            a_v = _with_posture(a_v_raw, place)
            a_c = _with_posture(_constriction(a_v_raw, place, 0.3e-4), place)
            clo0_ms = tl.frames_ms()
            if prev_geom is not None:
                # coarticulation IN: the previous vowel tail blends into the
                # closure (the F2-transition-into-closure channel)
                n_bl = tl.nfr(40.0)
                for i in range(n_bl):
                    u = (i + 1) / n_bl
                    tl.add(prev_geom * (1.0 - u) + a_c * u,
                           Phase.ONSET, FRAME_MS, 0.15,
                           tl.base_f0 * reg0, 0.0)
            else:
                tl.add(a_c, Phase.ONSET, 40.0, 0.15, tl.base_f0 * reg0, 0.0)
            rel_ms = tl.frames_ms()
            tl.stop_segments.append((clo0_ms, rel_ms, asp))
            tl.burst_events.append((rel_ms, place, asp, _node_of(place)))
            # release: geometry moves to the vowel over 40 ms
            n_rel = tl.nfr(40.0)
            for i in range(n_rel):
                u = (i + 1) / n_rel
                tl.add(a_c * (1.0 - u) + a_v * u, Phase.TRANSITION,
                       FRAME_MS, 0.5, tl.base_f0 * reg0, 0.0)
            tl.add_stable_vowel(final, a_v, 180.0, 0.85, tl.base_f0 * reg1, 0.0)

        elif onset in NASAL_PLACE:
            place = NASAL_PLACE[onset]
            a_v = _with_posture(a_v_raw, place)
            a_c = _with_posture(
                _constriction(a_v_raw, place, NASAL_CLOSURE_FLOOR), place)
            if prev_geom is not None:
                n_bl = tl.nfr(40.0)
                for i in range(n_bl):
                    u = (i + 1) / n_bl
                    port = NASAL_PORT_OPEN * min(1.0, u * 2.0)
                    tl.add(prev_geom * (1.0 - u) + a_c * u,
                           Phase.ONSET, FRAME_MS, 0.3,
                           tl.base_f0 * reg0, port)
            else:
                tl.add(a_c, Phase.ONSET, 45.0, 0.3, tl.base_f0 * reg0,
                       NASAL_PORT_OPEN)
            # sustained nasal closure (murmur), velum fully open.
            # (2026-10-30 B3c-2 v1 finding: 120 ms closure read as 含糊 —
            # shortened to the real-mspeech 60-90 ms range.)
            tl.nasal_segments.append((tl.frames_ms(),
                                      tl.frames_ms() + 45.0))
            tl.add(a_c, Phase.ONSET, 45.0, 0.3, tl.base_f0 * reg0,
                   NASAL_PORT_OPEN)
            # gentle release into the vowel (no burst); velum closes FAST —
            # by ~13 ms into the transition (u*3.0) so the vowel onset is
            # NOT nasalized (the registered muffledness hypothesis #1).
            n_rel = tl.nfr(40.0)
            for i in range(n_rel):
                u = (i + 1) / n_rel
                port = NASAL_PORT_OPEN * max(0.0, 1.0 - u * 3.0)
                tl.add(a_c * (1.0 - u) + a_v * u, Phase.TRANSITION,
                       FRAME_MS, 0.6, tl.base_f0 * reg0, port)
            tl.add_stable_vowel(final, a_v, 180.0, 0.85, tl.base_f0 * reg1, 0.0)

        elif onset == "h":
            a_v = a_v_raw
            h0_ms = tl.frames_ms()
            if prev_geom is not None:
                n_bl = tl.nfr(30.0)
                for i in range(n_bl):
                    u = (i + 1) / n_bl
                    tl.add(prev_geom * (1.0 - u) + a_v * 0.9 * u,
                           Phase.TRANSITION, FRAME_MS, 0.4,
                           tl.base_f0 * reg0, 0.0)
            else:
                tl.add(a_v * 0.9, Phase.TRANSITION, 40.0, 0.4,
                       tl.base_f0 * reg0, 0.0)
            h1_ms = tl.frames_ms()
            tl.noise_events.append((h0_ms, h1_ms, "laryngeal",
                                    _node_of("velar")))
            tl.add_stable_vowel(final, a_v, 180.0, 0.85, tl.base_f0 * reg1, 0.0)

        elif onset in ("w", "j"):
            a_v = a_v_raw
            src_final = "u" if onset == "w" else "i"
            a_g = canonical_a44_of(src_final)
            n_g = tl.nfr(50.0)
            for i in range(n_g):
                u = (i + 1) / n_g
                tl.add(a_g * (1.0 - u) + a_v * u, Phase.TRANSITION,
                       FRAME_MS, 0.5, tl.base_f0 * reg0, 0.0)
            tl.add_stable_vowel(final, a_v, 180.0, 0.85, tl.base_f0 * reg1, 0.0)

        else:
            raise ValueError(f"unsupported onset: {onset!r}")

        # ---- coda nasal (voiced, velum open, no burst) ----
        if coda in NASAL_PLACE:
            place = NASAL_PLACE[coda]
            a_v_out = _c1_off if _c1_off is not None else a_v
            a_coda_base = _c1_off if _c1_off is not None else a_v_raw
            a_coda = _with_posture(
                _constriction(a_coda_base, place, NASAL_CLOSURE_FLOOR), place)
            n_bl = tl.nfr(60.0)
            for i in range(n_bl):
                u = (i + 1) / n_bl
                port = NASAL_PORT_OPEN * min(1.0, u * 1.8)
                tl.add(a_v_out * (1.0 - u) + a_coda * u, Phase.TRANSITION,
                       FRAME_MS, 0.6, tl.base_f0 * reg1, port)
            tl.add(a_coda, Phase.ONSET, 70.0, 0.3, tl.base_f0 * reg1,
                   NASAL_PORT_OPEN)
            prev_geom = a_coda
        else:
            prev_geom = np.asarray(tl.frames[-1].geometry, dtype=np.float64)

        tl.tone_spans.append((i_syl0, tl.n_frames, reg0, reg1))

    # ---- tone contours: linear register glide over each syllable span ----
    for (i0, i1, reg0, reg1) in tl.tone_spans:
        n = max(1, i1 - i0)
        for k in range(i0, i1):
            u = (k - i0) / max(1, n - 1)
            tl.f0_frames[k] = tl.base_f0 * (reg0 + u * (reg1 - reg0))

    return _finalize_timeline(tl, envelope_base=None, lat_rate=lat_rate,
                              shape_rate=lat_rate)


def _finalize_timeline(tl, envelope_base=None, extra_meta=None,
                       lat_rate=None, shape_rate=None):
    """Lattice-rate meta channels + trajectory (shared by the parametric
    and template paths).

    envelope_base: per-frame amplitude targets (template mode — measured
    from the native sample). None (parametric/gate path) keeps the
    committed v2 semantics: unit gain, stop closures floored.
    lat_rate: the lattice rate for the meta-channel index math. None =
        LAT_RATE (the 0.175 m research lattice); the female-variant song
        path passes the 0.16 m rate (94600); the canonical sentence path
        passes CANONICAL_LAT_RATE.
    shape_rate: the lattice the burst and noise waveforms are synthesized
        on. None = LAT_RATE, which is what every caller had before the
        female voice adoption (the song path's variant included), so those
        renders stay byte-identical. The canonical sentence path passes
        CANONICAL_LAT_RATE: its waveforms are synthesized on the lattice
        that plays them.
    """
    if lat_rate is None:
        lat_rate = LAT_RATE
    if shape_rate is None:
        shape_rate = LAT_RATE
    # ---- lattice-rate meta channels ----
    duration_ms = tl.frames_ms()
    n_lat = int(round(duration_ms / 1000.0 * lat_rate))

    floor = max(ONSET_SOURCE_GAIN, 1e-6)
    ramp_lat = max(1, int(round(SOURCE_RAMP_MS / 1000.0 * lat_rate)))
    if envelope_base is None:
        # committed v2 semantics (gates run here): unit gain except stop
        # closures (voiced floor + log-linear release ramp, FE-AE-01 law)
        sg = np.ones(n_lat, dtype=np.float64)
        for (clo0_ms, rel_ms, asp) in tl.stop_segments:
            b0 = int(round(clo0_ms / 1000.0 * lat_rate))
            r0 = int(round(rel_ms / 1000.0 * lat_rate))
            # closure-ENTRY down-ramp (2026-10-31 click fix): in sentences
            # the closure begins mid-sound — a hard floor step was an
            # audible tick (measured at 1.520 s in the B3T render). Ramp
            # the envelope down into the floor over the first 20 ms.
            # CONTINUITY (2026-10-31 clicks 专项 fix): the ramp must start
            # from the PRECEDING sample's actual gain, not from the
            # envelope — after a floored coda the preceding value IS the
            # floor, and a 1.0-start ramp re-created a 0.005 -> 1.000
            # single-sample up-step at the boundary (自's affricate, 3921).
            start = sg[b0 - 1] if b0 > 0 else 1.0
            r_in = min(r0 - b0, int(0.020 * lat_rate))
            for k in range(r_in):
                u = (k + 1) / r_in
                s = u * u * (3.0 - 2.0 * u)
                sg[b0 + k] = start + (floor - start) * s
            sg[b0 + r_in:r0] = floor
            a_end = min(sg.size,
                        r0 + (int(0.030 * lat_rate) if asp else 0))
            sg[r0:a_end] = floor
            end = min(sg.size, a_end + ramp_lat)
            n_ramp = max(1, end - a_end)
            sg[a_end:end] = floor * (floor ** (-np.arange(1, n_ramp + 1)
                                               / n_ramp))
    else:
        # template mode: measured RMS envelope on the frame grid, expanded
        # to lattice rate and smoothed (~20 ms hann); syllables rise and
        # fall with the native speaker's delivery; stop closures keep the
        # voiced floor; the sentence tail declinates.
        en = np.asarray(envelope_base, dtype=np.float64)
        idx = np.linspace(0, en.size - 1, n_lat)
        j0 = np.floor(idx).astype(int)
        j1 = np.minimum(j0 + 1, en.size - 1)
        w = idx - j0
        en_lat = en[j0] * (1.0 - w) + en[j1] * w
        ns = max(3, int(0.020 * lat_rate) | 1)
        kern = np.hanning(ns)
        kern = kern / kern.sum()
        en_lat = np.convolve(en_lat, kern, mode="same")
        # bounded dynamics mapping (2026-10-31 diagnosis): the native
        # teaching clip carries a ~20 dB crescendo (soft 你係 -> loud
        # 邊個); faithfully reproducing it makes the soft half inaudible
        # because OUR burst level is peak-normalized (rendering constant)
        # and then dominates the global peak normalizer. Floor the measured
        # envelope at max − 12 dB: the contour shape is the sample's, the
        # extreme swing is a recording-dynamics artifact our fixed-burst
        # chain cannot reproduce.
        en_max_db = 20.0 * np.log10(max(float(en_lat.max()), 1e-12))
        en_floor_db = en_max_db - 12.0
        en_lat = 10.0 ** (np.maximum(
            20.0 * np.log10(en_lat + 1e-12), en_floor_db) / 20.0)
        en_lat = en_lat / max(float(en_lat.max()), 1e-12)
        tail = min(n_lat, int(0.120 * lat_rate))
        en_lat[-tail:] *= np.linspace(1.0, 0.3, tail)
        sg = en_lat
        # nasal murmur cap (2026-10-31 diagnosis): the measured envelope
        # tracks the NATIVE vowel energy, which climbs while OUR murmur
        # block is still closed — uncapped, the murmur plays at vowel level
        # and muffles the onset. Nasal murmur is physically 10-25 dB below
        # the vowel; cap = -9 dB.
        for (m0_ms, m1_ms) in tl.nasal_segments:
            w0 = int(round(m0_ms / 1000.0 * lat_rate))
            w1 = min(sg.size, int(round(m1_ms / 1000.0 * lat_rate)))
            sg[w0:w1] = np.minimum(sg[w0:w1], 0.35)
            # smooth release out of the cap (2026-10-31: the hard window
            # edge stepped 0.35 -> next-span gain at every nasal-coda
            # boundary — an audible tick at each syllable boundary)
            r_n = min(sg.size - w1, max(1, int(0.030 * lat_rate)))
            for k in range(r_n):
                u = (k + 1) / r_n
                s_ = u * u * (3.0 - 2.0 * u)
                sg[w1 + k] = 0.35 + (sg[w1 + k] - 0.35) * s_
        # per-syllable transfer compensation (measured table)
        comp_db = []
        if getattr(tl, "transfer_gains", None):
            ref_db = max(g for _, _, g in tl.transfer_gains)
            for (m0_ms, m1_ms, g_db) in tl.transfer_gains:
                w0 = int(round(m0_ms / 1000.0 * lat_rate))
                w1 = min(sg.size, int(round(m1_ms / 1000.0 * lat_rate)))
                lin = 10.0 ** ((ref_db - g_db) / 20.0)
                sg[w0:w1] *= lin
                comp_db.append(round(ref_db - g_db, 2))
            ns2 = max(3, int(0.020 * lat_rate) | 1)
            k2 = np.hanning(ns2)
            k2 = k2 / k2.sum()
            sg = np.convolve(sg, k2, mode="same")
        # unreleased stop CODAS: the voiced floor holds through the coda
        # closure, then rises smoothly into the next span's gain (no burst,
        # no release — the registry has no release event for syllable-final
        # stops). ORDER (2026-10-31 clicks 专项 fix): this loop must run
        # BEFORE the stop_segments loop below — the closure-entry ramps
        # read sg[b0] as their starting gain, and when the coda floor was
        # written AFTER them, a closure that follows a coda (出 coda t ->
        # 自 affricate) kept the ramp's pre-floor start value (1.0): a
        # 0.005 -> 1.000 SINGLE-SAMPLE up-step at the boundary — full-gain
        # source into a closing tract = the audible pop at 3921 ms. Coda
        # floors first, so every subsequent closure-entry ramp starts from
        # the ACTUAL (floored) local gain.
        for (c0_ms, c1_ms) in getattr(tl, "coda_segments", []):
            b0 = int(round(c0_ms / 1000.0 * lat_rate))
            c1 = min(sg.size, int(round(c1_ms / 1000.0 * lat_rate)))
            # closure-ENTRY down-ramp (same law as the stop closures — the
            # bare coda floor was itself a 1.0 -> floor hard step at 3875)
            r_in = max(1, min(c1 - b0, int(round(0.020 * lat_rate))))
            for k in range(r_in):
                u = (k + 1) / r_in
                s = u * u * (3.0 - 2.0 * u)
                sg[b0 + k] = floor + (sg[b0 + k] - floor) * (1.0 - s)
            sg[b0 + r_in:c1] = floor
            r_out = min(sg.size, c1 + max(1, int(round(SOURCE_RAMP_MS
                                                       / 1000.0 * lat_rate))))
            n_r = max(1, r_out - c1)
            rise = floor * (floor ** (-np.arange(1, n_r + 1) / n_r))
            # the rise must NOT lift samples already floored by a
            # SUBSEQUENT stop/affricate closure (2026-10-31: max(sg, rise)
            # spiked the next closure's floor back to 1.0 — a tick at every
            # stop-coda -> stop-onset boundary, e.g. 不->出)
            cur = sg[c1:r_out]
            sg[c1:r_out] = np.where(cur <= floor * 2.0, floor,
                                    np.maximum(cur, rise))
        for (clo0_ms, rel_ms, asp) in tl.stop_segments:
            b0 = int(round(clo0_ms / 1000.0 * lat_rate))
            r0 = int(round(rel_ms / 1000.0 * lat_rate))
            # closure-ENTRY down-ramp (2026-10-31 click fix): in sentences
            # the closure begins mid-sound — a hard floor step was an
            # audible tick (measured at 1.520 s in the B3T render). Ramp
            # the envelope down into the floor over the first 20 ms.
            # CONTINUITY (2026-10-31 clicks 专项 fix): the ramp must start
            # from the PRECEDING sample's actual gain, not from the
            # envelope — after a floored coda the preceding value IS the
            # floor, and a 1.0-start ramp re-created a 0.005 -> 1.000
            # single-sample up-step at the boundary (自's affricate, 3921).
            start = sg[b0 - 1] if b0 > 0 else 1.0
            r_in = min(r0 - b0, int(0.020 * lat_rate))
            for k in range(r_in):
                u = (k + 1) / r_in
                s = u * u * (3.0 - 2.0 * u)
                sg[b0 + k] = start + (floor - start) * s
            sg[b0 + r_in:r0] = floor
            a_end = min(sg.size,
                        r0 + (int(0.030 * lat_rate) if asp else 0))
            sg[r0:a_end] = floor
            end = min(sg.size, a_end + ramp_lat)
            n_ramp = max(1, end - a_end)
            # log-linear rise floor -> local envelope (2026-10-31 click fix:
            # np.maximum(en_lat, ramp) stepped to the envelope instantly —
            # a -40 dB step at the release, coinciding with the burst)
            # normalized log-linear rise floor -> local envelope. NOTE the
            # shape: (floor**(1-k/n) - floor)/(1 - floor) rises 0 -> 1. The
            # previous expression (1 - floor**(-k/n)) hit -199 at k=n and
            # drove sg to -178 — negative-gain spikes that inverted the
            # signal and crushed the whole sentence under the peak
            # normalizer (the "2 unintelligible sounds" regression).
            karr = np.arange(1, n_ramp + 1) / n_ramp
            ramp_n = (floor ** (1.0 - karr) - floor) / (1.0 - floor)
            sg[a_end:end] = floor + (en_lat[a_end:end] - floor) * ramp_n

    # events: bursts at stop releases (+ h aspiration noise)
    ev = np.zeros(n_lat, dtype=np.float64)
    node_t = np.full(n_lat, -1, dtype=np.int64)
    ev_scale = float(getattr(tl, "event_scale", 1.0))
    for (rel_ms, place, asp, node) in tl.burst_events:
        s0 = int(round(rel_ms / 1000.0 * lat_rate))
        n_b = max(1, int((BURST_ATTACK_MS + BURST_HOLD_MS) / 1000.0 * lat_rate))
        s1 = min(n_lat, s0 + n_b)
        burst = _make_burst(place, asp, n_b, shape_rate)[: s1 - s0]
        ev[s0:s1] = EVENT_GAIN * ev_scale * burst
        node_t[s0:s1] = node
        # burst-tail RELEASE (2026-10-31 clicks 专项 fix): the injection
        # node switches back to -1 at s1 while the junction still holds
        # injected pressure — inside a still-closed constriction (p/t/k)
        # that stored pressure releases in ONE sample (pop at e.g. 不's
        # burst end, 3165 ms). Wind the injection down over the last 2 ms
        # so the node switch sees ~zero injected amplitude.
        n_t = max(1, min(int(round(0.002 * lat_rate)), (s1 - s0) // 4))
        ev[s1 - n_t:s1] *= 0.5 * (1.0 + np.cos(np.pi * np.arange(n_t)
                                               / n_t))
        if asp:
            s2 = min(n_lat, s1 + int(0.030 * lat_rate))
            ev[s1:s2] = EVENT_GAIN * 0.35
            node_t[s1:s2] = node
    for (ms0, ms1, place, node) in tl.noise_events:
        s0 = int(round(ms0 / 1000.0 * lat_rate))
        s1 = min(n_lat, int(round(ms1 / 1000.0 * lat_rate)))
        n_b = max(1, s1 - s0)
        rng = np.random.default_rng(77)
        band = PLACE_BURST_BAND_HZ.get(place, (500.0, 5000.0))
        env_n = np.ones(n_b)
        n_f = max(1, min(int(0.050 * lat_rate), n_b // 2))
        env_n[:n_f] = 0.5 * (1 - np.cos(np.pi * np.arange(n_f) / n_f))
        env_n[-n_f:] = 0.5 * (1 + np.cos(np.pi * np.arange(n_f) / n_f))
        # glottal-like turbulence (2026-10-31: the h noise was band-limited
        # white 500-5000 Hz at 0.8 — read as harsh/strained; real [h] is
        # low-frequency-dominant turbulent flow) — lowpass 2 kHz, softer
        noise = _band_noise(rng.standard_normal(n_b), band[0],
                            min(band[1], 2000.0), shape_rate)
        from scipy.signal import butter as _butter, filtfilt as _filtfilt
        b_, a_ = _butter(2, 2000.0 / (lat_rate / 2), btype="low")
        noise = _filtfilt(b_, a_, noise)
        noise = noise / (np.abs(noise).max() + 1e-12)
        ev[s0:s1] = EVENT_GAIN * 0.5 * env_n * noise
        node_t[s0:s1] = node

    # velum schedule -> nasal profile rows (cavity constant, port scheduled)
    velum = np.asarray(tl.velum_frames, dtype=np.float64)
    nasal_t = None
    if float(np.abs(velum).max()) > 1e-12:
        nasal_t = np.tile(nasal_branch_areas(), (len(velum), 1))
        nasal_t[:, 0] = velum

    meta = {
        "event_source": ev.tolist(),
        "event_node_t": node_t.tolist(),
        "source_gain_t": sg.tolist(),
        "f0_t_hz": np.asarray(tl.f0_frames, dtype=np.float64).tolist(),
        "sentence": [dict(s) for s in getattr(tl, "specs", [])],
        "base_f0": float(np.median([x for x in tl.f0_frames if x > 0])
                         if any(x > 0 for x in tl.f0_frames) else 340.0),
    }
    if extra_meta:
        meta.update(extra_meta)
    if getattr(tl, "transfer_gains", None):
        ref_db = max(g for _, _, g in tl.transfer_gains)
        meta["transfer_compensation_db"] = [
            round(ref_db - g, 2) for _, _, g in tl.transfer_gains]
    if not tl.burst_events and not tl.noise_events:
        meta.pop("event_source")
        meta.pop("event_node_t")
    if float(np.abs(sg - 1.0).max()) < 1e-12:
        meta.pop("source_gain_t")
    if nasal_t is not None:
        meta["nasal_areas_t"] = nasal_t.tolist()

    _base = float(np.median([x for x in tl.f0_frames if x > 0])
                  if any(x > 0 for x in tl.f0_frames) else 340.0)
    ctx = ExecutionContext(f0=_base, duration_ms=duration_ms,
                           energy=0.8)
    traj = PhonemeTrajectory(
        component_id=f"SENT:{tl.cid}",
        duration_ms=duration_ms,
        frames=tl.frames,
        context=ctx,
        kind="transition",
        meta=meta,
    )
    return traj


def _build_from_template(syllables, template, sentence_id,
                         lat_rate=CANONICAL_LAT_RATE):
    """Template-driven assembly (principal ruling 2026-10-30): EVERY prosodic
    quantity is measured from the native clip — per-syllable spans
    (ForcedAligner), F0(t) (pyin), RMS envelope. Our contribution is the
    certified GEOMETRY per syllable (identity) and the articulatory
    sub-splitting of each aligned span into closure/transition/vowel/coda by
    fixed structural proportions (not listening-tuned values)."""
    spans = template["syllables"]
    if len(spans) != len(syllables):
        raise ValueError(f"template has {len(spans)} syllables, "
                         f"{len(syllables)} specs given")
    f0_t = np.asarray(template["f0_t"], dtype=np.float64)
    en_t = np.asarray(template["energy_t"], dtype=np.float64)
    fms = float(template["frame_ms"])
    n_frames = int(template["n_frames"])

    tl = _Timeline(base_f0=340.0, component_id=sentence_id)
    tl.specs = [dict(s) for s in syllables]
    prev_geom = None

    for syl, sp in zip(syllables, spans):
        onset = syl.get("onset")
        final = syl["final"]
        coda = syl.get("coda")
        asp = bool(syl.get("aspirated", False))
        a_v_raw = canonical_a44_of(final)
        _c1_on, _c1_off = (c1_final_endpoints(final)
                           if final in C1_COMPOUND_FINALS else (None, None))
        if _c1_on is not None:
            a_v_raw = _c1_on

        i0 = int(round(float(sp["t0"]) * 1000.0 / fms))
        i1 = int(round(float(sp["t1"]) * 1000.0 / fms))
        i0 = max(0, min(i0, n_frames - 2))
        i1 = max(i0 + 2, min(i1, n_frames))
        n = i1 - i0
        s0_ms = i0 * fms

        # ALIGNMENT: hold frames up to this span's start (lead-in silence
        # and inter-syllable gaps). The prosody arrays are assigned by
        # ABSOLUTE template frame index; without these holds every measured
        # value lands early by the accumulated unaligned length.
        while tl.n_frames < i0:
            g = prev_geom if prev_geom is not None else a_v_raw
            tl.frames.append(PhonemeState(
                component_id=sentence_id, phase=Phase.STABLE, t_ms=tl.t_ms,
                geometry=tuple(float(x) for x in g), f0=0.0, energy=0.2,
                source="voiced"))
            tl.t_ms += fms
            tl.f0_frames.append(0.0)
            tl.energy_frames.append(0.2)
            tl.velum_frames.append(0.0)

        place = _onset_place(onset)
        a_v = _with_posture(a_v_raw, place)
        blocks = []

        # feedforward per-syllable transfer compensation (2026-10-31): the
        # certified chain's per-vowel radiation differs by ~18 dB broadband
        # (measured table). Compensate each syllable by its (final, place,
        # measured median F0) transfer so the rendered loudness contour
        # follows the native envelope instead of the transfer lottery.
        if getattr(tl, "vt_table", None) is None:
            try:
                tl.vt_table = json.load(open(os.path.join(
                    BASE, "vowel_transfer_table.json"),
                    encoding="utf-8"))["table"]
            except FileNotFoundError:
                tl.vt_table = {}
        if final in getattr(tl, "vt_table", {}):
            row = (_vt_row := tl.vt_table[final])
            row = row["postured"].get(place) if place else row["raw"]
            if row:
                f0_span = [f for f in f0_t[i0:i1] if f > 0]
                f0_mid = float(np.median(f0_span)) if f0_span else 0.0
                if f0_mid > 0:
                    f0_key = str(min(row.keys(),
                                     key=lambda k: abs(int(k) - f0_mid)))
                    tl.transfer_gains.append(
                        (s0_ms, s0_ms + n * fms, float(row[f0_key])))

        if onset in STOP_PLACE:
            a_c = _with_posture(_constriction(a_v_raw, place, 0.3e-4), place)
            # articulatory DURATION CEILINGS (2026-10-31 diagnosis): fixed
            # proportions on the slow teaching-tempo template spans stretched
            # closures to 105-168 ms (real articulation 50-90 ms), which
            # swallowed the syllables. The vowel absorbs the remainder.
            n_clo = max(1, min(int(round(n * 0.15)),
                               int(0.090 / (fms / 1000))))
            n_rel = max(1, min(int(round(n * 0.15)),
                               int(0.060 / (fms / 1000))))
            n_vow = n - n_clo - n_rel
            tl.stop_segments.append((s0_ms, s0_ms + n_clo * fms, asp))
            tl.burst_events.append((s0_ms + n_clo * fms, place, asp,
                                    _node_of(place)))
            for k in range(n_clo):
                u = (k + 1) / n_clo
                g = a_c if prev_geom is None else \
                    prev_geom * (1.0 - u) + a_c * u
                blocks.append((g, Phase.ONSET, 0.15, 0.0))
            for k in range(n_rel):
                u = (k + 1) / n_rel
                blocks.append((a_c * (1.0 - u) + a_v * u,
                               Phase.TRANSITION, 0.5, 0.0))
            blocks.extend([(_vowel_frame_geom(final, a_v, (k + 1) / n_vow),
                           Phase.STABLE, 0.85, 0.0)
                          for k in range(n_vow)])
        elif onset in NASAL_PLACE:
            a_c = _with_posture(
                _constriction(a_v_raw, place, NASAL_CLOSURE_FLOOR), place)
            n_clo = max(2, min(int(round(n * 0.30)),
                               int(0.120 / (fms / 1000))))
            n_rel = max(1, min(int(round(n * 0.10)),
                               int(0.040 / (fms / 1000))))
            n_vow = n - n_clo - n_rel
            tl.nasal_segments.append((s0_ms, s0_ms + n_clo * fms))
            for k in range(n_clo):
                u = (k + 1) / n_clo
                g = a_c if prev_geom is None else \
                    prev_geom * (1.0 - u) + a_c * u
                port = NASAL_PORT_OPEN * min(1.0, u * 2.0)
                blocks.append((g, Phase.ONSET, 0.3, port))
            for k in range(n_rel):
                u = (k + 1) / n_rel
                blocks.append((a_c * (1.0 - u) + a_v * u,
                               Phase.TRANSITION, 0.6,
                               NASAL_PORT_OPEN * max(0.0, 1.0 - u * 3.0)))
            blocks.extend([(_vowel_frame_geom(final, a_v, (k + 1) / n_vow),
                           Phase.STABLE, 0.85, 0.0)
                          for k in range(n_vow)])
        elif onset in ("h", "w", "j"):
            n_on = max(1, min(int(round(n * 0.15)),
                              int(0.080 / (fms / 1000))))
            n_vow = n - n_on
            if onset == "h":
                tl.noise_events.append((s0_ms, s0_ms + n_on * fms,
                                        "laryngeal", _node_of("velar")))
            a_g = a_v * 0.9 if onset == "h" else canonical_a44_of(
                "u" if onset == "w" else "i")
            for k in range(n_on):
                u = (k + 1) / n_on
                g = a_g if prev_geom is None else \
                    prev_geom * (1.0 - u) + a_g * u
                blocks.append((g, Phase.TRANSITION, 0.4, 0.0))
            blocks.extend([(_vowel_frame_geom(final, a_v, (k + 1) / n_vow),
                           Phase.STABLE, 0.85, 0.0)
                          for k in range(n_vow)])
        else:
            blocks = [(_vowel_frame_geom(final, a_v, (k + 1) / n),
                   Phase.STABLE, 0.85, 0.0) for k in range(n)]

        # ---- coda nasal occupies the tail of the span ----
        if coda in NASAL_PLACE:
            cplace = NASAL_PLACE[coda]
            a_v_out = _c1_off if _c1_off is not None else a_v
            a_coda_base = _c1_off if _c1_off is not None else a_v_raw
            a_coda = _with_posture(
                _constriction(a_coda_base, cplace, NASAL_CLOSURE_FLOOR), cplace)
            n_cod = max(2, min(int(round(n * 0.35)),
                               int(0.180 / (fms / 1000))))
            n_vow_free = len(blocks) - n_cod
            if n_vow_free < 2:
                raise ValueError(f"span too short for coda: {n} frames")
            blocks = blocks[:n_vow_free]
            n_bl = max(1, int(n_cod * 0.4))
            for k in range(n_bl):
                u = (k + 1) / n_bl
                blocks.append((a_v_out * (1.0 - u) + a_coda * u,
                               Phase.TRANSITION, 0.6,
                               NASAL_PORT_OPEN * min(1.0, u * 1.8)))
            blocks.extend([(a_coda, Phase.ONSET, 0.3, NASAL_PORT_OPEN)]
                          * (n_cod - n_bl))
            tl.nasal_segments.append((s0_ms + (len(blocks) - n_cod + n_bl)
                                      * fms, s0_ms + len(blocks) * fms))
            prev_geom = a_coda
        else:
            prev_geom = blocks[-1][0]

        for (g, phase, energy, port) in blocks:
            tl.frames.append(PhonemeState(
                component_id=sentence_id, phase=phase, t_ms=tl.t_ms,
                geometry=tuple(float(x) for x in g),
                f0=0.0, energy=float(energy), source="voiced"))
            tl.t_ms += fms
            tl.f0_frames.append(0.0)
            tl.energy_frames.append(float(energy))
            tl.velum_frames.append(float(port))
        tl.tone_spans.append((i0, i0 + len(blocks), 0.0, 0.0))

    # hold frames if the spans end before the clip
    while tl.n_frames < n_frames:
        g = np.asarray(tl.frames[-1].geometry, dtype=np.float64)
        tl.frames.append(PhonemeState(
            component_id=sentence_id, phase=Phase.STABLE, t_ms=tl.t_ms,
            geometry=tuple(float(x) for x in g), f0=0.0, energy=0.2,
            source="voiced"))
        tl.t_ms += fms
        tl.f0_frames.append(0.0)
        tl.energy_frames.append(0.2)
        tl.velum_frames.append(0.0)

    # measured prosody overrides everything
    tl.f0_frames = [float(f0_t[k]) if k < f0_t.size else 0.0
                    for k in range(tl.n_frames)]

    tl.energy_frames = [float(en_t[k]) if k < en_t.size else 0.2
                        for k in range(tl.n_frames)]


    return _finalize_timeline(
        tl, envelope_base=tl.energy_frames,
        extra_meta={"template": {"file": template.get("file"),
                                 "text": template.get("text"),
                                 "jyutping": template.get("jyutping"),
                                 "f0_median": template.get("f0_median"),
                                 "source": template.get("source")}},
        lat_rate=lat_rate, shape_rate=lat_rate)


def _render_at(traj, f0_regime, tract_len):
    """Render through `render_traj` at the canonical voice length (or the
    length the caller built the trajectory for)."""
    return rar.render_traj(
        traj, f0_regime=f0_regime,
        params_update={"tract_len": CANONICAL_TRACT_LEN if tract_len is None
                       else float(tract_len)})


def render_sentence_calibrated(syllables, template, sentence_id,
                               f0_regime="sentence", max_iters=4,
                               tol_db=1.5, tract_len=None):
    """Closed-loop loudness-contour equalization against the template
    (2026-10-31 diagnosis): the KL waveguide's per-vowel transfer differs
    by up to ~20 dB (steady-state: /i/@263 Hz vs /ei/@220 Hz), so the
    rendered per-syllable loudness does NOT follow the measured envelope.
    The template's OWN loudness contour (measured RMS envelope of the
    native clip) is the target.

    ITERATIVE (the renderer's global peak normalizer couples all spans —
    a per-span gain change moves the normalizer's reference — so one pass
    cannot converge): each pass renders, measures the per-syllable
    vowel-window RMS, and MULTIPLICATIVELY updates the per-span gains by
    the measured residual. The normalizer's global scalar is absorbed
    per iteration. Converged when max residual < tol_db or max_iters.
    Deterministic; the target is the sample's own contour — no imagined
    values.
    """
    traj = build_sentence(syllables, template=template,
                          sentence_id=sentence_id, tract_len=tract_len)
    spans = template["syllables"]
    sr = 44100.0
    lat = (CANONICAL_LAT_RATE if tract_len is None
           else _lat_rate_of(tract_len))
    n_sp = len(spans)

    def rms_seg(sig, a, b):
        i0 = max(0, int(a * sr))
        i1 = min(sig.size, int(b * sr))
        seg = sig[i0:i1]
        return (float(np.sqrt(np.mean(seg ** 2))) if seg.size >= 16
                else 0.0)

    # target contour: native clip's measured envelope at each span middle
    target = []
    for sp in spans:
        a, b = float(sp["t0"]), float(sp["t1"])
        k0 = int((a + 0.2 * (b - a)) / 0.005)
        k1 = int((a + 0.8 * (b - a)) / 0.005)
        target.append(max(float(np.mean(
            np.asarray(template["energy_t"])[k0:max(k1, k0 + 1)])), 1e-3))
    target = np.array(target)

    span_bounds = [(max(0.0, float(sp["t0"])), float(sp["t1"]))
                   for sp in spans]
    gains = np.ones(n_sp)
    history = []
    y = None
    for it in range(max_iters):
        y, buf, st = _render_at(traj, f0_regime, tract_len)
        y = np.asarray(y, dtype=np.float64)
        render_rms = np.array([
            max(rms_seg(y, a + 0.2 * (b - a), a + 0.8 * (b - a)), 1e-9)
            for (a, b) in span_bounds])
        residual_db = 20 * np.log10(target / render_rms)
        history.append({
            "iter": it,
            "render_rms_dbfs": [round(20 * np.log10(r), 2)
                                for r in render_rms],
            "residual_db": [round(float(x), 2) for x in residual_db],
        })
        if float(np.max(np.abs(residual_db - residual_db.mean()))) <= tol_db:
            break
        # multiplicative update in the linear domain, centred so the
        # normalizer's global scalar is absorbed
        update = 10 ** ((residual_db - residual_db.mean()) / 20.0)
        gains = gains * update
        sg = np.asarray(traj.meta["source_gain_t"], dtype=np.float64).copy()
        base = np.asarray(traj.meta["source_gain_t"], dtype=np.float64)
        # recompute from the PRISTINE base each time: sg_base per span ×
        # cumulative gains (avoids drift through repeated convolution)
        sg_new = base.copy()
        for (a, b), g in zip(span_bounds, gains):
            w0 = max(0, int(a * lat))
            w1 = min(sg_new.size, int(b * lat))
            sg_new[w0:w1] *= g
        ns = max(3, int(0.030 * lat) | 1)
        kern = np.hanning(ns)
        kern = kern / kern.sum()
        traj.meta["source_gain_t"] = np.convolve(
            sg_new, kern, mode="same").tolist()

    traj.meta["loudness_equalization"] = {
        "per_syllable_gains": [round(float(g), 4) for g in gains],
        "target_contour": [round(float(t), 4) for t in target],
        "iterations": history,
        "method": "iterative closed-loop to the native clip's own RMS "
                  "contour (multiplicative residual updates)",
    }
    return y, buf, st, gains


def render_sentence_template_final(syllables, template, sentence_id,
                                   f0_regime="sentence", tract_len=None):
    """Feedforward + ONE measured correction pass (2026-10-31): the steady
    transfer table predicts the in-sentence per-vowel transfer to ~±7 dB
    (coarticulation/coda context the table cannot see). After the
    feedforward render, measure the per-syllable vowel-window residual
    against the native contour and apply ONE multiplicative correction per
    span (the sg array is healthy/positive, and the renderer's peak
    normalizer is absorbed by renormalizing the correction set to max 1
    BEFORE applying... the residual global scale is re-fit after render).
    Deterministic; target = the native clip's own contour."""
    traj = build_sentence(syllables, template=template,
                          sentence_id=sentence_id, tract_len=tract_len)
    y1, _b, _s = _render_at(traj, f0_regime, tract_len)
    y1 = np.asarray(y1, dtype=np.float64)
    spans = template["syllables"]
    sr = 44100.0
    lat = (CANONICAL_LAT_RATE if tract_len is None
           else _lat_rate_of(tract_len))

    def rms_seg(sig, a, b):
        i0 = max(0, int(a * sr)); i1 = min(sig.size, int(b * sr))
        seg = sig[i0:i1]
        return (float(np.sqrt(np.mean(seg ** 2))) if seg.size >= 16 else 0.0)

    target, render1 = [], []
    for sp in spans:
        a, b = float(sp["t0"]), float(sp["t1"])
        m0, m1 = a + 0.25 * (b - a), a + 0.75 * (b - a)
        render1.append(max(rms_seg(y1, m0, m1), 1e-9))
        k0 = int(m0 / 0.005); k1 = int(m1 / 0.005)
        target.append(max(float(np.mean(np.asarray(
            template["energy_t"])[k0:max(k1, k0 + 1)])), 1e-3))
    corr = np.array([t / r for t, r in zip(target, render1)])
    corr = corr / max(float(corr.max()), 1e-12)      # loudest span = 1.0
    sg = np.asarray(traj.meta["source_gain_t"], dtype=np.float64).copy()
    for sp, g in zip(spans, corr):
        a = int(float(sp["t0"]) / 0.005) * 5 / 1000.0
        b = int(float(sp["t1"]) / 0.005) * 5 / 1000.0
        sg[max(0, int(a * lat)):min(sg.size, int(b * lat))] *= g
    ns = max(3, int(0.030 * lat) | 1)
    kern = np.hanning(ns); kern = kern / kern.sum()
    traj.meta["source_gain_t"] = np.convolve(sg, kern, mode="same").tolist()
    traj.meta["contour_correction"] = {
        "per_syllable_gain": [round(float(g), 4) for g in corr],
        "render1_rms_dbfs": [round(20 * np.log10(r), 2) for r in render1],
    }
    y2, buf, st = _render_at(traj, f0_regime, tract_len)
    # global least-squares refit of the absolute scale to the template
    y2 = np.asarray(y2, dtype=np.float64)
    r2 = np.array([max(rms_seg(y2, a + 0.25 * (b - a), a + 0.75 * (b - a)),
                       1e-9) for a, b in
                   ((float(sp["t0"]), float(sp["t1"])) for sp in spans)])
    g_star = float(np.dot(np.array(target), r2) / max(float(np.dot(r2, r2)),
                                                      1e-18))
    y2 = y2 * g_star
    buf.data[...] = (buf.data * g_star).astype(buf.data.dtype)
    return y2, buf, st, corr


def render_sentence(traj, f0_regime="sentence", tract_len=None):
    """Render one sentence trajectory through the KL renderer, at the
    canonical voice length unless the caller built it for another."""
    return _render_at(traj, f0_regime, tract_len)


def smoke() -> int:
    """Render 我听到妈妈 (ŋ onset, ŋ coda, m onsets, tones 4/1/3/4/1)."""
    syls = [
        {"onset": "ŋ", "final": "o", "tone": 4},
        {"onset": "t", "aspirated": True, "final": "e", "tone": 1,
         "coda": "ŋ"},
        {"onset": "t", "aspirated": False, "final": "ou", "tone": 3},
        {"onset": "m", "final": "a", "tone": 4},
        {"onset": "m", "final": "a", "tone": 1},
    ]
    traj = build_sentence(syls, base_f0=340.0, sentence_id="SMOKE")
    print(f"frames {len(traj.frames)}  duration {traj.duration_ms:.0f} ms  "
          f"meta keys {sorted(traj.meta.keys())}")
    y, buf, state = render_sentence(traj)
    print(f"render {y.size} samples @ 44100 ({y.size / 44100:.2f} s)  "
          f"finite {bool(np.isfinite(y).all())}  "
          f"peak {float(np.abs(y).max()):.3f}")
    return 0 if (y.size > 10000 and np.isfinite(y).all()) else 1


if __name__ == "__main__":
    raise SystemExit(smoke())
