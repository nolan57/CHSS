"""Download Track D reference audio from CUHK Lexis (Phase 0+/MVP-07).

Source: https://humanum.arts.cuhk.edu.hk/Lexis/lexi-mf/sound/<jyut>.Mp3
  (44.1 kHz mono MP3, fixed-duration padded, single female speaker).
One file per can_record_script.json item (P-class pinjam variants are
404 upstream by design -> recorded as documented misses, NOT failures).
Retry x4 per URL (transfer jitter observed). Skip-if-present with
sha check. Audio NEVER committed (see .gitignore data_pipeline/can_audio/).

License posture (no explicit audio license published; CUHK general
disclaimer only): LOCAL research analysis only, with attribution +
source URL + access date in the manifest. No redistribution, no git.
Revisit if upstream publishes terms.
Writes: data_pipeline/can_audio/raw/<ID>_<jyut>.Mp3 + can_audio_manifest.json
"""
import hashlib
import json
import os
import sys
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
REC = os.path.join(BASE, "can_record_script.json")
RAW = os.path.join(BASE, "data_pipeline", "can_audio", "raw")
MANIFEST = os.path.join(BASE, "data_pipeline", "can_audio", "can_audio_manifest.json")
SRC_TMPL = "https://humanum.arts.cuhk.edu.hk/Lexis/lexi-mf/sound/%s.Mp3"
ATTRIBUTION = ("Audio (c) CUHK Humanum Lexis multifunctional character "
               "database; fetched for local non-commercial research "
               "analysis only, not redistributed.")
# Upstream files ONLY the canonical reading: pinjam variant labels have
# no audio on site (verified per character page 2026-09-25). Variant
# items resolve to their canonical file, flagged substituted in the
# manifest. Pinjam CONTENT stays unverified (user-recorded or dropped).
UPSTREAM_ALIAS = {"aap2": "aap3", "hap2": "hap6", "hok2": "hok6",
                  "dip2": "dip6", "gaap2": "gaap3", "gap2": "gap3",
                  "gok2": "gok3"}


def fetch(url, tries=4, timeout=60):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DSS-can-trackD"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(), None
        except Exception as e:  # noqa: BLE001
            last = e
    s = str(last)
    return None, ("HTTP404" if "404" in s else "FETCHFAIL:" + s[:80])


def main():
    os.makedirs(RAW, exist_ok=True)
    items = json.load(open(REC, encoding="utf-8"))["items"]
    man = {"source": SRC_TMPL % "<jyut>", "attribution": ATTRIBUTION,
           "upstream_alias": UPSTREAM_ALIAS,
           "items": [], "n_ok": 0, "n_sub": 0, "n_miss": 0}
    for it in items:
        fn = "%s_%s.Mp3" % (it["id"], it["jyutping"])
        path = os.path.join(RAW, fn)
        upstream = UPSTREAM_ALIAS.get(it["jyutping"], it["jyutping"])
        substituted = upstream != it["jyutping"]
        data, err = (None, None)
        if os.path.exists(path):
            data = open(path, "rb").read()
        else:
            data, err = fetch(SRC_TMPL % upstream)
            if data is not None:
                open(path, "wb").write(data)
        rec = {"id": it["id"], "jyutping": it["jyutping"], "char": it["char"],
               "class": it["class"], "speaker": "lexis-f1",
               "file": fn if data else None,
               "upstream_file": (upstream + ".Mp3") if data else None,
               "substituted": substituted and data is not None,
               "bytes": len(data) if data else 0,
               "sha16": hashlib.sha256(data).hexdigest()[:16] if data else None,
               "status": "OK" if data and not substituted else
                         ("OK_CANONICAL_SUB" if data else err)}
        man["items"].append(rec)
        if not data:
            man["n_miss"] += 1
        elif substituted:
            man["n_sub"] += 1
        else:
            man["n_ok"] += 1
        print("[can-audio] %s %-8s %s" % (rec["status"], it["jyutping"],
                                          rec["bytes"] or rec["status"]))
    json.dump(man, open(MANIFEST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[can-audio] ok=%d sub=%d miss=%d -> %s" % (
        man["n_ok"], man["n_sub"], man["n_miss"], MANIFEST))
    return 0


if __name__ == "__main__":
    sys.exit(main())
