"""Build the minimal Cantonese recording script (Track D, Phase 0).

Orthogonal coverage from the vendored lexicon (no recordings needed):
  T tones 1-6 (open) + entering 7/8/9 (stop coda x tone 1/3/6),
  C stop codas -p/-t/-k, N nasal codas -m/-n/-ng,
  L long/short pairs (aa/a sharing onset+tone),
  S syllabic nasals (m/ng), P pinjam variant readings.
Emits can_record_script.json (machine) + can_record_script.txt
(read-aloud sheet for the singer) + performance-take instructions.
Target: <= 200 unique items; singer records 3 takes each (spec in txt).
"""
import json
import os
import re
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
LEX = os.path.join(BASE, "can_third_party", "jyut6ping3.chars.dict.yaml")
OUT_JSON = os.path.join(BASE, "can_record_script.json")
OUT_TXT = os.path.join(BASE, "can_record_script.txt")


def load():
    syl2chars = defaultdict(list)
    for ln in open(LEX, encoding="utf-8"):
        m = re.match(r"^(\S+)\t([a-z]+\d)", ln)
        if m:
            syl2chars[m.group(2)].append(m.group(1))
    return syl2chars


def pick(syl2chars, syl):
    cs = syl2chars.get(syl, [])
    if syl in PREFERRED and PREFERRED[syl] in cs:
        return PREFERRED[syl]
    return cs[0] if cs else None


# Common characters first: the singer must be able to read every item.
PREFERRED = {
    "si1": "诗", "si2": "史", "si3": "试", "si4": "时", "si5": "市", "si6": "是",
    "wai1": "威", "wai2": "委", "wai3": "喂", "wai4": "為", "wai5": "偉", "wai6": "胃",
    "ji1": "衣", "ji2": "以", "ji3": "意", "ji4": "移", "ji5": "已", "ji6": "二",
    "kap1": "級", "gaap3": "甲", "sap6": "十",
    "cat1": "七", "baat3": "八", "bat6": "拔",
    "bak1": "北", "baak3": "百", "luk6": "六",
    "sam1": "心", "jam1": "音", "san1": "新", "man4": "文",
    "seng1": "聲", "gang2": "梗",
    "m4": "唔", "ng4": "吳", "ng5": "五", "ng6": "悟",
    "hap2": "盒", "hok2": "鶴", "dip2": "碟", "gap2": "鴿", "gok2": "角",
}
# Hand-picked LONG/SHORT rime pairs (aa-subsystem length contrast only).
L_PAIRS = [
    ("daai6", "大", "dai6", "第"), ("naai5", "奶", "nei5", "你"),
    ("saai3", "曬", "sai3", "細"), ("baau1", "包", "bou1", "煲"),
    ("gaau1", "交", "gou1", "高"),
]


def main():
    syl2chars = load()
    items = []
    seq = [0]

    def add(cls, tone, jyut, note=""):
        ch = pick(syl2chars, jyut)
        if ch is None:
            return False
        seq[0] += 1
        items.append({"id": "CAN-%03d" % seq[0], "class": cls, "tone": tone,
                      "jyutping": jyut, "char": ch, "note": note})
        return True

    # T: open tones 1-6, fixed everyday open-syllable carriers (si/ji/wai).
    for t in "123456":
        for syl in ("si%s" % t, "ji%s" % t, "wai%s" % t):
            add("T", t, syl)
    # C: entering = stop coda x tone 1/3/6 (tones 7/8/9), everyday chars.
    for jyut, tone in (("kap1", "7"), ("gaap3", "8"), ("sap6", "9"),
                       ("cat1", "7"), ("baat3", "8"), ("bat6", "9"),
                       ("bak1", "7"), ("baak3", "8"), ("luk6", "9")):
        add("C", tone, jyut, "entering -%s" % jyut[-2])
    # N: nasal codas m/n/ng, everyday chars.
    for jyut in ("sam1", "jam1", "san1", "man4", "seng1", "gang2"):
        add("N", jyut[-1], jyut, "nasal -%s" % ("ng" if jyut.endswith("ng1") or jyut.endswith("ng2") else jyut[-2]))
    # L: hand-picked long/short pairs.
    for lj, lc, sj, sc in L_PAIRS:
        add("L", lj[-1], lj, "long half of pair")
        add("L", sj[-1], sj, "short half of pair")
    # S: syllabic nasals
    for syl in ("m2", "m4", "m6", "ng2", "ng4", "ng5", "ng6"):
        add("S", syl[-1], syl, "syllabic nasal")
    # P: pinjam changed-tone readings, everyday chars (gap2 pairs gaap2).
    for syl in ("aap2", "hap2", "hok2", "dip2", "gaap2", "gap2", "gok2"):
        add("P", syl[-1], syl, "changed-tone variant")
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump({"spec": "minimal orthogonal set T/C/N/L/S/P",
                   "n_items": len(items), "takes_per_item": 3,
                   "record_spec": {"sr": 16000, "channels": 1, "style": "dry, quiet room",
                                   "takes": 3, "extra_takes": [
                                       "5 slow octave glides on fixed vowel (system-ID)",
                                       "1 hummed scale, mouth closed (nasal+source lock)",
                                       "5 anchor syllables x 3 effort levels (soft/mid/loud)"]},
                   "items": items}, f, ensure_ascii=False, indent=1)
    with open(OUT_TXT, "w", encoding="utf-8") as f:
        f.write("Cantonese minimal recording script (%d items x 3 takes, 16kHz mono dry)\n" % len(items))
        f.write("Plus: 5 octave glides / 1 hummed scale / 5 anchors x 3 efforts.\n\n")
        for it in items:
            f.write("%s [%s tone-%s] %s (%s) %s\n" % (
                it["id"], it["class"], it["tone"], it["char"], it["jyutping"], it["note"]))
    print("[can-rec] items=%d -> %s" % (len(items), OUT_JSON))


if __name__ == "__main__":
    main()
