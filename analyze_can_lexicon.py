"""Coverage audit of the vendored Jyutping lexicon (Track L evidence).

Reads can_third_party/jyut6ping3.chars.dict.yaml, audits the
G-CAN-01 coverage grid:
  tones 1-6 (+ entering 7/8/9 derived as tone 1/3/6 + stop coda),
  stop codas -p/-t/-k, nasal codas -m/-n/-ng, long/short vowel pairs
  (aa/a, plus eo/oe, yu, eot/ut edge finals), syllabic nasals (m/ng),
  pinjam variant readings (e.g. aap2 alongside canonical aap1/3).
Writes can_lexicon_out.json (gate evidence, committed).
"""
import hashlib
import json
import os
import re
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__))
LEX = os.path.join(BASE, "can_third_party", "jyut6ping3.chars.dict.yaml")
OUT = os.path.join(BASE, "can_lexicon_out.json")

LONG_SHORT = [("aa", "a"), ("oeng", "ong"), ("eoi", "ei")]
EDGE_FINALS = ["eot", "ut", "oe", "eo", "yu", "oet", "yt"]


def parse():
    toks = Counter()
    n_char = 0
    with open(LEX, encoding="utf-8") as f:
        for ln in f:
            m = re.match(r"^(\S+)\t([a-z]+\d)", ln)
            if m:
                n_char += 1
                toks[m.group(2)] += 1
    return n_char, toks


def main():
    raw = open(LEX, "rb").read()
    n_char, toks = parse()
    syls = sorted(toks)
    tones = sorted(set(t[-1] for t in syls))
    stop = sorted(t for t in syls if re.search(r"[ptk]\d$", t))
    stop_by_tone = {t: sorted(s for s in stop if s.endswith(t)) for t in "136"}
    nasal_m = sorted(t for t in syls if re.search(r"m\d$", t) and t not in ("m2", "m4", "m6"))
    nasal_n = sorted(t for t in syls if re.search(r"n\d$", t))
    nasal_ng = sorted(t for t in syls if re.search(r"ng\d$", t))
    syllabic = sorted(t for t in syls if re.match(r"^(m\d|ng\d)$", t))
    ls = {a: len([t for t in syls if a in t]) > 0 and len([t for t in syls if b in t]) > 0
          for a, b in LONG_SHORT}
    edge = {e: sorted(t for t in syls if e in t)[:6] for e in EDGE_FINALS}
    edge = {e: v for e, v in edge.items() if v}
    pinjam = sorted(t for t in syls if re.search(r"[ptk][25]\d*$", t) or
                    (re.search(r"[ptk]\d$", t) and not t[-1] in "136"))
    out = {
        "lexicon": os.path.basename(LEX),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "char_entries": n_char,
        "distinct_syllables": len(syls),
        "tones_present": tones,
        "stop_codas": {"n": len(stop),
                       "by_entering_tone": {k: len(v) for k, v in stop_by_tone.items()}},
        "nasal_codas": {"m": len(nasal_m), "n": len(nasal_n), "ng": len(nasal_ng)},
        "syllabic_nasals": syllabic,
        "long_short_pairs_both_present": ls,
        "edge_finals_samples": edge,
        "pinjam_variant_readings_n": len(pinjam),
        "pinjam_variant_samples": pinjam[:12],
        "g_can_01_grid": {
            "tones_1_6": tones == ["1", "2", "3", "4", "5", "6"],
            "entering_7_8_9_derivable": all(len(v) > 0 for v in stop_by_tone.values()),
            "stop_ptk": len(stop) > 0,
            "nasal_m_n_ng": all([nasal_m, nasal_n, nasal_ng]),
            "syllabic_m_ng": len(syllabic) > 0,
        },
    }
    out["g_can_01_grid"]["ALL_PASS"] = all(out["g_can_01_grid"].values())
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("[can-lex] syllables=%d tones=%s stop=%d entering=%s" % (
        len(syls), "".join(tones), len(stop),
        {k: len(v) for k, v in stop_by_tone.items()}))
    print("[can-lex] nasal m/n/ng = %d/%d/%d syllabic=%s" % (
        len(nasal_m), len(nasal_n), len(nasal_ng), syllabic))
    print("[can-lex] G-CAN-01 grid ALL_PASS=%s -> %s" % (out["g_can_01_grid"]["ALL_PASS"], OUT))


if __name__ == "__main__":
    main()
