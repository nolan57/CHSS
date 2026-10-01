# -*- coding: utf-8 -*-
"""dA9_can_registry: Cantonese G1 schedule — E0 gesture classes through the
phoneme Registry + trajectory engine (replaces the hand-written
dA9_render_hybrid.build_timeline approximation for the val clips).

SOFA cantonese IPA stream (validated timing) mapped to Registry primitives:
  onsets p pʰ t tʰ k kʰ kʷ kʷʰ -> stop (closure+burst[+aspiration]);
         ts tsʰ -> affricate (+frication 6 frames); m n ŋ -> nasal
         (closure+velum+voiced); f s -> fricative (slit+event); h ->
         aspirate; j w l -> approximant (no gesture, sung through)
  rime   -> nucleus (CoreArtic via the registered Mandarin-vocab
            approximation)
  codas  p t k -> CHECKED: place closure, NO burst (E0 truncation 16/16),
            voiceless short
         m n ŋ -> nasal coda: place closure + velum + voiced
  short SPs (<0.35 s) absorbed into the preceding nucleus (sing-through).
"""
import numpy as np

import dA9_primitives as P

STOP_FLOOR = 0.3e-4
CAN_ONSETS = {
    "p": {"cls": "stop", "place": "labial", "band": (39, 43), "asp": False},
    "pʰ": {"cls": "stop", "place": "labial", "band": (39, 43), "asp": True},
    "t": {"cls": "stop", "place": "alveolar", "band": (31, 36), "asp": False},
    "tʰ": {"cls": "stop", "place": "alveolar", "band": (31, 36), "asp": True},
    "k": {"cls": "stop", "place": "velar", "band": (16, 22), "asp": False},
    "kʰ": {"cls": "stop", "place": "velar", "band": (16, 22), "asp": True},
    "kʷ": {"cls": "stop", "place": "velar", "band": (16, 22), "asp": False},
    "kʷʰ": {"cls": "stop", "place": "velar", "band": (16, 22), "asp": True},
    "ts": {"cls": "affr", "place": "alveolar", "band": (31, 36)},
    "tsʰ": {"cls": "affr", "place": "alveolar", "band": (31, 36)},
    "m": {"cls": "nasal", "place": "labial", "band": (39, 43)},
    "n": {"cls": "nasal", "place": "alveolar", "band": (31, 36)},
    "ŋ": {"cls": "nasal", "place": "velar", "band": (16, 22)},
    "f": {"cls": "fric", "band": (39, 43), "slit": 0.5, "gain": 0.7},
    "s": {"cls": "fric", "band": (31, 36), "slit": 0.5, "gain": 1.0},
    "h": {"cls": "asp", "gain": 0.4},
    "j": {"cls": "approx"}, "w": {"cls": "approx"}, "l": {"cls": "approx"},
}
CHECKED = {"p": (39, 43), "t": (31, 36), "k": (16, 22)}
NASAL_C = {"m": (39, 43), "n": (31, 36), "ŋ": (16, 22)}
PLACE_SYM = {"labial": "b", "alveolar": "d", "velar": "g"}
NODE_PLACE = {"labial": 41, "alveolar": 33, "velar": 19}
NODE_FRIC = {"f": 41, "s": 33, "h": 30}
GAP_S = 0.35


def build_can_score(ph, dur, T, rime_map, final_map, vocab):
    """-> phones [T] (symbols for CoreArtic), constr [T] (lo,hi,floor)|None,
    velum [T], evg [T], node [T], voiceless [T]"""
    phones = ["SP"] * T
    constr = [None] * T
    velum = np.zeros(T)
    evg = np.zeros(T)
    node = np.full(T, 33, dtype=np.int64)
    voiceless = np.zeros(T, dtype=bool)
    gsc = P.PARAMS["gain_scale"]

    def fo(a, b, TT=None):
        TT = T if TT is None else TT
        return int(a * 100), min(int(np.ceil(b * 100)), TT)

    # group into syllables: [onset?] [rime] [coda?] + absorbed short SPs
    sylls = []
    t = 0.0
    i = 0
    while i < len(ph):
        if ph[i] in ("SP", "AP"):
            t += dur[i]
            i += 1
            continue
        toks, ds = [], []
        syl_a = t
        # onset(s)
        while i < len(ph) and ph[i] in CAN_ONSETS and ph[i] not in \
                ("m̩",) and not _is_rime(ph[i], rime_map):
            toks.append(ph[i])
            ds.append(dur[i])
            t += dur[i]
            i += 1
        # rime
        if i < len(ph) and ph[i] not in ("SP", "AP"):
            toks.append(ph[i])
            ds.append(dur[i])
            t += dur[i]
            i += 1
        # coda(s): checked/nasal tokens that are not onsets of the next
        # syllable (heuristic: a coda follows a rime within the same group)
        while i < len(ph) and ph[i] in CHECKED or (
                i < len(ph) and ph[i] in NASAL_C and _prev_rime(toks)):
            toks.append(ph[i])
            ds.append(dur[i])
            t += dur[i]
            i += 1
        # absorb short SPs
        while i < len(ph) and ph[i] in ("SP", "AP") and dur[i] < GAP_S:
            t += dur[i]
            i += 1
        sylls.append((syl_a, toks, ds, t))

    for syl_a, toks, ds, syl_b in sylls:
        tt = syl_a
        for tok, d in zip(toks, ds):
            ta, tb = tt, tt + d
            tt = tb
            spec = CAN_ONSETS.get(tok)
            ia, ib = fo(ta, tb, T)
            if spec and spec["cls"] in ("stop", "affr", "nasal", "fric",
                                        "asp"):
                if (ib - ia) / 100.0 < spec.get("min_dur", 0.045):
                    ib = min(ia + int(spec.get("min_dur", 0.045) * 100), T)
                if spec["cls"] in ("stop", "affr", "nasal"):
                    lo, hi = spec["band"]
                    for k in range(ia, ib):
                        constr[k] = (lo, hi, STOP_FLOOR)
                if spec["cls"] in ("stop", "affr"):
                    sym = PLACE_SYM[spec["place"]]
                    if ib > ia:
                        phones[ia:ib] = [sym] * (ib - ia)
                    rb = min(ib - 1, T - 1)
                    evg[rb] = gsc
                    node[rb] = NODE_PLACE[spec["place"]]
                    n_rel = 3 if spec.get("asp") else \
                        (6 if spec["cls"] == "affr" else 0)
                    g = 0.4 * gsc if spec.get("asp") else 0.5 * gsc
                    for k in range(1, n_rel + 1):
                        if rb + k < T:
                            evg[rb + k] = g
                            node[rb + k] = node[rb]
                            constr[rb + k] = (spec["band"][0],
                                              spec["band"][1], STOP_FLOOR)
                            voiceless[rb + k] = True
                    voiceless[ia:ib] = True
                elif spec["cls"] == "nasal":
                    if ib > ia:
                        phones[ia:ib] = [tok] * (ib - ia)
                    for k in range(ia, ib):
                        ramp = min(1.0, (k - ia + 1)
                                   / P.PARAMS["velum_ramp_f"])
                        velum[k] = max(velum[k], ramp)
                elif spec["cls"] in ("fric", "asp"):
                    if ib > ia:
                        phones[ia:ib] = [tok] * (ib - ia)
                    for k in range(ia, ib):
                        evg[k] = spec.get("gain", 0.4) * gsc
                        node[k] = NODE_FRIC.get(tok, 33)
                        voiceless[k] = True
                    if spec["cls"] == "fric":
                        lo, hi = spec["band"]
                        for k in range(ia, ib):
                            constr[k] = (lo, hi, spec["slit"] * 1e-4)
                continue
            # rime: nucleus (CoreArtic via the registered approximation)
            mand = final_map.get(rime_map.get(tok, tok))
            if mand and ib > ia:
                phones[ia:ib] = [mand] * (ib - ia)
            # checked / nasal coda detection (coda = token itself)
            if tok in CHECKED:
                lo, hi = CHECKED[tok]
                for k in range(ia, ib):
                    constr[k] = (lo, hi, STOP_FLOOR)
                    voiceless[k] = True
            elif tok in NASAL_C:
                lo, hi = NASAL_C[tok]
                for k in range(ia, ib):
                    constr[k] = (lo, hi, STOP_FLOOR)
                    ramp = min(1.0, (k - ia + 1) / P.PARAMS["velum_ramp_f"])
                    velum[k] = max(velum[k], ramp)
    return phones, constr, velum, evg, node, voiceless


def _is_rime(tok, rime_map):
    return tok in rime_map


def _prev_rime(toks):
    return any(t in ("ɐ", "a:", "ɐi", "ɐu", "ɐn", "ɐŋ", "a:i", "a:u",
                     "a:n", "a:ŋ", "ˈɛ:", "ei", "i:", "i:u", "ɔ:", "ɔ:i",
                     "ou", "u:", "u:i", "œ:", "ɵy", "ɵ", "y:", "ɪ", "ʊ",
                     "m̩", "ɐm", "a:m", "ɐp", "a:p", "ɐt", "a:t", "ɐk",
                     "a:k", "ɛ:ŋ", "ɛ:k", "i:m", "i:n", "i:p", "ɔ:n",
                     "ɔ:ŋ", "ɔ:t", "ɔ:k", "u:n", "ʊŋ", "u:t", "ʊk",
                     "œ:ŋ", "œ:k", "ɵn", "ɵt", "y:n", "y:t")
               for t in toks[-1:])
