# -*- coding: utf-8 -*-
"""can_bb06_audit: B-b-06 first-pass phonetic-coverage audit of the TARGET
SINGER corpus (D:/Docs/Clips-Lyrics alignment TextGrids, 106 singing clips).

Method: parse each TextGrid (words tier = syllable anchors, phones tier =
Cantonese IPA jyutping-based) -> assign phones to syllables by word-interval
overlap -> syllabify (onset* -> nucleus pieces -> optional coda; diphthongs
arrive as separate nucleus phones and are JOINED) -> coverage grid over
onsets / nuclei / codae vs the branch E0 phonology. Tones are f0-segmental,
not in TextGrids (own to the D-REG analysis). Writes can_bb06_audit.json.
"""
import glob
import json
import os
import re
import sys
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__))
LY = r"D:\Docs\Clips-Lyrics"
OUT = os.path.join(BASE, "can_bb06_audit.json")

IPA_ONSET = {
    "p": "b", "pʰ": "p", "t": "d", "tʰ": "t", "k": "g", "kʰ": "k",
    "kʷ": "gw", "kʷʰ": "kw", "ts": "z", "tsʰ": "c",
    "m": "m", "n": "n", "ŋ": "ng", "f": "f", "s": "s", "h": "h",
    "j": "j", "w": "w", "l": "l",
}
IPA_NUCLEUS = {
    "aː": "aa", "a:": "aa", "a": "a", "ɐ": "a",
    "ɛː": "e", "ɛ:": "e", "e": "ei", "ei": "ei", "eɪ": "ei",
    "i": "i", "iː": "i", "i:": "i", "ɪ": "i",
    "ɔː": "o", "ɔ:": "o", "o": "ou", "ou": "ou",
    "u": "u", "uː": "u", "u:": "u", "ʊ": "u",
    "œː": "oe", "œ:": "oe", "ɵ": "eon", "y": "yu", "yː": "yu",
    "y:": "yu", "ɵy": "yu",
    "ɐu": "au", "ɐi": "ai", "ɐm": "am", "ɐn": "an", "ɐŋ": "ang",
    "ɐt": "at", "ɐk": "ak", "ɐp": "ap",
    "aːi": "aai", "a:i": "aai", "aːu": "aau", "a:u": "aau",
    "aːm": "aam", "a:m": "aam", "aːn": "aan", "a:n": "aan",
    "aːŋ": "aang", "a:ŋ": "aang", "aːp": "aap", "a:p": "aap",
    "aːt": "aat", "a:t": "aat", "aːk": "aak", "a:k": "aak",
    "ɔːi": "oi", "ɔ:i": "oi", "ɔːn": "on", "ɔ:n": "on",
    "ɔːŋ": "ong", "ɔ:ŋ": "ong", "ɔːt": "ot", "ɔ:t": "ot",
    "ɔːk": "ok", "ɔ:k": "ok", "ɛːŋ": "eng", "ɛ:ŋ": "eng",
    "ɛːk": "ek", "ɛ:k": "ek", "iːŋ": "ing", "i:ŋ": "ing",
    "iːk": "ik", "i:k": "ik", "iːu": "iu", "i:u": "iu",
    "uːŋ": "ung", "u:ŋ": "ung", "uːk": "uk", "u:k": "uk",
    "uːi": "ui", "u:i": "ui", "œːŋ": "oeng", "œ:ŋ": "oeng",
    "œːk": "oek", "œ:k": "oek", "yːn": "yun", "y:n": "yun",
    "yːt": "yut", "y:t": "yut", "ɵn": "eon", "ɵt": "eot",
    "ɵŋ": "eong", "ɵk": "eok", "m̩": "m",
}
IPA_CODA = {"m": "m", "n": "n", "ŋ": "ng", "p": "p", "t": "t", "k": "k",
            "j": "j", "w": "w"}
AP = {"AP", "SP", "", "sil", "silence", "pau"}

RX = re.compile(
    r'xmin = ([0-9.eE+-]+)\s*\n\s*xmax = ([0-9.eE+-]+)\s*\n'
    r'\s*text = "([^"]*)"')


def parse_tiers(path):
    txt = open(path, encoding="utf-8", errors="replace").read()
    out = {}
    for tier in ("words", "phones"):
        i = txt.find('name = "%s"' % tier)
        if i < 0:
            out[tier] = []
            continue
        j = txt.find("item [3]", i)
        seg = txt[i:j if j > 0 else len(txt)]
        out[tier] = [(float(a), float(b), t) for a, b, t in RX.findall(seg)]
    return out["words"], out["phones"]


def main():
    tgs = sorted(glob.glob(os.path.join(LY, "*", "alignment", "*.TextGrid")))
    inv = Counter()
    onsets, nuclei, codas = Counter(), Counter(), Counter()
    finals = Counter()
    per_clip, unparsed = {}, []
    for p in tgs:
        clip = os.path.basename(p)[:-len(".TextGrid")]
        words, phones = parse_tiers(p)
        if not words or not phones:
            unparsed.append(clip)
            continue
        syl = {i: [] for i in range(len(words))}
        for a, b, t in phones:
            if t in AP:
                continue
            mid = 0.5 * (a + b)
            best = max(range(len(words)),
                       key=lambda i: min(words[i][1], b) - max(words[i][0], a))
            syl[best].append(t)
        for i, (wa, wb, wt) in enumerate(words):
            if wt in AP:
                continue
            phs = syl.get(i, [])
            inv.update(phs)
            cur_on, cur_nuc, cur_coda = [], [], None
            for ph in phs:
                if ph == "m̩":
                    continue
                if ph in IPA_NUCLEUS:
                    cur_nuc.append(IPA_NUCLEUS[ph])
                elif cur_nuc and ph in IPA_CODA:
                    cur_coda = IPA_CODA[ph]
                elif ph in IPA_ONSET:
                    cur_on.append(IPA_ONSET[ph])
            if cur_nuc:
                final = "".join(cur_nuc) + (cur_coda or "")
                onsets["".join(cur_on) or "-"] += 1
                nuclei["".join(cur_nuc)] += 1
                codas[cur_coda or "-"] += 1
                finals[final] += 1
            elif phs:
                onsets["-"] += 1
                nuclei["m4"] += 1
                codas["-"] += 1
                finals["m4"] += 1
        per_clip[clip] = len(phones)
    unknown = {p: c for p, c in inv.items()
               if p not in IPA_ONSET and p not in IPA_NUCLEUS
               and p not in IPA_CODA and p not in AP}
    out = {
        "component": "B-b-06 first-pass phonetic-coverage audit (target singer)",
        "textgrids": len(tgs), "unparsed": unparsed,
        "n_clips_with_phones": len(per_clip),
        "total_phones": int(sum(inv.values())),
        "inventory": dict(inv.most_common()),
        "unmapped_phones": unknown,
        "onset_coverage": dict(onsets.most_common()),
        "nucleus_coverage": dict(nuclei.most_common()),
        "coda_coverage": dict(codas.most_common()),
        "final_coverage": dict(finals.most_common()),
        "tone_note": "tones are f0-segmental, not in TextGrids — tone "
                     "coverage owns to the D-REG realization analysis",
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
              indent=1)
    print(f"[bb06] {len(tgs)} TextGrids, {len(per_clip)} parsed, "
          f"{sum(inv.values())} phones; onsets {len(onsets)}, "
          f"nuclei {len(nuclei)}, finals {len(finals)}, "
          f"codas {dict(codas)}")
    print(f"[bb06] unmapped: {unknown}")
    print(f"[bb06] -> {OUT}")


if __name__ == "__main__":
    main()
