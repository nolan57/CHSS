# -*- coding: utf-8 -*-
"""build_vowel_transfer_table: measure the certified chain's per-vowel
steady-state transfer gain on an F0 grid (feedforward compensation for the
2026-10-31 per-syllable level lottery).

Diagnosis: the KL waveguide's narrow formants + tonal LF source give each
(certified final geometry, F0) pair a strongly F0- and vowel-dependent
radiation efficiency — steady-state test: /i/@263 Hz radiates ~20 dB louder
than /ei/@220 Hz. The template-driven sentence renderer needs per-syllable
feedforward gains so the rendered loudness contour follows the NATIVE
clip's envelope instead of this transfer lottery.

The table is MEASURED from the frozen chain (steady LF phonation through
TractWaveguide at the certified geometry, M4 posture per place applied as
the sentence builder does) — no imagined values.

Usage:  python -X utf8 build_vowel_transfer_table.py
Out:    vowel_transfer_table.json  {final: {f0_hz: output_rms_db}}
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from tract.waveguide import TractWaveguide
from tract.source_interface import lf_flow_f0t, GLOTTAL_FLOW_GAIN
from render_sentence_runtime import (
    a44_of, _with_posture, _onset_place, NASAL_PLACE, STOP_PLACE,
)

OUT = os.path.join(BASE, "vowel_transfer_table.json")
FINALS = ["a", "aau", "ai", "au", "e", "ei", "eoi", "i", "iu",
          "o", "ou", "u", "ui"]
F0_GRID = list(range(150, 401, 25))
DUR = 0.30


def main() -> int:
    wg = TractWaveguide(loss_alpha=0.15, r_lip=-0.95, a_glottis=8e-6)

    def steady_db(geom, f0):
        areas = torch.from_numpy(np.asarray(geom, dtype=np.float32))
        n_src = int(DUR * 44100)
        u = lf_flow_f0t(np.full(int(DUR / 0.005), float(f0)), n_src,
                        sample_rate=44100)
        n_lat = int(round(DUR * wg.sample_rate))
        u_lat = torch.nn.functional.interpolate(
            u.unsqueeze(1), size=n_lat, mode="linear",
            align_corners=False).squeeze(1) * GLOTTAL_FLOW_GAIN
        with torch.no_grad():
            p = wg.forward_varying(areas.repeat(n_lat, 1), u_lat)
        y = p.squeeze().numpy()[int(0.05 * n_lat):int(0.25 * n_lat)]
        return 20 * np.log10(max(float(np.sqrt(np.mean(y ** 2))), 1e-12))

    table = {}
    for fin in FINALS:
        # the sentence builder postures the vowel by the syllable's onset
        # place; the table stores the RAW geometry transfer and the
        # postured variant per place (the renderer picks by onset)
        row = {"raw": {}, "postured": {}}
        a_raw = a44_of(fin)
        for f0 in F0_GRID:
            row["raw"][str(f0)] = round(steady_db(a_raw, f0), 2)
        for place in ("labial", "alveolar", "velar"):
            a_p = _with_posture(a_raw, place)
            d = {}
            for f0 in F0_GRID:
                d[str(f0)] = round(steady_db(a_p, f0), 2)
            row["postured"][place] = d
        table[fin] = row
        print(f"{fin}: raw@200 {row['raw']['200']} dB  "
              f"spread {max(row['raw'].values()) - min(row['raw'].values()):.1f} dB",
              flush=True)

    meta = {
        "purpose": "feedforward per-syllable transfer compensation for the "
                   "template-driven sentence renderer (2026-10-31 level "
                   "lottery diagnosis)",
        "chain": "LF steady phonation @f0 -> TractWaveguide(loss_alpha=0.15, "
                 "r_lip=-0.95, a_glottis=8e-6) at certified geometry",
        "finals": FINALS, "f0_grid": F0_GRID, "dur_s": DUR,
        "note": "output_rms_db over the steady window; raw = no M4 posture, "
                "postured = with the place posture applied",
    }
    json.dump({"meta": meta, "table": table},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
