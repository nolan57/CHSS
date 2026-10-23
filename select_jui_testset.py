# -*- coding: utf-8 -*-
"""select_jui_testset — pre-registered selection of the 50–100 character
Traditional-Chinese Cantonese lyric test set (L6-JUI follow-up, P-A selection).

Selection domain : syllables actually SUNG in the DiffSinger 1984 Cantonese
                   corpus (1,657 clips, phoneme-level transcriptions).
Readings         : hanzi->phoneme map from dictionaries/cantonese.txt (external,
                   DiffSinger project); tone-bearing jyutping from
                   data_pipeline/polyu_daily inventories (PolyU CLC, external).
Rule (pre-registered before selection):
  1. syllable frequency = occurrences in the sung corpus (ph_seq grouped into
     syllables: onset* nucleus coda?).
  2. candidate characters = chars whose dictionary phoneme tuple matches a sung
     syllable exactly (syllable -> char via dictionary inversion).
  3. greedy coverage: rank by (new onsets covered, new codas covered, new
     nuclei covered, sung frequency), take until 100 chars; after a 60-char
     floor only coverage-contributing additions are taken.
  4. every selected char carries: character, sung syllable(s), coverage flags,
     tone-bearing jyutping where available from polyu_daily (descriptive), and
     the count of homograph chars sharing the syllable.
No thresholds, no renderer interaction — this is a data-selection audit.
"""
import csv
import json
import os
import collections

CORPUS = "D:/Docs/DiffSinger/data/cantonese/raw/transcriptions.csv"
DICT = "D:/Docs/DiffSinger/dictionaries/cantonese.txt"
DAILY = "D:/Docs/SS/DSS_project/data_pipeline/polyu_daily"
OUT = "jui_testset_candidates.csv"
OUT_JSON = "jui_testset_candidates_out.json"

CODAS = {"m", "n", "ŋ", "p", "t", "k"}
VOWEL_MARKS = (":", "ː")  # corpus uses ASCII colon (ɔ:, a:u); unicode ː kept for safety


def is_nucleus(p):
    return any(m in p for m in VOWEL_MARKS) or p in (
        "ɐ", "ɐi", "ɐu", "ei", "ou", "ɵy", "ai", "au", "oi", "ui", "eɪ", "ou")


def syllabify(ph_seq):
    """Group a DiffSinger-Cantonese phoneme sequence into syllables:
    onset consonants -> nucleus -> optional coda. A nucleus ends the syllable
    unless the immediately following phone is a coda (V-C-V split)."""
    syllables = []
    cur = []
    n = len(ph_seq)
    for idx, p in enumerate(ph_seq):
        if p in ("SP", "AP"):
            if cur:
                syllables.append(tuple(cur))
                cur = []
            continue
        cur.append(p)
        if p in CODAS:
            syllables.append(tuple(cur))
            cur = []
        elif is_nucleus(p):
            nxt = ph_seq[idx + 1] if idx + 1 < n else None
            if nxt is None or nxt in ("SP", "AP") or nxt not in CODAS:
                syllables.append(tuple(cur))
                cur = []
    if cur:
        syllables.append(tuple(cur))
    return syllables


def main():
    # 1. dictionary: char -> phoneme tuple (external readings)
    char2ph = {}
    with open(DICT, encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) >= 2:
                ch, phs = parts[0], tuple(parts[1].split())
                char2ph.setdefault(ch, phs)
    # 2. sung syllable frequencies
    sung = collections.Counter()
    with open(CORPUS, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            for s in syllabify(row["ph_seq"].split()):
                if len(s) >= 1:
                    sung[s] += 1
    # 3. sung syllables that map to a character (exact phoneme-tuple match)
    syl2chars = collections.defaultdict(list)
    for ch, phs in char2ph.items():
        if phs in sung:
            syl2chars[phs].append(ch)
    # 4. polyu_daily tone-bearing jyutping per character
    jyut = {}
    for inv in ("inventory_vocab.json", "inventory_sentence.json"):
        try:
            d = json.load(open(os.path.join(DAILY, inv), encoding="utf-8"))
        except Exception:
            continue

        def walk(x):
            if isinstance(x, dict):
                if "text" in x and "jyutping" in x:
                    for ch in x["text"]:
                        jyut.setdefault(ch, set()).add(x["jyutping"])
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(d)

    def nuc_of(phs):
        return tuple(p for p in phs if is_nucleus(p) and p not in CODAS)

    # 5. greedy coverage selection
    cov_on, cov_coda, cov_nuc = set(), set(), set()
    cands = []
    for syl, freq in sung.items():
        chars = syl2chars.get(syl, [])
        if not chars:
            continue
        ch = chars[0]
        on = syl[0] if (syl[0] not in CODAS and not is_nucleus(syl[0])) else None
        coda = syl[-1] if syl[-1] in CODAS else None
        nuc = nuc_of(syl)
        cands.append(dict(char=ch, syl=" ".join(syl), freq=freq, on=on, coda=coda,
                          nuc=" ".join(nuc) if nuc else "", jyut="/".join(sorted(jyut.get(ch, []))),
                          n_chars=len(chars)))
    def key(c):
        return (0 if (c["on"] and c["on"] not in cov_on) else 1,
                0 if (c["coda"] and c["coda"] not in cov_coda) else 1,
                0 if (c["nuc"] and c["nuc"] not in cov_nuc) else 1,
                -c["freq"], c["char"])
    cands.sort(key=key)
    selected = []
    for c in cands:
        if len(selected) >= 100:
            break
        new = ((c["on"] and c["on"] not in cov_on) or (c["coda"] and c["coda"] not in cov_coda)
               or (c["nuc"] and c["nuc"] not in cov_nuc))
        if selected and not new and len(selected) >= 60:
            continue
        c["new_coverage"] = bool(new)
        selected.append(c)
        if c["on"]:
            cov_on.add(c["on"])
        if c["coda"]:
            cov_coda.add(c["coda"])
        if c["nuc"]:
            cov_nuc.add(c["nuc"])
    # 6. report
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["char", "sung_syllable", "sung_freq", "onset", "coda", "nucleus",
                    "jyutping(polyu_daily)", "homograph_chars", "new_coverage"])
        for c in selected:
            w.writerow([c["char"], c["syl"], c["freq"], c["on"] or "", c["coda"] or "",
                        c["nuc"], c["jyut"], c["n_chars"], c["new_coverage"]])
    # authoritative onset inventory: syllable-initial consonants of the corpus itself
    all_on = collections.Counter()
    for s, freq in sung.items():
        if s and s[0] not in CODAS and not is_nucleus(s[0]):
            all_on[s[0]] += freq
    missing_on = sorted(set(all_on) - cov_on)
    summary = {
        "selection_domain": "DiffSinger 1984 Cantonese singing corpus (1657 clips)",
        "sung_syllables_total": sum(sung.values()),
        "sung_syllable_types": len(sung),
        "chars_selected": len(selected),
        "onset_coverage": f"{len(cov_on)}/{len(all_on)}",
        "onsets_missing": missing_on,
        "onset_missing_freq": {m: all_on[m] for m in missing_on},
        "coda_coverage": f"{len(cov_coda)}/{len(CODAS)}",
        "nuclei_covered": len(cov_nuc),
        "chars_with_polyu_jyutping": sum(1 for c in selected if c["jyut"]),
        "rule": "pre-registered: coverage-greedy over sung frequency; 60-char floor before freq-only additions",
    }
    json.dump(dict(summary=summary, selected=selected), open(OUT_JSON, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("wrote", OUT, OUT_JSON)


if __name__ == "__main__":
    assert os.path.exists(CORPUS) and os.path.exists(DICT), "corpus/dictionary paths missing"
    main()
