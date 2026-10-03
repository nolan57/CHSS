# -*- coding: utf-8 -*-
"""polyu_download_initials: L2 reference audio from PolyU Cantonese initials.

Source (user-provided):
  https://www.polyu.edu.hk/clc/cantonese/phoneticKnowledge/initial/recognizingInitial/

Audio pattern (from page JS):
  https://www.polyu.edu.hk/clc/cantonese/static/sound-mp3/{token}M.mp3  (male)
  https://www.polyu.edu.hk/clc/cantonese/static/sound-mp3/{token}F.mp3  (female)

Tokens are the single-character examples (聲母 column). These are
CALIBRATION EVIDENCE (Reference realization), not ground truth and not
the primitive object itself.

Writes:
  data_pipeline/polyu_initial/{ipa}_{letter}_{token}{M|F}.mp3
  data_pipeline/polyu_initial/manifest.json

Run:  python -X utf8 polyu_download_initials.py
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE, "data_pipeline", "polyu_initial")
MANIFEST = os.path.join(OUT_DIR, "manifest.json")
ROOT = "https://www.polyu.edu.hk/clc/cantonese/static/sound-mp3/"

# PolyU table: letter → (IPA, example token char, jyutping, meaning)
# (例字只取其聲母 — the recording is /C/+vowel+tone; calibration only)
TABLE = [
    ("b", "p", "爸", "baa1", "father"),
    ("p", "pʰ", "爬", "paa4", "crawl"),
    ("m", "m", "媽", "maa1", "mother"),
    ("f", "f", "花", "faa1", "flower"),
    ("d", "t", "打", "daa2", "hit"),
    ("t", "tʰ", "他", "taa1", "he"),
    ("n", "n", "拿", "naa4", "take"),
    ("l", "l", "啦", "laa1", "particle"),
    ("z", "ts", "渣", "zaa1", "dregs"),
    ("c", "tsʰ", "叉", "caa1", "fork"),
    ("s", "s", "沙", "saa1", "sand"),
    ("j", "j", "也", "jaa5", "also"),
    ("g", "k", "家", "gaa1", "home"),
    ("k", "kʰ", "卡", "kaa1", "card"),
    ("ng", "ŋ", "牙", "ngaa4", "tooth"),
    ("h", "h", "哈", "haa1", "ha"),
    ("gw", "kʷ", "瓜", "gwaa1", "melon"),
    ("kw", "kʷʰ", "誇", "kwaa1", "boast"),
    ("w", "w", "蛙", "waa1", "frog"),
    ("zero", "∅", "丫", "aa1", "zero-initial"),
]


def fetch(url: str, dest: str, timeout: float = 30.0) -> bool:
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
        print("  FAIL", url, e)
        return False


def main() -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    items = []
    n_ok = 0
    for letter, ipa, token, jyutping, gloss in TABLE:
        row = {
            "letter": letter, "ipa": ipa, "token": token,
            "jyutping": jyutping, "gloss": gloss,
            "note": "example is C+vowel+tone; use onset region only for calibration",
            "files": {},
        }
        for gender, suffix in (("male", "M"), ("female", "F")):
            name = f"{token}{suffix}.mp3"
            url = ROOT + urllib.parse.quote(name)
            fn = f"{letter}_{ipa.replace('ʰ','h').replace('ʷ','w').replace('ŋ','ng').replace('∅','zero')}_{token}{suffix}.mp3"
            dest = os.path.join(OUT_DIR, fn)
            ok = fetch(url, dest)
            row["files"][gender] = {
                "ok": ok, "url": url, "file": fn if ok else None,
                "bytes": os.path.getsize(dest) if ok else 0,
            }
            if ok:
                n_ok += 1
        items.append(row)
        print(letter, ipa, token,
              "M" if row["files"]["male"]["ok"] else "-",
              "F" if row["files"]["female"]["ok"] else "-")

    manifest = {
        "source": (
            "https://www.polyu.edu.hk/clc/cantonese/phoneticKnowledge/"
            "initial/recognizingInitial/"
        ),
        "role": (
            "L2 minimal acoustic anchors / calibration evidence — NOT ground "
            "truth and NOT the primitive object. Token = C+vowel+tone; extract "
            "onset region only. No large corpus."
        ),
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_items": len(items),
        "n_files_ok": n_ok,
        "items": items,
    }
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
    print("downloaded", n_ok, "files ->", OUT_DIR)
    return 0 if n_ok > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
