# -*- coding: utf-8 -*-
"""render_audition_runtime: audition set on the executable-object path.

Strict Runtime object model:

  PhonemePrimitive / PhonemeComponent
      → ArticulatoryState → AreaFunction (a44 / frame series)
      → AcousticState (identity, F0-free)
      → PhonemeTrajectory
      → KLRenderer (time-varying WG)
      → continuous AudioBuffer

Finals:  ExecutablePhoneme.execute → Trajectory → KLRenderer
Initials: hand-built PhonemeTrajectory (closure → release → vowel frames)
          + event_source meta → same KLRenderer (no wav concat)

Writes audition_runtime/ + manifest.json

Run:  python -X utf8 render_audition_runtime.py
"""
from __future__ import annotations

import json
import os
import sys
import wave
from datetime import datetime, timezone

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from acoustic_state import acoustic_state_from_geometry
from dss_runtime import RuntimeContext, RuntimeState, AudioBuffer
from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import (
    ExecutionContext, ExecutablePhoneme, Phase, PhonemeState, PhonemeTrajectory,
)
from phoneme_primitive import load_inventory, p1_0_gates
from kl_renderer import KLRenderer, DEFAULT_PARAMS
from tract.source_interface import GLOTTAL_FLOW_GAIN

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
REG_PATH = os.path.join(BASE, "dA9_registry.json")
OUT_DIR = os.path.join(BASE, "audition_runtime")
MANIFEST = os.path.join(OUT_DIR, "manifest.json")
TARGET_SR = 44100
EVENT_GAIN = 3e-4
# FE-AE-01 (DR docs/design/
# DSS_Renderer_Freeze_Exception_Amplitude_Envelope_DR_2026-10-06.md):
# closure-source attenuation in build_cv_trajectory.  During closed ONSET
# frames the glottal source is suppressed to near zero per the closed
# state and ramps back continuously (log-linear, constant dB/s) across
# the closure->release boundary -- no source discontinuity click, no new
# artificial transient.  This is trajectory-level source attenuation
# (meta["source_gain_t"]); PhonemeState.energy stays contract metadata
# with unchanged semantics (proven acoustically inert: renders with
# energy 0.15 vs 0.005 were byte-identical).  EVENT_GAIN is NOT touched.
ONSET_SOURCE_GAIN = 0.005
SOURCE_RAMP_MS = 48.0
# CR-2026-10-26-003 §1 (ruling A7 phase 1): the release burst gets its OWN
# multi-frame attack so it can deliver the registered EVENT_GAIN peak while
# respecting the source-ramp continuity bound. Raised-cosine attack, C1 at
# both ends; the listening acceptance (phase 3) tests whether the attack is
# perceptually equivalent to a natural release transient.
# Impulse-length burst (A8b finding 2026-10-26: a 45 ms dB-linear rise smears
# the release into a noise swell -- the spectral place cue is measurable but
# not perceptible as a stop release). 5 ms / -6 dB start = exactly the 6 dB
# per 5 ms slope bound of CR-2026-10-26-003 §2, i.e. the legal minimum.
BURST_ATTACK_MS = 5.0
BURST_HOLD_MS = 5.0
# start level of the dB-linear attack: 30 dB below the peak. The attack slope
# is then start_db / attack_ms per ms => 30/45 = 0.67 dB/ms = 3.33 dB per
# 5 ms frame, inside the ruling's 6 dB / 5 ms impulse-slope bound
# (CR-2026-10-26-003 §2).
BURST_START_DB = -6.0
# Place-dependent burst spectra (A8 finding: a smooth pulse injected at a
# different node radiates an IDENTICAL spectrum, so node position alone is not
# a place cue). These bands mirror the registry's acoustic_gate
# burst/frication centroid ranges; the burst is band-shaped noise so the
# radiated burst actually realises the registered place cue.
# Recalibrated per PolyU l2_anchors (2026-10-27): the waveguide |H| boosts
# HF content, so the source band is set BELOW the target centroid to
# compensate. Target centroids (PolyU M-F range):
#   labial ~1290-1948, alveolar ~1255-1771 (d) / 1743-3845 (t),
#   velar ~2245-2483
PLACE_BURST_BAND_HZ = {
    "labial": (400.0, 2500.0),
    "labial_asp": (400.0, 2500.0),
    # Alveolar: aspiration split RESTORED per DR
    # docs/design/DSS_Plosive_Deployment_Retune_DR_2026-10-31.md — the A/B
    # winning frozen per-token values, re-measured at posture 0.35 in the
    # registered polyu instrument: d=(80,650) -> 1505 Hz in [1255,1771],
    # t=(800,2500) -> 3119 Hz in [1743,3845] (sweep_alveolar_band_out.json).
    # VOT remains the primary aspiration carrier (23.9/63.8 ms unchanged).
    "alveolar": (80.0, 650.0),
    "alveolar_asp": (800.0, 2500.0),
    "velar": (600.0, 1800.0),
    "velar_asp": (1200.0, 2400.0),
    "palatal": (2000.0, 4000.0),
    "laryngeal": (500.0, 5000.0),
}
PLACE_BAND_SEED = {"labial": 11, "alveolar": 22, "velar": 33}
LF = {"tension": 0.5, "airflow": 0.4, "omega": 0.5, "larynx_r": 0.5, "attack": 0.3}
V0 = ["a", "i", "u", "e", "o"]
F0S = (120.0, 385.0)


def write_wav(path, y, sr):
    y = np.asarray(y, dtype=np.float64)
    peak = np.abs(y).max() if y.size else 0.0
    if peak > 1e-9:
        y = y / peak * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def render_traj(traj, f0_regime="120", params_update=None):
    rctx = RuntimeContext(sample_rate=TARGET_SR, renderer_id="kl44",
                          f0_regime=str(f0_regime))
    rstate = RuntimeState()
    _params = dict(DEFAULT_PARAMS)
    if params_update:
        _params.update(params_update)
    r = KLRenderer(params=_params, lf_controls=dict(LF))
    r.prepare(rctx, rstate)
    buf = r.render(traj, rctx, rstate)
    r.finalize()
    y = np.asarray(buf.data, dtype=np.float64)
    # release fade — hard stop makes the waveguide ring as a trailing beep
    n_fade = max(1, int(0.035 * TARGET_SR))
    if y.size > n_fade:
        y = y.copy()
        y[-n_fade:] *= np.linspace(1.0, 0.0, n_fade)
    return y, buf, rstate


def build_cv_trajectory(ini_spec, a44_vowel, f0=120.0, burst_gain_db=0.0,
                        clo_ms=55.0, rel_ms=40.0, vot_ms=20.0, vow_ms=260.0,
                        a44_vowel_end=None, place_posture=None):
    """PhonemeTrajectory for C+V (closure → release → vowel).

    AreaFunction frames: constriction at place_band, then vowel a44.
    With a44_vowel_end (FE-W1R-01, DR docs/design/
    DSS_Renderer_Freeze_Exception_Registry_Adoption_Glides_DR_2026-10-24.md):
    the post-closure frames carry a diphthong GLIDE from a44_vowel to
    a44_vowel_end — smoothstep s(u)=3u^2-2u^3 over the post-closure frame
    span (zero end-velocities, C1-continuous at the closure->release
    boundary).  a44_vowel_end=None (default) keeps the path byte-identical
    to the pre-FE-W1R-01 behavior (verified: prefix render hashes).

    event_source in meta drives the burst through KLRenderer.
    """
    place = ini_spec.get("place", "labial")
    cls = ini_spec.get("class", "stop")
    aspirated = bool(ini_spec.get("aspirated", False))
    band = ini_spec.get("place_band") or {
        "labial": [39, 43], "alveolar": [31, 36], "velar": [16, 22],
    }.get(place, [33, 38])
    lo, hi = int(band[0]), int(band[1])
    PLACE_POSTURE = {
        "labial":   {"bands": [(36, 44)], "mult": 0.35},
        "alveolar": {"bands": [(24, 36)], "mult": 0.35},
        "velar":    {"bands": [(10, 24)], "mult": 0.35},
    }
    posture = PLACE_POSTURE.get(place) if (
        place_posture and ini_spec.get("class") in ("stop", "fricative",
                                                   "affricate", "nasal")) else None

    def with_posture(geom: np.ndarray) -> np.ndarray:
        if posture is None:
            return geom
        g = geom.copy()
        for (b0, b1), m_ in ((b, posture["mult"]) for b in posture["bands"]):
            g[b0:b1] = g[b0:b1] * m_
        return g


    a_v = np.clip(np.asarray(a44_vowel, dtype=np.float64), 0.3e-4, None)
    a_end = (None if a44_vowel_end is None else
             np.clip(np.asarray(a44_vowel_end, dtype=np.float64),
                     0.3e-4, None))
    if a_end is not None and a_end.shape != a_v.shape:
        raise ValueError("a44_vowel_end shape mismatch")
    a_c = a_v.copy()
    a_c[lo:hi + 1] = 0.3e-4 if cls == "stop" else 0.5e-4
    a_v = with_posture(a_v)
    a_c = with_posture(a_c)
    if a_end is not None:
        a_end = with_posture(a_end)

    frame_ms = 5.0
    def nfr(ms):
        return max(1, int(round(ms / frame_ms)))

    n_post = nfr(rel_ms) + nfr(vot_ms + vow_ms)   # post-closure frame count

    # PLACE POSTURE (ruling CR/DR-2-REVIEW-003+; minimal M4 subset): a fixed
    # tongue-body/lip geometry per place, applied to EVERY frame of the
    # trajectory (closure and vowel alike), so the place-dependent vocal-tract
    # shape persists after the release instead of collapsing within one frame.
    # Registered values (cm^2 targets per zone, applied as area multipliers on
    # the base profile; identity fields are NOT touched — this is a rendering-
    # path posture, switchable, default off):
    #   labial   -> lip/prolabial zone narrowed + slight rounding of [36,39)
    #   alveolar -> front-palatal/alveolar zone [24,36) narrowed (tongue front)
    #   velar    -> velar zone [10,24) narrowed (tongue dorsum)
    # No floor is applied to the posture itself (the closure floor governs the
    # band separately); the posture is a MULTIPLICATIVE shaping of the rest of
    # the tract, which is what creates a sustained F2 locus.
    def vowel_geom(i):
        # i in [0, n_post): smoothstep blend a_v -> a_end (FE-W1R-01)
        if a_end is None:
            return a_v
        u = i / max(1, n_post - 1)
        s = u * u * (3.0 - 2.0 * u)
        return a_v + s * (a_end - a_v)

    frames = []
    t = 0.0
    def add(geom, phase, ms, energy=0.2):
        nonlocal t
        for _ in range(nfr(ms)):
            frames.append(PhonemeState(
                component_id=f"{ini_spec.get('id','C')}+V",
                phase=phase, t_ms=t,
                geometry=tuple(float(x) for x in geom),
                f0=float(f0), energy=float(energy),
                source="voiced" if phase != Phase.ONSET else "mixed",
            ))
            t += frame_ms

    add(a_c, Phase.ONSET, clo_ms, 0.15)
    for i in range(nfr(rel_ms)):
        add(vowel_geom(i), Phase.TRANSITION, frame_ms, 0.5)
    for i in range(nfr(rel_ms), n_post):
        add(vowel_geom(i), Phase.STABLE, frame_ms, 0.85)

    # event_source at lattice rate inside KLRenderer
    duration_s = t / 1000.0
    n_lat = int(round(duration_s * (44 * 344.0 / 0.175)))
    ev = np.zeros(max(n_lat, 8), dtype=np.float64)
    # burst at release start
    clo_s = clo_ms / 1000.0
    lat_rate = 44 * 344.0 / 0.175
    b0 = int(round(clo_s * lat_rate))
    # window = attack + hold (CR-2026-10-26-003 §1: the attack must be able
    # to span multiple frames, not be clamped by a fixed 12 ms burst)
    b1 = min(ev.size, b0 + max(1, int((BURST_ATTACK_MS + BURST_HOLD_MS)
                                      / 1000.0 * 86500)))
    # FE-W1R-01: the release burst is a stop/fricative event.  Glide onsets
    # (class "glide", dA9_registry FE-W1R-01 additions j/w/l) are voiced
    # continuous approximants -- no burst, no aspiration, no frication.
    if cls != "glide":
        # multi-frame attack (CR-2026-10-26-003 §1): raised-cosine rise over
        # BURST_ATTACK_MS, then hold at the registered peak.
        n_b = max(1, b1 - b0)
        n_a = max(1, min(int(round(BURST_ATTACK_MS / 1000.0 * lat_rate)), n_b))
        att = np.ones(n_b, dtype=np.float64)
        # dB-linear rise from BURST_START_DB to 0 dB: the slope is constant and
        # measurable (the ruling bounds the ATTACK SLOPE for impulse events,
        # not the audio-envelope frame jump — CR-2026-10-26-003 §2)
        u = np.arange(n_a, dtype=np.float64) / max(n_a - 1, 1)
        att[:n_a] = 10.0 ** (BURST_START_DB * (1.0 - u) / 20.0)
        # place-shaped noise burst (A8 remediation): white noise band-limited
        # to the place's registered burst band, deterministic per place.
        seed = PLACE_BAND_SEED.get(place, 11)
        rng = np.random.default_rng(seed)
        noise = rng.standard_normal(n_b)
        band_key = place + ("_asp" if aspirated else "")
        band = PLACE_BURST_BAND_HZ.get(band_key, PLACE_BURST_BAND_HZ.get(place, (400.0, 3000.0)))
        nfft = 1 << int(np.ceil(np.log2(max(n_b, 16) * 4)))
        F = np.fft.rfft(noise, nfft)
        f = np.fft.rfftfreq(nfft, d=1.0 / lat_rate)
        # raised-cosine skirts outside the registered band (6 dB/oct-ish),
        # flat inside
        lo, hi = band
        gain = np.zeros_like(f)
        inside = (f >= lo) & (f <= hi)
        gain[inside] = 1.0
        # one-third-octave skirts
        skirt_lo = (f < lo) & (f >= lo / 2.0)
        gain[skirt_lo] = 0.5 * (1.0 + np.cos(np.pi * (np.log2(lo / np.maximum(f[skirt_lo], 1e-9)))))
        skirt_hi = (f > hi) & (f <= hi * 2.0)
        gain[skirt_hi] = 0.5 * (1.0 + np.cos(np.pi * (np.log2(np.maximum(f[skirt_hi], 1e-9) / hi))))
        shaped = np.fft.irfft(F * gain, nfft)[:n_b]
        pk = float(np.max(np.abs(shaped)))
        if pk > 1e-12:
            shaped = shaped / pk
        _burst = att * shaped
        _bpk = float(np.max(np.abs(_burst)))
        if _bpk > 1e-12:
            _burst = _burst / _bpk          # peak normalisation AFTER shaping
        ev[b0:b1] = EVENT_GAIN * _burst
    if aspirated:
        b2 = min(ev.size, b1 + int(0.03 * 86500))
        ev[b1:b2] = EVENT_GAIN * 0.35
    elif cls == "fricative":
        ev[:b0] = EVENT_GAIN * 0.8

    # FE-AE-01 closure-source attenuation (sole execution variable; DR
    # DSS_Renderer_Freeze_Exception_Amplitude_Envelope_DR_2026-10-06.md):
    # near-zero glottal source over the closed ONSET frames, then a
    # log-linear (constant dB/s) ramp back to unity across the
    # closure->release boundary -- continuous, no discontinuity click,
    # no artificial transient.  Applies to the voiced source only; the
    # event_source burst above is untouched.  Log-linear is required by
    # the pre-registered 6 dB / 5 ms frame continuity bound (a linear
    # ramp would step ~28 dB on the first frame).
    sg = np.ones(max(n_lat, 8), dtype=np.float64)
    if cls == "stop":
        # Closed state: attenuate ALL source energy (voiced + the release
        # event burst) by the same trajectory envelope, so the boundary
        # stays a controlled continuous transition -- an unattenuated
        # burst would surface as an isolated artificial transient
        # (measured: 36 dB frame step, and EVENT_GAIN-dependent envelope).
        # EVENT_GAIN itself is unchanged; it is shaped, not re-leveled.
        ramp_lat = max(1, int(round(SOURCE_RAMP_MS / 1000.0 * lat_rate)))
        # ASPIRATION TIMING (L1 finding 2026-10-26): with the ramp starting at
        # the release, every stop measured VOT ~= 16 ms -- the aspiration
        # contrast did not exist in the time domain at all. For aspirated stops
        # the voiced source stays at the closure floor through the aspiration
        # window, then ramps: VOT_asp - VOT_unasp ~= the aspiration duration.
        # (Event layer owns timing -- M4 invariant 1.)
        ramp_start = b2 if (cls == "stop" and aspirated) else b0
        r1 = min(sg.size, ramp_start + ramp_lat)
        n_ramp = max(1, r1 - b0)
        floor = max(ONSET_SOURCE_GAIN, 1e-6)
        sg[:ramp_start] = floor
        n_ramp = max(1, r1 - ramp_start)
        sg[ramp_start:r1] = floor * (floor ** (-np.arange(1, n_ramp + 1) / n_ramp))
        # CR-2026-10-26-003 §1: the burst is NOT multiplied by the closure
        # envelope anymore -- it carries its own attack envelope (above) whose
        # peak IS the registered EVENT_GAIN. sg stays the VOICED-source
        # attenuation (source_gain_t) only; geometry/event separation holds.
    # fricative: no closure state (the constriction IS the source), so no
    # closure attenuation applies -- its render is unchanged.
    use_sg = cls == "stop"

    # BURST LEVEL CALIBRATION (diagnostic knob, backend_calibration class —
    # not an identity field): scales the delivered event amplitude. Default
    # 0.0 dB multiplies by exactly 1.0 -> the registered path is unchanged
    # (envelope gate + pure-vowel hashes re-verified after this edit).
    if burst_gain_db:
        ev = ev * (10.0 ** (float(burst_gain_db) / 20.0))

    node = int(max(1, min(42, (lo + hi) // 2)))
    ctx = ExecutionContext(f0=float(f0), duration_ms=t, energy=0.8)
    traj = PhonemeTrajectory(
        component_id=f"C+V:{ini_spec.get('id','?')}",
        duration_ms=t,
        frames=frames,
        context=ctx,
        kind="transition",
        meta={
            "event_source": ev.tolist(),
            "event_node": node,
            "source_gain_t": sg.tolist() if use_sg else None,
            "onset_class": cls,
            "aspirated": aspirated,
        },
    )
    return traj


def main() -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    pkg = json.load(open(PCF1, encoding="utf-8"))
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    onsets = reg.get("onsets", {})
    inv = load_inventory()

    files = []

    # ---- Finals: Primitive → ExecutablePhoneme → Trajectory → KLRenderer ----
    for f0 in F0S:
        for v in V0:
            comp = component_from_pcf1(pkg["components"][v],
                                       identity_contract=P13IdentityContract())
            exe = ExecutablePhoneme(comp)
            traj = exe.execute(ExecutionContext(f0=f0, duration_ms=450.0))
            y, buf, rstate = render_traj(traj, f0_regime=str(int(f0)))
            st = acoustic_state_from_geometry(v, a44_lib[v])
            name = f"final_{v}_f0{int(f0)}.wav"
            write_wav(os.path.join(OUT_DIR, name), y, TARGET_SR)
            files.append({
                "kind": "final", "phone": v, "f0": f0, "file": name,
                "path": "Primitive→ExecutablePhoneme→Trajectory→KLRenderer→AudioBuffer",
                "identity_sha16": st.sha16(),
                "buf_sha16": buf.sha16(),
                "n": int(y.size),
            })

    # ---- Initials + /aa/: Primitive articulation → Trajectory → KLRenderer ----
    aa = a44_lib["a"]
    for ini in ["b", "p", "d", "t", "g", "k", "m", "n", "s", "f", "h"]:
        spec = onsets.get(ini)
        if not spec:
            continue
        spec = {**spec, "id": ini}
        if spec.get("class") == "nasal":
            spec = {**spec, "class": "stop", "aspirated": False}
        traj = build_cv_trajectory(spec, aa, f0=120.0)
        y, buf, rstate = render_traj(traj, f0_regime="120")
        name = f"initial_{ini}aa.wav"
        write_wav(os.path.join(OUT_DIR, name), y, TARGET_SR)
        prim = inv.get(ini)
        files.append({
            "kind": "initial_cv", "phone": f"{ini}+aa", "f0": 120.0, "file": name,
            "path": "Primitive articulation → AreaFunction frames → Trajectory → KLRenderer",
            "identity_sha16": prim.sha16() if prim else None,
            "buf_sha16": buf.sha16(),
            "n": int(y.size),
            "class": spec.get("class"),
        })

    # zero-initial
    comp = component_from_pcf1(pkg["components"]["a"],
                               identity_contract=P13IdentityContract())
    traj = ExecutablePhoneme(comp).execute(ExecutionContext(f0=120.0, duration_ms=350.0))
    y, buf, _ = render_traj(traj)
    write_wav(os.path.join(OUT_DIR, "initial_zero_aa.wav"), y, TARGET_SR)
    files.append({
        "kind": "initial_cv", "phone": "zero+aa", "f0": 120.0,
        "file": "initial_zero_aa.wav",
        "path": "same as final_a_f0120 (zero initial = vowel only)",
        "buf_sha16": buf.sha16(), "n": int(y.size),
    })

    # P1-0 snapshot on this inventory
    p10 = {
        "n": inv and len(inv),
        "n_pass": sum(1 for p in inv.values() if p1_0_gates(p)["PASS"]),
    }

    manifest = {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "role": "audition on executable-object path (Runtime model)",
        "path_chain": (
            "PhonemePrimitive → ArticulatoryState → AreaFunction → "
            "AcousticState → PhonemeTrajectory → KLRenderer → AudioBuffer"
        ),
        "renderer": {
            "id": "kl44",
            "time_varying_geometry": True,
            "update_every_lat_samples": 64,
            "frame_concat": False,
            "EVENT_GAIN": EVENT_GAIN,
        },
        "P1_0_inventory": p10,
        "n_files": len(files),
        "files": files,
        "note": (
            "Finals use ExecutablePhoneme.execute(). Initials use a CV "
            "PhonemeTrajectory (closure/release/vowel frames + event_source) "
            "through the SAME KLRenderer — not wav concat of isolated phones."
        ),
    }
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
    print("wrote", len(files), "->", OUT_DIR)
    for row in files[:6]:
        print(" ", row["file"], row.get("buf_sha16", "")[:8], row.get("n"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
