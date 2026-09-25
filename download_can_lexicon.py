"""Download + pin the Cantonese Jyutping lexicon (Track L, Phase 0).

Source: rime/rime-cantonese, file jyut6ping3.chars.dict.yaml
Fallback chain: raw.githubusercontent.com -> gh-proxy.com mirror.
Writes: can_third_party/jyut6ping3.chars.dict.yaml (+ .sha256 sidecar).
Evidence: provenance block is consumed by analyze_can_lexicon.py
-> can_lexicon_out.json. Re-run any time; byte-identical output.
"""
import hashlib
import os
import sys
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE, "can_third_party")
OUT = os.path.join(OUT_DIR, "jyut6ping3.chars.dict.yaml")
VERSION = "2026.08.10"
EXPECT_SIZE = 345329
EXPECT_SHA256 = "9b053a594c80eae76545bcdd83239884a49b1ba48b89ca0ab9e8daac79f33013"
URLS = [
    "https://raw.githubusercontent.com/rime/rime-cantonese/main/jyut6ping3.chars.dict.yaml",
    "https://gh-proxy.com/https://raw.githubusercontent.com/rime/rime-cantonese/main/jyut6ping3.chars.dict.yaml",
]
LICENSE_NOTE = ("rime-cantonese: CC-BY + ODbL "
                "(see upstream LICENSE-CC-BY / LICENSE-ODbL). "
                "Vendored for offline deterministic builds; "
                "re-fetch via this script.")


def fetch(url, timeout=120, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DSS-can-track0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001 - retry then fallback chain
            last = e
            print("[lexicon] try %d/%d failed: %s" % (i + 1, tries, e))
    raise last


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    data = None
    used = None
    for u in URLS:
        try:
            data = fetch(u)
            used = u
            break
        except Exception as e:  # noqa: BLE001 - fallback chain
            print("[lexicon] failed %s: %s" % (u, e))
    if data is None:
        print("[lexicon] ALL SOURCES FAILED -> hand-built G-CAN-01 fixture fallback")
        return 2
    sha = hashlib.sha256(data).hexdigest()
    print("[lexicon] url=%s" % used)
    print("[lexicon] bytes=%d sha256=%s" % (len(data), sha))
    ok = (len(data) == EXPECT_SIZE and sha == EXPECT_SHA256)
    print("[lexicon] pin-match=%s (version %s)" % (ok, VERSION))
    if not ok:
        print("[lexicon] UPSTREAM CHANGED - review before vendoring")
        return 3
    with open(OUT, "wb") as f:
        f.write(data)
    with open(OUT + ".sha256", "w", encoding="utf-8") as f:
        f.write("%s  %s\n# %s\n# %s\n" % (sha, os.path.basename(OUT), used, LICENSE_NOTE))
    print("[lexicon] vendored %s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
