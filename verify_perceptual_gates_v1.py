# -*- coding: utf-8 -*-
"""verify_perceptual_gates_v1: signal gates for the Perceptual-Gated loop.

Implements the signal half of docs/engineering/"Perceptual-Gated Synthesis
Loop Technical Specification.md" (sections 6-8) on real rendered material:

  pressed / breathiness / tail truncation / coda integrity /
  tone contour fidelity / tone-melody coherence.  Overall naturalness is
  LISTENER class and never gets a signal gate (spec 3.1).

Every gate is ADVISORY + PENDING_CALIBRATION: it produces evidence and a
recommendation, never blocks promotion (spec 2.6, 5.4).  UNMEASURABLE is a
first-class outcome (spec 6) and routes to manual review; NOT_APPLICABLE
means the material has no targets for the dimension.

Instrumentation notes
---------------------
* F0: librosa pyin, identical instrument on reference and candidate.
* Render<->reference alignment: DTW on the voiced-F0 sequences; TextGrid
  phone/word boundaries (reference time) are mapped into render time
  through the DTW path, so coda windows and per-token directions are
  measured in render time without assuming a locked timeline.
* Entering-tone syllables come from the phones tier (coda in {p,t,k}).
* Lexical tone labels are the standard jyutping readings of the 月定012
  lyric line -- provenance recorded, to be re-anchored to the yue_identity
  registry (PENDING; coherence/tone gates stay ADVISORY either way).
* Directionality is declared per dimension (spec 5.1); thresholds are null
  while PENDING_CALIBRATION; summary scalars carry bootstrap CIs.

Run:  python -X utf8 verify_perceptual_gates_v1.py
      (writes verify_perceptual_gates_v1_out.json next to this script)
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import librosa
import numpy as np
from scipy.linalg import solve_toeplitz

from listening_protocol import PROTOCOL_VERSION, SCHEMA_VERSION, measure_loudness, read_wav


def sha16_file(p: str) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]

OUT = Path("verify_perceptual_gates_v1_out.json")
SEED = 20261103
SR = 44100
HOP = 512
FMIN, FMAX = 100.0, 800.0

REFERENCE_WAV = "yueding_012_data/yueding_441_012.wav"
TEXTGRID = "yueding_012_data/yueding_441_012.TextGrid"
MATERIAL = [
    ("reference_real", REFERENCE_WAV, "reference"),
    ("render_baseline", "yueding_012_render/blind_song_render/blind_a_baseline.wav", "render"),
    ("render_p1_legacy", "yueding_012_render/blind_pressed_render/p1_legacy_baseline.wav", "render"),
    ("render_p2_tefix", "yueding_012_render/blind_pressed_render/p2_tefix.wav", "render"),
    ("render_p3_legacy_tail", "yueding_012_render/blind_pressed_render/p3_legacy_tail.wav", "render"),
    ("render_p4_tefix_tail", "yueding_012_render/blind_pressed_render/p4_tefix_tail.wav", "render"),
]

# jyutping tone of each lyric token (月定012: 明日天地只恐怕認不出自己).
# provenance: standard jyutping readings; PENDING re-anchor to yue registry.
TOKEN_TONES = {"明": 4, "日": 6, "天": 1, "地": 6, "只": 2, "恐": 2,
               "怕": 3, "認": 6, "不": 1, "出": 1, "自": 6, "己": 2}
TONE_DIRECTION = {1: "level", 2: "rise", 3: "level",
                  4: "fall", 5: "rise", 6: "level"}
ENTERING_CODAS = ("p", "t", "k")


# --------------------------------------------------------------------------
def boot_ci(vals: list[float], n: int = 400) -> list[float] | None:
    rng = np.random.default_rng(SEED)
    v = np.asarray([x for x in vals if x is not None and np.isfinite(x)], float)
    if v.size < 3:
        return None
    idx = rng.integers(0, v.size, (n, v.size))
    means = v[idx].mean(axis=1)
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


def parse_textgrid(path: str) -> tuple[list[dict], list[dict]]:
    """Minimal parser for the two-interval-tier TextGrid (words, phones)."""
    txt = Path(path).read_text(encoding="utf-8")
    tiers = re.split(r"item \[\d+\]:", txt)[1:]
    words, phones = [], []
    for tier in tiers:
        name = re.search(r'name = "(\w+)"', tier)
        ivs = re.findall(
            r'xmin = ([\d.eE+-]+)\s*\n\s*xmax = ([\d.eE+-]+)\s*\n\s*text = "([^"]*)"',
            tier.replace("\r", ""))
        rows = [{"t0": float(a), "t1": float(b), "label": c} for a, b, c in ivs]
        if name and name.group(1) == "words":
            words = rows
        else:
            phones = rows
    return words, phones


def rms_envelope(y: np.ndarray, sr: int, win_s: float = 0.01) -> tuple[np.ndarray, np.ndarray]:
    win = max(1, int(win_s * sr))
    hop = win
    n = (len(y) - win) // hop + 1
    if n < 2:
        return np.empty(0), np.empty(0)
    idx = np.arange(n) * hop
    frames = np.lib.stride_tricks.sliding_window_view(y, win)[::hop][:n]
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    return idx / sr + win_s / 2, 20.0 * np.log10(rms + 1e-12)


def slope_db_per_s(t: np.ndarray, db: np.ndarray) -> float | None:
    if t.size < 4:
        return None
    k = np.polyfit(t, db, 1)[0]
    return float(k)


def extract_f0(y: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray, float]:
    f0, vflag, vprob = librosa.pyin(y, sr=sr, fmin=FMIN, fmax=FMAX,
                                    frame_length=1024, hop_length=HOP)
    f0 = np.asarray(f0, float)
    voiced = np.asarray(vflag, bool) & np.isfinite(f0)
    ratio = float(voiced.mean()) if f0.size else 0.0
    return f0, voiced, ratio


def dtw_map(ref_f0: np.ndarray, ref_v: np.ndarray, cand_f0: np.ndarray,
            cand_v: np.ndarray) -> dict:
    """DTW over voiced F0; returns aligned pairs + a time warp ref->cand."""
    ri = np.where(ref_v)[0]
    ci = np.where(cand_v)[0]
    if ri.size < 10 or ci.size < 10:
        return {"ok": False, "reason": "voiced frames insufficient"}
    lr = np.log(ref_f0[ri])
    lc = np.log(cand_f0[ci])
    D, wp = librosa.sequence.dtw(lr[None, :], lc[None, :], metric="euclidean")
    pairs = [(int(ri[i]), int(ci[j])) for i, j in wp[::-1]]
    return {"ok": True, "pairs": pairs,
            "ref_idx": ri, "cand_idx": ci}


def warp_time(ref_t: float, pairs: list[tuple[int, int]], sr: int) -> float:
    """Map a reference-time point into candidate time via the DTW path."""
    fr = int(round(ref_t * sr / HOP))
    best, bestc = None, 10 ** 9
    for i, j in pairs:
        d = abs(i - fr)
        if d < bestc:
            bestc, best = d, j
    return best * HOP / sr


def hnr_frame(y: np.ndarray, sr: int, lag: int) -> float | None:
    """Praat-style HNR from the normalized autocorrelation peak at the
    pitch period (r_t > 0 => HNR = 10*log10(r/(1-r)), capped at 40 dB)."""
    if lag < 16 or lag >= len(y) - 1:
        return None
    x = y - y.mean()
    den = float(x @ x)
    if den < 1e-9:
        return None
    seg = x[: len(x) - lag]
    r = float(x[lag:] @ seg) / den
    if r <= 0.05:
        return -10.0
    r = min(r, 0.9901)
    return float(10.0 * np.log10(r / (1.0 - r)))


def spectral_tilt_db(y: np.ndarray, sr: int) -> float:
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=len(y) // 4)) ** 2
    f = librosa.fft_frequencies(sr=sr, n_fft=1024)
    band = (f >= 100) & (f <= 5000)
    P = S[band].mean(axis=1)
    fb = f[band]
    m = P > 1e-12
    if m.sum() < 5:
        return 0.0
    return float(np.polyfit(fb[m] / 1000.0, 10 * np.log10(P[m]), 1)[0])


def formants_lpc(y: np.ndarray, sr: int) -> tuple[float | None, float | None]:
    if len(y) < int(0.02 * sr):
        return None, None
    y = y - y.mean()
    y = y / (np.abs(y).max() + 1e-9)
    try:
        # autocorrelation LPC (scipy.signal.lpc unavailable in this env)
        order = int(2 + sr / 1000) * 2
        seg = y[: int(0.025 * sr)] if len(y) > int(0.025 * sr) else y
        x = seg - seg.mean()
        ac = np.correlate(x, x, "full")[len(x) - 1:]
        ac = ac / (ac[0] + 1e-12)
        if ac[0] < 1e-9 or ac.size < order + 1:
            return None, None
        coef = solve_toeplitz(ac[:order], -ac[1:order + 1])
        a = np.concatenate(([1.0], coef))
        rts = np.roots(a)
        rts = rts[np.abs(rts) < 1.0]
        ang = np.angle(rts) * sr / (2 * np.pi)
        bw = -np.log(np.abs(rts) + 1e-9) * sr / np.pi
        cand = [(f, b) for f, b in zip(ang, bw)
                if 200 < f < 1000 and b < 400]
        cand.sort(key=lambda z: z[0])
        f1 = cand[0][0] if cand else None
        f2c = [(f, b) for f, b in zip(ang, bw)
               if 700 < f < 2500 and b < 500]
        f2c.sort(key=lambda z: z[0])
        f2 = f2c[0][0] if f2c else None
        return (float(f1) if f1 else None, float(f2) if f2 else None)
    except Exception:
        return None, None


# --------------------------------------------------------------------------
def main() -> int:
    t_start = datetime.now(timezone.utc)
    rng = np.random.default_rng(SEED)

    words, phones = parse_textgrid(TEXTGRID)
    tok_words = [w for w in words if w["label"] not in ("SP", "AP")]

    # entering-tone syllables (checked): word whose phones end in p/t/k
    entering: list[dict] = []
    for w in tok_words:
        ph = [p for p in phones if p["t0"] >= w["t0"] - 1e-4
              and p["t1"] <= w["t1"] + 1e-4]
        if ph and ph[-1]["label"].strip("ʰː:")[-1:] in ENTERING_CODAS:
            entering.append({"word": w, "coda": ph[-1]["label"],
                             "vowel": ph[-2] if len(ph) > 1 else None})

    # ---- load + F0 for all material --------------------------------------
    audio, f0s, loud = {}, {}, {}
    for name, wav, role in MATERIAL:
        y, sr = read_wav(Path(wav))
        if sr != SR:
            import scipy.signal as ss
            g = np.gcd(sr, SR)
            y = ss.resample_poly(y, SR // g, sr // g)
            sr = SR
        audio[name] = y
        f0s[name] = extract_f0(y, SR)
        loud[name] = measure_loudness(y, SR)
    ref = "reference_real"
    ref_f0, ref_v, _ = f0s[ref]

    # ---- DTW alignment ref -> each render (populated before use) ---------
    dtw_cache.clear()
    for name, wav, role in MATERIAL:
        if name == ref:
            continue
        dtw_cache[name] = dtw_map(ref_f0, ref_v, f0s[name][0], f0s[name][1])
        if not dtw_cache[name]["ok"]:
            print(f"  alignment FAILED for {name}: {dtw_cache[name]['reason']}")

    # ---- per-item signal extraction --------------------------------------
    items_out: dict[str, dict] = {}
    for name, wav, role in MATERIAL:
        y = audio[name]
        f0, vflag, vrate = f0s[name]
        t_f0 = np.arange(f0.size) * HOP / SR
        rec: dict = {"wav": wav, "role": role,
                     "loudness": loud[name],
                     "f0_voiced_ratio": round(vrate, 3),
                     "f0_median_hz": (None if not vflag.any()
                                      else round(float(np.median(f0[vflag])), 1))}
        # voiced-frame signal pool (subsample for speed)
        vi = np.where(vflag)[0]
        sub = vi[:: max(1, vi.size // 800)] if vi.size else vi

        # -- pressed / breathiness frame pool (HNR, tilt) ------------------
        hnr_vals, tilt_vals, jit_pairs, sh_pairs = [], [], [], []
        rms_t, rms_db = rms_envelope(y, SR)
        frame_len = 1024
        for i in sub:
            s = i * HOP
            seg = y[s: s + frame_len]
            if seg.size < frame_len:
                continue
            lag = int(round(sr / f0[i]))
            h = hnr_frame(seg, sr, lag)
            if h is not None:
                hnr_vals.append(h)
            tilt_vals.append(spectral_tilt_db(seg, SR))
        med_f0 = float(np.median(f0[vflag])) if vflag.any() else None
        if med_f0 and med_f0 > 0:
            pc = 100 * np.diff(f0[vi]) / f0[vi][:-1]
            jit_pairs = np.abs(pc).tolist()          # % period-to-period
            env = rms_db
            te = np.interp(t_f0[vi], rms_t, env)
            sh_pairs = (np.abs(np.diff(te))).tolist()  # dB frame-to-frame
        rec["pressed"] = {
            "hnr_db_median": round(float(np.median(hnr_vals)), 2) if hnr_vals else None,
            "spectral_tilt_db_per_khz": round(float(np.median(tilt_vals)), 2) if tilt_vals else None,
            "jitter_pct_median": round(float(np.median(jit_pairs)), 3) if jit_pairs else None,
            "shimmer_db_median": round(float(np.median(sh_pairs)), 3) if sh_pairs else None,
            "n_frames": len(hnr_vals)}
        rec["breathiness"] = {
            "hnr_db_median": rec["pressed"]["hnr_db_median"],
            "spectral_tilt_db_per_khz": rec["pressed"]["spectral_tilt_db_per_khz"],
            "f0_reliability": round(vrate, 3)}
        rec["breathiness"]["status"] = (
            "OK" if vrate >= 0.30 else "UNMEASURABLE(f0 unreliable)")

        # -- tail truncation: per-word final-250 ms RMS slope (dB/s) -------
        tails = []
        if name == ref or dtw_cache[name].get("ok", False):
            for w in tok_words:
                t1c = warp_time(w["t1"], dtw_cache[name]["pairs"], SR) if name != ref else w["t1"]
                t0c = warp_time(w["t0"], dtw_cache[name]["pairs"], SR) if name != ref else w["t0"]
                span = t1c - t0c
                if span <= 0.12 or not rms_t.size:
                    continue
                m = (rms_t >= t1c - 0.25) & (rms_t <= t1c - 0.02)
                if m.sum() < 4:
                    continue
                sl = slope_db_per_s(rms_t[m], rms_db[m])
                if sl is not None:
                    tails.append({"token": w["label"], "slope_db_s": round(sl, 1)})
        rec["tail"] = {"per_token": tails}

        # -- coda integrity (entering-tone syllables) ----------------------
        codas = []
        if name != ref and not dtw_cache[name].get("ok", False):
            codas = [{"status": "UNMEASURABLE",
                      "reason": "DTW alignment failed"}]
        for e in (entering if (name == ref or dtw_cache[name].get("ok", False))
                  else []):
            w = e["word"]
            t1c = warp_time(w["t1"], dtw_cache[name]["pairs"], SR) if name != ref else w["t1"]
            t0c = warp_time(w["t0"], dtw_cache[name]["pairs"], SR) if name != ref else w["t0"]
            dur = t1c - t0c
            if dur < 0.08 or not rms_t.size:
                codas.append({"token": w["label"], "status": "UNMEASURABLE",
                              "reason": "mapped syllable too short"})
                continue
            m_close = (rms_t >= t1c - min(0.08, dur / 3)) & (rms_t <= t1c - 0.005)
            m_floor = (rms_t >= t1c - 0.05) & (rms_t <= t1c)
            m_burst = (rms_t > t1c + 0.002) & (rms_t <= t1c + 0.032)
            close_slope = slope_db_per_s(rms_t[m_close], rms_db[m_close]) if m_close.sum() >= 4 else None
            floor_db = float(rms_db[m_floor].min()) if m_floor.any() else None
            burst_db = float(rms_db[m_burst].max()) if m_burst.any() else None
            rec_f1 = rec_f2 = None
            if e["vowel"]:
                v_t0c = warp_time(e["vowel"]["t0"], dtw_cache[name]["pairs"], SR) if name != ref else e["vowel"]["t0"]
                s0 = int((t1c - 0.03) * SR)
                s1 = int(t1c * SR)
                if 0 <= s0 < s1 <= len(y):
                    rec_f1, rec_f2 = formants_lpc(y[s0:s1], SR)
            codas.append({"token": w["label"], "coda": e["coda"],
                          "dur_s": round(dur, 3),
                          "closure_slope_db_s": (round(close_slope, 1)
                                                 if close_slope is not None else None),
                          "floor_db": (round(floor_db, 1) if floor_db is not None else None),
                          "burst_excess_db": (round(burst_db - floor_db, 2)
                                              if burst_db is not None and floor_db is not None else None),
                          "vowel_end_f1_hz": (round(rec_f1, 1) if rec_f1 else None),
                          "vowel_end_f2_hz": (round(rec_f2, 1) if rec_f2 else None),
                          "status": "OK"})
        rec["coda"] = {"per_syllable": codas,
                       "n_targets": len(entering)}

        # -- tone contour (DTW-RMSE / corr / register) ----------------------
        if name == ref:
            rec["tone"] = {"status": "REFERENCE"}
        else:
            dm = dtw_cache[name]
            if not dm["ok"]:
                rec["tone"] = {"status": "UNMEASURABLE", "reason": dm["reason"]}
            else:
                pr = [(ref_f0[i], f0[j]) for i, j in dm["pairs"]]
                a = np.array([p[0] for p in pr])
                b = np.array([p[1] for p in pr])
                rmse = float(np.sqrt(((a - b) ** 2).mean()))
                mean_ref = float(np.median(ref_f0[ref_v]))
                r = float(np.corrcoef(np.log(a), np.log(b))[0, 1])
                span_r = np.percentile(ref_f0[ref_v], [10, 90])
                span_c = np.percentile(f0[vflag], [10, 90]) if vflag.any() else None
                rec["tone"] = {
                    "status": "OK",
                    "dtw_rmse_hz": round(rmse, 2),
                    "dtw_rmse_pct_of_ref_mean": round(100 * rmse / mean_ref, 2),
                    "f0_corr_log": round(r, 4),
                    "register_span_ref_hz": [round(float(span_r[0]), 1), round(float(span_r[1]), 1)],
                    "register_span_hz": ([round(float(span_c[0]), 1), round(float(span_c[1]), 1)]
                                         if span_c is not None else None),
                    "register_compression_pct": (round(100 * (1 - (span_c[1] - span_c[0]) / (span_r[1] - span_r[0])), 1)
                                                 if span_c is not None else None),
                    "n_pairs": len(pr)}
        items_out[name] = rec

    # coherence (needs ref-vs-render per token) computed after the loop
    coherence = {"dimension": "tone_melody_coherence",
                 "gate_class": "ADVISORY",
                 "calibration_status": "PENDING_CALIBRATION",
                 "level": "phrase/line (does not block single syllables, spec 8.3)",
                 "operational_definition": {
                     "direction": "sign of linear F0 slope (cents/s) over the DTW-mapped token span",
                     "magnitude_ratio": "render excursion / reference excursion in cents over the token span (v0 definition, PENDING_FINALIZATION)"},
                 "per_item": {}}
    for name, wav, role in MATERIAL:
        if name == ref or not dtw_cache[name]["ok"]:
            continue
        f0 = f0s[name][0]
        t_cand = np.arange(f0.size) * HOP / SR
        t_ref = np.arange(ref_f0.size) * HOP / SR
        rows = []
        for w in tok_words:
            tone = TOKEN_TONES.get(w["label"])
            if tone is None:
                continue
            lex_dir = TONE_DIRECTION[tone]
            t0c = warp_time(w["t0"], dtw_cache[name]["pairs"], SR)
            t1c = warp_time(w["t1"], dtw_cache[name]["pairs"], SR)
            sel = (t_cand >= t0c) & (t_cand <= t1c) & f0s[name][1]
            selr = (t_ref >= w["t0"]) & (t_ref <= w["t1"]) & ref_v
            if sel.sum() < 4 or selr.sum() < 4:
                rows.append({"token": w["label"], "status": "UNMEASURABLE"})
                continue
            def exc(sel, f, tgrid):
                c = 1200 * np.log(f[sel] / np.median(f[sel]))
                t = tgrid[sel]
                return float(np.polyfit(t, c, 1)[0]), float(c.max() - c.min())
            s_c, ex_c = exc(sel, f0, t_cand)
            s_r, ex_r = exc(selr, ref_f0, t_ref)
            rows.append({"token": w["label"], "lexical_tone": tone,
                         "lexical_direction": lex_dir,
                         "render_dir_sign": "rise" if s_c > 20 else ("fall" if s_c < -20 else "level"),
                         "ref_dir_sign": "rise" if s_r > 20 else ("fall" if s_r < -20 else "level"),
                         "render_excursion_cents": round(ex_c, 1),
                         "ref_excursion_cents": round(ex_r, 1),
                         "magnitude_ratio": (round(ex_c / ex_r, 2) if ex_r > 5 else None),
                         "status": "OK"})
        ok_rows = [r for r in rows if r["status"] == "OK"]
        dir_ok = sum(1 for r in ok_rows
                     if r["render_dir_sign"] == r["ref_dir_sign"])
        coherence["per_item"][name] = {
            "rows": rows,
            "direction_consistency": round(dir_ok / len(ok_rows), 3) if ok_rows else None,
            "n_tokens": len(ok_rows)}
    gates_out = build_gate_records(items_out, coherence, entering)

    out = {"schema_version": SCHEMA_VERSION,
           "protocol_version": PROTOCOL_VERSION,
           "spec": "docs/engineering/Perceptual-Gated Synthesis Loop "
                   "Technical Specification.md (sections 6-8)",
           "generated_utc": t_start.isoformat(),
           "seed": SEED,
           "material": [{"name": n, "wav": w, "role": r,
                         "sha16": sha16_file(w)} for n, w, r in MATERIAL],
           "alignment": {"method": "DTW on voiced pyin F0; TextGrid "
                                   "boundaries mapped ref->render via DTW path",
                         "sr": SR, "hop": HOP},
           "gates": gates_out,
           "notes": ["All gates ADVISORY + PENDING_CALIBRATION; evidence "
                     "only, never blocks promotion.",
                     "naturalness = LISTENER class, no signal gate (spec 3.1).",
                     "lexical tone labels: jyutping readings of 月定012 "
                     "lyric, PENDING re-anchor to yue_identity registry."]}
    Path(OUT).write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"wrote {OUT}")
    for g in gates_out:
        print(f"  {g['dimension']:<24} {g['gate_class']:<9} "
              f"{g['calibration_status']:<22} status={g['status']}")
    return 0


def build_gate_records(items_out, coherence, entering) -> list[dict]:
    """Assemble per-dimension gate records with directionality + CIs."""
    gates = []

    def gate(dim, directionality, per_item, summary, status, note=None):
        gates.append({"dimension": dim, "gate_class": "ADVISORY",
                      "calibration_status": "PENDING_CALIBRATION",
                      "status": status,
                      "directionality": directionality,
                      "threshold": None,
                      "threshold_note": "PENDING_CALIBRATION - advisory "
                                        "evidence only (spec 5.4)",
                      "per_item": per_item,
                      "summary": summary,
                      "note": note})

    # pressed / breathiness (song-level medians, bootstrap over items)
    for dim, key in (("pressed_phonation", "pressed"),
                     ("breathiness", "breathiness")):
        per_item = {n: r[key] for n, r in items_out.items() if key in r}
        hnr = [v["hnr_db_median"] for v in per_item.values()
               if v.get("hnr_db_median") is not None]
        gate(dim, {"hnr_db_median": "two-sided (lower may indicate "
                                    "breathiness, higher may indicate pressed)",
                   "spectral_tilt_db_per_khz": "two-sided"},
             per_item,
             {"hnr_db_median_items": hnr,
              "hnr_ci95": boot_ci(hnr)},
             "EVIDENCE_ONLY")

    # tail truncation: render vs reference slope deviation per token
    tail_rows = []
    ref_tails = {r["token"]: r["slope_db_s"]
                 for r in items_out["reference_real"]["tail"]["per_token"]}
    for n, r in items_out.items():
        if n == "reference_real" or "tail" not in r:
            continue
        for row in r["tail"]["per_token"]:
            base = ref_tails.get(row["token"])
            tail_rows.append({"item": n, "token": row["token"],
                              "render_slope_db_s": row["slope_db_s"],
                              "ref_slope_db_s": base,
                              "deviation_db_s": (round(row["slope_db_s"] - base, 1)
                                                 if base is not None else None)})
    devs = [r["deviation_db_s"] for r in tail_rows
            if r["deviation_db_s"] is not None]
    gate("tail_truncation",
         {"deviation_db_s": "upper-bound (positive = render decays less / "
                            "swells into word-ends vs reference)"},
         {"per_token": tail_rows},
         {"n_pairs": len(devs), "deviation_mean_db_s": round(float(np.mean(devs)), 1) if devs else None,
          "deviation_max_db_s": round(float(np.max(devs)), 1) if devs else None,
          "deviation_ci95": boot_ci(devs)},
         "EVIDENCE_ONLY" if devs else "UNMEASURABLE")

    # coda integrity
    all_coda = []
    for n, r in items_out.items():
        for c in r["coda"]["per_syllable"]:
            all_coda.append({"item": n, **c})
    n_ok = sum(1 for c in all_coda if c.get("status") == "OK")
    bursts = [c["burst_excess_db"] for c in all_coda
              if c.get("burst_excess_db") is not None]
    gate("entering_tone_coda_integrity",
         {"duration_ratio": "two-sided",
          "closure_slope_db_s": "lower-bound (spec suggests >= 70 % of ref)",
          "burst_excess_db": "upper-bound (spec suggests < floor + 3 dB)",
          "vowel_end_f1_f2": "two-sided"},
         {"per_syllable": all_coda,
          "n_entering_targets": len(entering),
          "coda_place_classifier": "NOT_BUILT (open dependency, spec 8.1)"},
         {"n_measured": n_ok, "burst_excess_db_values": bursts,
          "burst_ci95": boot_ci(bursts)},
         ("EVIDENCE_ONLY" if n_ok else
          ("NOT_APPLICABLE" if not entering else "UNMEASURABLE")))

    # tone contour
    tone_per = {n: r.get("tone") for n, r in items_out.items()
                if "tone" in r}
    rms_pct = [v["dtw_rmse_pct_of_ref_mean"] for v in tone_per.values()
               if isinstance(v, dict) and v.get("status") == "OK"]
    gate("tone_contour_fidelity",
         {"dtw_rmse_pct_of_ref_mean": "upper-bound (spec suggests < 15 %)",
          "f0_corr_log": "lower-bound (spec suggests > 0.85)",
          "register_compression_pct": "upper-bound (spec suggests < 30 %)"},
         tone_per,
         {"n_items_ok": len(rms_pct), "dtw_rmse_pct_values": rms_pct,
          "rmse_ci95": boot_ci(rms_pct)},
         "EVIDENCE_ONLY" if rms_pct else "UNMEASURABLE")

    gate("tone_melody_coherence", {"direction_consistency": "lower-bound (spec suggests >= 90 %)",
                                   "magnitude_ratio": "two-sided (spec suggests [0.5, 2.0])"},
         coherence["per_item"], coherence, "EVIDENCE_ONLY")
    return gates


# dtw cache built in main; declared here for build_gate_records access
dtw_cache: dict = {}


if __name__ == "__main__":
    raise SystemExit(main())
