# -*- coding: utf-8 -*-
"""polyu_download_daily: L3 reference audio — PolyU CLC daily-communication pages.

Sources (T2, fetched 2026-10-09):
  https://www.polyu.edu.hk/clc/cantonese/dailyExpression/index/
  https://www.polyu.edu.hk/clc/cantonese/dailyExpression/practicalExpression/

Inputs (committed inventories, zero dropped rows):
  data_pipeline/polyu_daily/inventory_vocab.json      138 items / 10 tabs
  data_pipeline/polyu_daily/inventory_sentence.json   117 items /  5 tabs

Audio: same pattern as the vowel page —
  https://www.polyu.edu.hk/clc/cantonese/static/sound-mp3/{sound_key}.mp3
(a few keys differ from the displayed text: 舊年→舊年2, 今年→今年2, 出年→出年2 —
already resolved inside the inventories' audio_url field).

Output:
  data_pipeline/polyu_daily/audio/{inv}_{tab_id}_{seq:03d}.mp3
  data_pipeline/polyu_daily/manifest.json   (per-item url/file/bytes/sha256_16)

Idempotent: existing non-empty files are skipped (re-run resumes).
Reference material for the T2 standard-pronunciation benchmark — NOT training
corpus; no large scale-up.

Run:  python -X utf8 polyu_download_daily.py [--limit N] [--force]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import urllib.request
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
IN_DIR = os.path.join(BASE, "data_pipeline", "polyu_daily")
OUT_DIR = os.path.join(IN_DIR, "audio")
MANIFEST = os.path.join(IN_DIR, "manifest.json")
UA = "DSS-phoneme-primitive-L3-daily/1.0"

INVENTORIES = [
    ("vocab", "inventory_vocab.json"),
    ("sentence", "inventory_sentence.json"),
]


def fetch(url: str, dest: str, timeout: float = 30.0) -> bool:
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="stop after N downloads")
    ap.add_argument("--force", action="store_true", help="re-fetch even if present")
    args = ap.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    items = []
    n_ok = n_skip = n_fail = n_done = 0

    for inv, fname in INVENTORIES:
        path = os.path.join(IN_DIR, fname)
        with io.open(path, encoding="utf-8") as f:
            inv_json = json.load(f)
        for tab in inv_json["tabs"]:
            for seq, it in enumerate(tab["items"], start=1):
                if args.limit and n_done >= args.limit:
                    break
                fn = f"{inv}_{tab['tab_id']}_{seq:03d}.mp3"
                dest = os.path.join(OUT_DIR, fn)
                url = it["audio_url"]
                if not args.force and os.path.exists(dest) and os.path.getsize(dest) >= 200:
                    ok, skipped = True, True
                else:
                    ok, skipped = fetch(url, dest), False
                if ok:
                    n_skip += int(skipped)
                    n_ok += int(not skipped)
                else:
                    n_fail += 1
                n_done += 1
                size = os.path.getsize(dest) if ok else 0
                sha = hashlib.sha256(io.open(dest, "rb").read()).hexdigest()[:16] if ok else None
                items.append({
                    "inventory": inv, "tab_id": tab["tab_id"], "tab_label": tab["label"],
                    "seq": seq, "role": it.get("role"),
                    "text": it["text"], "jyutping": it["jyutping"], "gloss": it.get("gloss"),
                    "sound_key": it["sound_key"], "url": url,
                    "ok": ok, "file": fn if ok else None,
                    "bytes": size, "sha256_16": sha,
                })
                if n_done % 50 == 0:
                    print(f"  .. {n_done} done")
            else:
                continue
            break
        else:
            continue
        break

    manifest = {
        "source": [
            "https://www.polyu.edu.hk/clc/cantonese/dailyExpression/index/",
            "https://www.polyu.edu.hk/clc/cantonese/dailyExpression/practicalExpression/",
        ],
        "audio_url_pattern": "https://www.polyu.edu.hk/clc/cantonese/static/sound-mp3/{sound_key}.mp3",
        "role": (
            "T2 reference material: standard-pronunciation benchmark against the "
            "PolyU daily-communication pages. Reference only — not training corpus."
        ),
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_items": len(items),
        "n_downloaded": n_ok, "n_skipped_cached": n_skip, "n_failed": n_fail,
        "items": items,
    }
    with io.open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
    print(f"total={len(items)} downloaded={n_ok} cached={n_skip} failed={n_fail} -> {OUT_DIR}")
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
