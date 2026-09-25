"""E0 — Jyutping phonological compiler (Cantonese-Exclusive Physics Branch).

Jyutping syllable -> phonological compiler -> gesture score.
Six compiler inputs (Segment / Tone / Duration / Checkedness /
Nasality / Context) -> five gesture states (Laryngeal / Oral
constriction / Pressure / Velum / Event source).

Deterministic, no RNG. Tone targets are "tone-targets-v0"
HYPOTHESIS placeholders (G-CAN-02/03 decide); structure is the
contract, values are versioned. Entering tones 7/8/9 derive as
tone 1/3/6 + stop coda; stop coda + tone 2/4/5 = pinjam variant
(flagged, never an error). Mandarin path untouched.
"""
import json
import os
import re

BASE = os.path.dirname(os.path.abspath(__file__))
LEX = os.path.join(BASE, "can_third_party", "jyut6ping3.chars.dict.yaml")
GESTURE_OUT = os.path.join(BASE, "can_gesture_score.json")
TONE_TARGETS_VERSION = "tone-targets-v0-hypothesis"

INITIALS = ["gw", "kw", "ng", "b", "p", "m", "f", "d", "t", "n", "l",
            "g", "k", "h", "w", "z", "c", "s", "j"]

FINALS = {
    "aa", "aai", "aau", "aam", "aan", "aang", "aap", "aat", "aak",
    "a", "ai", "au", "am", "an", "ang", "ap", "at", "ak",
    "e", "ei", "eu", "em", "en", "eng", "ep", "et", "ek",
    "i", "iu", "im", "in", "ing", "ip", "it", "ik",
    "o", "oi", "ou", "on", "ong", "ot", "ok",
    "u", "ui", "un", "ung", "up", "ut", "uk",
    "oe", "oeng", "oet", "oek",
    "eo", "eoi", "eon", "eot",
    "yu", "yun", "yut",
    "m", "ng",
}
STOP_CODAS = ("p", "t", "k")
NASAL_CODAS = ("m", "n", "ng")
ENTER_MAP = {"1": "7", "3": "8", "6": "9"}  # open tone -> entering tone

# Normalized pitch-space targets (0..1); v0 HYPOTHESIS, G-CAN-02/03 decide.
TONE_TARGETS = {
    "1": {"contour": "level", "points": [1.0, 1.0]},
    "2": {"contour": "rise", "points": [0.4, 0.7, 1.0]},
    "3": {"contour": "level", "points": [0.6, 0.6]},
    "4": {"contour": "fall", "points": [0.2, 0.1, 0.0]},
    "5": {"contour": "rise", "points": [0.4, 0.5, 0.6]},
    "6": {"contour": "level", "points": [0.4, 0.4]},
}
ONSET_EVENT = {
    "b": "burst", "p": "burst_aspirated", "d": "burst", "t": "burst_aspirated",
    "g": "burst", "k": "burst_aspirated", "gw": "burst_labialized",
    "kw": "burst_aspirated_labialized", "z": "affricate", "c": "affricate_aspirated",
    "j": "affricate_palatal", "s": "frication", "f": "frication", "h": "frication",
    "m": "nasal_murmur", "n": "nasal_murmur", "ng": "nasal_murmur",
    "l": "lateral", "w": "glide", "": "vowel_onset",
}


def split_onset_rime(body):
    for ini in INITIALS:
        if body.startswith(ini) and body[len(ini):] in FINALS:
            return ini, body[len(ini):]
    if body in FINALS:  # zero initial (vowel-led) or syllabic nasal
        return "", body
    return None, None


def duration_class(rime, checked):
    if checked:
        return "CHECKED"
    if rime in ("m", "ng"):
        return "SYLLABIC"
    if rime.startswith("aa") or rime in ("oeng", "eoi"):
        return "LONG"
    if (re.match(r"^a[iu]?[mngptk]?$", rime) or rime == "a"
            or rime in ("ei", "ou", "eu")):
        return "SHORT"
    return "NEUTRAL"


def compile_syllable(syl):
    """syl like 'gaap3' -> gesture-score record (dict). Raises ValueError."""
    m = re.match(r"^([a-z]+)([1-6])$", syl)
    if not m:
        raise ValueError("tone parse fail: %s" % syl)
    body, tone = m.group(1), m.group(2)
    onset, rime = split_onset_rime(body)
    if rime is None:
        raise ValueError("inventory fail: %s" % syl)
    checked = any(rime.endswith(c) for c in STOP_CODAS) and rime not in ("m", "ng")
    nasal = any(rime.endswith(c) for c in NASAL_CODAS) and rime not in ("m", "ng")
    syllabic = rime in ("m", "ng")
    pinjam = checked and tone not in "136"
    disp_tone = ENTER_MAP.get(tone, tone) if (checked and not pinjam) else tone
    tgt = dict(TONE_TARGETS[tone])  # entering reuses open-tone shape + truncated
    return {
        "jyutping": syl,
        "segment": {"onset": onset if not syllabic else "SYLLABIC",
                    "rime": rime, "syllabic": syllabic},
        "tone": {"written": tone, "canonical": disp_tone,
                 "checked": checked, "pinjam_variant": pinjam},
        "duration": {"class": duration_class(rime, checked)},
        "checkedness": {"stop_coda": checked,
                        "coda": rime[-1] if checked else None},
        "nasality": {"nasal_coda": nasal,
                     "coda": rime[-2:] if rime.endswith("ng") and nasal
                     else (rime[-1] if nasal else None)},
        "context": {"neighbors": None, "pinjam_flag": pinjam},
        "laryngeal": {"targets": tgt["points"], "contour": tgt["contour"],
                      "targets_version": TONE_TARGETS_VERSION,
                      "truncated": checked and not pinjam},
        "oral": {"constriction": "closure_%s" % onset if onset in
                 ("b", "p", "d", "t", "g", "k", "gw", "kw", "z", "c", "j")
                 else ("narrowing_%s" % onset if onset else "vowel_%s" % rime)},
        "pressure": {"states": ["CLOSED", "PRESSURE_BUILD", "HELD",
                                "RELEASE_TRUNCATED"] if checked
                     else ["OPEN"]},
        "velum": {"states": ["CLOSED", "OPENING", "OPEN"] if (nasal or syllabic)
                  else ["CLOSED"]},
        "event": {"onset": ONSET_EVENT.get(onset, "vowel_onset"),
                  "coda_release": False if checked else None},
    }


def load_lexicon_syllables():
    syls = set()
    for ln in open(LEX, encoding="utf-8"):
        m = re.match(r"^\S+\t([a-z]+[1-6])", ln)
        if m:
            syls.add(m.group(1))
    return sorted(syls)


def main():
    recs = {}
    errors = []
    for syl in load_lexicon_syllables():
        try:
            recs[syl] = compile_syllable(syl)
        except ValueError as e:  # noqa: BLE001 - collected into evidence
            errors.append(str(e))
    with open(GESTURE_OUT, "w", encoding="utf-8") as f:
        json.dump({"tone_targets_version": TONE_TARGETS_VERSION,
                   "n": len(recs), "errors": errors, "records": recs},
                  f, ensure_ascii=False, indent=1, sort_keys=True)
    print("[can-e0] compiled=%d errors=%d -> %s" % (len(recs), len(errors), GESTURE_OUT))
    for e in errors[:10]:
        print("  ERR", e)


if __name__ == "__main__":
    main()
