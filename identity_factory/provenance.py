# -*- coding: utf-8 -*-
"""Provenance — every package answers source questions (EP-01-5, IF-G01/G05)."""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Optional, Sequence


def sha16_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def sha16_obj(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True)
class ProvenanceRecord:
    """Immutable source chain for one identity package."""
    corpus: str
    audio_paths_note: str
    measurement_tool: str
    windows_used: int
    windows_rejected: int
    aggregation: str
    inversion_version: str
    solver: str
    validation: str
    source_files: Mapping[str, str] = field(default_factory=dict)  # name -> sha16
    rejected_window_ids: Sequence[str] = field(default_factory=tuple)
    extra: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["source_files"] = dict(self.source_files)
        d["rejected_window_ids"] = list(self.rejected_window_ids)
        d["extra"] = dict(self.extra)
        d["rebuild_contract"] = "rebuild == reproducible (content-hash seeds; no RNG at aggregate)"
        return d

    def is_complete(self) -> bool:
        return bool(self.corpus) and bool(self.measurement_tool) \
            and bool(self.aggregation) and bool(self.inversion_version) \
            and bool(self.solver) and self.windows_used >= 0


def file_shas(paths: Mapping[str, str]) -> dict:
    """Map logical name -> sha16 of an existing file."""
    out = {}
    for name, path in paths.items():
        if os.path.isfile(path):
            out[name] = sha16_file(path)
        else:
            out[name] = "MISSING"
    return out
