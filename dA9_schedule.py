# -*- coding: utf-8 -*-
"""dA9_schedule: the round-7 articulation schedule (shared by the corpus
re-render and the val renders).

Full phoneme classes on the SOFA IPA timeline:
  stops/affricates  closure = a44 clamped to the 0.3 cm^2 floor at the
                    place; release burst through the constricted junction;
                    aspiration/frication ride the same constriction
  fricatives        s/f = narrow slit (0.5 cm^2) at the place + frication
                    event over the whole span; h = OPEN tract + weaker
                    aspiration event (takes the following vowel's color)
  nasals            oral closure + velum open (A4 profile ramp) + VOICED
  rimes             compound finals split nucleus 65% + glide 35%
  everything else   coarticulated onto the syllable final (unchanged)
"""
import csv

import numpy as np

VOCAB = None   # injected by callers (58-vocab list)
RIME_TOKEN_TO_FINAL = None
FINAL_MAP = None

EVENT_GAIN = 3e-4
PLACE_STOP = {"p": (39, 43), "pʰ": (39, 43),
              "t": (31, 36), "tʰ": (31, 36),
              "ts": (31, 36), "tsʰ": (31, 36),
              "k": (16, 22), "kʰ": (16, 22),
              "kʷ": (16, 22), "kʷʰ": (16, 22),
              "m": (39, 43), "m̩": (39, 43),
              "n": (31, 36), "ŋ": (16, 22)}
PLACE_FRIC = {"s": (31, 36), "f": (39, 43)}
FRIC_GAIN = {"s": 1.0, "f": 0.7, "h": 0.4}
STOPS = {"p", "pʰ", "t", "tʰ", "k", "kʰ", "kʷ", "kʷʰ", "ts", "tsʰ"}
ASPIRATED = {"pʰ", "tʰ", "kʰ", "kʷʰ"}
AFFRICATES = {"ts", "tsʰ"}
NASALS = {"m", "n", "ŋ", "m̩"}
FRICATIVES = {"s", "f", "h"}
ONSET_MAP = {"p": "p", "pʰ": "p", "t": "t", "tʰ": "t", "k": "k",
             "kʰ": "k", "kʷ": "k", "kʷʰ": "k", "ts": "z", "tsʰ": "c",
             "m": "m", "n": "n", "s": "s", "f": "f", "h": "h"}
VELUM_IDX = 22
# --- sweep-able articulation parameters (defaults = round-7 values) ---
PARAMS = {
    "dur_scale": 1.0,       # consonant span scale around its center
    "gain_scale": 1.0,      # burst/frication event gain scale
    "fric_slit_cm2": 0.5,   # fricative slit area
    "velum_ramp_f": 4,      # velum open ramp frames (~10 ms each)
    "glide_split": 0.65,    # rime nucleus/glide split point
}
VELUM_RAMP_F = 4
STOP_FLOOR = 0.3e-4       # m^2 (A16-B floor = closure)
DIPHTHONG = {
    "aai": ("a", "i"), "aau": ("a", "u"), "ai": ("a", "i"),
    "au": ("a", "u"), "ei": ("e", "i"), "ou": ("o", "u"),
    "oi": ("o", "i"), "iu": ("i", "u"), "ui": ("u", "i"),
    "eoi": ("e", "v"),
}
NODE_OF = {"t": 33, "p": 41, "f": 41, "m": 41, "m̩": 41,
           "k": 19, "ŋ": 19, "s": 33, "h": 30}


def phone_rows(csv_path, clip):
    for r in csv.DictReader(open(csv_path, encoding="utf-8")):
        if r["name"] == clip:
            return r["ph_seq"].split(), [float(x) for x in
                                         r["ph_dur"].split()]
    raise AssertionError(f"{clip} not in {csv_path}")


def frames_of(a, b, T):
    return int(a * 100), min(int(np.ceil(b * 100)), T)


def build_schedule(csv_path, clip, T):
    """-> pid [T], glot [T], velum [T], evg [T], node [T],
    constr [T] list of (lo, hi, floor) or None"""
    ph, dur = phone_rows(csv_path, clip)
    pid = np.full(T, VOCAB.index("SP"), dtype=np.int64)
    glot = np.ones(T, dtype=np.float64)
    velum = np.zeros(T, dtype=np.float64)
    evg = np.zeros(T, dtype=np.float64)
    node = np.full(T, 33, dtype=np.int64)
    constr = [None] * T
    t = 0.0
    i = 0
    ipa2jyut = {v: k for k, v in RIME_TOKEN_TO_FINAL.items()}
    while i < len(ph):
        if ph[i] in ("SP", "AP"):
            t += dur[i]
            i += 1
            continue
        j = i
        while j < len(ph) and ph[j] not in ("SP", "AP"):
            j += 1
        toks, ds = ph[i:j], dur[i:j]
        a, b = t, t + sum(ds)
        rime = next((x for x in toks if x in RIME_TOKEN_TO_FINAL), None)
        if rime is not None and rime in toks:
            r_start = a + sum(ds[:toks.index(rime)])
        else:
            r_start = a
        jyut = ipa2jyut.get(rime) if rime else None
        rn = b - r_start
        if jyut in DIPHTHONG and rn > 0.12:
            nuc, gli = DIPHTHONG[jyut]
            cut = r_start + PARAMS["glide_split"] * rn
            ia1, ib1 = frames_of(r_start, cut, T)
            ia2, ib2 = frames_of(cut, b, T)
            if ib1 > ia1:
                pid[ia1:ib1] = VOCAB.index(FINAL_MAP[nuc])
            if ib2 > ia2:
                pid[ia2:ib2] = VOCAB.index(FINAL_MAP[gli])
        else:
            mand = FINAL_MAP.get(jyut)
            if mand:
                ia, ib = frames_of(r_start, b, T)
                if ib > ia:
                    pid[ia:ib] = VOCAB.index(mand)
        tt = a
        for tok, d in zip(toks, ds):
            ta, tb = tt, tt + d
            tt = tb
            if tok in STOPS or tok in NASALS or tok in FRICATIVES:
                c = (ta + tb) / 2.0
                ta = c - (c - ta) * PARAMS["dur_scale"]
                tb = c + (tb - c) * PARAMS["dur_scale"]
            ia2, ib2 = frames_of(ta, tb, T)
            is_stop = tok in STOPS
            is_nasal = tok in NASALS
            is_fric = tok in FRICATIVES
            if not (is_stop or is_nasal or is_fric):
                continue
            # geometry: closure (stops/nasals) or slit (s/f); h stays open
            lo = hi = None
            if is_stop or is_nasal:
                lo, hi = PLACE_STOP[tok]
                for k in range(ia2, ib2):
                    constr[k] = (lo, hi, STOP_FLOOR)
            elif tok in PLACE_FRIC:
                lo, hi = PLACE_FRIC[tok]
                slit = PARAMS["fric_slit_cm2"] * 1e-4
                for k in range(ia2, ib2):
                    constr[k] = (lo, hi, slit)
            if ONSET_MAP.get(tok) and ib2 > ia2:
                pid[ia2:ib2] = VOCAB.index(ONSET_MAP[tok])
            if is_nasal:
                for k in range(ia2, ib2):
                    ramp = min(1.0, (k - ia2 + 1)
                               / PARAMS["velum_ramp_f"])
                    velum[k] = max(velum[k], ramp)
                continue
            if is_fric:
                for k in range(ia2, ib2):
                    glot[k] = 0.0
                    evg[k] = FRIC_GAIN[tok] * PARAMS["gain_scale"]
                    node[k] = NODE_OF[tok]
                continue
            # stop: release burst + aspiration/frication through the
            # same constriction
            rb2 = min(ib2 - 1, T - 1)
            evg[rb2] = PARAMS["gain_scale"]
            node[rb2] = NODE_OF[tok[0]]
            n_rel = int(round(0.03 * 100)) if tok in ASPIRATED else \
                (int(round(0.06 * 100)) if tok in AFFRICATES else 0)
            g = (0.4 if tok in ASPIRATED else 0.5) \
                * PARAMS["gain_scale"]
            for k in range(1, n_rel + 1):
                if rb2 + k < T:
                    evg[rb2 + k] = g
                    node[rb2 + k] = node[rb2]
                    constr[rb2 + k] = (lo, hi, STOP_FLOOR)
                    glot[rb2 + k] = 0.0
        t = b
        i = j
    return pid, glot, velum, evg, node, constr


def apply_constriction(a44_t, constr):
    a = a44_t.copy()
    for t, c in enumerate(constr):
        if c is not None:
            a[t, c[0]:c[1] + 1] = c[2]
    return a
