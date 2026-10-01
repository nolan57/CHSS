# -*- coding: utf-8 -*-
"""dA9_primitives: registry-driven compositional engine v0 (G1 realization,
P0 minimal) — phonemes as compositional specifications, not static lookup.

Pipeline:
  1. build_score: ph_seq/dur -> per-frame phone symbols + registry overlays
     (constrictions, velum, events) — durations GENERATED (articulatory
     minimums), short SPs absorbed (OpenSinger convention)
  2. solve_targets: one CoreArtic forward per unique phone (utterance-
     median f0, mean-trained embedding) -> a44 target per phone
  3. trajectory: piecewise-LINEAR a44 through the targets with transition
     windows at every phone boundary (coarticulation v0) — the trajectory
     PASSES THROUGH each phone's target at its span center
  4. overlays applied after assembly; voicing gate from the registry
"""
import json
import os
import sys

import numpy as np
import torch

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

REG = json.load(open(os.path.join(BASE, "dA9_registry.json"),
                     encoding="utf-8"))
STOP_FLOOR = 0.3e-4
VOCAB = None          # injected
PARAMS = {"gain_scale": 1.4, "velum_ramp_f": 4}
NODE_OF_PLACE = {"labial": 41, "alveolar": 33, "velar": 19}
NODE_OF_FRIC = {"s": 33, "f": 41, "h": 30}
FALLBACK = {"iong": "ong", "ue": "e", "ir": "i", "i0": "i", "E": "e",
            "En": "an"}


def _parse_final(tok):
    tok = FALLBACK.get(tok, tok)
    coda = None
    core = tok
    if tok.endswith("ng") and len(tok) > 2:
        coda, core = "ng", tok[:-2]
    elif tok.endswith("n") and len(tok) > 1:
        coda, core = "n", tok[:-1]
    onglide = None
    if len(core) > 1 and core[0] in "iuv":
        onglide, core = core[0], core[1:]
    offglide = None
    if coda is None and len(core) > 1 and core[-1] in "iu":
        offglide, core = core[-1], core[:-1]
    return onglide, core, coda, offglide


def build_score(ph, dur, T):
    """-> phones [T] (symbol str), constr [T] (lo,hi,floor)|None,
    velum [T], evg [T], node [T], voiceless [T] bool"""
    vocab = VOCAB
    phones = ["SP"] * T
    constr = [None] * T
    velum = np.zeros(T)
    evg = np.zeros(T)
    node = np.full(T, 33, dtype=np.int64)
    voiceless = np.zeros(T, dtype=bool)
    gsc = PARAMS["gain_scale"]

    def fo(a, b, TT=None):
        TT = T if TT is None else TT
        return int(a * 100), min(int(np.ceil(b * 100)), TT)

    GAP_S = 0.35
    sylls = []
    t = 0.0
    i = 0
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

    for syl_a, toks, ds, syl_b in sylls:
        # ---- onset (registry primitive) ----
        if len(toks) > 1:
            otok = toks[0]
            spec = REG["onsets"].get(otok)
            if spec:
                oa, ob = syl_a, syl_a + ds[0]
                if (ob - oa) < spec["min_dur"]:
                    ob = oa + spec["min_dur"]
                ia, ib = fo(oa, ob, T)
                if spec["class"] in ("stop", "nasal", "fricative"):
                    lo, hi = spec["place_band"]
                    floor = STOP_FLOOR if spec["class"] != "fricative" \
                        else spec["slit_cm2"] * 1e-4
                    for k in range(ia, ib):
                        constr[k] = (lo, hi, floor)
                    if spec["class"] == "stop":
                        # feed the place's stop phone to the core
                        sym = {"labial": "b", "alveolar": "d",
                               "velar": "g"}[spec["place"]]
                        pid = vocab.index(sym)
                        for k in range(ia, ib):
                            phones[k] = sym
                if spec.get("voiced") is False:
                    voiceless[ia:ib] = True
                if spec["class"] in ("fricative", "aspirate"):
                    phones[ia:ib] = [otok] * (ib - ia)
                    for k in range(ia, ib):
                        evg[k] = spec["fric_gain"] * gsc
                        node[k] = NODE_OF_FRIC[otok]
                    voiceless[ia:ib] = True
                if spec["class"] == "nasal":
                    phones[ia:ib] = [otok] * (ib - ia)
                    for k in range(ia, ib):
                        ramp = min(1.0, (k - ia + 1)
                                   / PARAMS["velum_ramp_f"])
                        velum[k] = max(velum[k], ramp)
                if spec["class"] == "stop":
                    rb = min(ib - 1, T - 1)
                    evg[rb] = gsc
                    node[rb] = NODE_OF_PLACE[spec["place"]]
                    if spec.get("aspirated"):
                        for k in range(1, 4):
                            if rb + k < T:
                                evg[rb + k] = 0.4 * gsc
                                node[rb + k] = node[rb]
                                constr[rb + k] = (
                                    spec["place_band"][0],
                                    spec["place_band"][1], STOP_FLOOR)
                                voiceless[rb + k] = True
                    else:
                        voiceless[ia:ib] = True
        # ---- final (medial / nucleus / offglide / nasal coda) ----
        fin = toks[-1]
        fa = syl_a if len(toks) == 1 else syl_a + ds[0]
        span = syl_b - fa
        onglide, core, coda, offglide = _parse_final(fin)
        pos = fa
        if onglide and span > 0.12:
            cut = pos + REG["medials"][onglide]["span_frac"] * span
            ia, ib = fo(pos, cut, T)
            phones[ia:ib] = [onglide] * (ib - ia)
            pos = cut
        if coda and span > 0.12:
            cspec = REG["codas"][coda]
            cut = syl_b - cspec["span_frac"] * span
            ia, ib = fo(pos, cut, T)
            if ib > ia:
                phones[ia:ib] = [core] * (ib - ia)
            ia2, ib2 = fo(cut, syl_b, T)
            if cspec.get("nasal"):
                if ib2 > ia2:
                    phones[ia2:ib2] = [core] * (ib2 - ia2)
                    lo, hi = cspec["place_band"]
                    for k in range(ia2, ib2):
                        constr[k] = (lo, hi, STOP_FLOOR)
                        ramp = min(1.0, (k - ia2 + 1)
                                   / PARAMS["velum_ramp_f"])
                        velum[k] = max(velum[k], ramp)
            elif cspec.get("glide"):
                if ib2 > ia2:
                    phones[ia2:ib2] = [coda] * (ib2 - ia2)
        elif offglide and span > 0.12:
            cut = syl_b - REG["codas"][offglide]["span_frac"] * span
            ia, ib = fo(pos, cut, T)
            if ib > ia:
                phones[ia:ib] = [core] * (ib - ia)
            ia2, ib2 = fo(cut, syl_b, T)
            if ib2 > ia2:
                phones[ia2:ib2] = [offglide] * (ib2 - ia2)
        else:
            ia, ib = fo(pos, syl_b, T)
            if ib > ia:
                phones[ia:ib] = [core] * (ib - ia)
    return phones, constr, velum, evg, node, voiceless


def solve_targets(phones_unique, core, mean_emb, f0_med):
    """one CoreArtic forward per unique phone -> a44 target (m^2)."""
    uniq = sorted(set(phones_unique))
    phn = np.zeros((len(uniq), len(VOCAB)), dtype=np.float32)
    for i, p in enumerate(uniq):
        if p in VOCAB:
            phn[i, VOCAB.index(p)] = 1.0
    logf0 = np.full((len(uniq), 1), float(np.log(max(f0_med, 1e-6))),
                    dtype=np.float32)
    with torch.no_grad():
        _, a44 = core(torch.from_numpy(phn),
                      torch.from_numpy(logf0),
                      torch.zeros(len(uniq), dtype=torch.long),
                      singer_emb_override=mean_emb)
    return {p: a44[i].numpy() for i, p in enumerate(uniq)}


def trajectory(phones, a44_by_ph, T):
    """piecewise-linear a44 through per-phone targets; transition window
    at each boundary = min(0.6*span_prev, 0.6*span_next, 0.08s)."""
    # segment list: (start_f, end_f, phone)
    segs = []
    s = 0
    for t in range(1, T + 1):
        if t == T or phones[t] != phones[s]:
            segs.append((s, t, phones[s]))
            s = t
    a44 = np.zeros((T, 44), dtype=np.float32)
    centers = [( (a + b - 1) / 2.0, p) for a, b, p in segs]
    for fi in range(T):
        # nearest segment centers around this frame
        left = max([c for c in centers if c[0] <= fi], default=centers[0])
        right = min([c for c in centers if c[0] >= fi], default=centers[-1])
        if left[0] == right[0]:
            a44[fi] = a44_by_ph[left[1]]
            continue
        w = (fi - left[0]) / (right[0] - left[0])
        w = np.clip(w, 0.0, 1.0)
        a44[fi] = (1 - w) * a44_by_ph[left[1]] + w * a44_by_ph[right[1]]
    return np.clip(a44, 0.3e-4, None)
