# -*- coding: utf-8 -*-
"""render_audition_samples: short audition set — initials + finals.

Runtime path:
  Primitive (L1+L2) → area function + event schedule
      → TractWaveguide (continuous) → AudioBuffer-like wav

Finals:  5 geo-lib vowels @ F0=120 and 385 (KLRenderer identity path)
Initials: p t k b d g m n s f h + zero → /aa/  (registry place_band +
          EVENT_GAIN=3e-4 burst/aspiration/frication, P3-H1 validated)

These are ENGINEERING audition clips, not G1-C acceptance stimuli and
not identity certificates. Reference PolyU tokens sit beside them for A/B.

Writes audition/ + audition/manifest.json

Run:  python -X utf8 render_audition_samples.py
"""
from __future__ import annotations

import json
import math
import os
import sys
import wave
from datetime import datetime, timezone

import numpy as np
import torch
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow, GLOTTAL_FLOW_GAIN
from kl_renderer import DEFAULT_PARAMS

GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
REG_PATH = os.path.join(BASE, "dA9_registry.json")
OUT_DIR = os.path.join(BASE, "audition")
MANIFEST = os.path.join(OUT_DIR, "manifest.json")
TARGET_SR = 44100
EVENT_GAIN = 3e-4
F0_DEFAULT = 120.0
VOWEL_F0S = (120.0, 385.0)
LF = {"tension": 0.5, "airflow": 0.4, "omega": 0.5, "larynx_r": 0.5, "attack": 0.3}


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


def render_static(a44, f0, duration_s=0.45):
    """Continuous vowel via KL (same as KLRenderer core)."""
    a44 = np.clip(np.asarray(a44, dtype=np.float32), 0.3e-4, None)
    wg = TractWaveguide(loss_alpha=float(DEFAULT_PARAMS["loss_alpha"]),
                        r_lip=float(DEFAULT_PARAMS["r_lip"]),
                        a_glottis=float(DEFAULT_PARAMS["a_glottis"]))
    n_src = int(round(duration_s * TARGET_SR))
    u_g, _ = lf_flow(float(f0), LF["tension"], LF["airflow"], LF["omega"],
                     LF["larynx_r"], LF["attack"], n_src,
                     sample_rate=TARGET_SR, noise_bias=-6.0)
    n_lat = int(round(duration_s * wg.sample_rate))
    u_lat = F.interpolate(u_g.unsqueeze(1), size=n_lat, mode="linear",
                          align_corners=False).squeeze(1) * GLOTTAL_FLOW_GAIN
    areas = torch.from_numpy(a44)[None, :].float()
    with torch.no_grad():
        p_lat = wg(areas, u_lat)
        p_out = F.interpolate(p_lat.unsqueeze(1), size=n_src, mode="linear",
                              align_corners=False).squeeze(1)
    y = p_out.detach().squeeze(0).cpu().numpy().astype(np.float64)
    return y / max(1e-9, np.abs(y).max()) * 0.8


def _wg_pass(areas, source_lat, ev_lat=None, node=None, sr_lat=None):
    """One static-geometry waveguide pass → 44.1 kHz mono."""
    if sr_lat is None:
        sr_lat = 44 * 344.0 / 0.175
    wg = TractWaveguide(loss_alpha=float(DEFAULT_PARAMS["loss_alpha"]),
                        r_lip=float(DEFAULT_PARAMS["r_lip"]),
                        a_glottis=float(DEFAULT_PARAMS["a_glottis"]))
    a = torch.from_numpy(np.clip(np.asarray(areas, np.float32), 0.3e-4, None))[None, :]
    src = torch.from_numpy(np.asarray(source_lat, np.float32))[None, :]
    with torch.no_grad():
        if ev_lat is not None and np.max(ev_lat) > 0:
            ev = torch.from_numpy(np.asarray(ev_lat, np.float32))[None, :]
            n = node if node is not None else 22
            p = wg(a, src, event_source=ev, event_node=int(n))
        else:
            p = wg(a, src)
    n_out = max(1, int(round(src.shape[1] / sr_lat * TARGET_SR)))
    y = F.interpolate(p.unsqueeze(1), size=n_out, mode="linear",
                      align_corners=False).squeeze(1)
    return y.detach().squeeze(0).cpu().numpy().astype(np.float64)


def _xfade(parts, fade=0.005):
    if not parts:
        return np.zeros(16)
    if len(parts) == 1:
        return parts[0]
    nfade = max(1, int(fade * TARGET_SR))
    out = [parts[0]]
    for nxt in parts[1:]:
        prev = out[-1]
        if prev.size < nfade or nxt.size < nfade:
            out.append(nxt)
            continue
        ramp = np.linspace(0.0, 1.0, nfade)
        tail = prev[-nfade:] * (1.0 - ramp) + nxt[:nfade] * ramp
        out[-1] = np.concatenate([prev[:-nfade], tail])
        out.append(nxt[nfade:])
    return np.concatenate(out)


def render_cv(onset_spec, a44_vowel, f0=F0_DEFAULT,
              closure_ms=55.0, burst_ms=12.0, vot_ms=25.0,
              fric_ms=80.0, vowel_ms=280.0):
    """Simple C+V for audition: static-geometry segments + event burst.

    WG areas are static per forward (B,N). Use 3 segments with 5 ms crossfade:
      closure/fric (constriction) → burst/VOT (vowel shape + event) → vowel.
    Not the production continuous-geometry path — engineering audition only.
    """
    place = onset_spec.get("place", "labial")
    cls = onset_spec.get("class", "stop")
    aspirated = bool(onset_spec.get("aspirated", False))
    band = onset_spec.get("place_band") or {"labial": [39, 43],
                                            "alveolar": [31, 36],
                                            "velar": [16, 22]}.get(place, [33, 38])
    lo, hi = int(band[0]), int(band[1])
    node = int(max(1, min(42, (lo + hi) // 2)))
    a_v = np.clip(np.asarray(a44_vowel, dtype=np.float64), 0.3e-4, None)
    a_c = a_v.copy()
    a_c[lo:hi + 1] = 0.3e-4 if cls == "stop" else 0.5e-4

    def lat_ms(ms):
        sr_lat = 44 * 344.0 / 0.175
        return max(2, int(round(ms * 1e-3 * sr_lat)))

    parts = []
    rng = np.random.default_rng(7)

    # 1) closure / frication
    n_c = lat_ms(closure_ms if cls == "stop" else fric_ms)
    u_c = np.zeros(n_c, dtype=np.float64)
    ev_c = np.zeros(n_c, dtype=np.float64)
    if cls == "fricative":
        ev_c[:] = EVENT_GAIN * 0.8
        u_c += rng.normal(0, GLOTTAL_FLOW_GAIN * 0.02, n_c)
    parts.append(_wg_pass(a_c, u_c, ev_c, node))

    # 2) burst + VOT on vowel geometry
    n_b = lat_ms(burst_ms + (vot_ms if aspirated else 6.0))
    u_b = np.zeros(n_b, dtype=np.float64)
    ev_b = np.zeros(n_b, dtype=np.float64)
    ev_b[: max(1, lat_ms(burst_ms))] = EVENT_GAIN
    if aspirated:
        ev_b[max(1, lat_ms(burst_ms)):] = EVENT_GAIN * 0.35
    u_b += rng.normal(0, GLOTTAL_FLOW_GAIN * 0.04, n_b)
    parts.append(_wg_pass(a_v, u_b, ev_b, node))

    # 3) vowel
    n_v = lat_ms(vowel_ms)
    n_src = int(round(n_v / (44 * 344.0 / 0.175) * TARGET_SR)) + 4
    u_v, _ = lf_flow(float(f0), LF["tension"], LF["airflow"], LF["omega"],
                     LF["larynx_r"], LF["attack"], n_src,
                     sample_rate=TARGET_SR, noise_bias=-6.0)
    u_v = u_v.detach().squeeze(0).cpu().numpy() * GLOTTAL_FLOW_GAIN
    u_v_lat = np.interp(np.linspace(0, 1, n_v),
                        np.linspace(0, 1, u_v.size), u_v)
    parts.append(_wg_pass(a_v, u_v_lat, None, node))

    y = _xfade(parts, fade=0.005)
    if y.size and np.abs(y).max() > 1e-9:
        y = y / np.abs(y).max() * 0.8
    return y


def main() -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    onsets = reg.get("onsets", {})

    files = []
    # ---- finals: 5 vowels ----
    for f0 in VOWEL_F0S:
        for v in ["a", "i", "u", "e", "o"]:
            y = render_static(a44_lib[v], f0, duration_s=0.45)
            name = f"final_{v}_f0{int(f0)}.wav"
            write_wav(os.path.join(OUT_DIR, name), y, TARGET_SR)
            files.append({"kind": "final", "phone": v, "f0": f0, "file": name,
                          "n": int(y.size)})

    # ---- initials + /aa/ ----
    aa = a44_lib["a"]
    initials = ["b", "p", "d", "t", "g", "k", "m", "n", "s", "f", "h"]
    for ini in initials:
        spec = onsets.get(ini)
        if not spec:
            continue
        if spec.get("class") == "nasal":
            # simple nasal murmur: low constriction + voicing into /aa/
            y = render_cv({**spec, "class": "stop", "aspirated": False},
                          aa, f0=F0_DEFAULT, closure_ms=70, burst_ms=8,
                          vot_ms=5, vowel_ms=280)
        else:
            y = render_cv(spec, aa, f0=F0_DEFAULT,
                          vowel_ms=280)
        name = f"initial_{ini}aa.wav"
        write_wav(os.path.join(OUT_DIR, name), y, TARGET_SR)
        files.append({"kind": "initial_cv", "phone": f"{ini}+aa",
                      "f0": F0_DEFAULT, "file": name, "n": int(y.size),
                      "class": spec.get("class"), "aspirated": spec.get("aspirated")})

    # zero-initial /aa/
    y = render_static(aa, F0_DEFAULT, duration_s=0.35)
    write_wav(os.path.join(OUT_DIR, "initial_zero_aa.wav"), y, TARGET_SR)
    files.append({"kind": "initial_cv", "phone": "zero+aa", "f0": F0_DEFAULT,
                  "file": "initial_zero_aa.wav", "n": int(y.size)})

    manifest = {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "role": "engineering audition clips (not G1-C acceptance)",
        "path": "audition/",
        "runtime": "Primitive → areas/event → TractWaveguide → wav",
        "EVENT_GAIN": EVENT_GAIN,
        "f0": {"finals": list(VOWEL_F0S), "cv": F0_DEFAULT},
        "n_files": len(files),
        "files": files,
        "note": (
            "Initials use registry place_band + P3-H1 event burst. "
            "Compare with PolyU tokens in data_pipeline/polyu_initial/ and "
            "polyu_vowel/ for A/B listening."
        ),
    }
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
    print("wrote", len(files), "clips ->", OUT_DIR)
    for row in files:
        print(" ", row["file"], row.get("n"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
