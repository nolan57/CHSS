# -*- coding: utf-8 -*-
"""range_parquet.py -- seekable HTTP-range reader for remote Parquet files.

Lets pyarrow read ONLY the column chunks it needs (e.g. the phoneme columns of
a 455 MB shard) via HTTP Range requests, instead of downloading the shard.
Block-cached; falls back to increasing block size on repeated reads.
"""
import os
import subprocess
import tempfile

BLOCK = 8 * 1024 * 1024


class RangeReader:
    """File-like (seek/read/tell/size) backed by HTTP range fetches via curl."""

    def __init__(self, url, total_size=None):
        self.url = url
        self.pos = 0
        self._cache = {}          # block_idx -> bytes
        self._size = total_size if total_size else self._head_size()

    def _head_size(self):
        out = subprocess.run(
            ["curl.exe", "-sIL", "--max-time", "30", self.url],
            capture_output=True, text=True)
        sizes = [ln.split(":", 1)[1].strip()
                 for ln in out.stdout.splitlines()
                 if ln.lower().startswith("content-length")]
        return int(sizes[-1])

    def _fetch(self, start, end):
        want = end - start + 1
        last = b""
        for attempt in range(5):
            fd, tmp = tempfile.mkstemp(suffix=".blk")
            os.close(fd)
            try:
                subprocess.run(
                    ["curl.exe", "-sL", "-r", f"{start}-{end}", "-o", tmp,
                     "--max-time", "180", self.url],
                    capture_output=True)
                with open(tmp, "rb") as f:
                    last = f.read()
            finally:
                if os.path.exists(tmp):
                    os.remove(tmp)
            if len(last) == want:
                return last
        raise IOError(f"range fetch failed {start}-{end}: "
                      f"got {len(last)} of {want} bytes")

    def _block(self, i):
        if i not in self._cache or not self._cache[i]:
            start = i * BLOCK
            end = min(self._size - 1, start + BLOCK - 1)
            self._cache[i] = self._fetch(start, end)
        return self._cache[i]

    def seek(self, off, whence=0):
        if whence == 0:
            self.pos = off
        elif whence == 1:
            self.pos += off
        else:
            self.pos = self._size + off
        return self.pos

    def tell(self):
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self._size - self.pos
        n = max(0, min(n, self._size - self.pos))
        out = bytearray()
        while len(out) < n:
            i = self.pos // BLOCK
            off = self.pos % BLOCK
            blk = self._block(i)
            take = min(n - len(out), len(blk) - off)
            if take <= 0:
                break
            out += blk[off:off + take]
            self.pos += take
        return bytes(out)

    def readable(self):
        return True

    def seekable(self):
        return True


def open_remote_parquet(url, attempts=4):
    """fsspec HTTP block-cache reader; retries transient failures."""
    import time
    import pyarrow.parquet as pq
    import fsspec
    last = None
    for _ in range(attempts):
        try:
            of = fsspec.open(url, "rb", block_size=8 * 1024 * 1024,
                             cache_type="blockcache").open()
            return pq.ParquetFile(of)
        except Exception as exc:
            last = exc
            time.sleep(3)
    raise RuntimeError(f"open_remote_parquet failed after {attempts}: {last}")
