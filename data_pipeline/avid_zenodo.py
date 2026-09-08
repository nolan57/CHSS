"""AVID (Aalto Vocal Intensity Database) ranged-zip access — Zenodo 10524873.

CC-BY-4.0, 50 speakers (25M/25F), 44.1 kHz two-channel recordings
(ch1/ch2 = speech + EGG; first 5 s of each file is a calibration tone),
four vocal-intensity categories. The Zenodo archive is a single 9.9 GB zip;
this module reads its central directory over HTTP Range requests and
downloads INDIVIDUAL members, so a single speaker (~100-160 MB) can be
fetched without pulling the whole archive.

Usage:
  python avid_zenodo.py list [--filter Spk1]     # list members
  python avid_zenodo.py get "AVID/Repository 1/Spk11_1606.wav" [out]
"""
import io
import json
import os
import struct
import sys
import urllib.request
import zlib

BASE = os.path.dirname(os.path.abspath(__file__))
RECORD = "10524873"
INDEX_PATH = os.path.join(BASE, "avid_zip_index.json")


def record_meta(record=RECORD):
    req = urllib.request.Request(f"https://zenodo.org/api/records/{record}")
    return json.load(urllib.request.urlopen(req, timeout=60))


def _fetch_range(url, start, end):
    req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
    return urllib.request.urlopen(req, timeout=300).read()


def build_index(meta_path=os.path.join(BASE, "avid_meta.json")):
    """Fetch the zip central directory over range requests; cache locally.
    Handles zip64 (archive > 4 GB): 0xFFFFFFFF fixed fields are resolved
    from the 0x0001 extra header."""
    if os.path.exists(meta_path):
        d = json.load(open(meta_path))
    else:
        d = record_meta()
        json.dump(d, open(meta_path, "w"))
    f = [x for x in d["files"] if x["key"].endswith("AVID.zip")][0]
    url, size = f["links"]["self"], f["size"]
    tail_n = min(size, 1 << 20)
    tail = _fetch_range(url, size - tail_n, size - 1)
    eocd = tail.rfind(b"PK" + bytes([6, 6]))
    if eocd < 0:
        eocd = tail.rfind(b"PK" + bytes([5, 6]))
        cd_size, cd_off = struct.unpack_from("<II", tail, eocd + 12)
    else:
        cd_size, cd_off = struct.unpack_from("<QQ", tail, eocd + 40)
    cd = _fetch_range(url, cd_off, cd_off + cd_size - 1)
    entries, pos = [], 0
    SIG = b"PK" + bytes([1, 2])
    while pos < len(cd) and cd[pos:pos + 4] == SIG:
        nlen, elen, clen = struct.unpack_from("<HHH", cd, pos + 28)
        method = struct.unpack_from("<H", cd, pos + 10)[0]
        csize32 = struct.unpack_from("<I", cd, pos + 20)[0]
        lho32 = struct.unpack_from("<I", cd, pos + 42)[0]
        extra = cd[pos + 46 + nlen: pos + 46 + nlen + elen]
        zfields, epos = {}, 0
        while epos + 4 <= len(extra):
            hid, hsz = struct.unpack_from("<HH", extra, epos)
            if hid == 0x0001:
                zdata = extra[epos + 4: epos + 4 + hsz]
                zpos = 0
                for key, is64 in (("usize", csize32 == 0xFFFFFFFF),
                                  ("csize", csize32 == 0xFFFFFFFF),
                                  ("lho", lho32 == 0xFFFFFFFF)):
                    if is64 and zpos + 8 <= len(zdata):
                        zfields[key] = struct.unpack_from("<Q", zdata, zpos)[0]
                        zpos += 8
                break
            epos += 4 + hsz
        csize = zfields.get("csize", csize32)
        lho = zfields.get("lho", lho32)
        name = cd[pos + 46: pos + 46 + nlen].decode("utf-8", "ignore")
        entries.append({"name": name, "method": method, "csize": csize,
                        "lho": lho})
        pos += 46 + nlen + elen + clen
    idx = {"url": url, "size": size, "entries": entries}
    json.dump(idx, open(INDEX_PATH, "w"))
    return idx


def load_index():
    if not os.path.exists(INDEX_PATH):
        return build_index()
    return json.load(open(INDEX_PATH))


def get_member(name, out_path=None, index=None):
    """Download one zip member via range requests (handles stored/deflate)."""
    idx = index or load_index()
    ent = next(e for e in idx["entries"] if e["name"] == name)
    url = idx["url"]
    lh = _fetch_range(url, ent["lho"], ent["lho"] + 512)
    nlen, elen = struct.unpack_from("<HH", lh, 26)
    data_start = ent["lho"] + 30 + nlen + elen
    comp = _fetch_range(url, data_start, data_start + ent["csize"] - 1)
    if ent["method"] == 0:
        raw = comp
    elif ent["method"] == 8:
        raw = zlib.decompress(comp, -15)
    else:
        raise ValueError(f"unsupported zip method {ent['method']}")
    if out_path:
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        open(out_path, "wb").write(raw)
        return out_path
    return raw


def main():
    ap = sys.argv[1:]
    idx = load_index()
    names = [e["name"] for e in idx["entries"]
             if not e["name"].startswith("__MACOSX") and e["csize"] > 0]
    if not ap or ap[0] == "list":
        filt = ap[1] if len(ap) > 1 else ""
        for n in names:
            if filt.lower() in n.lower():
                sz = next(e["csize"] for e in idx["entries"] if e["name"] == n)
                print(f"{sz/1e6:9.2f} MB  {n}")
    elif ap[0] == "get":
        out = ap[2] if len(ap) > 2 else os.path.basename(ap[1])
        get_member(ap[1], out)
        print("saved", out, f"({os.path.getsize(out)/1e6:.1f} MB)")


if __name__ == "__main__":
    main()
