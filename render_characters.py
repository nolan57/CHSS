# -*- coding: utf-8 -*-
"""render_characters.py — Character → Correct Sound (发对字的音)

Takes Chinese characters as input, converts to pinyin via pypinyin,
maps to DSS phoneme components, and renders through the KL waveguide.

Pipeline:
  Chinese text → punctuation split (prosodic phrases + pause class)
  → pypinyin (TONE3, jieba-aware) → initial/final + lexical tone
  → tone sandhi per phrase (三声连读 / 半三声 / 不 / 一) + neutral rules
  → prosodic words (jieba) → micro-rhythm gaps
  → F0 plan: phrase base (reset + global drift) + within-phrase declination
           + tone contour + boundary tone + focus + cross-syllable carryover
  → PCF-1 component + onset spec → PhonemeTrajectory (per-frame F0)
  → KLRenderer → WAV

Prosody layers (F0 = F_phrase + F_syllable + boundary + focus, architecture
docs/architecture/DSS_Architecture_v3.0.md F0(t) = F_phrase + F_syllable + F_note + vibrato):
  1. phrase segmentation: punctuation → phrase, pause 0.25-0.5 s by class
  2. phrase F0 reset + global drift (−2.5%/phrase) + within-phrase declination
  3. boundary tone (last 40% of phrase-final syllable): statement −1.5 st /
     comma +0.8 st / question +4.5 st / exclaim −2 st
  4. tone realization: citation contours + sandhi (T3→T2, 半三声, 不, 一)
  5. neutral tone: digitless pinyin + word-list, F0 target by preceding tone
  6. tone coarticulation: 50% carryover from previous syllable end, 30% window
  7. focus (--focus TEXT): +1.8 st, ×1.22 energy, ×1.15 duration
  8. rhythm: intra/inter-word gaps, phrase-final lengthening ×1.12

Usage:
  python -X utf8 render_characters.py "你好世界"
  python -X utf8 render_characters.py "妈麻马骂" --f0 200
  python -X utf8 render_characters.py "我爱中国，你呢？" --focus "中国"
  python -X utf8 render_characters.py "妈麻马骂" --citation   # dictionary tones
  python -X utf8 render_characters.py "我爱中国" --no-tone     # flat-F0 A/B

Tone contours are stamped per frame (meta["f0_t_hz"]) → renderer
phase-continuous source (lf_flow_f0t; verify_eng_f0 gated). The f0t path
does not carry the production aspiration map (noise_beta) — registered
open item "F0(t) glide noise parameter" (Progress Brief 2026-10-05).
Use --no-tone to keep the LF+noise source for A/B.

Known limitations: 儿化 not realizable (rhotacization needs geometry the
onset registry cannot express); unlisted neutral-tone words stay full tone.

Requires: pypinyin (pip install pypinyin); optional: jieba (word/phrase
segmentation — falls back to 2-syllable chunking without it).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from phoneme_component import component_from_pcf1, P13IdentityContract
from phoneme_executable import (
    ExecutionContext, ExecutablePhoneme, Phase, PhonemeState, PhonemeTrajectory,
)
from kl_renderer import KLRenderer, DEFAULT_PARAMS

try:
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        import jieba
        jieba.setLogLevel(60)
    HAS_JIEBA = True
except ImportError:
    HAS_JIEBA = False

# ── Constants ────────────────────────────────────────────────────────────────
PCF1 = os.path.join(BASE, "pcf1_canonical_phonemes.json")
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")
REG_PATH = os.path.join(BASE, "dA9_registry.json")
TARGET_SR = 44100
EVENT_GAIN = 3e-4
ONSET_SOURCE_GAIN = 0.005
SOURCE_RAMP_MS = 48.0
LF = {"tension": 0.5, "airflow": 0.4, "omega": 0.5, "larynx_r": 0.5, "attack": 0.3}

# pinyin initials (split_pinyin) — full 23-initial set
INITIALS = ["b", "p", "m", "f", "d", "t", "n", "l", "g", "k", "h",
            "j", "q", "x", "zh", "ch", "sh", "r", "z", "c", "s", "y", "w"]

# pypinyin finals → PCF-1 component keys
FINAL_MAP = {
    "a": "a", "ai": "ai", "an": "an", "ang": "ang", "ao": "ao",
    "e": "e", "ei": "ei", "en": "en", "eng": "eng", "er": "er",
    "i": "i", "ia": "ia", "ian": "ian", "iang": "iang", "iao": "iao",
    "ie": "ie", "in": "in", "ing": "ing", "iong": "iong", "iu": "iu",
    "o": "o", "ong": "ong", "ou": "ou",
    "u": "u", "ua": "ua", "uai": "uai", "uan": "uan", "uang": "uang",
    "ue": "ue", "ui": "ui", "un": "un", "uo": "uo",
    "v": "v", "van": "van", "ve": "ve", "vn": "vn",
}

FINALS = sorted(set(FINAL_MAP) | {"ng", "m", "hm", "hng"})
FINALS_SET = set(FINALS)

# ── Tone contours (Mandarin 4 tones + neutral + half-third) ─────────────────
# F0 multiplier on base F0 as a function of normalized voiced time t ∈ [0,1],
# in semitones (Chao 1930 / Lin & Wang 2007 tone letters):
#   Tone 1: high level     (55)   Tone 2: rising    (35)
#   Tone 3: full dip-rise  (214)  Tone 31: half-third (21, before non-T3)
#   Tone 4: falling        (51)   Tone 5: neutral (context-dependent, below)
TONE_CONTOURS = {
    1: lambda t: 2.0,                                    # high level
    2: lambda t: -4.0 + 6.0 * t,                         # rising
    3: lambda t: (-3.0 - 5.0 * (t / 0.45) if t < 0.45    # fall to dip
                  else -8.0 + 7.0 * ((t - 0.45) / 0.55)),  # then rise
    31: lambda t: (-3.0 - 10.0 * t if t < 0.5 else -8.0),  # half-third: 21
    4: lambda t: 2.0 - 8.0 * t,                          # falling
    5: lambda t: -1.0,                                   # neutral (flat, short)
}
TONE_DUR_SCALE = {1: 1.0, 2: 1.0, 3: 1.15, 4: 0.9, 5: 0.6, 31: 1.0}
TONE_ENERGY = {1: 1.0, 2: 0.97, 3: 0.92, 4: 1.0, 5: 0.72, 31: 0.95}
# neutral-tone F0 target by PRECEDING realized tone (standard offset, st)
NEUTRAL_ST = {1: -1.0, 2: 0.5, 3: 1.5, 4: -3.0, 31: -3.0}

# ── Prosodic punctuation: pause class + boundary tone ───────────────────────
PAUSE_MAP = {
    "，": 0.25, ",": 0.25, "、": 0.25, "；": 0.30, ";": 0.30, "：": 0.30, ":": 0.30,
    "。": 0.40, ".": 0.40, "！": 0.40, "!": 0.40, "？": 0.40, "?": 0.40,
    "…": 0.50, "～": 0.30, "~": 0.30,
}
BOUNDARY_ST = {
    "，": 0.8, ",": 0.8, "、": 0.8, "；": 0.0, ";": 0.0, "：": 0.0, ":": 0.0,
    "。": -1.5, ".": -1.5, "！": -2.0, "!": -2.0, "？": 4.5, "?": 4.5,
    "…": -1.0, "～": -1.0, "~": -1.0,
}
BOUNDARY_ST_EOS = -1.5          # end of string = statement fall
PHRASE_DRIFT = 0.025            # global F0 drift down per phrase
DECLINATION = 0.06              # within-phrase F0/energy declination
CARRY_STRENGTH = 0.5            # cross-syllable carryover (0..1)
CARRY_WINDOW = 0.30             # carryover over first 30% of voiced span
FOCUS_ST = 1.8
FOCUS_ENERGY = 1.22
FOCUS_DUR = 1.15
FINAL_LENGTHEN = 1.12           # phrase-final lengthening

# ── Neutral-tone word list (last syllable → tone 5; AA redup, grammatical) ──
NEUTRAL_WORDS = [
    "爸爸", "妈妈", "哥哥", "姐姐", "弟弟", "妹妹", "爷爷", "奶奶", "姥姥",
    "姥爷", "叔叔", "舅舅", "姑姑", "阿姨", "太太", "宝宝", "娃娃", "星星",
    "月亮", "衣服", "东西", "先生", "姑娘", "师傅", "休息", "认识", "告诉",
    "明白", "漂亮", "招呼", "毛病", "玻璃", "师父", "打听", "收拾", "暖和",
    "糊涂", "应付", "喜欢", "热闹", "已经", "因为", "似的", "尾巴", "荔枝",
]
NEUTRAL_SET = sorted(NEUTRAL_WORDS, key=len, reverse=True)


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def parse_tone(py: str) -> int:
    """Trailing digit of a TONE3 pinyin → tone 1-5; no digit → neutral (5)."""
    if py and py[-1].isdigit():
        d = int(py[-1])
        if d in (1, 2, 3, 4):
            return d
        return 5
    return 5


def tone_semitone(tone: int, t: float) -> float:
    """F0 offset in semitones for a tone at normalized voiced time t."""
    fn = TONE_CONTOURS.get(tone, TONE_CONTOURS[5])
    return fn(max(0.0, min(1.0, t)))


def f0_from_tone(base_f0: float, tone: int, t: float) -> float:
    """Convert base F0 + tone + normalized time → absolute F0 in Hz."""
    st = tone_semitone(tone, t)
    return base_f0 * 2.0 ** (st / 12.0)


def split_pinyin(py: str) -> tuple:
    """Split a pinyin string into (initial, final). Tone number stripped."""
    py = py.lower().strip()
    while py and py[-1].isdigit():
        py = py[:-1]
    py = py.replace("ü", "v").replace("lv", "nv").replace("lve", "nve")
    for k in range(min(2, len(py)), 0, -1):
        cand = py[:k]
        if cand in INITIALS and py[k:] in FINALS_SET:
            return cand, py[k:]
    if py in FINALS_SET:
        return "", py
    for fin in sorted(FINALS_SET, key=len, reverse=True):
        if py.endswith(fin):
            ini = py[:-len(fin)]
            if not ini or ini in INITIALS:
                return ini, fin
    return "", py


def segment_phrases(text: str) -> list:
    """Split text into prosodic phrases on punctuation.

    Returns [(phrase_chars, start_idx, boundary_char_or_None), ...].
    boundary None = end of string (statement).
    """
    phrases = []
    cur, start = [], None
    for i, ch in enumerate(text):
        if ch in PAUSE_MAP:
            if cur:
                phrases.append(("".join(cur), start, ch))
                cur, start = [], None
        elif ch.isspace():
            continue
        else:
            if not cur:
                start = i
            cur.append(ch)
    if cur:
        phrases.append(("".join(cur), start, None))
    return phrases


def prosodic_words(chars: str) -> list:
    """Word list for micro-rhythm; each entry = (word, char_offset)."""
    if HAS_JIEBA:
        words, off = [], 0
        for w in jieba.cut(chars):
            if w.strip():
                words.append((w, off))
            off += len(w)
        if words:
            return words
    # fallback: 2-syllable prosodic-word chunking
    return [(chars[i:i + 2], i) for i in range(0, len(chars), 2)]


def mark_neutral(chars: str, lex: list, pinyins: list) -> list:
    """Word-list neutral tone: last syllable of a matched word → tone 5."""
    out = list(lex)
    i = 0
    while i < len(chars):
        hit = None
        for w in NEUTRAL_SET:
            if chars.startswith(w, i):
                hit = w
                break
        if hit:
            j = i + len(hit) - 1
            if j < len(out) and out[j] in (1, 2, 3, 4):
                out[j] = 5
            i += len(hit)
        else:
            i += 1
    return out


def realize_tones(lexical: list, pinyins: list, chars: str,
                  citation: bool = False) -> list:
    """Lexical tones → realized tones within one phrase.

    Rules (standard Mandarin, connected speech):
      3 + lexical 3 → 2 (三声连读; run-final 3 keeps 3)
      lexical 3 before non-3 (not phrase-final) → 31 半三声 (fall, no rise)
      不 bu4 + lexical 4 → bu2; 一 yi1 + lexical 4/5 → yi2, else yi4
      neutral (5) passes through; word-list neutral applied first
    """
    lex = mark_neutral(chars, lexical, pinyins)
    if citation:
        return lex
    n = len(lex)
    out = list(lex)

    def py_base(i: int) -> str:
        return re.sub(r"\d+$", "", pinyins[i]).lower()

    for i in range(n):
        nxt = lex[i + 1] if i + 1 < n else None
        if out[i] == 3 and nxt == 3:
            out[i] = 2
        if out[i] == 4 and nxt == 4 and py_base(i) == "bu":
            out[i] = 2
        if out[i] == 1 and nxt is not None and py_base(i) == "yi":
            out[i] = 2 if nxt in (4, 5) else 4
    for i in range(n):
        if out[i] == 3 and i + 1 < n:      # next lexical ≠ 3 (else sandhi fired)
            out[i] = 31
    return out


def apply_tone(traj, base_f0: float, tone: int, voiced_from: int = 0,
               prev_end_f0=None, boundary_st: float = 0.0,
               focus_st: float = 0.0, neutral_prev=None) -> None:
    """Stamp the full prosody plan onto per-frame F0 (renderer f0t path).

    Layers (all additive in semitones over base_f0):
      tone contour (or neutral target by preceding tone)
      + boundary-tone ramp over the second half of the voiced span
      + focus offset (ramped edges)
      + carryover: blend 50% toward the previous syllable's final F0 over
        the first 30% of the voiced span (tone target underspreading)
    Frames before voiced_from (stop closure) hold the t=0 value → continuous.
    Writes meta["f0_t_hz"] → renderer phase-continuous source (lf_flow_f0t).
    """
    frames = traj.frames
    n = len(frames)
    if n == 0:
        return
    vf = max(0, min(int(voiced_from), n - 1))
    span = max(1, n - 1 - vf)
    f0s = []
    for i, fr in enumerate(frames):
        t = 0.0 if i < vf else (i - vf) / span
        if tone == 5:
            st = float(NEUTRAL_ST.get(neutral_prev, -1.0))
        else:
            st = tone_semitone(tone, t)
        if boundary_st and t > 0.6:
            st += boundary_st * smoothstep((t - 0.6) / 0.4)
        if focus_st:
            st += (focus_st
                   * smoothstep(t / 0.15) * smoothstep((1.0 - t) / 0.15))
        if prev_end_f0 is not None and prev_end_f0 > 0 and t < CARRY_WINDOW:
            p_rel = 12.0 * math.log2(prev_end_f0 / base_f0)
            st = st + CARRY_STRENGTH * (p_rel - st) * (
                1.0 - smoothstep(t / CARRY_WINDOW))
        f = base_f0 * 2.0 ** (st / 12.0)
        fr.f0 = f
        f0s.append(f)
    traj.meta = {**dict(traj.meta or {}), "f0_t_hz": f0s}


def render_traj(traj, f0_regime="120"):
    """Render a PhonemeTrajectory through the KLRenderer."""
    from dss_runtime import RuntimeContext, RuntimeState, AudioBuffer
    rctx = RuntimeContext(sample_rate=TARGET_SR, renderer_id="kl44",
                          f0_regime=str(f0_regime))
    rstate = RuntimeState()
    r = KLRenderer(params=dict(DEFAULT_PARAMS), lf_controls=dict(LF))
    r.prepare(rctx, rstate)
    buf = r.render(traj, rctx, rstate)
    r.finalize()
    y = np.asarray(buf.data, dtype=np.float64)
    n_fade = max(1, int(0.035 * TARGET_SR))
    if y.size > n_fade:
        y = y.copy()
        y[-n_fade:] *= np.linspace(1.0, 0.0, n_fade)
    return y


def build_vowel_traj(comp, f0, duration_ms=400.0):
    """Build a PhonemeTrajectory for a pure vowel (zero-initial)."""
    exe = ExecutablePhoneme(comp)
    return exe.execute(ExecutionContext(f0=f0, duration_ms=duration_ms))


def build_cv_traj(ini_spec, a44_vowel, f0=200.0,
                  clo_ms=55.0, rel_ms=40.0, vot_ms=20.0, vow_ms=260.0):
    """Build a PhonemeTrajectory for C+V (consonant + vowel)."""
    place = ini_spec.get("place", "labial")
    cls = ini_spec.get("class", "stop")
    aspirated = bool(ini_spec.get("aspirated", False))
    band = ini_spec.get("place_band") or {
        "labial": [39, 43], "alveolar": [31, 36], "velar": [16, 22],
    }.get(place, [33, 38])
    lo, hi = int(band[0]), int(band[1])
    a_v = np.clip(np.asarray(a44_vowel, dtype=np.float64), 0.3e-4, None)
    a_c = a_v.copy()
    a_c[lo:hi + 1] = 0.3e-4 if cls == "stop" else 0.5e-4

    frame_ms = 5.0
    def nfr(ms):
        return max(1, int(round(ms / frame_ms)))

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
    add(a_v, Phase.TRANSITION, rel_ms, 0.5)
    add(a_v, Phase.STABLE, vot_ms + vow_ms, 0.85)

    duration_s = t / 1000.0
    n_lat = int(round(duration_s * (44 * 344.0 / 0.175)))
    ev = np.zeros(max(n_lat, 8), dtype=np.float64)
    clo_s = clo_ms / 1000.0
    lat_rate = 44 * 344.0 / 0.175
    b0 = int(round(clo_s * lat_rate))
    b1 = min(ev.size, b0 + max(1, int(0.012 * 86500)))
    ev[b0:b1] = EVENT_GAIN
    if aspirated:
        b2 = min(ev.size, b1 + int(0.03 * 86500))
        ev[b1:b2] = EVENT_GAIN * 0.35
    elif cls == "fricative":
        ev[:b0] = EVENT_GAIN * 0.8

    sg = np.ones(max(n_lat, 8), dtype=np.float64)
    if cls == "stop":
        ramp_lat = max(1, int(round(SOURCE_RAMP_MS / 1000.0 * lat_rate)))
        r1 = min(sg.size, b0 + ramp_lat)
        n_ramp = max(1, r1 - b0)
        floor = max(ONSET_SOURCE_GAIN, 1e-6)
        sg[:b0] = floor
        sg[b0:r1] = floor * (floor ** (-np.arange(1, n_ramp + 1) / n_ramp))
        ev = ev * sg
    use_sg = cls == "stop"

    node = int(max(1, min(42, (lo + hi) // 2)))
    ctx = ExecutionContext(f0=float(f0), duration_ms=t, energy=0.8)
    return PhonemeTrajectory(
        component_id=f"C+V:{ini_spec.get('id','?')}",
        duration_ms=t, frames=frames, context=ctx, kind="transition",
        meta={"event_source": ev.tolist(), "event_node": node,
              "source_gain_t": sg.tolist() if use_sg else None,
              "onset_class": cls, "aspirated": aspirated},
    )


def write_wav(path, y, sr):
    """Write a WAV file: remove DC, peak-normalize to 0.85."""
    y = np.asarray(y, dtype=np.float64)
    if y.size:
        y = y - y.mean()
    peak = np.abs(y).max() if y.size else 0.0
    if peak > 1e-9:
        y = y / peak * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def render_syllable(ini, fin, f0, a44_lib, pkg, onsets, vow_dur_ms=400.0,
                    tone=1, use_tone=True, dur_scale=None, tone_opts=None):
    """Render one syllable (initial + final).

    Returns (waveform, final_f0) — final_f0 feeds the next syllable's
    carryover. dur_scale overrides the tone duration table (main passes
    tone × phrase-final lengthening × focus). use_tone=False → flat F0
    (no meta["f0_t_hz"]) → LF source with production aspiration map.
    """
    fin_key = FINAL_MAP.get(fin, fin)
    if fin_key not in pkg["components"]:
        nucleus = fin[0] if fin else "a"
        fin_key = FINAL_MAP.get(nucleus, nucleus)
    if fin_key not in pkg["components"]:
        fin_key = "a"
    comp_data = pkg["components"][fin_key]
    comp = component_from_pcf1(comp_data, identity_contract=P13IdentityContract())
    scale = TONE_DUR_SCALE.get(tone, 1.0) if dur_scale is None else dur_scale
    opts = dict(tone_opts or {})
    ini_spec = onsets.get(ini) if ini else None
    if not ini_spec:
        traj = build_vowel_traj(comp, f0, duration_ms=vow_dur_ms * scale)
        end_f0 = f0
        if use_tone:
            apply_tone(traj, f0, tone, voiced_from=0, **opts)
            end_f0 = traj.frames[-1].f0
        return render_traj(traj, f0_regime=str(int(f0))), end_f0
    ini_spec = {**ini_spec, "id": ini}
    if ini_spec.get("class") == "nasal":
        ini_spec = {**ini_spec, "class": "stop", "aspirated": False}
    a44 = np.asarray(a44_lib.get(fin_key, a44_lib["a"]), dtype=np.float64)
    vow_ms = max(100.0, vow_dur_ms - 115.0) * scale
    traj = build_cv_traj(ini_spec, a44, f0=f0,
                         clo_ms=55.0, rel_ms=40.0, vot_ms=20.0,
                         vow_ms=vow_ms)
    voiced_from = next((i for i, fr in enumerate(traj.frames)
                        if fr.phase != Phase.ONSET), 0)
    end_f0 = f0
    if use_tone:
        apply_tone(traj, f0, tone, voiced_from=voiced_from, **opts)
        end_f0 = traj.frames[-1].f0
    return render_traj(traj, f0_regime=str(int(f0))), end_f0


def build_syllables(text, phrases, args):
    """pypinyin per phrase → syllable records with structure."""
    from pypinyin import lazy_pinyin, Style
    syls = []
    for pi, (chars, start, boundary) in enumerate(phrases):
        pinyins = lazy_pinyin(chars, style=Style.TONE3,
                              errors=lambda c: None if c.isspace() else c)
        pinyins = [p for p in pinyins if p]
        if not pinyins:
            continue
        n = min(len(pinyins), len(chars))
        pinyins = pinyins[:n]
        chars_c = chars[:n]
        lexical = [parse_tone(py) for py in pinyins]
        realized = realize_tones(lexical, pinyins, chars_c,
                                 citation=args.citation)
        words = prosodic_words(chars_c)
        w_of = [0] * n
        for wi, (w, off) in enumerate(words):
            for k in range(off, min(off + len(w), n)):
                w_of[k] = wi
        for si, py in enumerate(pinyins):
            ini, fin = split_pinyin(py)
            syls.append({
                "char": chars_c[si], "py": py, "ini": ini, "fin": fin,
                "lex": lexical[si], "real": realized[si],
                "phrase": pi, "word": w_of[si], "start_idx": start + si,
                "phrase_n": 0, "is_final": False,
                "boundary": boundary, "focus": False,
            })
    # position within phrase + phrase-final flag
    by_p = {}
    for i, s in enumerate(syls):
        by_p.setdefault(s["phrase"], []).append(i)
    for idxs in by_p.values():
        for k, i in enumerate(idxs):
            syls[i]["si"] = k
            syls[i]["phrase_n"] = len(idxs)
            syls[i]["is_final"] = (k == len(idxs) - 1)
    if args.focus and syls:
        pos = text.find(args.focus)
        if pos >= 0:
            span = set(range(pos, pos + len(args.focus)))
            for s in syls:
                if s["start_idx"] in span:
                    s["focus"] = True
    return syls


def render_all(syls, args):
    """Full F0/rhythm plan → waveform segments → concatenated signal."""
    n_syl = len(syls)
    segments = []
    prev_end_f0 = None
    prev_phrase = None
    gap = args.syllable_gap
    for idx, s in enumerate(syls):
        si = s["si"]
        n = s["phrase_n"]
        # ── F0 plan ─────────────────────────────────────────────────────
        phrase_base = args.f0 * (1.0 - PHRASE_DRIFT * s["phrase"])
        u = (si / (n - 1)) if n > 1 else 0.0
        base = phrase_base * (1.0 - DECLINATION * u)
        # boundary tone (phrase-final syllable only)
        if s["is_final"] and not args.citation:
            b_st = BOUNDARY_ST.get(s["boundary"], BOUNDARY_ST_EOS)
        else:
            b_st = 0.0
        # carryover: previous syllable in the SAME phrase only
        carry = prev_end_f0 if s["phrase"] == prev_phrase else None
        opts = {
            "prev_end_f0": carry,
            "boundary_st": b_st,
            "focus_st": FOCUS_ST if s["focus"] else 0.0,
            "neutral_prev": syls[idx - 1]["real"] if si > 0 else None,
        }
        # ── duration plan ───────────────────────────────────────────────
        scale = TONE_DUR_SCALE.get(s["real"], 1.0)
        if s["is_final"]:
            scale *= FINAL_LENGTHEN
        if s["focus"]:
            scale *= FOCUS_DUR
        # ── render ──────────────────────────────────────────────────────
        y, end_f0 = render_syllable(
            s["ini"], s["fin"], base, A44_LIB, PKG, ONSETS,
            vow_dur_ms=args.vow_dur, tone=s["real"],
            use_tone=not args.no_tone, dur_scale=scale, tone_opts=opts)
        # ── energy plan ─────────────────────────────────────────────────
        e = TONE_ENERGY.get(s["real"], 1.0) * (1.0 - DECLINATION * u)
        if s["focus"]:
            e *= FOCUS_ENERGY
        y = y * e
        segments.append(y)
        # ── rhythm: gap or phrase pause ─────────────────────────────────
        if idx < n_syl - 1:
            nxt = syls[idx + 1]
            if nxt["phrase"] != s["phrase"]:
                pause = PAUSE_MAP.get(s["boundary"], 0.4)
                segments.append(np.zeros(max(1, int(pause * TARGET_SR))))
            elif nxt["word"] != s["word"]:
                segments.append(np.zeros(max(1, int(gap * 1.25 * TARGET_SR))))
            else:
                segments.append(np.zeros(max(1, int(gap * 0.75 * TARGET_SR))))
        prev_end_f0 = end_f0
        prev_phrase = s["phrase"]
    return np.concatenate(segments) if segments else np.zeros(TARGET_SR)


PKG = None
REG = None
ONSETS = None
A44_LIB = None


def load_assets():
    global PKG, REG, ONSETS, A44_LIB
    PKG = json.load(open(PCF1, encoding="utf-8"))
    REG = json.load(open(REG_PATH, encoding="utf-8"))
    ONSETS = REG.get("onsets", {})
    A44_LIB = np.load(GEO_LIB, allow_pickle=True)["a44"].item()


def main():
    parser = argparse.ArgumentParser(
        description="发对字的音 — Render Chinese characters through DSS")
    parser.add_argument("text", help="Chinese characters to render")
    parser.add_argument("--f0", type=float, default=200.0,
                        help="Base F0 in Hz (default: 200)")
    parser.add_argument("--out", type=str, default=None,
                        help="Output WAV path (default: auto-generated)")
    parser.add_argument("--syllable-gap", type=float, default=0.04,
                        help="Base gap between syllables in seconds "
                             "(intra-word ×0.75, inter-word ×1.25)")
    parser.add_argument("--vow-dur", type=float, default=220.0,
                        help="Vowel duration in ms (default: 220)")
    parser.add_argument("--focus", type=str, default=None,
                        help="Substring to receive prosodic focus "
                             "(+1.8 st, louder, longer)")
    parser.add_argument("--citation", action="store_true",
                        help="Dictionary tones: no sandhi / boundary tones")
    parser.add_argument("--no-tone", action="store_true",
                        help="Flat F0 per syllable (keeps production "
                             "aspiration noise; A/B against tonal renders)")
    parser.add_argument("--list-phonemes", action="store_true",
                        help="Print prosody plan and exit (no rendering)")
    args = parser.parse_args()

    load_assets()
    phrases = segment_phrases(args.text)
    if not phrases:
        print("ERROR: no renderable characters")
        return 1
    syls = build_syllables(args.text, phrases, args)
    if not syls:
        print("ERROR: pypinyin produced no syllables")
        return 1

    if args.list_phonemes:
        print(f"Text: {args.text}")
        print(f"Base F0: {args.f0} Hz  |  jieba: {'on' if HAS_JIEBA else 'off'}"
              f"  |  mode: {'citation' if args.citation else 'sandhi+prosody'}"
              f"{'  |  FLAT (--no-tone)' if args.no_tone else ''}")
        for pi, (chars, start, boundary) in enumerate(phrases):
            same = [s for s in syls if s["phrase"] == pi]
            if not same:
                continue
            b = boundary or "EOS"
            pause = PAUSE_MAP.get(boundary, 0.0) if boundary else 0.0
            bst = BOUNDARY_ST.get(boundary, BOUNDARY_ST_EOS) if boundary \
                else BOUNDARY_ST_EOS
            print(f"  Phrase {pi + 1} [{chars}] boundary={b} "
                  f"pause={pause:.2f}s boundary_F0={bst:+.1f}st "
                  f"{'(suppressed)' if args.citation else ''}")
            for k, s in enumerate(same):
                tone_s = (f"{s['lex']}" if s["real"] == s["lex"]
                          else f"{s['lex']}->{s['real']}")
                flags = []
                if s["focus"]:
                    flags.append("FOCUS")
                if k > 0 and s["word"] != same[k - 1]["word"]:
                    flags.append("word-start")
                if s["is_final"]:
                    flags.append("phrase-final")
                print(f"    {k + 1}. {s['char']} -> /{s['py']}/ -> "
                      f"ini='{s['ini'] or '(zero)'}', fin='{s['fin']}', "
                      f"tone={tone_s}{'  [' + ', '.join(flags) + ']' if flags else ''}")
        return 0

    if args.no_tone:
        mode = "flat F0 (--no-tone)"
    elif args.citation:
        mode = "citation tones"
    else:
        mode = "tone+prosody"
    print(f"Rendering '{args.text}' at F0={args.f0} Hz [{mode}] "
          f"({len(phrases)} phrase(s), {len(syls)} syllable(s)) ...")
    full = render_all(syls, args)
    out_path = args.out
    if not out_path:
        out_dir = os.path.join(BASE, "render_characters_out")
        os.makedirs(out_dir, exist_ok=True)
        safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", args.text)[:20]
        safe = safe.replace(" ", "_")
        flat = "_flat" if args.no_tone else ""
        cit = "_cit" if args.citation else ""
        foc = "_foc" if args.focus else ""
        out_path = os.path.join(
            out_dir, f"{safe}_f0{int(args.f0)}{flat}{cit}{foc}.wav")
    write_wav(out_path, full, TARGET_SR)
    print(f"  -> {out_path} ({len(full) / TARGET_SR:.2f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
