# -*- coding: utf-8 -*-
"""parse_yueding: parse the yueding/012 singing item (DiffSinger .ds format)
into render constraints for the certified sentence chain — per the
principal's ruling (2026-10-31): 用该数据约束音素发音时长、声高、声调进行
渲染实验.

The item carries everything the chain lacked a stable reference for:
  - 音素发音时长: ph_dur — per-PHONEME durations from real singing
  - 声高: note_seq (the score: F4+46 ...) + f0.npy (the measured contour)
  - 声调: the tonal gesture rides the melody — the measured f0 within each
    aligned word IS the tone realization

Output: yueding_012_constraints.json
  syllables: [{hanzi, initial{token,class,place,aspirated,dur_s},
               nucleus{final,dur_s}, coda{type,token,dur_s}|null,
               note, note_hz, f0_t (measured Hz per frame of the word span)}]
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

# .ds phoneme -> (our final key, registered-approximation flag)
VOWEL_MAP = {
    "ɪ": ("i", False), "i:": ("i", False), "ei": ("ei", False),
    "ɐ": ("a", True), "a:": ("a", False), "ʊ": ("u", True),
    "ɵ": ("eoi", True), "u": ("u", False), "o": ("o", False),
    "ɔ": ("o", True), "ɐi": ("ai", False), "ɐu": ("au", False),
}
CODA_MAP = {"ŋ": "nasal", "n": "nasal", "m": "nasal", "t": "stop",
            "k": "stop"}
INIT_MAP = {
    "m": ("m", "nasal", "labial", False),
    "n": ("n", "nasal", "alveolar", False),
    "ŋ": ("ŋ", "nasal", "velar", False),
    "j": ("j", "glide", None, False),
    "w": ("w", "glide", None, False),
    "t": ("t", "stop", "alveolar", False),
    "tʰ": ("t", "stop", "alveolar", True),
    "p": ("p", "stop", "labial", False),
    "pʰ": ("p", "stop", "labial", True),
    "k": ("k", "stop", "velar", False),
    "kʰ": ("k", "stop", "velar", True),
    "ts": ("ts", "affricate", "alveolar", False),
    "tsʰ": ("ts", "affricate", "alveolar", True),
    "h": ("h", "fricative", None, False),
    "f": ("f", "fricative", "labial", False),
    "s": ("s", "fricative", "alveolar", False),
}


def note_hz(note):
    """'F4+46' -> Hz (A4 = 440)."""
    name, cents = note, 0.0
    if "+" in note:
        name, c = note.split("+")
        cents = float(c)
    elif "-" in note:
        name, c = note.split("-")
        cents = -float(c)
    semis = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6,
             "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}[name[:-1]] \
        + (int(name[-1]) + 1) * 12
    return 440.0 * 2.0 ** ((semis - 69) / 12.0 + cents / 1200.0)


def main() -> int:
    ds = json.loads(Path("yueding_012_data/yueding_441_012.ds")
                    .read_text(encoding="utf-8"))[0]
    f0 = np.load("yueding_012_data/yueding_441_012.f0.npy",
                 allow_pickle=False).astype(np.float64)
    import soundfile as sf
    total_s = sf.info("yueding_012_data/yueding_441_012.wav").duration
    f0_hop_s = total_s / f0.size

    ph_seq = ds["ph_seq"].split()
    ph_dur = [float(x) for x in ds["ph_dur"].split()]
    ph_num = [int(x) for x in ds["ph_num"].split()]
    word_seq = ds["word_seq"].split()
    note_seq = ds["note_seq"].split()
    assert len(ph_seq) == len(ph_dur)

    syllables, approximations = [], []
    ip = 0
    for w, (hanzi, n_ph) in enumerate(zip(word_seq, ph_num)):
        toks = ph_seq[ip:ip + n_ph]
        durs = ph_dur[ip:ip + n_ph]
        t0_s = sum(ph_dur[:ip])
        word_dur = sum(durs)
        note = note_seq[w] if w < len(note_seq) else "rest"
        hz = note_hz(note) if note != "rest" else 0.0

        if toks[0] in ("SP", "AP"):
            ip += n_ph
            continue

        initial = toks[0] if toks[0] in INIT_MAP else None
        coda_tok = toks[-1] if toks[-1] in CODA_MAP else None
        nucleus_toks = list(toks[(1 if initial else 0):])
        if coda_tok:
            nucleus_toks = nucleus_toks[:-1]
        vow_tok = nucleus_toks[0]
        assert vow_tok in VOWEL_MAP, f"unmapped vowel {vow_tok} in {hanzi}"
        final, approx = VOWEL_MAP[vow_tok]
        if approx:
            approximations.append(f"{hanzi}: {vow_tok}→{final}")

        ini = INIT_MAP[initial] if initial else None
        n_vow_tok = len(nucleus_toks)
        dur_initial = durs[0] if initial else 0.0
        dur_nucleus = (sum(durs[1:1 + n_vow_tok]) if initial
                       else sum(durs[:n_vow_tok]))
        dur_coda = durs[-1] if coda_tok else 0.0

        i0 = int(t0_s / f0_hop_s)
        i1 = min(f0.size, int((t0_s + word_dur) / f0_hop_s) + 1)
        f0_seg = [round(float(x), 2) if x > 5.0 else 0.0 for x in f0[i0:i1]]

        syllables.append({
            "hanzi": hanzi,
            "t0_s": round(t0_s, 4),
            "word_dur_s": round(word_dur, 4),
            "note": note,
            "note_hz": round(hz, 2) if hz else None,
            "initial": ({"token": initial, "class": ini[1], "place": ini[2],
                         "aspirated": ini[3], "dur_s": round(dur_initial, 4)}
                        if ini else None),
            "nucleus": {"final": final, "dur_s": round(dur_nucleus, 4)},
            "coda": ({"type": CODA_MAP[coda_tok], "token": coda_tok,
                      "dur_s": round(dur_coda, 4)} if coda_tok else None),
            "f0_t": f0_seg,
        })
        ip += n_ph

    out = {
        "item": "yueding_012 (DiffSinger .ds singing item; data copies "
                "under yueding_012_data/)",
        "sentence": "".join(h for h in word_seq if h not in ("SP", "AP")),
        "lang": ds["lang"],
        "spk": ds["spk"],
        "total_dur_s": round(sum(ph_dur), 4),
        "f0_hop_s": round(f0_hop_s, 5),
        "syllables": syllables,
        "approximations": sorted(set(approximations)),
        "registered_notes": [
            "ɐ→a, ɪ→i, ʊ→u, ɵ→eoi: the short-vowel qualities approximated "
            "by the nearest certified finals (the aa/a long-short "
            "distinction is NOT in the certified set)",
            "stop codas t/k are UNRELEASED: closure without a burst — a new "
            "render path (the registry's events list has no release for "
            "syllable-final stops)",
            "affricates ts/tsʰ are certified: closure→burst→frication, "
            "frication window 0.03-0.141 s per the registry",
        ],
    }
    Path("yueding_012_constraints.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for s in syllables:
        print(f"{s['hanzi']} {s['note']:8} {s['note_hz']} Hz  "
              f"ini {s['initial']['token'] if s['initial'] else '∅':4} "
              f"({s['initial']['dur_s'] if s['initial'] else 0:.3f}s)  "
              f"nuc {s['nucleus']['final']:3} ({s['nucleus']['dur_s']:.3f}s)  "
              f"coda {s['coda']['token'] if s['coda'] else '∅':3} "
              f"({s['coda']['dur_s'] if s['coda'] else 0:.3f}s)")
    print("approximations:", out["approximations"])
    print("evidence -> yueding_012_constraints.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
