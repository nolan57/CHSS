# -*- coding: utf-8 -*-
"""render_yueding: render the yueding/012 singing item through the certified
sentence chain with REAL-SINGING constraints (principal ruling 2026-10-31:
用该数据约束音素发音时长、声高、声调进行渲染实验).

Constraints honored per syllable:
  - 音素发音时长: the .ds ph_dur — initial/nucleus/coda frame counts are the
    MEASURED singing durations (no parametric proportions)
  - 声高: per-frame f0 = the singer's measured contour (f0.npy) within the
    aligned word span; unvoiced/zero frames carry the nearest voiced value
    or the score note
  - 声调: the tonal gesture IS the measured contour riding the score note

New render paths this exercise exercises:
  - affricates ts/tsʰ: closure -> burst -> frication (registry events)
  - UNRELEASED stop codas t/k: closure without a burst or release
  - nasal codas ŋ (murmur) — already supported

Usage:  python -X utf8 render_yueding.py
Out:    yueding_012_render/{render.wav, render_a4_report.json}
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from render_sentence_runtime import (
    EVENT_GAIN, ONSET_SOURCE_GAIN, SOURCE_RAMP_MS, FRAME_MS, LAT_RATE,
    NASAL_PORT_OPEN, NASAL_CLOSURE_FLOOR, NASAL_PLACE, STOP_PLACE,
    PLACE_BAND, _Timeline, _finalize_timeline, _node_of, _make_burst,
    _band_noise, a44_of, _with_posture, _constriction,
)
from phoneme_executable import Phase, PhonemeState

CONS_PATH = Path("yueding_012_constraints.json")
OUT_DIR = Path("yueding_012_render")

AFFRICATE_FRICTION_HZ = (2000.0, 8000.0)
STOP_CODA_FLOOR = 0.3e-4


def _smoothstep(u):
    return u * u * (3.0 - 2.0 * u)


FEMALE_VARIANT_FILES = {
    "a": "a_variant_r4_areas.npy",
    "u": "female_variant_u_s_16.npy",
    "eoi": "female_variant_eoi_16.npy",
    "oe": "female_variant_oe_16.npy",
    "yu": "female_variant_yu_16.npy",
}
_variant_cache = {}


def _variant_geom(final):
    """The female-variant areas for the final (loaded once), or None."""
    f = FEMALE_VARIANT_FILES.get(final)
    if f is None:
        return None
    if f not in _variant_cache:
        fp = Path(f)
        _variant_cache[f] = (np.load(fp, allow_pickle=False)
                             if fp.exists() else None)
    return _variant_cache[f]


def build_yue_song(cons, female_variant=True, note_swell=0.0) -> dict:
    """note_swell (default 0.0 — byte-identical): nucleus tail decay per
    syllable. R6 voice-distance evidence: render shimmer 6.6% vs the real
    singer's 11.9% and voiced_frac 0.93 vs 0.79 — every nucleus is a full-
    level plateau, which reads as pressed/strained delivery (声带发紧).
    >0 tapers the envelope to (1 - note_swell) across the last 65% of each
    nucleus (singing delivery: sustain then release), restoring amplitude
    micro-dynamics EQ cannot synthesize."""
    tl = _Timeline(base_f0=340.0, component_id="YUEDING_012")
    tl.specs = [dict(s) for s in cons["syllables"]]
    f0_frames, energy_frames = [], []
    stop_segments, burst_events, noise_events = [], [], []
    nasal_segments, coda_segments = [], []
    nuc_spans = []                        # (k0, k1) frame index spans
    prev_geom = None
    t_ms = 0.0
    render_spans = []

    def add_frames(n, geom_fn, phase, energy, port, source="voiced"):
        nonlocal t_ms
        for k in range(n):
            g = geom_fn(k)
            tl.frames.append(PhonemeState(
                component_id="YUEDING_012", phase=phase, t_ms=t_ms,
                geometry=tuple(float(x) for x in g),
                f0=0.0, energy=float(energy), source=source))
            t_ms += FRAME_MS
            f0_frames.append(0.0)
            energy_frames.append(float(energy))
            velum_frames.append(float(port))

    velum_frames = []

    for si, syl in enumerate(cons["syllables"]):
        ini = syl["initial"]
        nuc = syl["nucleus"]
        coda = syl["coda"]
        render_spans.append({"s0_ms": None, "note_hz": syl.get("note_hz"),
                             "f0_seg": syl["f0_t"]})
        a_v_raw = a44_of(nuc["final"])
        has_variant = False
        if female_variant:
            v = _variant_geom(nuc["final"])
            if v is not None:
                a_v_raw = v          # the variant IS the optimized shape
                has_variant = True   # -> SKIP the M4 posture (re-posturing
                #                     the variant re-darkens it and cancels
                #                     the whole female variant — the ON/OFF
                #                     无差别 root cause, 2026-10-31)
        place = (ini["place"] if ini and ini["place"] else None)
        a_v = a_v_raw if has_variant else _with_posture(a_v_raw, place)
        n_ini = int(round(ini["dur_s"] * 1000.0 / FRAME_MS)) if ini else 0
        n_nuc = int(round(nuc["dur_s"] * 1000.0 / FRAME_MS))
        n_coda = int(round(coda["dur_s"] * 1000.0 / FRAME_MS)) if coda else 0
        n_vow = max(2, n_nuc)
        s0_ms = t_ms

        # ---------- initial ----------
        if ini and ini["class"] == "nasal":
            a_c = (_constriction(a_v_raw, ini["place"], NASAL_CLOSURE_FLOOR)
                   if has_variant else
                   _with_posture(
                       _constriction(a_v_raw, ini["place"],
                                     NASAL_CLOSURE_FLOOR), ini["place"]))
            tl.nasal_segments.append((s0_ms, s0_ms + n_ini * FRAME_MS))
            for k in range(n_ini):
                u = (k + 1) / max(1, n_ini)
                g = a_c if prev_geom is None else \
                    prev_geom * (1.0 - u) + a_c * u
                port = NASAL_PORT_OPEN * u
                add_frames(1, lambda kk, g=g, port=port: g, Phase.ONSET,
                           0.3, port)
            prev_geom = a_c
        elif ini and ini["class"] == "glide":
            a_g = a44_of("u" if ini["token"] == "w" else "i")
            for k in range(n_ini):
                u = (k + 1) / max(1, n_ini)
                g = a_g if prev_geom is None else \
                    prev_geom * (1.0 - u) + a_g * u
                add_frames(1, lambda kk, g=g: g, Phase.TRANSITION, 0.5, 0.0)
            prev_geom = a_g
        elif ini and ini["class"] == "stop":
            pl = ini["place"]
            a_c = (_constriction(a_v_raw, pl, 0.3e-4) if has_variant else
                   _with_posture(_constriction(a_v_raw, pl, 0.3e-4), pl))
            clo0 = t_ms
            for k in range(n_ini):
                u = (k + 1) / max(1, n_ini)
                g = a_c if prev_geom is None else \
                    prev_geom * (1.0 - u) + a_c * u
                add_frames(1, lambda kk, g=g: g, Phase.ONSET, 0.15, 0.0)
            rel_ms = t_ms
            stop_segments.append((clo0, rel_ms, bool(ini["aspirated"])))
            burst_events.append((rel_ms, pl, bool(ini["aspirated"]),
                                 _node_of(pl)))
            prev_geom = a_c
        elif ini and ini["class"] == "affricate":
            pl = ini["place"]
            a_c = (_constriction(a_v_raw, pl, 0.3e-4) if has_variant else
                   _with_posture(_constriction(a_v_raw, pl, 0.3e-4), pl))
            clo0 = t_ms
            n_closed = max(1, int(n_ini * 0.5))
            for k in range(n_closed):
                u = (k + 1) / max(1, n_closed)
                g = a_c if prev_geom is None else \
                    prev_geom * (1.0 - u) + a_c * u
                add_frames(1, lambda kk, g=g: g, Phase.ONSET, 0.15, 0.0)
            rel_ms = t_ms
            stop_segments.append((clo0, rel_ms, False))
            burst_events.append((rel_ms, pl, False, _node_of(pl)))
            # sustained frication for the remainder of the affricate slot
            n_fric = max(1, n_ini - n_closed)
            noise_events.append((rel_ms, rel_ms + n_fric * FRAME_MS,
                                 "affricate", _node_of(pl)))
            for k in range(n_fric):
                add_frames(1, lambda kk: a_c, Phase.TRANSITION, 0.4, 0.0)
            prev_geom = a_c
        elif ini and ini["class"] == "fricative":
            pl = ini["place"] or "velar"
            a_c = a_v * 0.9
            h0 = t_ms
            for k in range(n_ini):
                u = (k + 1) / max(1, n_ini)
                g = a_c if prev_geom is None else \
                    prev_geom * (1.0 - u) + a_c * u
                add_frames(1, lambda kk, g=g: g, Phase.TRANSITION, 0.4, 0.0)
            noise_events.append((h0, t_ms, "laryngeal"
                                 if ini["token"] == "h" else "alveolar",
                                 _node_of(pl)))
            prev_geom = a_c
        elif n_ini > 0:
            add_frames(n_ini, lambda kk: a_v, Phase.TRANSITION, 0.5, 0.0)
            prev_geom = a_v

        render_spans[-1]["s0_ms"] = s0_ms
        render_spans[-1]["t1_ms"] = None      # filled after the coda

        # ---------- nucleus ----------
        nuc_end = t_ms + n_vow * FRAME_MS
        nuc_spans.append((int(round(t_ms / FRAME_MS)),
                          int(round(nuc_end / FRAME_MS))))
        for k in range(n_vow):
            add_frames(1, lambda kk: a_v, Phase.STABLE, 1.0, 0.0)

        # ---------- coda ----------
        if coda and coda["type"] == "nasal":
            cpl = NASAL_PLACE.get(coda["token"], "velar")
            a_coda = (_constriction(a_v_raw, cpl, NASAL_CLOSURE_FLOOR)
                       if has_variant else
                       _with_posture(
                           _constriction(a_v_raw, cpl,
                                         NASAL_CLOSURE_FLOOR), cpl))
            n_bl = max(1, min(n_coda // 2, int(0.060 / 0.005)))
            for k in range(n_bl):
                u = (k + 1) / n_bl
                port = NASAL_PORT_OPEN * min(1.0, u * 1.8)
                add_frames(1, lambda kk: a_v * (1.0 - u) + a_coda * u,
                           Phase.TRANSITION, 0.6, port)
            tl.nasal_segments.append((t_ms, s0_ms + (n_ini + n_vow
                                                     + n_coda) * FRAME_MS))
            # the velum closes over the FINAL 30 ms of the coda closure —
            # a full-open -> detached jump at the span boundary clicks
            # (3-way junction detaches mid-energy; measured at 3.161 s)
            n_close = max(1, min(int(0.030 / 0.005), n_coda - n_bl))
            for k in range(n_coda - n_bl):
                remain = (n_coda - n_bl) - k
                port = (NASAL_PORT_OPEN if remain > n_close
                        else NASAL_PORT_OPEN * remain / n_close)
                add_frames(1, lambda kk: a_coda, Phase.ONSET, 0.3, port)
            prev_geom = a_coda
        elif coda and coda["type"] == "stop":
            cpl = "alveolar" if coda["token"] == "t" else "velar"
            a_coda = (_constriction(a_v_raw, cpl, STOP_CODA_FLOOR)
                       if has_variant else
                       _with_posture(
                           _constriction(a_v_raw, cpl,
                                         STOP_CODA_FLOOR), cpl))
            n_bl = max(1, min(n_coda // 2, int(0.040 / 0.005)))
            c0 = t_ms
            for k in range(n_bl):
                u = (k + 1) / n_bl
                add_frames(1, lambda kk: a_v * (1.0 - u) + a_coda * u,
                           Phase.TRANSITION, 0.5, 0.0)
            for k in range(max(0, n_coda - n_bl)):
                add_frames(1, lambda kk: a_coda, Phase.ONSET, 0.15, 0.0)
            # UNRELEASED: no burst, no release — the voiced floor holds to
            # the span end; the next onset takes over from the closure.
            coda_segments.append((c0, t_ms))
            prev_geom = a_coda
        else:
            prev_geom = a_v

    # backfill span ends: each syllable ends where the next begins (the
    # t1-per-iteration version only ever set the LAST span)
    for i in range(len(render_spans) - 1):
        render_spans[i]["t1_ms"] = render_spans[i + 1]["s0_ms"]
    if render_spans:
        render_spans[-1]["t1_ms"] = t_ms

    # ---------- per-syllable onset envelopes (2026-10-31: the singing
    # path had NO amplitude shaping — every syllable's source started at
    # full level instantly = the abrupt 明/天/恐 onsets). A 40 ms
    # smoothstep rise at each syllable span's start, recorded as the
    # envelope for the finalizer's envelope_base path.
    env_frames = np.ones(len(tl.frames))
    T0_ms = cons["syllables"][0]["t0_s"] * 1000.0
    for syl in cons["syllables"]:
        t0r = syl["t0_s"] * 1000.0 - T0_ms
        wd = syl["word_dur_s"] * 1000.0
        k0 = max(0, int(round(t0r / FRAME_MS)))
        n_rise = max(1, int(round(0.080 / FRAME_MS)))
        for k in range(k0, min(k0 + n_rise, len(env_frames))):
            u = (k - k0 + 1) / n_rise
            s_ = u * u * (3.0 - 2.0 * u)
            env_frames[k] = min(env_frames[k], s_)

    # ---------- nucleus tail decay (note_swell, default 0 -> no-op) ----------
    if note_swell > 0.0:
        for k0, k1 in nuc_spans:
            n = max(2, k1 - k0)
            for k in range(k0, k1):
                u = (k - k0 + 1) / n
                if u > 0.35:               # sustain the first 35 %, then
                    d_ = (u - 0.35) / 0.65  # taper to (1 - note_swell)
                    s_ = d_ * d_ * (3.0 - 2.0 * d_)
                    env_frames[k] = min(env_frames[k],
                                        1.0 - note_swell * s_)

    # ---------- measured singing F0 onto our frame grid ----------
    tl.t_ms = t_ms          # the builder used a local clock; sync it
    total_ms = t_ms
    n_frames = len(tl.frames)
    f0_t = np.zeros(n_frames)
    hop_ms = cons["f0_hop_s"] * 1000.0
    # map each word's measured contour onto ITS ACTUAL RENDER SPAN (the
    # builder's own clock — no t0 bookkeeping to drift)
    for sp in render_spans:
        s0, t1, hz, seg = sp["s0_ms"], sp.get("t1_ms"), sp["note_hz"],             sp["f0_seg"]
        if s0 is None:
            continue
        k0 = max(0, int(round(s0 / FRAME_MS)))
        k1 = min(n_frames, int(round((t1 if t1 else s0 + len(seg) * hop_ms)
                                     / FRAME_MS)))
        for k in range(k0, k1):
            t_rel = (k - k0) * FRAME_MS
            j = int(t_rel / hop_ms)
            v = seg[j] if 0 <= j < len(seg) else 0.0
            if v <= 0:
                v = hz if hz else 0.0      # the score fills the gaps
            f0_t[k] = v


    tl.f0_frames = [float(x) for x in f0_t]
    tl.energy_frames = list(energy_frames)
    tl.velum_frames = list(velum_frames)
    tl.stop_segments = stop_segments
    tl.burst_events = burst_events
    tl.noise_events = noise_events
    tl.nasal_segments = nasal_segments
    tl.event_scale = 0.5   # singing consonants are softer than speech
    tl.coda_segments = coda_segments

    meta_extra = {
        "item": "yueding_012 singing constraints (durations/notes/f0 from "
                "the .ds + f0.npy)",
        "render_spans": [
            {"hanzi": s["hanzi"], "s0_ms": sp["s0_ms"],
             "t1_ms": sp.get("t1_ms"), "note_hz": sp["note_hz"]}
            for s, sp in zip(cons["syllables"], render_spans)
            if sp["s0_ms"] is not None],
    }
    lat_rate = 44 * 344.0 / (0.16 if female_variant else 0.175)
    traj = _finalize_timeline(tl, envelope_base=env_frames.tolist(),
                              extra_meta=meta_extra, lat_rate=lat_rate)
    # the measured F0 must reach the renderer through the f0_t path
    traj.meta["f0_t_hz"] = [float(x) for x in f0_t]
    return {"traj": traj, "n_frames": n_frames, "total_ms": total_ms}


def main() -> int:
    cons = json.loads(Path("yueding_012_constraints.json").read_text(
        encoding="utf-8"))
    # the certified render.wav is the CERTIFIED channel (a44 + posture,
    # 0.175 m lattice 86500). build_yue_song's default flipped to
    # female_variant=True during the R5 A/B session, which left main()
    # broken (variant meta channels at lat_rate 94600 vs the default
    # renderer lattice 86500 — event_node_t size mismatch). The female
    # variant render lives in render_female_ab.py; the certified gate
    # (verify_yueding_render) judges the certified channel.
    built = build_yue_song(cons, female_variant=False)
    traj = built["traj"]
    from render_sentence_runtime import render_traj
    y, buf, st = render_traj(traj, f0_regime="song")
    OUT_DIR.mkdir(exist_ok=True)
    import io as _io
    import wave
    y = np.asarray(y, dtype=np.float64)
    pk = float(np.abs(y).max())
    if pk > 1e-9:
        y = y / pk * 0.85
    bio = _io.BytesIO()
    with wave.open(bio, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
    (OUT_DIR / "render.wav").write_bytes(bio.getvalue())
    report = {
        "sentence": cons["sentence"],
        "duration_s": round(y.size / 44100.0, 3),
        "constraints": {
            "phoneme_durations": "ds ph_dur (real singing)",
            "pitch": "f0.npy measured contour + note_seq score",
            "tone": "the measured contour riding the score",
        },
        "finite": bool(np.isfinite(y).all()),
        "peak": round(float(np.abs(y).max()), 3),
        "meta_keys": sorted(traj.meta.keys()),
    }
    Path(OUT_DIR / "render_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"render {y.size/44100:.2f}s finite={report['finite']} "
          f"peak={report['peak']}")
    print("out ->", OUT_DIR / "render.wav")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
