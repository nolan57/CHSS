# -*- coding: utf-8 -*-
"""Minimal Jyutping -> sentence-spec parser for the local player.

Only the inventories that render_sentence_runtime.build_sentence actually
supports are accepted; anything else is rejected with a readable reason
(no silent fallback). This is a demo front end, not a phonology gate.

Supported onsets : b p d t g k m n ng h w j  (ng -> "?")
Supported finals : a aau ai au e ei eoi i iu o ou u ui
Supported codas  : m n ng
Tones            : 1..6 (default 1)
"""
from __future__ import annotations

ONSETS = ["ng", "b", "p", "d", "t", "g", "k", "m", "n", "h", "w", "j"]
ASPIRATED = {"p", "t", "k"}
FINAL_MAP = {
    "aa": "a", "a": "a", "aai": "ai", "aau": "aau", "ai": "ai", "au": "au",
    "e": "e", "ei": "ei", "eoi": "eoi", "i": "i", "iu": "iu", "o": "o",
    "ou": "ou", "u": "u", "ui": "ui",
}
CODAS = {"m": "m", "n": "n", "ng": "?"}
INVENTORY = (
    "onsets b p d t g k m n ng h w j; finals "
    + " ".join(sorted(FINAL_MAP)) + "; codas m n ng; tones 1-6"
)


def parse_token(tok: str) -> dict:
    t = (tok or "").strip().lower()
    if not t:
        raise ValueError("empty token")
    tone = 1
    if t[-1].isdigit():
        tone = int(t[-1])
        t = t[:-1]
        if not 1 <= tone <= 6:
            raise ValueError("%r: tone must be 1-6" % tok)
    if not t.isalpha():
        raise ValueError("%r: letters + optional tone digit only" % tok)

    onset = None
    rest = t
    for cand in ONSETS:
        if rest.startswith(cand):
            onset = cand
            rest = rest[len(cand):]
            break
    if rest == "":
        raise ValueError("%r: a final is required (syllabic m/ng not supported)" % tok)
    if onset is None and rest[0] not in "aeiou":
        raise ValueError("%r: onset %r is not in the demo inventory (%s)"
                         % (tok, rest[0], INVENTORY))

    coda = None
    for c in ("ng", "m", "n"):
        if rest.endswith(c) and len(rest) > len(c):
            stem = rest[:-len(c)]
            if stem in FINAL_MAP:
                coda = CODAS[c]
                rest = stem
                break
    if rest not in FINAL_MAP:
        raise ValueError(
            "%r: final %r not in the demo inventory (%s)" % (tok, rest, INVENTORY))
    if onset is None and coda is not None:
        raise ValueError("%r: coda without onset is not supported" % tok)
    spec = {"onset": ("?" if onset == "ng" else onset), "final": FINAL_MAP[rest],
            "tone": tone}
    if onset in ASPIRATED:
        spec["aspirated"] = True
    if coda is not None:
        spec["coda"] = coda
    return spec


def parse_text(text: str) -> list:
    toks = [x for x in (text or "").replace(",", " ").split() if x]
    if not toks:
        raise ValueError("type at least one syllable")
    if len(toks) > 12:
        raise ValueError("at most 12 syllables per render")
    return [parse_token(t) for t in toks]


if __name__ == "__main__":
    import sys
    for t in (sys.argv[1:] or ["ma1", "nei5", "hou2"]):
        print(t, "->", parse_token(t))
