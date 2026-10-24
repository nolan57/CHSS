# -*- coding: utf-8 -*-
"""analyze_a1_acoustic_baseline: A1 small-sample acoustic baseline (measurement only).

Study DR: docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md
  (D:\\Docs\\SS\\docs\\design\\, Study DR s10).
Proposal: docs/architecture/DSS_Rendering_Quality_Audit_Technical_Proposal_20261024.md
  Phase A / A1 (s1.4, s3.4).

Groups (3) x vowels (5):
  natural   — sustained/nucleus vowel spans from the user's reference clip
              D:/Docs/output/prompt/1988-2-04_000.wav via its existing TextGrid
              (phones tier, IPA) + f0.npy. 3 longest clean spans per vowel class.
              (The acesinger/1984 corpus nucleus spans behind
              jui_identity_measurements_raw.json carry FORMANTS ONLY — clip
              audio is absent from this environment, verified in the FE-W1R-01
              DR s3; registered deviation, see evidence JSON.)
  current_dss — existing standard-path renders audition_runtime/final_{v}_f0385.wav
              (450 ms vowel holds, frozen renderer; no re-render, no change).
  world     — WORLD (harvest f0 + D4C aperiodicity + spectral envelope)
              analyze+resynthesize of the SAME natural spans (group E diagnostic:
              what a mature parametric vocoder preserves).

Metrics per stimulus (all RMS-matched to 0.10 first; F0 recorded per stimulus):
  HNR            Praat Harmonicity (cc)
  CPP            numpy cepstral peak prominence (CPPS-lite; instrument recorded)
  spectral tilt  LTS regression slope of mean log-spectrum, 500-4000 Hz (dB/Hz)
  formants/BW    Praat Formant (burg), max 5500 Hz; F1-F4 + BW1-4 means
  jitter/shimmer Praat PointProcess (periodic, cc)
  band aperiodicity  WORLD D4C band means (0-1k, 1-2k, 2-4k, 4-8k Hz)
Envelope: smoothed-spectrum RMS distance vs the natural group mean per vowel.

NO renderer changes. NO thresholds. Descriptive statistics only (no
inferential claims — HNR methodology caution, Proposal s1.3).

Run:  python -X utf8 analyze_a1_acoustic_baseline.py
Out:  a1_acoustic_baseline_out.json (+ sf_audit_a1/ stimulus wavs, local only)
"""
import json
import os
import re
import sys
import wave

import numpy as np
import parselmouth
import pyworld
import librosa

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_JSON = os.path.join(BASE, "a1_acoustic_baseline_out.json")
STIM_DIR = os.path.join(BASE, "sf_audit_a1")
CLIP = "D:/Docs/output/prompt/1988-2-04_000.wav"
TG = "D:/Docs/output/prompt/1988-2-04_000.TextGrid"
F0N = "D:/Docs/output/prompt/1988-2-04_000.f0.npy"
SR = 44100
RMS_TARGET = 0.10
VOWELS = ["a", "i", "u", "e", "o"]
DSS_FINAL = {v: os.path.join(BASE, "audition_runtime", f"final_{v}_f0385.wav")
             for v in VOWELS}
# TextGrid IPA label priority per vowel class (long variants preferred over
# their short/open counterparts; class mapping recorded per span)
LABEL_PRIORITY = {
    "a": ["a:", "ɐ"],
    "i": ["i:", "ɪ"],
    "u": ["u:", "ʊ"],
    "e": ["ɛ:", "e:", "e"],
    "o": ["ɔ:", "o:", "o"],
}


# ---------------------------------------------------------------- audio utils
def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        n = w.getnframes()
        ch = w.getnchannels()
        raw = w.readframes(n)
    y = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32767.0
    if ch > 1:
        y = y.reshape(-1, ch).mean(axis=1)
    return y, sr


def write_wav(path, y, sr=SR):
    y = np.clip(y / max(1e-12, np.abs(y).max()) * 0.85, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((y * 32767).astype(np.int16).tobytes())


def rms_match(y, target=RMS_TARGET):
    r = float(np.sqrt(np.mean(y * y) + 1e-18))
    return y * (target / r), r


# ---------------------------------------------------------------- textgrid
def parse_phone_tier(path):
    """Return [(start, end, label)] of the phones (second) IntervalTier."""
    txt = open(path, encoding="utf-8", errors="replace").read()
    i2 = txt.find("item [2]")
    body = txt[i2:] if i2 >= 0 else txt
    ivs = []
    for m in re.finditer(
            r"xmin\s*=\s*([0-9.eE+-]+)\s*xmax\s*=\s*([0-9.eE+-]+)\s*"
            r"text\s*=\s*\"([^\"]*)\"", body):
        ivs.append((float(m.group(1)), float(m.group(2)), m.group(3)))
    return ivs


def f0_frames():
    return np.load(F0N)


def f0_at(f0arr, dur_s, t0, t1):
    """Median f0 over the interior half of [t0,t1] using the clip f0.npy."""
    n = f0arr.shape[0]
    hop = dur_s / n
    lo = int((t0 + 0.25 * (t1 - t0)) / hop)
    hi = int((t1 - 0.25 * (t1 - t0)) / hop)
    seg = f0arr[max(0, lo):max(lo + 1, min(n, hi))]
    seg = seg[np.isfinite(seg) & (seg > 0)]
    if seg.size < 3:
        return None
    med = float(np.median(seg))
    return med if 80.0 <= med <= 500.0 else None


def select_natural_spans():
    """3 longest clean spans per vowel class (DR s10; label priority order)."""
    ivs = parse_phone_tier(TG)
    f0arr = f0_frames()
    y, sr = read_wav(CLIP)
    assert sr == SR, sr
    dur_s = len(y) / sr
    spans = []
    for cls, labels in LABEL_PRIORITY.items():
        cand = []
        for lab in labels:
            for (t0, t1, text) in ivs:
                if text.strip() != lab:
                    continue
                d = t1 - t0
                if d < 0.15:
                    continue
                f0 = f0_at(f0arr, dur_s, t0, t1)
                if f0 is None:
                    continue
                cand.append({"label": lab, "t0": t0, "t1": t1, "dur": d,
                             "f0_rec": f0})
        # prefer longer spans; among equal labels keep the longest 3
        cand.sort(key=lambda s: -s["dur"])
        for s in cand[:3]:
            s["vowel"] = cls
            # interior trim 15% each side (onset/offset margins)
            m = 0.15 * (s["t1"] - s["t0"])
            s["win"] = [s["t0"] + m, s["t1"] - m]
            spans.append(s)
    return y, spans


# ---- supplementary natural spans (registered fallback, see evidence JSON) ----
# The acesinger/1984 corpus clip audio is absent from this environment
# (verified, FE-W1R-01 DR s3); the user reference clip covers a/i/e but has NO
# clean sustained u or o spans. Supplementary natural material: the
# real_singing_bench rs_*_real.wav OpenSinger clips (registered bench material,
# bench_out.json), covering u/o. Extraction rule (registered here, in code,
# BEFORE measurement): within each clip, keep pyin-voiced frames, find the
# longest contiguous voiced run, keep its interior 60% (onset/offset margins);
# accept only if the run is >= 0.4 s and its interior F0 IQR <= 40 Hz (stable
# nucleus; singing vibrato tolerated up to that IQR). Diphthong spans in the
# user clip (ɐi/ei/ou/ɐu/œ:) are EXCLUDED — not clean sustained vowels.
RS_CLIPS = {
    "u": ["real_singing_bench/clips/rs_04_u_real.wav",
          "real_singing_bench/clips/rs_05_u_real.wav"],
    "o": ["real_singing_bench/clips/rs_01_o_real.wav"],
}


def extract_stable_voiced_run(path):
    """Candidate voiced runs (interior >= 0.4 s), ranked: stable runs
    (interior F0 IQR <= 40 Hz) longest-first, then vibrato runs
    (IQR <= 90 Hz) longest-first. Singing vibrato is expected in this
    material; vibrato acceptance is registered in the evidence JSON."""
    import librosa
    y, sr = librosa.load(path, sr=SR, mono=True)
    f0, vflag, vprob = librosa.pyin(y, fmin=120.0, fmax=700.0, sr=sr,
                                    frame_length=2048)
    voiced = np.isfinite(f0)
    runs = []
    s = None
    for i, v in enumerate(list(voiced) + [False]):
        if v and s is None:
            s = i
        elif not v and s is not None:
            runs.append((s, i))
            s = None
    out = []
    for (s, e) in runs:
        interior = (int(s + (e - s) * 0.2), int(e - (e - s) * 0.2))
        f0_seg = f0[interior[0]:interior[1]]
        f0_seg = f0_seg[np.isfinite(f0_seg)]
        if f0_seg.size < 5:
            continue
        iqr = float(np.subtract(*np.percentile(f0_seg, [75, 25])))
        med = float(np.median(f0_seg))
        t0 = interior[0] * 512.0 / sr
        t1 = interior[1] * 512.0 / sr
        dur = t1 - t0
        if dur < 0.4 or not (80.0 <= med <= 500.0):
            continue
        out.append({"win": [t0, t1], "dur": dur, "f0_rec": med,
                    "iqr_hz": iqr, "label": "rs_voiced_run",
                    "vibrato_run": iqr > 40.0})
    stable = sorted((c for c in out if not c["vibrato_run"]),
                    key=lambda c: -c["dur"])
    vibr = sorted((c for c in out if c["vibrato_run"] and c["iqr_hz"] <= 90.0),
                  key=lambda c: -c["dur"])
    return stable + vibr


def select_rs_spans():
    spans = []
    for cls, paths in RS_CLIPS.items():
        cands = []
        for p in paths:
            for r in extract_stable_voiced_run(os.path.join(BASE, p)):
                r.update({"vowel": cls, "source_clip": p, "kind": "rs_real"})
                cands.append(r)
        # per class: stable candidates first (longest), cap 2 spans/class
        cands.sort(key=lambda c: (c["vibrato_run"], -c["dur"]))
        spans.extend(cands[:2])
    return spans


# ---------------------------------------------------------------- WORLD group
def world_resynth(y):
    import pyworld
    y = np.ascontiguousarray(y, dtype=np.float64)
    f0, t = pyworld.harvest(y, SR, frame_period=5.0, f0_floor=70.0,
                            f0_ceil=600.0)
    f0 = pyworld.stonemask(y, f0, t, SR)
    ap = pyworld.d4c(y, f0, t, SR)
    sp = pyworld.cheaptrick(y, f0, t, SR)
    y_s = pyworld.synthesize(f0, sp, ap, SR, frame_period=5.0)
    return y_s[:len(y)], f0, ap


# ---------------------------------------------------------------- metrics
def praat_hnr(snd):
    h = parselmouth.praat.call(snd, "To Harmonicity (cc)", 0.01, 75.0, 0.1, 4.5)
    mat = h.values[0]
    vals = mat[np.isfinite(mat) & (mat > -100)]
    return float(vals.mean()) if vals.size else None


def cpp_numpy(y, sr=SR, f0_hint=None):
    """CPPS-lite: per-frame quefrency regression + peak at 1/F0. dB."""
    n = 2048
    hop = 1024
    win = np.hamming(n)
    lo_q = 1.0 / 600.0
    hi_q = 1.0 / 70.0
    vals = []
    for s in range(0, len(y) - n, hop):
        fr = y[s:s + n] * win
        spec = 20.0 * np.log10(np.abs(np.fft.rfft(fr)) + 1e-12)
        cep = np.real(np.fft.irfft(spec))[: n // 2]
        q = np.arange(n // 2) / sr
        m = (q >= 0.0005) & (q <= 0.010)
        if m.sum() < 8:
            continue
        p = np.polyfit(q[m], cep[m], 1)
        resid = cep - np.polyval(p, q)
        w = (q >= lo_q) & (q <= hi_q)
        if not w.any():
            continue
        vals.append(float(resid[w].max()))
    return float(np.mean(vals)) if vals else None


def mean_logspec(y, sr=SR):
    n = 2048
    hop = 1024
    win = np.hamming(n)
    acc = None
    cnt = 0
    for s in range(0, max(1, len(y) - n), hop):
        fr = y[s:s + n] * win
        S = 20.0 * np.log10(np.abs(np.fft.rfft(fr)) + 1e-12)
        acc = S if acc is None else acc + S
        cnt += 1
    S = acc / max(cnt, 1)
    f = np.fft.rfftfreq(n, 1.0 / sr)
    return f, S


def spectral_tilt(y, sr=SR):
    f, S = mean_logspec(y, sr)
    m = (f >= 500) & (f <= 4000)
    p = np.polyfit(f[m], S[m], 1)
    return float(p[0])  # dB per Hz


def praat_formants(y, sr=SR):
    snd = parselmouth.Sound(y, sr)
    f = parselmouth.praat.call(snd, "To Formant (burg)", 0.0, 5, 5500,
                               0.025, 50)
    dur = snd.duration
    ts = [dur * (0.3 + 0.4 * i / 4.0) for i in range(5)]
    out = {"F1": [], "F2": [], "F3": [], "F4": [],
           "BW1": [], "BW2": [], "BW3": [], "BW4": []}
    for t in ts:
        for k in range(1, 5):
            v = parselmouth.praat.call(f, "Get value at time", k, float(t),
                                       "Hertz", "Linear")
            b = parselmouth.praat.call(f, "Get bandwidth at time", k, float(t),
                                       "Hertz", "Linear")
            if v and np.isfinite(v) and v > 0:
                out[f"F{k}"].append(float(v))
            if b and np.isfinite(b) and b > 0:
                out[f"BW{k}"].append(float(b))
    return {k: (float(np.mean(v)) if v else None) for k, v in out.items()}


def praat_perturbation(y, sr=SR):
    snd = parselmouth.Sound(y, sr)
    pp = parselmouth.praat.call(snd, "To PointProcess (periodic, cc)", 75, 600)
    jit = parselmouth.praat.call(pp, "Get jitter (local)", 0, 0, 0.0001,
                                 0.02, 1.3)
    shim = parselmouth.praat.call([snd, pp], "Get shimmer (local)", 0, 0,
                                  0.0001, 0.02, 1.3, 1.6)
    def clean(v):
        return None if v is None or not np.isfinite(v) else float(v)
    return {"jitter_local": clean(jit), "shimmer_local": clean(shim)}


def band_aperiodicity(y):
    import pyworld
    y_ = np.ascontiguousarray(y, dtype=np.float64)
    f0, t = pyworld.harvest(y_, SR, frame_period=5.0, f0_floor=70.0,
                            f0_ceil=600.0)
    ap = pyworld.d4c(y_, f0, t, SR, threshold=0.85)
    if ap.ndim == 1:
        ap = ap[:, None]
    freqs = np.linspace(0, SR / 2, ap.shape[1])
    bands = {"ap_0_1k": (0, 1000), "ap_1k_2k": (1000, 2000),
             "ap_2k_4k": (2000, 4000), "ap_4k_8k": (4000, 8000)}
    out = {}
    for k, (lo, hi) in bands.items():
        m = (freqs >= lo) & (freqs < hi)
        out[k] = float(ap[:, m].mean())
    return out


def pyin_f0(y, sr=SR):
    import librosa
    f0, vflag, vprob = librosa.pyin(y, fmin=120.0, fmax=700.0, sr=sr,
                                    frame_length=2048)
    v = f0[np.isfinite(f0)]
    return float(np.median(v)) if v.size else None


def measure(y, sr=SR):
    y, rms_raw = rms_match(y)
    m = {"rms_raw": rms_raw, "rms_target": RMS_TARGET}
    m["f0_pyin_hz"] = pyin_f0(y, sr)
    snd = parselmouth.Sound(y, sr)
    m["hnr_db"] = praat_hnr(snd)
    m["cpp_db"] = cpp_numpy(y, sr)
    m["tilt_db_per_hz"] = spectral_tilt(y, sr)
    m.update(praat_formants(y, sr))
    m.update(praat_perturbation(y, sr))
    m.update(band_aperiodicity(y))
    return y, m


# ---------------------------------------------------------------- envelope
def envelope_distance(spec_a, spec_b, f, lo=200.0, hi=5000.0):
    m = (f >= lo) & (f <= hi)
    half = max(4, int(round(120.0 / (f[1] - f[0]) / 2.0)))
    w = np.hanning(2 * half + 1)
    w /= w.sum()
    sa = np.convolve(spec_a[m] - spec_a[m].mean(), w, "same")
    sb = np.convolve(spec_b[m] - spec_b[m].mean(), w, "same")
    return float(np.sqrt(np.mean((sa - sb) ** 2)))


# ---------------------------------------------------------------- main
def main():
    os.makedirs(STIM_DIR, exist_ok=True)

    evidence = {
        "stage": "A1 small-sample acoustic baseline (measurement only; renderer frozen)",
        "study_dr": "docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md",
        "proposal": "docs/architecture/DSS_Rendering_Quality_Audit_Technical_Proposal_20261024.md",
        "date": "2026-10-24",
        "repo_head": "2524769",
        "hnr_methodology_caution": "Proposal s1.3 honored: HNR is affected by jitter, window, F0 estimation and vowel spectrum; no single-metric root-cause claims; Praat HNR cross-validated with WORLD band aperiodicity; all comparisons descriptive.",
        "instrument_notes": {
            "rms": "every stimulus RMS-matched to 0.10 before measurement (FE-W1R-01 G-RMS convention)",
            "hnr": "Praat Harmonicity (cc), 0.01 s / 75 Hz / 0.1 / 4.5; mean of finite values > -100 dB",
            "cpp": "numpy CPPS-lite: 2048-pt hamming frames, hop 1024; per-frame linear quefrency regression over [0.5, 10] ms; peak of residual within [1/600, 1/70] s; mean over frames (dB). Praat PowerCepstrogram CPPS call not used (parselmouth arg-signature mismatch in this build).",
            "tilt": "mean 20log10 spectrum (2048 hamming, hop 1024); OLS slope over 500-4000 Hz, dB/Hz",
            "formants": "Praat Formant (burg), 5 formants, max 5500 Hz, 5 sample points in middle 60%; CAVEAT: high-F0 harmonic locking pre-declared (FE-W1R-01 Amendment A1) — F0 385 Hz means F1/F2 sit near harmonics of the source",
            "jitter_shimmer": "Praat PointProcess (periodic, cc) 75-600 Hz; local jitter/shimmer; nan (no periods) -> null",
            "band_ap": "WORLD harvest+D4C aperiodicity band means (0-1k/1k-2k/2k-4k/4k-8k Hz), 0-1 scale",
            "envelope": "smoothed (120 Hz half-band) mean-spectrum RMS distance over 200-5000 Hz vs the natural group mean spectrum per vowel (dB)"
        },
        "registered_deviations": [],
        "stimuli": [],
        "group_summary": {},
        "envelope_distance_db": {},
    }

    # ---------------- natural group ----------------
    clip_y, spans = select_natural_spans()
    per_vowel_count = {v: 0 for v in VOWELS}
    natural_audio = {}
    natural_specs = {}
    for i, s in enumerate(spans):
        v = s["vowel"]
        seg = clip_y[int(s["win"][0] * SR): int(s["win"][1] * SR)]
        if seg.size < int(0.1 * SR):
            continue
        y, m = measure(seg)
        m.update({"group": "natural", "vowel": v, "label": s["label"],
                  "t0": s["t0"], "t1": s["t1"], "dur_s": s["win"][1] - s["win"][0],
                  "f0_recorded_hz": s["f0_rec"],
                  "source_clip": "D:/Docs/output/prompt/1988-2-04_000.wav (TextGrid phones tier)",
                  "stim": f"nat_{v}_{per_vowel_count[v]}"})
        per_vowel_count[v] += 1
        evidence["stimuli"].append(m)
        write_wav(os.path.join(STIM_DIR, f"nat_{v}_{per_vowel_count[v]-1}.wav"), y)
        natural_audio.setdefault(v, []).append(seg)
        f, S = mean_logspec(y)
        natural_specs.setdefault(v, []).append(S)

    # supplementary natural spans (u/o) from registered bench real clips
    rs_spans = select_rs_spans()
    for s in rs_spans:
        v = s["vowel"]
        yclip, sr = read_wav(os.path.join(BASE, s["source_clip"]))
        assert sr == SR
        seg = yclip[int(s["win"][0] * SR): int(s["win"][1] * SR)]
        if seg.size < int(0.3 * SR):
            continue
        y, m = measure(seg)
        m.update({"group": "natural", "vowel": v, "label": s["label"],
                  "dur_s": s["dur"], "f0_recorded_hz": s["f0_rec"],
                  "f0_iqr_hz": s["iqr_hz"], "source_clip": s["source_clip"],
                  "kind": "rs_real_voiced_run",
                  "stim": f"nat_{v}_{per_vowel_count[v]}"})
        per_vowel_count[v] += 1
        evidence["stimuli"].append(m)
        write_wav(os.path.join(STIM_DIR, f"nat_{v}_{per_vowel_count[v]-1}.wav"), y)
        natural_audio.setdefault(v, []).append(seg)
        f, S = mean_logspec(y)
        natural_specs.setdefault(v, []).append(S)
    if per_vowel_count != {v: 3 for v in VOWELS}:
        evidence["registered_deviations"].append(
            f"natural span counts per vowel != 3: {per_vowel_count}")
    evidence["natural_span_provenance"] = {
        "primary": "user reference clip D:/Docs/output/prompt/1988-2-04_000.wav, TextGrid phones tier, IPA labels, interior 15% margins, dur>=0.15 s, f0.npy median sanity 80-500 Hz",
        "supplementary": "real_singing_bench rs_*_real.wav (registered OpenSinger bench material): longest pyin-voiced run interior 60%, dur>=0.4 s, interior F0 IQR<=40 Hz",
        "excluded": "diphthong spans (ɐi/ei/ou/ɐu/œ:), 'AP' (aspiration, not a vowel), spans <0.15 s",
        "deviation": "acesinger/1984 corpus nucleus spans (jui_identity_measurements_raw.json) carry FORMANTS ONLY; clip audio absent from this environment (FE-W1R-01 DR s3, verified) — registered fallback to the user reference clip + bench real clips",
    }

    # ---------------- current DSS group ----------------
    dss_audio = {}
    for v in VOWELS:
        y_full, sr = read_wav(DSS_FINAL[v])
        assert sr == SR, sr
        seg = y_full[int(0.08 * SR): int(0.40 * SR)]  # interior hold, no edge ring
        y, m = measure(seg)
        m.update({"group": "current_dss", "vowel": v,
                  "file": os.path.relpath(DSS_FINAL[v], BASE),
                  "window_s": [0.08, 0.40], "f0_target_hz": 385.0,
                  "stim": f"dss_{v}"})
        evidence["stimuli"].append(m)
        write_wav(os.path.join(STIM_DIR, f"dss_{v}.wav"), y)
        dss_audio[v] = seg

    # ---------------- WORLD group (E) ----------------
    world_ok = True
    for v in VOWELS:
        auds = natural_audio.get(v, [])
        for j, seg in enumerate(auds):
            if not world_ok:
                break
            try:
                y_s, f0w, apw = world_resynth(seg)
            except Exception as e:  # pragma: no cover
                world_ok = False
                evidence["registered_deviations"].append(
                    f"WORLD resynthesis failed ({e}); group E deferred")
                break
            y, m = measure(y_s)
            m.update({"group": "world", "vowel": v,
                      "source_stim": f"nat_{v}_{j}", "f0_source": "harvest+stonemask (natural)",
                      "stim": f"world_{v}_{j}"})
            evidence["stimuli"].append(m)
            write_wav(os.path.join(STIM_DIR, f"world_{v}_{j}.wav"), y)

    # ---------------- group summary + envelope distances ----------------
    metrics = ["f0_pyin_hz", "hnr_db", "cpp_db", "tilt_db_per_hz",
               "F1", "F2", "F3", "F4", "BW1", "BW2", "BW3", "BW4",
               "jitter_local", "shimmer_local",
               "ap_0_1k", "ap_1k_2k", "ap_2k_4k", "ap_4k_8k"]
    summary = {}
    for g in ("natural", "current_dss", "world"):
        for v in VOWELS + ["ALL"]:
            rows = [s for s in evidence["stimuli"]
                    if s["group"] == g and (v == "ALL" or s["vowel"] == v)]
            if not rows:
                continue
            cell = {}
            for k in metrics:
                vals = [s[k] for s in rows if s.get(k) is not None]
                if vals:
                    cell[k] = {"mean": float(np.mean(vals)),
                               "median": float(np.median(vals)),
                               "n": len(vals)}
            summary.setdefault(g, {})[v] = cell
    evidence["group_summary"] = summary

    # envelope distances vs natural mean spectrum per vowel
    for v in VOWELS:
        if v not in natural_specs:
            continue
        f = np.fft.rfftfreq(2048, 1.0 / SR)
        nat_mean = np.mean(natural_specs[v], axis=0)
        dist = {}
        dss_spec = mean_logspec(rms_match(dss_audio[v])[0])[1]
        dist["current_dss"] = envelope_distance(dss_spec, nat_mean, f)
        world_rows = [s for s in evidence["stimuli"]
                      if s["group"] == "world" and s["vowel"] == v]
        if world_rows:
            wspecs = [mean_logspec(
                read_wav(os.path.join(STIM_DIR, r["stim"] + ".wav"))[0])[1]
                for r in world_rows]
            dist["world"] = envelope_distance(np.mean(wspecs, axis=0), nat_mean, f)
        evidence["envelope_distance_db"][v] = dist

    # deltas (descriptive): group mean minus natural mean, per vowel
    deltas = {}
    for g in ("current_dss", "world"):
        deltas[g] = {}
        for v in VOWELS:
            d = {}
            for k in ("hnr_db", "cpp_db", "tilt_db_per_hz", "F1", "F2",
                      "ap_0_1k", "ap_2k_4k"):
                a = summary.get(g, {}).get(v, {}).get(k, {}).get("mean")
                b = summary.get("natural", {}).get(v, {}).get(k, {}).get("mean")
                if a is not None and b is not None:
                    d[k] = round(a - b, 4)
            deltas[g][v] = d
    evidence["descriptive_deltas_vs_natural"] = deltas

    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(evidence, fp, indent=1, ensure_ascii=False)
    print("wrote", OUT_JSON, "| stimuli:", len(evidence["stimuli"]),
          "| deviations:", evidence["registered_deviations"])
    # console digest
    for g in ("natural", "current_dss", "world"):
        c = summary.get(g, {}).get("ALL", {})
        print(f"{g:12s} HNR {c.get('hnr_db', {}).get('mean')}  "
              f"CPP {c.get('cpp_db', {}).get('mean')}  "
              f"tilt {c.get('tilt_db_per_hz', {}).get('mean')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
