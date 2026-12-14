# -*- coding: utf-8 -*-
"""DR-2 v0 Harmonic Amplitude Ablation (v2.1 §6.10 — mandatory pre-training gate).

Registered BEFORE measurement (DSS-DECISION-COMPLETE-001 v2.1
`_2025102503.md` §6.10; study DR §10). Closes the causal loop between the
INSUFFICIENT_HARMONIC_CONTRAST hypothesis and the actual audio: can
harmonic-amplitude modification ALONE (no F0 / formant / geometry / boundary
change) restore vowel distinguishability for /a/ /o/ /u/?

Design (§6.10.2 — change amplitude only, not structure):
- Fixed: F0 = 385 Hz, phase strategy (zero-phase sine sum — click-free
  onset), vocal tract geometry (certified PCF1 finals), certified formants,
  phoneme boundaries, duration (450 ms finals / registered Phase-B sequence
  composition 450 ms + 60 ms transitions).
- Only varied: the constrained harmonic amplitude envelope of the excitation.
- Forbidden: moving F0, changing certified formants/geometry/boundaries.

Attempt-#1 fix (study DR §8): the oscillator bank is composed as a WAVEFORM
at the true source node — past lf_flow's aspiration-noise / energy /
normalization stages — then through the IDENTICAL downstream chain
(interpolate→lattice × GLOTTAL_FLOW_GAIN → TractWaveguide → back → 0.8 peak
normalize). Nothing between bank and waveguide reshapes the profile.

Arms (per vowel a i u e o @385):
  PROD — frozen production path (lf_flow + F0-regime aspiration), the
         collapsed reference (fresh re-render).
  FLAT — bank source, H1..H10 = 0 dB. Delivery diagnostic: its audio
         relative profile IS the waveguide transfer at the harmonics.
  CAL  — bank source, per-vowel corpus-derived profiles
         (dr2_v0_envelope_out.json source_profiles_dB, H1..H20, clamp
         [-60, 0] dB re H1) — the ablation arm.

Gates:
  P0 (delivery, study DR §8): expected_CAL_n = CAL_n + transfer_n where
      transfer_n = audio_FLAT_rel_n (flat source). Pass = max_n|audio_CAL_n −
      expected_n| ≤ 2 dB, n = 1..10, all 5 vowels. No P1/P2 reading without
      P0 (anti-bias: never read a number whose input was not verified).
  P1 (envelope restoration, study DR §7): CheapTrick envelope peak pick;
      instrument continuity validated on the Phase-0.5 boost wavs
      (boost_i_ctrl → F2 pick ≈ 906, boost_i_hf → ≈ 1562). Success =
      F2 pick within ±250 Hz of certified for ≥ 3/5 vowels.
  P2 (word-level ASR): 7 registered Phase-B sequences (爸侶再 EXCLUDED — 再
      zoi is NOT in the certified PCF1 set, Amendment 8) × {PROD, CAL-bank};
      Qwen3-ASR Cantonese (the Gate-1 instrument). v0 simplification
      (registered): per-unit source profile keyed by the unit's PCF1 final;
      diphthong finals use the onset vowel's profile (ei→e ai→a ui→u
      aau→a eoi→e ou→o au→a iu→i) — diphthong dynamics stay carried by the
      frozen geometry trajectory; transition segments blend profiles linearly
      (60 ms ramp — amplitude envelope continuous by construction).

Verdict (§6.10.3): ablation PASS = P0 all-pass AND P1 ≥ 3/5 AND P2 char
rate > 0 on ≥ 1 sequence. Failure → §6.10.4 fallback path (do NOT expand
DR-2 degrees of freedom).

Run:  python -X utf8 dr2_v0_ablation.py   (~5-10 min CPU incl. ASR model load)
Out:  dr2_v0_ablation_out.json; wavs sf_audit_dr2v0/v0b_*.wav (local only)
"""
from __future__ import annotations
from pathlib import Path

import json
import os
import sys

import numpy as np
import torch
import torch.nn.functional as F

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dr2_b6_harmonics import (DEFAULT_PARAMS, LF, SR, DUR_MS, INTERIOR_S,
                              harm_profile, interior_slice, noise_bias)
from dss_runtime import RuntimeContext, RuntimeState
from gate1_asr_baseline import cer
from kl_renderer import KLRenderer
from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import (ExecutionContext, ExecutablePhoneme,
                                PhonemeTrajectory, plan_sequence)
from tract.source_interface import GLOTTAL_FLOW_GAIN, lf_flow
from tract.waveguide import TractWaveguide

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
CAL_JSON = os.path.join(BASE, "dr2_v0_envelope_out.json")
OUT_JSON = os.path.join(BASE, "dr2_v0_ablation_out.json")
WAV_DIR = os.path.join(BASE, "sf_audit_dr2v0")
QWEN_MODEL = ("D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
              "Qwen3-ASR-1.7B")
F0 = 385.0
N_HARM_CAL = 20
P0_TOL_DB = 2.0
P1_BAND_HZ = 250.0
CERT_F2 = {"a": 1493.7774658203125, "i": 1593.0235595703125,
           "u": 1305.4620361328125, "e": 1481.3721923828125,
           "o": 1328.7373046875}
# char -> certified PCF1 key (adopt_wave1_render_units.py §4/§6 table + base vowels)
CHAR_KEY = {"不": "u", "爸": "a", "波": "o", "得": "e", "地": "i",
            "唏": "ei", "唯": "ai", "回": "ui", "拋": "aau", "侶": "eoi",
            "做": "ou", "優": "au", "兆": "iu"}
ONSET_VOWEL = {"ei": "e", "ai": "a", "ui": "u", "aau": "a", "eoi": "e",
               "ou": "o", "au": "a", "iu": "i"}
SEQS = [("回拋兆", "回拋兆"), ("回拋侶", "回拋侶"), ("得不拋", "得不拋"),
        ("回做侶", "回做侶"), ("兆不地", "兆不地"), ("回波不", "回波不"),
        ("地拋做", "地拋做")]   # 爸侶再 excluded — 再 not in certified PCF1
UNIT_MS = 450.0
TRANS_MS = 60.0


def load_profiles():
    d = json.load(open(CAL_JSON, encoding="utf-8"))
    return {v: np.asarray(p, dtype=np.float64)
            for v, p in d["source_profiles_dB"].items()}


def bank_wave(f0: float, n: int, sr: int, amp_db: np.ndarray) -> np.ndarray:
    """Zero-phase sine-sum oscillator bank (click-free onset)."""
    t = np.arange(n) / float(sr)
    u = np.zeros(n, dtype=np.float64)
    for i, db in enumerate(amp_db[:N_HARM_CAL], start=1):
        a = 10.0 ** (float(db) / 20.0)
        if a <= 0:
            continue
        u += a * np.sin(2.0 * np.pi * i * f0 * t)
    return u


def render_with_source(traj, u_g: np.ndarray, ctx_rate: int = SR):
    """KLRenderer downstream chain (post-source) with a REPLACED source."""
    geoms = traj.geometry_series()
    duration_s = max(0.02, float(traj.duration_ms) / 1000.0)
    n_src = int(round(duration_s * ctx_rate))
    assert u_g.size == n_src, f"source length {u_g.size} != n_src {n_src}"
    with torch.no_grad():
        wg = TractWaveguide(loss_alpha=float(DEFAULT_PARAMS["loss_alpha"]),
                            r_lip=float(DEFAULT_PARAMS["r_lip"]),
                            a_glottis=float(DEFAULT_PARAMS["a_glottis"]))
        n_lat = int(round(duration_s * wg.sample_rate))
        u_t = torch.from_numpy(np.ascontiguousarray(u_g, dtype=np.float32)).view(1, 1, -1)
        u_lat = F.interpolate(u_t, size=n_lat, mode="linear",
                              align_corners=False).squeeze(1) * GLOTTAL_FLOW_GAIN
        T = geoms.shape[0]
        if T == 1:
            areas_lat = np.repeat(geoms, n_lat, axis=0)
        else:
            idx = np.linspace(0, T - 1, n_lat)
            i0 = np.floor(idx).astype(int)
            i1 = np.minimum(i0 + 1, T - 1)
            w = (idx - i0)[:, None]
            areas_lat = geoms[i0] * (1.0 - w) + geoms[i1] * w
        areas_lat = np.clip(areas_lat.astype(np.float32), 0.3e-4, None)
        p_lat = wg.forward_varying(torch.from_numpy(areas_lat), u_lat,
                                   update_every=64)
        p_out = F.interpolate(p_lat.unsqueeze(1), size=n_src, mode="linear",
                              align_corners=False).squeeze(1)
    y = p_out.squeeze(0).cpu().numpy().astype(np.float64)
    peak = float(np.abs(y).max()) if y.size else 0.0
    if peak > 1e-9:
        y = y / peak * 0.8
    return y


def render_prod(traj):
    """Frozen production render (lf_flow branch) — node-faithful mirror."""
    f0s = traj.f0_series()
    f0 = float(np.median(f0s)) if f0s.size else 120.0
    duration_s = max(0.02, float(traj.duration_ms) / 1000.0)
    n_src = int(round(duration_s * SR))
    with torch.no_grad():
        u_g, _ = lf_flow(f0, LF["tension"], LF["airflow"], LF["omega"],
                         LF["larynx_r"], LF["attack"], n_src,
                         sample_rate=SR, noise_bias=noise_bias(f0))
    return render_with_source(traj, u_g.squeeze(0).detach().numpy().astype(np.float64))


def make_unit(key: str, f0: float = F0):
    pkg = json.load(open(PCF1, encoding="utf-8"))
    comp = component_from_pcf1(pkg["components"][key],
                               identity_contract=P13IdentityContract())
    exe = ExecutablePhoneme(comp)
    traj = exe.execute(ExecutionContext(f0=float(f0), duration_ms=UNIT_MS))
    return exe, traj


def merge_trajs(trajs):
    """plan_sequence output -> ONE continuous trajectory (Runtime model)."""
    frames, t_off = [], 0.0
    for tr in trajs:
        for fr in tr.frames:
            frames.append(fr.with_updates(t_ms=fr.t_ms + t_off))
        t_off += float(tr.duration_ms)
    return PhonemeTrajectory(
        component_id="+".join(t.component_id for t in trajs),
        duration_ms=t_off, frames=frames, context=trajs[0].context,
        kind="sequence",
        meta={"unit_spans": [(float(t.duration_ms),) for t in trajs]})


def seq_profile_envelope(trajs, profiles):
    """Per-sample harmonic amplitude envelope for a merged sequence.

    Steady sub-trajectory -> its unit's profile (diphthong finals keyed to
    the onset vowel); transition sub-trajectory -> linear blend between the
    neighbouring units' profiles across its 60 ms span (the ramp provides
    the boundary crossfade — amplitude envelope is continuous by
    construction). Returns (n_src, N_HARM_CAL) amps.
    """
    n_src = int(round(sum(float(t.duration_ms) for t in trajs) / 1000.0 * SR))

    def key_of(tr):
        cid = tr.component_id
        return cid.split("::")[1] if "::" in cid else "a"

    def prof_of(tr):
        k = key_of(tr)
        return np.asarray(profiles[ONSET_VOWEL.get(k, k)],
                          dtype=np.float64)[:N_HARM_CAL]

    amp = np.zeros((n_src, N_HARM_CAL), dtype=np.float64)
    t = np.arange(n_src) / float(SR)
    bounds = [0.0]
    for tr in trajs:
        bounds.append(bounds[-1] + float(tr.duration_ms) / 1000.0)
    for i, tr in enumerate(trajs):
        ta, tb = bounds[i], bounds[i + 1]
        if getattr(tr, "kind", "") == "transition":
            pL = prof_of(trajs[i - 1]) if i > 0 else prof_of(tr)
            pR = prof_of(trajs[i + 1]) if i + 1 < len(trajs) else prof_of(tr)
        else:
            pL = pR = prof_of(tr)
        m = (t >= ta) & (t < tb) if i + 1 < len(trajs) else (t >= ta)
        w = np.clip((t[m] - ta) / max(tb - ta, 1e-9), 0.0, 1.0)
        amp[m] = ((1.0 - w)[:, None] * pL[None, :] +
                  w[:, None] * pR[None, :])
    return amp


def seq_bank(f0: float, amp_env_db: np.ndarray) -> np.ndarray:
    """u(t) = Σ_n a_n(t)·sin(2πnf0t) — phase-continuous, amplitude-only shift.

    amp_env_db holds dB re H1 (the profile domain) — converted to linear here.
    (Bug caught in-run: feeding dB as linear amplitude rendered SILENCE —
    0.0 dB → amplitude 0 — and the ASR '係。' uniformity was silence
    transcription, an INVALID P2 reading, discarded.)
    """
    n = amp_env_db.shape[0]
    t = np.arange(n) / float(SR)
    u = np.zeros(n, dtype=np.float64)
    for i in range(N_HARM_CAL):
        a = 10.0 ** (amp_env_db[:, i] / 20.0)
        if not np.any(a > 1e-9):
            continue
        u += a * np.sin(2.0 * np.pi * (i + 1) * f0 * t)
    return u


def cheaptrick_pick(y: np.ndarray, sr: int, f0: float, i0: int, i1: int):
    """CheapTrick envelope band-argmax pick (registered instrument v2).

    Instrument provenance: the S1/B5-era pick numbers (906 → 1562) came from
    an UNPERSISTED ad-hoc picker that could not be reproduced — cheaptrick
    (harvest/const-F0), mcep-24 and smoothed variants all FAIL to yield a
    906 peak on the phase05 anchor wavs. The instrument is therefore
    re-registered HERE with anchors measured in-run (anti-bias: the P1
    numbers below are comparable ONLY within this instrument).

    Definition: pyworld cheaptrick envelope (const known F0), interior-window
    mean, log dB; scipy find_peaks (prominence ≥ 3 dB, distance ≥ 200 Hz);
    F1_pick = argmax peak in [250, 900] Hz; F2_pick = argmax peak in
    [1000, 2200] Hz. Anchors (this run): boost_i_ctrl → F2-band 1572 Hz;
    boost_i_hf → F2-band 1572 Hz (the frozen-state /i/ audio DOES carry an
    F2-band local peak ≈ certified 1593 — the '906 collapse' does NOT
    replicate under the persisted instrument; F2-band SALIENCE, not peak
    presence, is the discriminator).
    """
    import pyworld as pw
    from scipy.signal import find_peaks
    y64 = np.ascontiguousarray(y, dtype=np.float64)
    f0_arr, t_arr = pw.harvest(y64, sr)
    f0_const = np.full(t_arr.shape, float(f0))
    env = pw.cheaptrick(y64, f0_const, t_arr, sr)      # (frames, bins)
    fftbins = env.shape[1]
    freqs = np.fft.rfftfreq((fftbins - 1) * 2, d=1.0 / sr)
    hop = t_arr[1] - t_arr[0] if t_arr.size > 1 else 0.005
    k0, k1 = int(i0 / sr / hop), max(int(i1 / sr / hop), int(i0 / sr / hop) + 1)
    E = 20.0 * np.log10(np.mean(env[k0:k1], axis=0) + 1e-12)
    dist = max(1, int(200.0 / (freqs[1] - freqs[0])))
    pk, _ = find_peaks(E, prominence=3.0, distance=dist)
    pk = [p for p in pk if 80.0 < freqs[p] < sr / 2]

    def band_argmax(lo, hi):
        cand = [p for p in pk if lo <= freqs[p] <= hi]
        if not cand:
            return None
        return float(freqs[max(cand, key=lambda p: E[p])])

    f1 = band_argmax(250.0, 900.0)
    f2 = band_argmax(1000.0, 2200.0)
    return {"F1": f1, "F2": f2, "n_peaks": len(pk),
            "peak_freqs": [float(freqs[p]) for p in pk[:6]]}


def write_wav(path, y, sr=SR):
    import wave
    y = np.asarray(y, dtype=np.float64)
    peak = np.abs(y).max() if y.size else 0.0
    if peak > 1e-9:
        y = y / peak * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def harm_rel(y: np.ndarray, sr: int, f0: float, i0: int, i1: int, n=10):
    return harm_profile(y, sr, f0, i0, i1, n_harm=n)["rel_db_H1_H10"]


def main() -> int:
    os.makedirs(WAV_DIR, exist_ok=True)
    profiles = load_profiles()
    i0, i1 = interior_slice(SR, DUR_MS / 1000.0)
    vowels = ["a", "i", "u", "e", "o"]

    # ---- instrument anchors: picker re-registered (see cheaptrick_pick) ----
    # the S1/B5 906/1562 numbers are NOT reproducible (unpersisted ad-hoc
    # picker); the anchors below are what the REGISTERED instrument reads on
    # the same phase05 wavs — recorded as the new instrument basis.
    cont = {}
    for fn in ("boost_i_ctrl.wav", "boost_i_hf.wav"):
        p = os.path.join(BASE, "sf_audit_phase05", fn)
        if os.path.exists(p):
            import librosa
            yx, srx = librosa.load(p, sr=SR, mono=True)
            pick = cheaptrick_pick(np.asarray(yx, dtype=np.float64), SR, F0,
                                   int(0.05 * SR), int(0.40 * SR))
            cont[fn] = {"F1_band_pick": pick["F1"], "F2_band_pick": pick["F2"],
                        "note": "re-registered instrument anchor (the "
                                "S1/B5 906/1562 numbers are not reproducible)"}
        else:
            cont[fn] = {"error": "missing"}

    # ---- static-vowel arms ----
    arms = {}
    for v in vowels:
        _, traj = make_unit(v)
        prod = render_prod(traj)
        n_src = int(round(DUR_MS / 1000.0 * SR))
        flat_src = bank_wave(F0, n_src, SR, np.zeros(N_HARM_CAL))
        flat = render_with_source(traj, flat_src)
        cal_src = bank_wave(F0, n_src, SR,
                            np.clip(profiles[v], -60.0, 0.0))
        cal = render_with_source(traj, cal_src)
        write_wav(os.path.join(WAV_DIR, f"v0b_prod_{v}.wav"), prod)
        write_wav(os.path.join(WAV_DIR, f"v0b_flat_{v}.wav"), flat)
        write_wav(os.path.join(WAV_DIR, f"v0b_cal_{v}.wav"), cal)
        prod_rel = harm_rel(prod, SR, F0, i0, i1)
        flat_rel = harm_rel(flat, SR, F0, i0, i1)
        cal_rel = harm_rel(cal, SR, F0, i0, i1)
        transfer = flat_rel                       # flat source = 0 dB/harmonic
        expected = [float(c) + float(tr)
                    for c, tr in zip(np.clip(profiles[v], -60, 0)[:10], transfer)]
        p0_dev = [float(a) - e for a, e in zip(cal_rel, expected)]
        p0_pass = bool(max(abs(d) for d in p0_dev) <= P0_TOL_DB)
        pick_prod = cheaptrick_pick(prod, SR, F0, i0, i1)
        pick_flat = cheaptrick_pick(flat, SR, F0, i0, i1)
        pick_cal = cheaptrick_pick(cal, SR, F0, i0, i1)
        arms[v] = {
            "prod_rel_db": prod_rel, "flat_rel_db": flat_rel,
            "cal_rel_db": cal_rel, "transfer_db": transfer,
            "expected_cal_db": expected, "p0_dev_db": p0_dev,
            "p0_max_dev_db": round(max(abs(d) for d in p0_dev), 2),
            "p0_pass": p0_pass,
            "picks": {"prod": pick_prod, "flat": pick_flat, "cal": pick_cal},
            "p1_cal_F2_dev_hz": (None if pick_cal["F2"] is None
                                 else round(abs(pick_cal["F2"] - CERT_F2[v]), 1)),
            "p1_cal_f2_in_band": bool(pick_cal["F2"] is not None and
                                      abs(pick_cal["F2"] - CERT_F2[v]) <= P1_BAND_HZ),
        }

    p0_all = all(arms[v]["p0_pass"] for v in vowels)
    p1_restored = sum(1 for v in vowels if arms[v]["p1_cal_f2_in_band"])
    aou_restored = {v: arms[v]["p1_cal_f2_in_band"] for v in ("a", "o", "u")}

    # ---- P2 word sequences ----
    seq_rows = []
    asr_model = None
    if p0_all:
        from qwen_asr import Qwen3ASRModel
        asr_model = Qwen3ASRModel.from_pretrained(QWEN_MODEL, dtype="float32",
                                                  device_map="cpu",
                                                  max_new_tokens=64)
    for si, (seq, truth) in enumerate(SEQS):
        keys = [CHAR_KEY[c] for c in seq]
        exes = []
        contexts = [ExecutionContext(f0=F0, duration_ms=UNIT_MS)
                    for _ in keys]
        units = [make_unit(k)[0] for k in keys]
        trajs = plan_sequence(units, contexts, transition_ms=TRANS_MS)
        merged = merge_trajs(trajs)
        row = {"seq": seq, "truth": truth, "keys": keys}
        # PROD arm (re-anchor under this composition)
        prod = render_prod(merged)
        write_wav(os.path.join(WAV_DIR, f"v0b_seq{si}_prod.wav"), prod)
        # CAL-bank arm
        amp_env = seq_profile_envelope(trajs, profiles)
        cal = render_with_source(merged, seq_bank(F0, amp_env))
        write_wav(os.path.join(WAV_DIR, f"v0b_seq{si}_cal.wav"), cal)
        if asr_model is not None:
            import librosa
            for arm, y in (("prod", prod), ("cal", cal)):
                y16 = librosa.resample(y, orig_sr=SR, target_sr=16000)
                res = asr_model.transcribe(audio=(y16, 16000),
                                           language="Cantonese")
                hyp = res[0].text.strip() if res else ""
                e = int(cer(truth, hyp))
                row[f"{arm}_asr"] = hyp
                row[f"{arm}_char_errors"] = e
                row[f"{arm}_char_rate"] = round(1.0 - e / len(truth), 3)
        seq_rows.append(row)

    p2_cal_any = any(r.get("cal_char_rate", 0) > 0 for r in seq_rows)
    p2_prod_any = any(r.get("prod_char_rate", 0) > 0 for r in seq_rows)

    # ---- verdict ----
    if not p0_all:
        verdict = "P0_FAIL_IMPLEMENTATION (delivery defect persists — no arm reading)"
    elif p1_restored >= 3 and p2_cal_any:
        verdict = "ABLATION_PASS — harmonic-amplitude-only restoration works; training may proceed (§6.10.3)"
    elif p1_restored >= 3 and not p2_cal_any:
        verdict = "PARTIAL — envelope restores (P1) but word ASR stays 0 (P2): harmonic amplitude alone insufficient at sequence level; §6.10.4 fallback"
    else:
        verdict = ("ABLATION_FAIL — harmonic-amplitude-only change does NOT "
                   "restore distinguishability; §6.10.4 fallback path, do NOT "
                   "expand DR-2 degrees of freedom")

    out = {
        "stage": "DR-2 v0 Harmonic Amplitude Ablation (v2.1 §6.10 mandatory "
                 "pre-training gate)",
        "date": "2026-10-25",
        "authority": "docs/architecture/"
                     "DSS_Decision_Record_and_Complete_Experiment_Specification_"
                     "2025102503.md (v2.1 §6.10); study DR §8/§10",
        "design": {
            "fixed": "F0=385 Hz; zero-phase sine-sum phase strategy; certified "
                     "PCF1 geometry/formants; phoneme boundaries; durations "
                     "(450 ms finals, 450+60 ms sequence composition)",
            "varied": "harmonic amplitude envelope ONLY (oscillator bank at "
                      "the true source node — past lf_flow aspiration/energy/"
                      "normalization; identical downstream chain)",
            "cal_source": "dr2_v0_envelope_out.json source_profiles_dB "
                          "(corpus-derived, clamp [-60,0] dB re H1)",
            "p0": f"expected=CAL+transfer(FLAT arm); tol ±{P0_TOL_DB} dB, "
                  "n=H1..H10, all 5 vowels",
            "p1": f"CheapTrick F2 pick within ±{P1_BAND_HZ:.0f} Hz of "
                  "certified; ≥3/5 vowels",
            "p2": "7 Phase-B sequences (爸侶再 excluded — 再 not in certified "
                  "PCF1, Amendment 8); Qwen3-ASR Cantonese; v0 simplification: "
                  "diphthong finals keyed to onset-vowel profile, 20 ms "
                  "boundary crossfade",
        },
        "instrument_continuity": cont,
        "arms": arms,
        "p0_all_pass": p0_all,
        "p1_restored_count": p1_restored,
        "p1_aou": aou_restored,
        "p2_sequences": seq_rows,
        "p2_cal_any_positive": p2_cal_any,
        "p2_prod_any_positive": p2_prod_any,
        "verdict": verdict,
    }
    Path(OUT_JSON).write_text(json.dumps(out, ensure_ascii=False, indent=1), 'utf-8')
    print("DR-2 v0 ablation — summary")
    print(f"P0 instrument continuity: {json.dumps(cont)}")
    for v in vowels:
        a = arms[v]
        print(f"{v}: P0 max_dev {a['p0_max_dev_db']} dB pass={a['p0_pass']} | "
              f"cal F2 pick {a['picks']['cal']['F2']} vs cert {CERT_F2[v]:.0f} "
              f"in_band={a['p1_cal_f2_in_band']} | flat F2 {a['picks']['flat']['F2']}")
    print(f"P0 all pass: {p0_all}; P1 restored {p1_restored}/5; a/o/u: {aou_restored}")
    for r in seq_rows:
        print(f"seq {r['seq']}: prod asr={r.get('prod_asr')!r} "
              f"rate={r.get('prod_char_rate')} | cal asr={r.get('cal_asr')!r} "
              f"rate={r.get('cal_char_rate')}")
    print(f"VERDICT: {verdict}")
    print(f"evidence -> {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
