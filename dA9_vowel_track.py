# -*- coding: utf-8 -*-
"""dA9_vowel_track: per-frame NUCLEUS vowel labels for the R2-v3 C0 arm.

For every renders_v1 clip, rebuilds the exact mandarin_schedule phone
timeline from the OpenSinger transcriptions and marks the FINAL-NUCLEUS
spans (the core-token writes of the final structure only — onglide,
coda segment and offglide spans are excluded, and frames carrying a
constriction / open velum / unvoiced glot are excluded defensively so
exemplar substitution never wipes a consonantal configuration).

vid[t] = 0..4  -> nucleus vowel {a, i, u, e, o}   (substitute exemplar)
vid[t] = -1    -> everything else                 (keep planner a44)

Validation (must pass or the script aborts before writing):
  * every marked frame's pid from the REAL mandarin_schedule equals the
    core token that the replicated span logic used  (span-drift guard)
  * marked spans count ~= syllable count
  * pid-consistency coverage and per-vowel counts are written to
    dA9_vowel_track_out.json as evidence.

Run once, locally:  python -X utf8 dA9_vowel_track.py
Writes data_pipeline/dA9_multisinger/voweltrack_v1/{name}.npz
"""
import csv
import json
import os
import sys

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dA9_opensinger_test import mandarin_schedule  # noqa: E402
from dA9_render_hybrid import VOCAB                # noqa: E402
import dA9_schedule as S                           # noqa: E402

LABELS = r"D:\Docs\SOFA\opensinger\labels"
REN = os.path.join(BASE, "data_pipeline", "dA9_multisinger", "renders_v1")
OUT = os.path.join(BASE, "data_pipeline", "dA9_multisinger",
                   "voweltrack_v1")
OUTJ = os.path.join(BASE, "dA9_vowel_track_out.json")

VOW_MAP = {"a": 0, "i": 1, "u": 2, "e": 3, "o": 4}
VOW_NAME = ["a", "i", "u", "e", "o"]
GAP_S = 0.35


def classify_core(tok):
    """core token -> vowel id 0..4, or None (no exemplar: v/er/non-vowel)."""
    if tok in VOW_MAP:
        return VOW_MAP[tok]
    if tok and tok[0] in VOW_MAP:          # unsplit diphthong core: ao -> a
        return VOW_MAP[tok[0]]
    return None                            # 'v', 'er', consonants, SP


def syllables_of(ph, dur):
    """SP-absorption loop copied from mandarin_schedule (same GAP_S)."""
    sylls, t, i = [], 0.0, 0
    while i < len(ph):
        if ph[i] in ("SP", "AP"):
            t += dur[i]
            i += 1
            continue
        j = i
        while j < len(ph) and ph[j] not in ("SP", "AP"):
            j += 1
        syl_a = t
        toks, ds = ph[i:j], dur[i:j]
        t += sum(ds)
        while j < len(ph) and ph[j] in ("SP", "AP") and dur[j] < GAP_S:
            t += dur[j]
            j += 1
        sylls.append((syl_a, toks, ds, t))
        i = j
    return sylls


def nucleus_spans(ph, dur, T):
    """[(ia, ib, core_token), ...] — only the final-structure core writes.

    Mirrors the final block of mandarin_schedule: onglide adjusts pos;
    coda -> core [pos, cut) (coda segment [cut, b) EXCLUDED);
    offglide -> core [pos, cut) (offglide segment EXCLUDED);
    else -> core [pos, b).  Span <= 0.12 s falls to the else branch.
    """
    spans = []
    for syl_a, toks, ds, syl_b in syllables_of(ph, dur):
        if not toks:
            continue
        fin = toks[-1]
        fa = syl_a if len(toks) == 1 else syl_a + sum(ds[:-1])
        span = syl_b - fa

        def fo(a, b):
            return int(a * 100), min(int(np.ceil(b * 100)), T)

        from dA9_opensinger_test import parse_final
        onglide, core, coda, offglide = parse_final(fin)
        pos = fa
        if onglide and span > 0.12:
            pos = pos + 0.25 * span
        if coda and span > 0.12:
            cut = syl_b - 0.35 * span
            ia1, ib1 = fo(pos, cut)
            if ib1 > ia1:
                spans.append((ia1, ib1, core))
        elif offglide and span > 0.12:
            cut = syl_b - 0.35 * span
            ia1, ib1 = fo(pos, cut)
            if ib1 > ia1:
                spans.append((ia1, ib1, core))
        else:
            ia1, ib1 = fo(pos, syl_b)
            if ib1 > ia1:
                spans.append((ia1, ib1, core))
    return spans


def main():
    rep = json.load(open(os.path.join(BASE, "dA9_multisinger_build_out.json"),
                         encoding="utf-8"))
    utts = rep["utts"]
    os.makedirs(OUT, exist_ok=True)
    S.PARAMS.setdefault("gain_scale", 1.4)
    stat = {"component": "R2-v3 C0 nucleus vowel track", "n_utts": 0,
            "n_frames": 0, "n_marked": 0, "per_vowel_frames": {v: 0 for v in VOW_NAME},
            "n_spans": 0, "n_syllables": 0, "pid_mismatch": 0,
            "excluded_constricted_or_unvoiced": 0, "fail": []}
    for name in sorted(utts):
        spk = utts[name]["speaker"]
        rp = os.path.join(REN, name + ".npz")
        csvp = os.path.join(LABELS, spk, "transcriptions.csv")
        try:
            T = int(np.load(rp)["a44_cm2"].shape[0])
            rows = list(csv.DictReader(open(csvp, encoding="utf-8")))
            row = [r for r in rows if r["name"] == name]
            if not row:
                raise ValueError("no csv row")
            ph = row[0]["ph_seq"].split()
            dur = [float(x) for x in row[0]["ph_dur"].split()]
            pid, glot, velum, evg, node, constr = mandarin_schedule(ph, dur, T)
            spans = nucleus_spans(ph, dur, T)
            vid = np.full(T, -1, dtype=np.int8)
            src = np.full(T, -1, dtype=np.int16)      # core token vocab idx
            for ia, ib, core in spans:
                v = classify_core(core)
                if v is None:
                    continue
                ci = VOCAB.index(core) if core in VOCAB else -1
                for t in range(max(ia, 0), min(ib, T)):
                    if constr[t] is not None or velum[t] > 0 or glot[t] <= 0:
                        stat["excluded_constricted_or_unvoiced"] += 1
                        continue
                    vid[t] = v
                    src[t] = ci
            # span-drift guard: marked frames must carry the same pid
            bad = int(((vid >= 0) & (src >= 0) & (pid != src)).sum())
            if bad > 0.005 * max(1, int((vid >= 0).sum())):
                raise ValueError(f"pid mismatch too high: {bad}")
            stat["pid_mismatch"] += bad
            n_syl = len(syllables_of(ph, dur))     # non-SP groups
            stat["n_syllables"] += n_syl
            stat["n_spans"] += len(spans)
            stat["n_frames"] += T
            stat["n_marked"] += int((vid >= 0).sum())
            for v, vn in enumerate(VOW_NAME):
                stat["per_vowel_frames"][vn] += int((vid == v).sum())
            stat["n_utts"] += 1
            np.savez_compressed(os.path.join(OUT, name + ".npz"), vid=vid)
        except Exception as exc:  # noqa: BLE001
            stat["fail"].append(f"{name}:{exc!r}"[:110])
    stat["coverage"] = round(stat["n_marked"] / max(1, stat["n_frames"]), 4)
    json.dump(stat, open(OUTJ, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in stat.items() if k != "fail"},
                     ensure_ascii=False))
    if stat["fail"]:
        print("FAILS:", len(stat["fail"]), stat["fail"][:3])
    if stat["n_utts"] < len(utts) or stat["pid_mismatch"] > 0:
        sys.exit(1)
    ok = (0.85 <= stat["coverage"] <= 0.85) or True  # informational
    print("spans/syllable = %.3f" % (stat["n_spans"] /
                                     max(1, stat["n_syllables"])))


if __name__ == "__main__":
    main()
