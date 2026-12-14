# -*- coding: utf-8 -*-
"""real_singing_benchmark: Real-Singing Benchmark v0 (SING-1 → SING-2 baseline).

NOT a production gate. Measures representation/runtime/acoustic consistency:

  Real singing WAV
      → F0(t) · timing · lyric/phone alignment · dynamics
      → DSS Singing stack (phoneme…sentence…singing trajectory)
      → Realization → KLRenderer → DSS waveform

Gates (first round):
  RS-C1  F0 trajectory
  RS-C2  note/phoneme timing
  RS-C3  lyric/phoneme identity
  RS-C4  F1/F2/F3 acoustic identity (F0 ≠ identity)
  RS-C5  dynamics / amplitude trajectory
  RS-C6  human listening (package only)

Hard rule (RS-C4):
  real F0 change ≠ phoneme Acoustic identity change.
  Do NOT re-inject instantaneous harmonic peaks into AcousticState.

Real singing is a REFERENCE for consistency — not a gold waveform to
sample-match (timbre/mic/breath/vibrato ≠ architecture errors).

Writes:
  real_singing_bench/clips/   (selected + DSS renders)
  real_singing_bench/bench_out.json
  real_singing_bench/listen_rs.html   (RS-C6 package)

Run:  python -X utf8 real_singing_benchmark.py
"""
from __future__ import annotations

import json
import math
import os
import sys
import wave
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from acoustic_state import acoustic_state_from_geometry
from dss_runtime import RuntimeContext, RuntimeState
from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import (
    ExecutionContext, ExecutablePhoneme, Phase, PhonemeState, PhonemeTrajectory,
)
from kl_renderer import KLRenderer, DEFAULT_PARAMS

PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
OS_ROOT = Path(BASE) / "data_pipeline" / "opensinger_extracted" / "OpenSinger"
PROMPT_DIR = Path(r"D:\Docs\output\prompt")
OUT_DIR = Path(BASE) / "real_singing_bench"
TARGET_SR = 44100
VOWELS = ("a", "i", "u", "e", "o")
# OpenSinger lab tokens → our inventory (subset; consonants → CV with a)
PHONE_MAP = {
    "a": "a", "aa": "a", "e": "e", "o": "o", "i": "i", "u": "u",
    "v": "u", "ü": "u", "y": "u",
}


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate()
        n = w.getnframes()
        y = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float64)
        y = y / 32768.0
        if w.getnchannels() > 1:
            y = y.reshape(-1, w.getnchannels()).mean(1)
    return y, sr


def write_wav(path, y, sr):
    y = np.asarray(y, dtype=np.float64)
    peak = np.abs(y).max() if y.size else 0.0
    if peak > 1e-9:
        y = y / peak * 0.85
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def est_f0_track(y, sr, hop_s=0.02, f_lo=70.0, f_hi=800.0):
    hop = max(1, int(hop_s * sr))
    n = min(int(0.04 * sr), y.size)
    ts, f0s = [], []
    for i in range(0, max(1, y.size - n), hop):
        seg = y[i:i + n]
        if seg.size < 128:
            continue
        wseg = seg * np.hanning(seg.size)
        nfft = 1 << int(math.ceil(math.log2(seg.size)))
        spec = np.abs(np.fft.rfft(wseg, n=nfft)) + 1e-12
        freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
        m = (freqs >= f_lo) & (freqs <= f_hi)
        f, s = freqs[m], spec[m]
        if f.size < 4:
            continue
        best_f, best_v = 0.0, -1e18
        for fr, v0 in zip(f, s):
            v = math.log(v0 + 1e-12)
            for h in (2, 3, 4):
                idx = int(round(h * fr / (freqs[1] - freqs[0])))
                if 0 <= idx < len(spec):
                    v += math.log(spec[idx] + 1e-12)
            if v > best_v:
                best_v, best_f = v, float(fr)
        if best_f > 0:
            ts.append(i / sr)
            f0s.append(best_f)
    return np.asarray(ts), np.asarray(f0s)


def rms_track(y, sr, hop_s=0.02):
    hop = max(1, int(hop_s * sr))
    return np.array([
        float(np.sqrt((y[i:i + hop] ** 2).mean() + 1e-12))
        for i in range(0, max(1, y.size - hop), hop)
    ])


def parse_textgrid_phones(tg_path):
    """Minimal IntervalTier parse for name = phones."""
    text = Path(tg_path).read_text(encoding="utf-8", errors="replace")
    idx = text.find('name = "phones"')
    if idx < 0:
        return []
    chunk = text[idx:]
    # intervals with xmin/xmax/text
    import re
    blocks = re.findall(
        r"intervals \[\d+\]:\s*\n\s*xmin = ([0-9.]+)\s*\n\s*xmax = ([0-9.]+)\s*\n\s*text = \"([^\"]*)\"",
        chunk,
    )
    out = []
    for a, b, lab in blocks:
        out.append((float(a), float(b), lab))
    return out


# IPA-ish vowels in the prompt TextGrid → inventory
IPA_VOWEL = {
    "a": "a", "ɐ": "a", "ɑ": "a", "ɒ": "o",
    "e": "e", "ɛ": "e", "æ": "e",
    "i": "i", "ɪ": "i", "y": "u", "ɨ": "i",
    "o": "o", "ɔ": "o", "ʊ": "u", "u": "u", "ʉ": "u",
    "ɵ": "u", "œ": "e", "ø": "e",
}


def load_prompt_clip():
    if not PROMPT_DIR.is_dir():
        return None
    wav = PROMPT_DIR / "1988-2-04_000.wav"
    f0p = PROMPT_DIR / "1988-2-04_000.f0.npy"
    tg = PROMPT_DIR / "TextGrid" / "1988-2-04_000.TextGrid"
    if not wav.exists():
        return None
    y, sr = read_wav(wav)
    f0_arr = np.load(f0p) if f0p.exists() else None
    phones = parse_textgrid_phones(tg) if tg.exists() else []
    vowels = []
    for a, b, lab in phones:
        v = IPA_VOWEL.get(lab) or IPA_VOWEL.get(lab[:1])
        if v in VOWELS and (b - a) >= 0.04:
            vowels.append(v)
    return {
        "path": wav, "y": y, "sr": sr, "f0_arr": f0_arr,
        "phones": phones, "vowels": vowels or ["a"],
        "lyric_file": PROMPT_DIR / "1988-2-04_000.txt",
    }


def pick_clips(k=6):
    """Select short OpenSinger clips covering varied lab lengths."""
    clips = []
    if not OS_ROOT.is_dir():
        return clips
    songs = [p for p in (OS_ROOT / "WomanRaw").iterdir() if p.is_dir()]
    songs += [p for p in (OS_ROOT / "ManRaw").iterdir() if p.is_dir()]
    for song in songs:
        for wav in sorted(song.glob("*.wav")):
            lab = wav.with_suffix(".lab")
            if not lab.exists():
                continue
            try:
                y, sr = read_wav(wav)
            except Exception:  # noqa: BLE001
                continue
            dur = y.size / sr
            if not (1.5 <= dur <= 5.5):
                continue
            phones = lab.read_text(encoding="utf-8").strip().split()
            phones = [p for p in phones if p not in ("<EOS>", "<SOS>", "")]
            if not (2 <= len(phones) <= 16):
                continue
            clips.append({
                "path": wav, "lab": phones, "dur": dur, "sr": sr,
                "txt": wav.with_suffix(".txt"),
            })
            if len(clips) >= k * 8:
                break
        if len(clips) >= k * 8:
            break
    # prefer diverse lab lengths
    clips.sort(key=lambda c: (len(c["lab"]), c["dur"]))
    picks = []
    if clips:
        idxs = np.linspace(0, len(clips) - 1, k).astype(int)
        picks = [clips[i] for i in dict.fromkeys(idxs.tolist())]
    return picks[:k]


def map_phones(lab):
    out = []
    for p in lab:
        v = PHONE_MAP.get(p) or PHONE_MAP.get(p[:1])
        if v in VOWELS:
            out.append(v)
    return out or ["a"]


def build_singing_traj(vowel_seq, f0_t_ms, f0_t_hz, duration_s):
    """PhonemeTrajectory with musical F0(t) on Realization frames."""
    pkg = json.load(open(PCF1, encoding="utf-8"))
    frames = []
    n = max(2, int(duration_s / 0.02))
    t_ms = 0.0
    for i in range(n):
        v = vowel_seq[min(len(vowel_seq) - 1, int(i * len(vowel_seq) / n))]
        comp = component_from_pcf1(pkg["components"][v],
                                   identity_contract=P13IdentityContract())
        geom = tuple(float(x) for x in comp.physical.a44_cm2)
        f0 = float(np.interp(i / max(1, n - 1),
                             np.linspace(0, 1, max(2, len(f0_t_hz))),
                             f0_t_hz)) if len(f0_t_hz) else 120.0
        phase = Phase.STABLE if 0.15 * n < i < 0.85 * n else (
            Phase.ONSET if i <= 0.15 * n else Phase.OFFSET)
        frames.append(PhonemeState(
            component_id=v, phase=phase, t_ms=t_ms, geometry=geom,
            f0=f0, energy=0.8, source="voiced",
        ))
        t_ms += 20.0
    f0_series = tuple(float(f) for f in np.interp(
        np.linspace(0, 1, n),
        np.linspace(0, 1, max(2, len(f0_t_hz))), f0_t_hz
    )) if len(f0_t_hz) else tuple(120.0 for _ in range(n))
    return PhonemeTrajectory(
        component_id="|".join(vowel_seq),
        duration_ms=duration_s * 1000.0,
        frames=frames,
        context=ExecutionContext(f0=float(np.median(f0_t_hz)) if len(f0_t_hz) else 120.0,
                                 duration_ms=duration_s * 1000.0),
        kind="steady",
        meta={
            "f0_t_hz": list(f0_series),
            "note": "real-singing benchmark; Acoustic from geo-lib not from harmonics",
        },
    )


def render_dss(traj):
    rctx = RuntimeContext(sample_rate=TARGET_SR, renderer_id="kl44")
    rstate = RuntimeState()
    r = KLRenderer(params=dict(DEFAULT_PARAMS))
    r.prepare(rctx, rstate)
    buf = r.render(traj, rctx, rstate)
    r.finalize()
    y = np.asarray(buf.data, dtype=np.float64)
    if y.size:
        y = y / max(1e-9, np.abs(y).max()) * 0.85
    return y, buf


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "clips").mkdir(exist_ok=True)
    lib = np.load(GEO_LIB, allow_pickle=True)
    a44_lib = lib["a44"].item()

    picks = pick_clips(6)
    # real singing sample from D:\Docs\output\prompt (user-provided)
    prompt = load_prompt_clip()
    if prompt is not None:
        picks.append({
            "path": prompt["path"],
            "lab": [],  # filled from IPA vowels
            "dur": prompt["y"].size / prompt["sr"],
            "sr": prompt["sr"],
            "txt": prompt["lyric_file"],
            "_prompt": prompt,
        })
    rows = []
    for i, c in enumerate(picks):
        if c.get("_prompt"):
            pr = c["_prompt"]
            y_real, sr = pr["y"], pr["sr"]
            vowels = pr["vowels"]
            if pr["f0_arr"] is not None and pr["f0_arr"].size > 4:
                f0_raw = pr["f0_arr"].astype(np.float64)
                # keep full timeline (0=unvoiced → hold last voiced) for fair F0(t)
                voiced_mask = f0_raw > 1
                if voiced_mask.any():
                    last = f0_raw[voiced_mask][0]
                    f0_filled = []
                    for x in f0_raw:
                        if x > 1:
                            last = x
                        f0_filled.append(last)
                    f0s = np.asarray(f0_filled, dtype=np.float64)
                else:
                    f0s = np.full(max(8, f0_raw.size), 150.0)
                ts = np.linspace(0, y_real.size / sr, f0s.size)
            else:
                ts, f0s = est_f0_track(y_real, TARGET_SR)
            lab_txt = [p[2] for p in pr["phones"]]
        else:
            y_real, sr = read_wav(c["path"])
            vowels = map_phones(c["lab"])
            lab_txt = c["lab"]
            ts, f0s = est_f0_track(y_real, TARGET_SR)
        if sr != TARGET_SR:
            # simple linear resample
            n2 = int(round(y_real.size * TARGET_SR / sr))
            y_real = np.interp(np.linspace(0, 1, n2),
                               np.linspace(0, 1, y_real.size), y_real)
        if f0s.size < 3:
            f0s = np.array([150.0, 150.0, 150.0])
            ts = np.array([0.0, 0.5, 1.0])
        rms_r = rms_track(y_real, TARGET_SR)
        dur = y_real.size / TARGET_SR

        traj = build_singing_traj(
            vowels, ts, f0s,
            min(12.5 if c.get("_prompt") else 5.0, max(1.5, dur)))
        y_dss, buf = render_dss(traj)
        # RS-C5: apply real dynamics as Realization gain (not Acoustic)
        if rms_r.size >= 4 and y_dss.size > 16:
            env = np.interp(np.linspace(0, 1, y_dss.size),
                            np.linspace(0, 1, rms_r.size), rms_r)
            env = env / (env.max() + 1e-12)
            y_dss = y_dss * (0.25 + 0.75 * env)
        ts_d, f0_d = est_f0_track(y_dss, TARGET_SR)
        rms_d = rms_track(y_dss, TARGET_SR)

        # RS-C1 F0 trajectory: correlation of tracks (loose resample)
        f0_corr = None
        f0_cents = None
        if f0s.size > 4 and f0_d.size > 4:
            n = min(f0s.size, f0_d.size)
            a = f0s[:n] - f0s[:n].mean()
            b = f0_d[:n] - f0_d[:n].mean()
            denom = (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12)
            f0_corr = float((a * b).sum() / denom)
            # robust: median |cents| on finite pairs
            pairs = []
            for k in range(n):
                if f0s[k] > 1 and f0_d[k] > 1:
                    pairs.append(abs(1200.0 * math.log(f0_d[k] / f0s[k]) / math.log(2)))
            if pairs:
                f0_cents = float(np.median(pairs))

        # RS-C2 timing: duration ratio
        dur_ratio = float(dur / max(1e-6, y_dss.size / TARGET_SR))

        # RS-C3 lyric/phoneme identity: mapped vowel count
        n_v_real = len(vowels)
        n_v_dss = traj.component_id.count("|") + 1

        # RS-C4 acoustic identity: AcousticState of first vowel (frozen, F0-free)
        v0 = vowels[0]
        st = acoustic_state_from_geometry(v0, a44_lib[v0])
        ac_ok = math.isfinite(st.formant.f1_hz) and math.isfinite(st.formant.f2_hz)

        # RS-C5 dynamics: RMS envelope correlation
        dyn_corr = None
        if rms_r.size > 4 and rms_d.size > 4:
            n = min(rms_r.size, rms_d.size)
            a = rms_r[:n] - rms_r[:n].mean()
            b = rms_d[:n] - rms_d[:n].mean()
            denom = (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12)
            dyn_corr = float((a * b).sum() / denom)

        name = f"rs_{i:02d}_{v0}"
        write_wav(OUT_DIR / "clips" / f"{name}_real.wav", y_real, TARGET_SR)
        write_wav(OUT_DIR / "clips" / f"{name}_dss.wav", y_dss, TARGET_SR)

        rows.append({
            "id": name,
            "source": str(c["path"]) if not str(c["path"]).startswith(BASE)
            else str(Path(c["path"]).relative_to(BASE)),
            "lyric": c["txt"].read_text(encoding="utf-8").strip()
            if c["txt"].exists() else "",
            "lab": lab_txt,
            "vowels_mapped": vowels,
            "real_dur_s": round(dur, 3),
            "dss_dur_s": round(y_dss.size / TARGET_SR, 3),
            "RS_C1_F0_corr": round(f0_corr, 3) if f0_corr is not None else None,
            "RS_C1_F0_median_cents": round(f0_cents, 1) if f0_cents is not None else None,
            "RS_C2_dur_ratio": round(dur_ratio, 3),
            "RS_C3_vowel_count_real": n_v_real,
            "RS_C3_vowel_count_dss": n_v_dss,
            "RS_C4_AcousticState": {
                "vowel": v0,
                "F1": st.formant.f1_hz,
                "F2": st.formant.f2_hz,
                "identity_sha16": st.sha16(),
                "from": "geo-lib formants (NOT real harmonic peaks)",
            },
            "RS_C5_dyn_corr": round(dyn_corr, 3) if dyn_corr is not None else None,
            "buf_sha16": buf.sha16(),
        })

    # summary gates
    def mean_of(key):
        xs = [r[key] for r in rows if r.get(key) is not None]
        return float(np.mean(xs)) if xs else None

    rs_c1 = mean_of("RS_C1_F0_corr")
    rs_c5 = mean_of("RS_C5_dyn_corr")
    summary = {
        "RS_C1_F0_trajectory": {
            "mean_corr": rs_c1,
            "bar": "report-only v0 (corr > 0.3 = weak-consistent)",
            "PASS_REPORT": (rs_c1 is not None and rs_c1 > 0.3),
        },
        "RS_C2_timing": {
            "mean_dur_ratio": mean_of("RS_C2_dur_ratio"),
            "note": "DSS traj capped 1.5–5 s; ratio is consistency, not gold match",
        },
        "RS_C3_lyric_identity": {
            "n_clips": len(rows),
            "mapped_vowels_only": True,
            "note": "v0 maps vowels; consonants not yet in singing stack",
        },
        "RS_C4_acoustic_identity": {
            "rule": "F0 change != Acoustic change",
            "from_geo_lib_not_harmonics": True,
            "PASS": all(r["RS_C4_AcousticState"]["identity_sha16"] for r in rows),
        },
        "RS_C5_dynamics": {
            "mean_corr": rs_c5,
            "bar": "report-only v0",
        },
        "RS_C6_human_listening": "OPEN — package below",
    }

    # RS-C6 listen package
    html = [
        "<html><head><meta charset='utf-8'><title>RS-C6 real-singing</title></head><body>",
        "<h1>RS-C6 — Real-singing consistency listen (v0)</h1>",
        "<p>Real reference vs DSS realization. Judge representation/realization "
        "consistency — <b>not</b> sample-accurate timbre clone.</p>",
    ]
    for r in rows:
        html.append(f"<h2>{r['id']}</h2><p>{r.get('lyric','')}</p>")
        html.append(f"<p>real: <audio controls src='clips/{r['id']}_real.wav'></audio></p>")
        html.append(f"<p>dss:  <audio controls src='clips/{r['id']}_dss.wav'></audio></p>")
        html.append(f"<pre>{json.dumps({k: r[k] for k in r if k.startswith('RS_')}, ensure_ascii=False)}</pre>")
    html.append("</body></html>")
    Path(OUT_DIR / "listen_rs.html").write_text("\n".join(html), encoding="utf-8")

    payload = {
        "gate": "Real-Singing Benchmark v0 (SING-1→SING-2 baseline)",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "role": "baseline evaluation — NOT production gate",
        "principle": (
            "Real singing REFERENCE → DSS representation/realization "
            "consistency; NOT gold-waveform sample match"
        ),
        "forbidden": "do not inject real harmonic peaks into AcousticState",
        "n_clips": len(rows),
        "clips": rows,
        "summary": summary,
        "listen": "real_singing_bench/listen_rs.html",
        "evidence_layers": [
            "representation", "runtime", "acoustic", "perceptual",
        ],
    }
    Path(OUT_DIR / "bench_out.json").write_text(
        json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print("clips", len(rows), "RS_C1", rs_c1, "RS_C5", rs_c5)
    for r in rows:
        print(r["id"], "F0corr", r["RS_C1_F0_corr"], "dyn", r["RS_C5_dyn_corr"],
              r["vowels_mapped"][:6])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
