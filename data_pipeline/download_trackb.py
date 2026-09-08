"""Track B (singing-domain) acquisition — ace-opencpop-segments via hf-mirror.

Dataset: espnet/ace-opencpop-segments (CC-BY-NC-4.0, non-commercial research)
  = Opencpop segments: 100 Chinese pop songs, single professional female
  singer, 3756 utterances / 5.2 h, audio + note/MIDI + phoneme annotations.
  Shard layout: data/train-000XX-of-00089.parquet (~477 MB each, ~42 GB total)
  + data/test-000XX-of-00005.parquet.

Usage:
  python download_trackb.py list
  python download_trackb.py get data/test-00000-of-00005.parquet
  python download_trackb.py get-all --limit N     # N shards, resumable
"""
import os
import sys
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "trackb_opencpop")
MIRROR = "https://hf-mirror.com"
REPO = "datasets/espnet/ace-opencpop-segments"
RESOLVE = f"{MIRROR}/{REPO}/resolve/main"

SHARDS = ([f"data/test-{i:05d}-of-00005.parquet" for i in range(5)] +
          [f"data/train-{i:05d}-of-00089.parquet" for i in range(89)])


def fetch(name, out=None):
    out = out or os.path.join(OUT, os.path.basename(name))
    os.makedirs(OUT, exist_ok=True)
    req = urllib.request.Request(f"{RESOLVE}/{name}")
    with urllib.request.urlopen(req, timeout=600) as r, open(out, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    print("saved", out, f"({os.path.getsize(out)/1e6:.1f} MB)")
    return out


def main():
    if len(sys.argv) < 2 or sys.argv[1] == "list":
        for s in SHARDS:
            p = os.path.join(OUT, os.path.basename(s))
            mark = "[have]" if os.path.exists(p) else "     "
            print(mark, s)
    elif sys.argv[1] == "get":
        fetch(sys.argv[2])
    elif sys.argv[1] == "get-all":
        limit = int(sys.argv[sys.argv.index("--limit") + 1]) \
            if "--limit" in sys.argv else len(SHARDS)
        for s in SHARDS:
            if limit <= 0:
                break
            p = os.path.join(OUT, os.path.basename(s))
            if os.path.exists(p):
                continue
            fetch(s)
            limit -= 1


if __name__ == "__main__":
    main()
