# -*- coding: utf-8 -*-
"""polyu_download_vowels: L2 reference audio — PolyU Cantonese simple vowels.

Source: https://www.polyu.edu.hk/clc/cantonese/phoneticKnowledge/vowel/recognizingVowel/

7 單韻母 (simple vowels) + 2 syllabic nasals:
  aa 呀 · e 些 · i 衣 · o 柯 · u 烏 · oe 靴 · yu 於 · m 唔 · ng 五

Audio: /clc/cantonese/static/sound-mp3/{token}{M|F}.mp3
Token is a syllable (vowel+tone, sometimes with initial) — measure the
NUCLEUS (mid 50%) for formant anchors. Calibration evidence only.

Writes data_pipeline/polyu_vowel/{manifest.json, *.mp3}

Run:  python -X utf8 polyu_download_vowels.py
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE, "data_pipeline", "polyu_vowel")
MANIFEST = os.path.join(OUT_DIR, "manifest.json")
ROOT = "https://www.polyu.edu.hk/clc/cantonese/static/sound-mp3/"

# letter, IPA, token char, jyutping, maps_to_inventory_id
TABLE = [
    ("aa", "aː", "呀", "aa1", "a"),
    ("e", "ɛː", "些", "se1", "e"),      # se1 = s+e; nucleus is e
    ("i", "iː", "衣", "ji1", "i"),
    ("o", "ɔː", "柯", "o1", "o"),
    ("u", "uː", "烏", "wu1", "u"),
    ("oe", "œː", "靴", "hoe1", "oe"),
    ("yu", "yː", "於", "jyu1", "yu"),
    ("m", "m̩", "唔", "m4", "m_syllabic"),
    ("ng", "ŋ̩", "五", "ng5", "ng_syllabic"),
]


def fetch(url: str, dest: str, timeout: float = 30.0) -> bool:
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "DSS-phoneme-primitive-L2/1.0"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
            if len(data) < 200:
                return False
            with open(dest, "wb") as f:
                f.write(data)
            return True
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                print("  FAIL", url, e)
                return False
    return False


def main() -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    items = []
    n_ok = 0
    for letter, ipa, token, jyutping, inv_id in TABLE:
        row = {
            "letter": letter, "ipa": ipa, "token": token,
            "jyutping": jyutping, "inventory_id": inv_id,
            "note": "syllable token; use nucleus mid-50% for formant anchors",
            "files": {},
        }
        safe = letter.replace("ː", "")
        for gender, suffix in (("male", "M"), ("female", "F")):
            name = f"{token}{suffix}.mp3"
            url = ROOT + urllib.parse.quote(name)
            fn = f"{safe}_{token}{suffix}.mp3"
            dest = os.path.join(OUT_DIR, fn)
            ok = fetch(url, dest)
            row["files"][gender] = {
                "ok": ok, "url": url,
                "file": fn if ok else None,
                "bytes": os.path.getsize(dest) if ok else 0,
            }
            if ok:
                n_ok += 1
        items.append(row)
        print(letter, ipa, token, jyutping,
              "M" if row["files"]["male"]["ok"] else "-",
              "F" if row["files"]["female"]["ok"] else "-")

    manifest = {
        "source": (
            "https://www.polyu.edu.hk/clc/cantonese/phoneticKnowledge/"
            "vowel/recognizingVowel/"
        ),
        "role": (
            "L2 minimal acoustic anchors / calibration evidence — NOT ground "
            "truth. Token is a syllable (vowel+tone, sometimes +initial); "
            "measure nucleus only. No large corpus."
        ),
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_items": len(items),
        "n_files_ok": n_ok,
        "items": items,
    }
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
    print("downloaded", n_ok, "->", OUT_DIR)
    return 0 if n_ok > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
