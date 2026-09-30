# -*- coding: utf-8 -*-
"""dA9_prep_val: prepare the 3 D-A9 DDSP val clips for the DSS-hybrid side.

For each of 1986-11_024/026/027 (the clips DDSP-SVC converted for the
D-A9 first round):
  1. extract the 6D observables + f0 from the source wav (frame-level,
     no alignment needed — same extractors as can_bb06_extract6d)
  2. lyric text (Clips-Lyrics/_song.jsonl) -> per-char jyutping
     (vendored rime-cantonese lexicon) -> jyutping .lab files
  3. build the jyutping->IPA SOFA dictionary matched to the cantonese
     SOFA ckpt vocab (rime tokens + coda reuse of p/t/k/m/n/NG)

Outputs: data_pipeline/dA9_val/{<clip>.npz, sofa/<clip>.wav, sofa/<clip>.lab}
         + dA9_val_prep_out.json
"""
import glob
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from can_bb06_extract6d import extract_6d, extract_f0_pyin  # noqa: E402
import librosa                                              # noqa: E402
import soundfile as sf                                      # noqa: E402

CLIPS = r"D:\Docs\dataset-tools\datasets\clips"
LY = r"D:\Docs\Clips-Lyrics"
LEX = os.path.join(BASE, "can_third_party", "jyut6ping3.chars.dict.yaml")
OUT = os.path.join(BASE, "data_pipeline", "dA9_val")
SOFA = os.path.join(OUT, "sofa")
VAL = ["1986-11_024", "1986-11_026", "1986-11_027"]
SR = 16000

# ---- jyutping -> ckpt IPA tokens (rime + optional coda) --------------------
RIMES = {
    "a": ("ɐ", None), "aa": ("a:", None),
    "aai": ("a:i", None), "aau": ("a:u", None),
    "ai": ("ɐi", None), "au": ("ɐu", None),
    "am": ("ɐ", "m"), "aam": ("a:", "m"),
    "an": ("ɐ", "n"), "aan": ("a:", "n"),
    "ang": ("ɐ", "ŋ"), "aang": ("a:", "ŋ"),
    "ap": ("ɐ", "p"), "aap": ("a:", "p"),
    "at": ("ɐ", "t"), "aat": ("a:", "t"),
    "ak": ("ɐ", "k"), "aak": ("a:", "k"),
    "e": ("ˈɛ:", None), "ei": ("ei", None),
    "eng": ("ˈɛ:", "ŋ"), "ek": ("ˈɛ:", "k"),
    "i": ("i:", None), "iu": ("i:u", None),
    "im": ("i:", "m"), "in": ("i:", "n"),
    "ing": ("ɪ", "ŋ"), "ik": ("ɪ", "k"), "ip": ("i:", "p"),
    "o": ("ɔ:", None), "oi": ("ɔ:i", None), "ou": ("ou", None),
    "on": ("ɔ:", "n"), "ong": ("ɔ:", "ŋ"),
    "ot": ("ɔ:", "t"), "ok": ("ɔ:", "k"),
    "u": ("u:", None), "ui": ("u:i", None),
    "un": ("u:", "n"), "ung": ("ʊ", "ŋ"),
    "ut": ("u:", "t"), "uk": ("ʊ", "k"),
    "oe": ("œ:", None), "oeng": ("œ:", "ŋ"), "oek": ("œ:", "k"),
    "eoi": ("ɵy", None), "eon": ("ɵ", "n"), "eot": ("ɵ", "t"),
    "yu": ("y:", None), "yun": ("y:", "n"), "yut": ("y:", "t"),
    "m": ("m̩", None), "ng": ("ŋ", None),
}
ONSETS = {
    "b": "p", "p": "pʰ", "d": "t", "t": "tʰ", "g": "k", "k": "kʰ",
    "gw": "kʷ", "kw": "kʷʰ", "m": "m", "n": "n", "ng": "ŋ", "h": "h",
    "f": "f", "s": "s", "z": "ts", "c": "tsʰ", "j": "j", "w": "w",
    "l": "l",
}
ONSET_ORDER = sorted(ONSETS, key=len, reverse=True)

# ---- jyutping -> Mandarin 58-vocab approximation (recorded in evidence) ----
FINAL_MAP = {
    "a": "a", "aa": "a", "aai": "ai", "aau": "ao",
    "am": "an", "aam": "an", "an": "an", "aan": "an",
    "ang": "ang", "aang": "ang", "ap": "a", "aap": "a",
    "at": "a", "aat": "a", "ak": "a", "aak": "a",
    "ai": "ai", "au": "ao",
    "e": "e", "ei": "ei", "eng": "eng", "ek": "e",
    "i": "i", "iu": "iu", "im": "in", "in": "in",
    "ing": "ing", "ik": "i", "ip": "i",
    "o": "o", "oi": "ai", "ou": "ou", "on": "ong", "ong": "ong",
    "ot": "o", "ok": "o",
    "u": "u", "ui": "ui", "un": "un", "ung": "ong",
    "ut": "u", "uk": "u",
    "oe": "e", "oeng": "ong", "oek": "o",
    "eoi": "vn", "eon": "un", "eot": "un",
    "yu": "v", "yun": "vn", "yut": "v",
    "m": "en", "ng": "en",
}
INITIAL_MAP = {
    "b": "b", "p": "p", "d": "d", "t": "t", "g": "g", "k": "k",
    "gw": "g", "kw": "k", "m": "m", "n": "n", "ng": "n", "h": "h",
    "f": "f", "s": "s", "z": "z", "c": "c", "j": "y", "w": "w",
    "l": "l",
}
VOCAB = json.load(open(os.path.join(
    BASE, "data_pipeline", "data03_stg2_real_geo", "stg2_real_vocab.json"),
    encoding="utf-8"))["phn"]


S2T = {
    "让": "讓", "风": "風", "声": "聲", "属": "屬", "泪": "淚", "过": "過",
    "无": "無", "说": "説", "后": "後", "里": "裏", "于": "於", "几": "幾",
    "门": "門", "问": "問", "间": "間", "开": "開", "关": "關", "见": "見",
    "云": "雲", "来": "來", "两": "兩", "轻": "輕", "听": "聽", "远": "遠",
    "动": "動", "发": "發", "对": "對", "时": "時", "当": "當", "梦": "夢",
    "爱": "愛", "谁": "誰", "诗": "詩", "静": "靜", "离": "離", "忆": "憶",
    "愿": "願", "痴": "痴", "欢": "歡", "乐": "樂", "礼": "禮", "记": "記",
    "带": "帶", "份": "份", "知": "知", "边": "邊", "旧": "舊", "伤": "傷",
    "心": "心", "碎": "碎", "溶": "溶", "情": "情", "呆": "呆", "坐": "坐",
    "冷": "冷", "窗": "窗", "望": "望", "星": "星", "想": "想", "身": "身",
    "旁": "旁", "留": "留", "品": "品", "句": "句", "今": "今", "天": "天",
    "快": "快", "便": "便", "去": "去", "要": "要", "失": "失", "雨": "雨",
    "點": "點", "点": "點", "凝": "凝", "眼": "眼", "中": "中", "的": "的",
    "算": "算", "了": "了", "我": "我", "不": "不", "再": "再", "你": "你",
    "是": "是", "已": "已", "在": "在", "默": "默", "然": "然", "一": "一",
    "切": "切", "退": "退", "下": "下", "昨": "昨",
}


def load_lexicon():
    chars = {}
    with open(LEX, encoding="utf-8") as f:
        txt = f.read()
    i = txt.find("\n...\n")
    for line in txt[i:].splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0] and parts[0] not in chars:
            chars[parts[0]] = parts[1]
    return chars


def jyut_split(syl):
    """jyutping syllable (tone stripped) -> (onset|None, final)."""
    s = "".join(ch for ch in syl if not ch.isdigit())
    for o in ONSET_ORDER:
        if s.startswith(o):
            rest = s[len(o):]
            if rest in RIMES:
                return o, rest
    if s in RIMES:
        return None, s
    return None, None


def jyut_to_sofa_tokens(syl):
    o, fin = jyut_split(syl)
    if fin is None:
        return []
    toks = []
    if o:
        toks.append(ONSETS[o])
    r, coda = RIMES[fin]
    toks.append(r)
    if coda:
        toks.append(coda)
    return toks


def jyut_to_mandarin(syl):
    o, fin = jyut_split(syl)
    if fin is None:
        return None
    ini = INITIAL_MAP.get(o) if o else None
    f = FINAL_MAP.get(fin)
    return ini, f


def norm01(x):
    x = np.asarray(x, dtype=float)
    lo, hi = np.nanpercentile(x, 2), np.nanpercentile(x, 98)
    return np.clip((x - lo) / max(hi - lo, 1e-9), 0.0, 1.0)


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(SOFA, exist_ok=True)
    lex = load_lexicon()
    report = {"clips": {}, "unmapped_chars": [], "final_map": FINAL_MAP,
              "initial_map": INITIAL_MAP}

    # ASR words + word durations (SoulX-Singer Qwen3 ASR+ForcedAligner,
    # language=Cantonese — the sung words are ground truth; where they
    # differ from the lyric sheet this is recorded as ASR-vs-sheet)
    texts = json.load(open(os.path.join(BASE, "dA9_val_text.json"),
                           encoding="utf-8"))

    dict_lines = []
    for clip in VAL:
        wav = os.path.join(CLIPS, clip + ".wav")
        y, sr = sf.read(wav)
        if y.ndim > 1:
            y = y.mean(axis=1)
        y16 = librosa.resample(np.asarray(y, float), orig_sr=sr, target_sr=SR)
        f0 = extract_f0_pyin(y16)
        rms, cent, tilt, n = extract_6d(y16)
        m = min(n, len(f0))
        f0 = f0[:m]
        rms, cent, tilt = rms[:m], cent[:m], tilt[:m]
        voiced = np.isfinite(f0) & (f0 > 0)
        omega = np.full(m, np.nan)
        dv = np.diff(np.where(voiced, f0, np.nan))
        omega[:-1][np.isfinite(dv)] = np.abs(dv[np.isfinite(dv)])
        attack = np.zeros(m)
        attack[1:] = np.maximum(rms[1:] - rms[:-1], 0.0)
        ctrl = np.stack([
            norm01(np.where(voiced, f0, np.nan)),
            norm01(cent), norm01(tilt), norm01(rms),
            norm01(attack), norm01(omega),
        ], axis=1)                                   # canonical 6-col layout
        ctrl = np.nan_to_num(ctrl).astype(np.float32)  # bff87fb convention
        # words + timing from the aligner
        winfo = texts[clip]
        words, durs = winfo["words"], winfo["durs"]
        wb, syls, miss = [], [], []
        t0 = 0.0
        for w, d in zip(words, durs):
            a, b = t0, t0 + float(d)
            t0 = b
            if str(w) == "<SP>" or not str(w).strip():
                continue
            wb.append((a, b))
            for ch in str(w):
                ch = S2T.get(ch, ch)
                if ch in lex:
                    syls.append(lex[ch])
                else:
                    miss.append(ch)
        np.savez_compressed(
            os.path.join(OUT, clip + ".npz"),
            f0=np.nan_to_num(f0).astype(np.float32),
            controls=ctrl,
            voiced=voiced.astype(bool),
            words=np.array(wb, dtype=np.float32),
            words_text=json.dumps([str(w) for w in words
                                   if str(w) != "<SP>"],
                                  ensure_ascii=False),
            words_durs=json.dumps([round(float(d), 4) for w, d in
                                   zip(words, durs) if str(w) != "<SP>"],
                                  ensure_ascii=False),
            confidence=np.float32(0.9),
            note="ASR+aligner word timing (Qwen3, Cantonese); 6D canonical "
                 "layout [norm01(f0),cent,tilt,rms,attack,omega]; no "
                 "TextGrid for val clips")
        lab = " ".join("".join(ch for ch in s if not ch.isdigit()) for s in syls)
        sf.write(os.path.join(SOFA, clip + ".wav"), y, sr)
        with open(os.path.join(SOFA, clip + ".lab"), "w",
                  encoding="utf-8") as f:
            f.write(lab + "\n")
        seen = set(dict_lines)
        for s in syls:
            core = "".join(ch for ch in s if not ch.isdigit())
            if core in seen:
                continue
            toks = jyut_to_sofa_tokens(core)
            if toks:
                seen.add(core)
                dict_lines.append(f"{core}\t{' '.join(toks)}")
        mand = []
        for s in syls:
            core = "".join(ch for ch in s if not ch.isdigit())
            jm = jyut_to_mandarin(core)
            if jm and jm[1]:
                mand.append((jm[0] or "") + jm[1])
        report["clips"][clip] = {
            "n_frames": int(m), "voiced": int(voiced.sum()),
            "f0_median_voiced_hz": round(float(np.median(f0[voiced])), 1),
            "words": [str(w) for w in words],
            "durs": durs,
            "n_syllables": len(syls),
            "unmapped_chars": sorted(set(miss)),
            "mandarin_phones": " ".join(mand),
        }
        print(f"{clip}: {m} frames, {len(syls)} syl, "
              f"unmapped {sorted(set(miss))}")

    with open(os.path.join(OUT, "jyut_sofa.dict"), "w",
              encoding="utf-8") as f:
        f.write("\n".join(dict_lines) + "\n")
    report["dict_entries"] = len(dict_lines)
    report["asr_source"] = "SoulX-Singer Qwen3-ASR-1.7B + ForcedAligner-0.6B, language=Cantonese, CPU"
    json.dump(report, open(os.path.join(OUT, "dA9_val_prep_out.json"),
                           "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"dict entries: {len(dict_lines)}; unmapped chars: "
          f"{len(set(report['unmapped_chars']))}")


if __name__ == "__main__":
    main()
