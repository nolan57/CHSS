"""Track A batch-2: download additional AVID speakers to address spk9 coverage gap.

Background: M5.5-08 baseline report registered a held-out closure MAE caveat:
spk9 CQ std 0.162 = 1.6-2.4× training speakers → coverage limit. This
batch-2 adds more speakers (especially spk9) to broaden CQ dynamic range.

Strategy:
  - spk9 (THE missing speaker) - primary target
  - Additional diverse speakers (more male/female variety)
  - Different CQ range speakers to improve biological diversity

Usage: python download_avid_batch2.py [--speakers 9 20 23 ...]
"""
import json
import os
import sys
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from avid_zenodo import load_index, get_member

BASE = os.path.dirname(os.path.abspath(__file__))


def main(speakers):
    print(f"AVID batch-2: targeting {len(speakers)} speakers {speakers}")

    idx = load_index()
    by_spk = {}
    for e in idx["entries"]:
        n = e["name"]
        if n.startswith("__MACOSX") or "/Repository 1/" not in n:
            continue
        base = n.split("/")[-1]
        if base.startswith("Spk") and base.endswith(".wav"):
            spk = base[3:].split("_")[0]
            by_spk.setdefault(spk, (n, e["csize"]))

    results = []
    for spk in speakers:
        if spk not in by_spk:
            results.append({"spk": spk, "status": "not-found"})
            print(f"[WARN] Spk{spk} not in index")
            continue
        name, csize = by_spk[spk]
        out = os.path.join(BASE, "avid_" + name.split("/")[-1])
        if os.path.exists(out) and abs(os.path.getsize(out) - csize) < 1 << 20:
            results.append({"spk": spk, "status": "already"})
            print(f"[skip] Spk{spk} exists ({os.path.getsize(out)/1e6:.1f} MB)")
            continue
        print(f"[get ] Spk{spk}: {name} ({csize/1e6:.1f} MB)")
        try:
            get_member(name, out)
            results.append({
                "spk": spk,
                "status": "downloaded",
                "mb": os.path.getsize(out) / 1e6,
            })
            print(f"[done] Spk{spk}: {results[-1]['mb']:.1f} MB")
        except Exception as e:
            results.append({"spk": spk, "status": "error", "error": str(e)})
            print(f"[ERROR] Spk{spk}: {e}")

    # Update batch marker
    done_marker = os.path.join(BASE, "avid_batch2_done.json")
    with open(done_marker, "w") as f:
        json.dump(results, f, indent=1)
    print(f"\nDone. Results: {done_marker}")
    n_ok = sum(1 for r in results
               if r["status"] in ("downloaded", "already"))
    print(f"Result: {n_ok}/{len(speakers)} successful")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--speakers", type=str,
                    default="9,20,23,24,25,26,29,31,33",
                    help="Comma-separated speaker IDs to download")
    args = ap.parse_args()
    speakers = [s.strip() for s in args.speakers.split(",")]
    sys.exit(main(speakers))
