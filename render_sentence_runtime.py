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
LAT_RATE = 44 * 344.0 / 0.175          # 86.5 kHz lattice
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


def _make_burst(place, aspirated, n_b):
    """Place-shaped, band-limited burst with dB-linear attack (same shaping
    law as build_cv_trajectory: deterministic seed per place, current
    registered bands). Returns (n_b,) float64 normalized to peak 1."""
    n_b = max(1, int(n_b))
    seed = PLACE_BAND_SEED.get(place, 11)
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n_b)
    band_key = place + ("_asp" if aspirated else "")
    band = PLACE_BURST_BAND_HZ.get(
        band_key, PLACE_BURST_BAND_HZ.get(place, (400.0, 3000.0)))
    return _shape_burst(noise, band, n_b, aspirated)


def _burst_attack(n_b):
    n_a = max(1, min(int(round(BURST_ATTACK_MS / 1000.0 * LAT_RATE)), n_b))
    att = np.ones(n_b, dtype=np.float64)
    u = np.arange(n_a, dtype=np.float64) / max(n_a - 1, 1)
    att[:n_a] = 10.0 ** (BURST_START_DB * (1.0 - u) / 20.0)
    return att


def _shape_burst(noise, band, n_b, aspirated):
    nfft = 1 << int(np.ceil(np.log2(max(n_b, 16) * 4)))
    F = np.fft.rfft(noise, nfft)
    f = np.fft.rfftfreq(nfft, d=1.0 / LAT_RATE)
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
    burst = _burst_attack(n_b) * shaped
    bpk = float(np.max(np.abs(burst)))
    return burst / bpk if bpk > 1e-12 else burst


def _band_noise(noise, lo, hi):
    nfft = 1 << int(np.ceil(np.log2(max(noise.size, 16) * 4)))
    F = np.fft.rfft(noise, nfft)
    f = np.fft.rfftfreq(nfft, d=1.0 / LAT_RATE)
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

    @property
    def n_frames(self):
        return len(self.frames)

    def frames_ms(self):
        return self.t_ms


def build_sentence(syllables, base_f0=340.0, sentence_id="S",
                   template=None):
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
    """
    if template is not None:
        return _build_from_template(syllables, template, sentence_id)
    tl = _Timeline(base_f0, sentence_id)
    tl.specs = [dict(s) for s in syllables]
    prev_geom = None            # geometry of the last frame of prev syllable

    for syl in syllables:
        onset = syl.get("onset")
        final = syl["final"]
        tone = int(syl.get("tone", 1))
        coda = syl.get("coda")
        asp = bool(syl.get("aspirated", False))
        a_v_raw = a44_of(final)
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
            tl.add(a_v, Phase.STABLE, 200.0, 0.85, tl.base_f0 * reg1, 0.0)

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
            tl.add(a_v, Phase.STABLE, 180.0, 0.85, tl.base_f0 * reg1, 0.0)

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
            tl.add(a_v, Phase.STABLE, 180.0, 0.85, tl.base_f0 * reg1, 0.0)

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
            tl.add(a_v, Phase.STABLE, 180.0, 0.85, tl.base_f0 * reg1, 0.0)

        elif onset in ("w", "j"):
            a_v = a_v_raw
            src_final = "u" if onset == "w" else "i"
            a_g = a44_of(src_final)
            n_g = tl.nfr(50.0)
            for i in range(n_g):
                u = (i + 1) / n_g
                tl.add(a_g * (1.0 - u) + a_v * u, Phase.TRANSITION,
                       FRAME_MS, 0.5, tl.base_f0 * reg0, 0.0)
            tl.add(a_v, Phase.STABLE, 180.0, 0.85, tl.base_f0 * reg1, 0.0)

        else:
            raise ValueError(f"unsupported onset: {onset!r}")

        # ---- coda nasal (voiced, velum open, no burst) ----
        if coda in NASAL_PLACE:
            place = NASAL_PLACE[coda]
            a_coda = _with_posture(
                _constriction(a_v_raw, place, NASAL_CLOSURE_FLOOR), place)
            n_bl = tl.nfr(60.0)
            for i in range(n_bl):
                u = (i + 1) / n_bl
                port = NASAL_PORT_OPEN * min(1.0, u * 1.8)
                tl.add(a_v * (1.0 - u) + a_coda * u, Phase.TRANSITION,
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

    return _finalize_timeline(tl, envelope_base=None)


def _finalize_timeline(tl, envelope_base=None, extra_meta=None):
    """Lattice-rate meta channels + trajectory (shared by the parametric
    and template paths).

    envelope_base: per-frame amplitude targets (template mode — measured
    from the native sample). None (parametric/gate path) keeps the
    committed v2 semantics: unit gain, stop closures floored.
    """
    # ---- lattice-rate meta channels ----
    duration_ms = tl.frames_ms()
    n_lat = int(round(duration_ms / 1000.0 * LAT_RATE))

    floor = max(ONSET_SOURCE_GAIN, 1e-6)
    ramp_lat = max(1, int(round(SOURCE_RAMP_MS / 1000.0 * LAT_RATE)))
    if envelope_base is None:
        # committed v2 semantics (gates run here): unit gain except stop
        # closures (voiced floor + log-linear release ramp, FE-AE-01 law)
        sg = np.ones(n_lat, dtype=np.float64)
        for (clo0_ms, rel_ms, asp) in tl.stop_segments:
            b0 = int(round(clo0_ms / 1000.0 * LAT_RATE))
            r0 = int(round(rel_ms / 1000.0 * LAT_RATE))
            sg[b0:r0] = floor
            a_end = min(sg.size,
                        r0 + (int(0.030 * LAT_RATE) if asp else 0))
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
        ns = max(3, int(0.020 * LAT_RATE) | 1)
        kern = np.hanning(ns)
        kern = kern / kern.sum()
        en_lat = np.convolve(en_lat, kern, mode="same")
        en_lat = en_lat / max(float(en_lat.max()), 1e-12)
        tail = min(n_lat, int(0.120 * LAT_RATE))
        en_lat[-tail:] *= np.linspace(1.0, 0.3, tail)
        sg = en_lat
        for (clo0_ms, rel_ms, asp) in tl.stop_segments:
            b0 = int(round(clo0_ms / 1000.0 * LAT_RATE))
            r0 = int(round(rel_ms / 1000.0 * LAT_RATE))
            sg[b0:r0] = floor
            a_end = min(sg.size,
                        r0 + (int(0.030 * LAT_RATE) if asp else 0))
            sg[r0:a_end] = floor
            end = min(sg.size, a_end + ramp_lat)
            n_ramp = max(1, end - a_end)
            ramp = floor * (floor ** (-np.arange(1, n_ramp + 1) / n_ramp))
            sg[a_end:end] = np.maximum(en_lat[a_end:end], ramp)

    # events: bursts at stop releases (+ h aspiration noise)
    ev = np.zeros(n_lat, dtype=np.float64)
    node_t = np.full(n_lat, -1, dtype=np.int64)
    for (rel_ms, place, asp, node) in tl.burst_events:
        s0 = int(round(rel_ms / 1000.0 * LAT_RATE))
        n_b = max(1, int((BURST_ATTACK_MS + BURST_HOLD_MS) / 1000.0 * LAT_RATE))
        s1 = min(n_lat, s0 + n_b)
        burst = _make_burst(place, asp, n_b)[: s1 - s0]
        ev[s0:s1] = EVENT_GAIN * burst
        node_t[s0:s1] = node
        if asp:
            s2 = min(n_lat, s1 + int(0.030 * LAT_RATE))
            ev[s1:s2] = EVENT_GAIN * 0.35
            node_t[s1:s2] = node
    for (ms0, ms1, place, node) in tl.noise_events:
        s0 = int(round(ms0 / 1000.0 * LAT_RATE))
        s1 = min(n_lat, int(round(ms1 / 1000.0 * LAT_RATE)))
        n_b = max(1, s1 - s0)
        rng = np.random.default_rng(77)
        band = PLACE_BURST_BAND_HZ.get(place, (500.0, 5000.0))
        ev[s0:s1] = EVENT_GAIN * 0.8 * _band_noise(
            rng.standard_normal(n_b), band[0], band[1])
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


def _build_from_template(syllables, template, sentence_id):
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
        a_v_raw = a44_of(final)

        i0 = int(round(float(sp["t0"]) * 1000.0 / fms))
        i1 = int(round(float(sp["t1"]) * 1000.0 / fms))
        i0 = max(0, min(i0, n_frames - 2))
        i1 = max(i0 + 2, min(i1, n_frames))
        n = i1 - i0
        s0_ms = i0 * fms

        place = _onset_place(onset)
        a_v = _with_posture(a_v_raw, place)
        blocks = []

        if onset in STOP_PLACE:
            a_c = _with_posture(_constriction(a_v_raw, place, 0.3e-4), place)
            n_clo = max(1, int(round(n * 0.15)))
            n_rel = max(1, int(round(n * 0.15)))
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
            blocks.extend([(a_v, Phase.STABLE, 0.85, 0.0)] * n_vow)
        elif onset in NASAL_PLACE:
            a_c = _with_posture(
                _constriction(a_v_raw, place, NASAL_CLOSURE_FLOOR), place)
            n_clo = max(2, int(round(n * 0.30)))
            n_rel = max(1, int(round(n * 0.10)))
            n_vow = n - n_clo - n_rel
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
            blocks.extend([(a_v, Phase.STABLE, 0.85, 0.0)] * n_vow)
        elif onset in ("h", "w", "j"):
            n_on = max(1, int(round(n * 0.15)))
            n_vow = n - n_on
            if onset == "h":
                tl.noise_events.append((s0_ms, s0_ms + n_on * fms,
                                        "laryngeal", _node_of("velar")))
            a_g = a_v * 0.9 if onset == "h" else a44_of(
                "u" if onset == "w" else "i")
            for k in range(n_on):
                u = (k + 1) / n_on
                g = a_g if prev_geom is None else \
                    prev_geom * (1.0 - u) + a_g * u
                blocks.append((g, Phase.TRANSITION, 0.4, 0.0))
            blocks.extend([(a_v, Phase.STABLE, 0.85, 0.0)] * n_vow)
        else:
            blocks = [(a_v, Phase.STABLE, 0.85, 0.0)] * n

        # ---- coda nasal occupies the tail of the span ----
        if coda in NASAL_PLACE:
            cplace = NASAL_PLACE[coda]
            a_coda = _with_posture(
                _constriction(a_v_raw, cplace, NASAL_CLOSURE_FLOOR), cplace)
            n_cod = max(2, int(round(n * 0.35)))
            n_vow_free = len(blocks) - n_cod
            if n_vow_free < 2:
                raise ValueError(f"span too short for coda: {n} frames")
            blocks = blocks[:n_vow_free]
            n_bl = max(1, int(n_cod * 0.4))
            for k in range(n_bl):
                u = (k + 1) / n_bl
                blocks.append((a_v * (1.0 - u) + a_coda * u,
                               Phase.TRANSITION, 0.6,
                               NASAL_PORT_OPEN * min(1.0, u * 1.8)))
            blocks.extend([(a_coda, Phase.ONSET, 0.3, NASAL_PORT_OPEN)]
                          * (n_cod - n_bl))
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
                                 "source": template.get("source")}})


def render_sentence(traj, f0_regime="sentence"):
    """Render one sentence trajectory through the KL renderer."""
    return rar.render_traj(traj, f0_regime=f0_regime)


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
