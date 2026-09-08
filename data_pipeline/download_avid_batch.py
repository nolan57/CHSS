"""Track A batch: download the balanced 10-speaker AVID subset (5M+5F)
via ranged-zip member extraction. Resumable: skips existing files.
Usage: python download_avid_batch.py"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from avid_zenodo import load_index, get_member

BASE = os.path.dirname(os.path.abspath(__file__))
sel = json.load(open(os.path.join(BASE, "avid_speaker_genders.json")))
selected = sel["selected_balanced_10"]
done_marker = os.path.join(BASE, "avid_batch_done.json")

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
for spk in selected:
    if spk not in by_spk:
        results.append({"spk": spk, "status": "not-found"})
        continue
    name, csize = by_spk[spk]
    out = os.path.join(BASE, "avid_" + name.split("/")[-1])
    if os.path.exists(out) and abs(os.path.getsize(out) - csize) < 1 << 20:
        results.append({"spk": spk, "status": "already"})
        print(f"[skip] {spk} exists", flush=True)
        continue
    print(f"[get ] {spk}: {name} ({csize/1e6:.1f} MB)", flush=True)
    get_member(name, out)
    results.append({"spk": spk, "status": "downloaded",
                    "mb": os.path.getsize(out) / 1e6})
    print(f"[done] {spk}: {results[-1]['mb']:.1f} MB", flush=True)

json.dump(results, open(done_marker, "w"), indent=1)
print("batch complete:", sum(1 for r in results if r["status"] != "not-found"),
      "/", len(selected))
