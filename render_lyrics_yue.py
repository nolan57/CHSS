# -*- coding: utf-8 -*-
"""render_lyrics_yue — D-YUE-02 Stage-2: full-chain 44.1 kHz Cantonese
lyric render with the CERTIFIED carrier pair (mirror of the Mandarin
Amendment-1 unified path).

Chain (B-b-04 geometry core + E0-validated consonant events + f0t aspiration):
  metadata (jyutping + note MIDI + durations)
    -> ScoreIR (Cantonese initial/final tokens, 25% onset split)
    -> build_phn_timeline (score_interpreter, fps=100)
    -> schedule_19_yue (anchors from load_anchors(): certified OE + e from
       pcf1_yue.json — D-YUE-02 Stage-2 adoption, owner sign-off 2026-10-09;
       YU from the pcf1_cantonese_ext.json blend; a/e/o/i/u/v/er from the
       B-b-04 archetype blends; syllabic m/ng -> REST)
    -> GeometryAdapter 19->44 (D7 chain)
    -> per-frame TractWaveguide @ lattice rate 86491 Hz with:
         * phase-continuous F0(t) glottal source + aspiration noise
           (lf_flow_f0t aspiration param — the closed "F0(t) glide noise
           parameter" open item; default 0 verified bit-identical in
           verify_eng_f0)
         * localized aperiodic EVENT bursts at the E0-validated gains
           (EVENT_GAIN=3e-4, gain_scale=1.4; nodes 19/30/33/41; band-noise
           300-7500 Hz seeded per frame) for stops/affricates/fricatives,
           with the glottal source muted through voiceless spans
    -> scipy.signal.resample to 44.1 kHz
    -> peak-normalized 44.1 kHz WAV   (supersedes the T3-r3 pre-adoption
       render t3_render_yue_44k.wav, kept as history)

Comparison vs the ORIGINAL 44.1 kHz reference (no resampling):
  C1 f0        render frame f0 vs score target (cents stats)
  C2 formants  per-vowel-phone Praat median F1/F2: render vs reference
  C3 mel-LSD   per-word log-mel LSD (40 mels, 2048-FFT @44.1k)
  C4 cons-bdB  voiceless-consonant 300-7500 Hz band level: render vs ref

Registered simplifications: per-syllable onset always present; diphthong
finals -> first-element nucleus; nasal codas no velum branch; checked-coda
closure constriction NOT applied (events only); consonant min-dur not
enforced; uncertified yue vowels keep archetype/ext carriers (D-YUE-02
coverage limitation). Output: audio_demos/t3_render_yue_44k_s2.wav +
render_lyrics_yue_out.json
Run:    python -X utf8 render_lyrics_yue.py
"""
from __future__ import annotations

import io
import json
import math
import os
import time

import numpy as np
import torch

import verify_b_b02 as bb
import verify_b_b04 as b4
import score_interpreter as si
from tract.source_interface import lf_flow_f0t

OUT_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "render_lyrics_yue_out.json")
WAV_OUT = os.path.join("audio_demos", "t3_render_yue_44k_s2.wav")
EXT_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "pcf1_cantonese_ext.json")
PCF1_YUE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "pcf1_yue.json")   # D-YUE-02 Stage-2 certified carrier
REF_DIR = r"D:\docs\output\prompt"
STEM = "1988-2-04_000"

SR_OUT = 44100
N44_F = int(round(bb.FRAME_S * SR_OUT))          # 441 samples/frame @44.1k
N_LAT_F = int(round(bb.FRAME_S * bb.wg.sample_rate))   # 882 @88.2k lattice
EVENT_GAIN = 3e-4                                # validated P3-H1 amplitude
GAIN_SCALE = 1.4                                 # dA9_primitives.PARAMS
ASPIRATION = 0.05

YUE_INITIALS = ["gw", "kw", "ng", "zh", "ch", "sh",
                "b", "p", "m", "f", "d", "t", "n", "l", "g", "k", "h",
                "w", "j", "z", "c", "s"]
CODA = "ptkmnng"
CORE_NUCLEUS = {
    "aa": "a", "a": "a", "e": "e", "i": "i", "o": "o", "ou": "o", "u": "u",
    "oe": "OE", "yu": "YU",
    "ai": "a", "au": "a", "ei": "e", "iu": "i", "oi": "o", "ui": "u",
}

# E0-validated consonant layer (dA9_can_registry NODE tables + gains)
NODE_PLACE = {"labial": 41, "alveolar": 33, "velar": 19}
NODE_FRIC = {"f": 41, "s": 33, "h": 30}
CONS_CLASS = {
    "b": ("stop", "labial", False), "d": ("stop", "alveolar", False),
    "g": ("stop", "velar", False),
    "p": ("stop", "labial", True), "t": ("stop", "alveolar", True),
    "k": ("stop", "velar", True),
    "z": ("affr", "alveolar", False), "c": ("affr", "alveolar", True),
    "s": ("fric", "alveolar", False), "f": ("fric", "labial", False),
    "h": ("fric", "velar", False),
    "gw": ("stop", "velar", False), "kw": ("stop", "velar", True),
}
SONORANT = {"m", "n", "ng", "l", "w", "j"}


def split_jyutping(tok: str):
    s = tok[4:] if tok.startswith("yue_") else tok
    letters = "".join(ch for ch in s if ch.isalpha()).lower()
    if letters in ("m", "ng"):
        return "", letters
    for ini in YUE_INITIALS:
        if letters.startswith(ini) and len(letters) > len(ini):
            return ini, letters[len(ini):]
    return "", letters


def final_core(final: str):
    core = final
    if len(core) > 2 and core.endswith("ng"):
        return core[:-2]
    if len(core) > 1 and core.endswith(CODA):
        return core[:-1]
    return core


def final_nucleus_yue(tok: str):
    if tok in ("SP", "AP"):
        return "REST"
    if tok in ("m", "ng"):
        return "REST"
    core = final_core(tok)
    if core in CORE_NUCLEUS:
        return CORE_NUCLEUS[core]
    if core[:2] in CORE_NUCLEUS:
        return CORE_NUCLEUS[core[:2]]
    if core[:1] in CORE_NUCLEUS:
        return CORE_NUCLEUS[core[:1]]
    return None


def load_anchors():
    """A_19 anchors (D-YUE-02 Stage-2): certified OE/e from pcf1_yue.json
    (owner sign-off 2026-10-09 — unified render consumes certified
    carriers, mirror of Mandarin Amendment 1); other nuclei keep their
    prior carriers (registered limitation): a/e/o/i/u/v/er from the
    B-b-04 archetype blends, YU from the ext blend.

    NOTE: the certified 'e' overrides the archetype-blend 'e' (the pilot
    pair must realize the PolyU oe-e separation); uncertified vowels
    stay on their previous carriers.
    """
    anc = {nuc: b4.anchor19(nuc)
           for nuc in ("a", "e", "o", "i", "u", "v", "er", "REST")}
    ext = json.load(io.open(EXT_JSON, encoding="utf-8"))
    for key, name in (("OE", "oe"), ("YU", "yu")):
        a19 = np.asarray(ext["components"][name]["a19_cm2"], dtype=np.float64)
        anc[key] = a19
    # D-YUE-02 Stage-2 adoption: certified pair overrides (fail-closed —
    # the carrier package must exist; adoption is DR-authorized)
    pkg = json.load(io.open(PCF1_YUE, encoding="utf-8"))
    for key, name in (("OE", "oe"), ("e", "e")):
        a19 = np.asarray(pkg["components"][name]["a19_cm2"],
                         dtype=np.float64)
        assert np.isfinite(a19).all() and a19.shape == (19,)
        anc[key] = a19
    return anc


def schedule_19_yue(segs, T, anc, fps=si.FPS):
    anchor = np.zeros((T, 19), dtype=np.float64)
    slot = []
    for k in range(T):
        t = k / fps
        seg = None
        for (s, e, tok) in segs:
            if s <= t < e:
                seg = (s, e, tok)
                break
        tok = seg[2] if seg else "SP"
        slot.append((tok, final_nucleus_yue(tok)))
    vframes = [k for k, (_, n) in enumerate(slot) if n is not None]
    if not vframes:
        return np.repeat(anc["REST"][None, :], T, axis=0), slot
    last = vframes[0]
    for i, k in enumerate(vframes):
        nuc = slot[k][1]
        if i == 0:
            anchor[:k] = anc[nuc][None, :]
        elif i == len(vframes) - 1:
            prev = anc[slot[last][1]]
            for j in range(last, T):
                w = (j - last) / max(1, (T - 1 - last))
                anchor[j] = prev * (1 - w) + anc[nuc] * w
        else:
            prev = anc[slot[last][1]]
            nxt = vframes[i + 1]
            for j in range(last, nxt + 1):
                w = (j - last) / max(1, (nxt - last))
                anchor[j] = prev * (1 - w) + anc[nuc] * w
        last = k
    return anchor, slot


def build_cons_layer(segs, T, fps=si.FPS):
    """Per-frame (evg, node, voiceless) from the Cantonese onset tokens."""
    evg = np.zeros(T)
    node = np.full(T, 33, dtype=np.int64)
    voiceless = np.zeros(T, dtype=bool)
    gsc = GAIN_SCALE
    for (s, e, tok) in segs:
        spec = CONS_CLASS.get(tok)
        if spec is None:
            continue
        cls, place, asp = spec
        ia = int(round(s * fps))
        ib = min(int(round(e * fps)), T)
        if ib <= ia:
            continue
        voiceless[ia:ib] = True
        if cls == "fric":
            for k in range(ia, ib):
                evg[k] = 0.4 * gsc
                node[k] = NODE_FRIC.get(tok, 33)
        else:                              # stop / affr: closure + release
            rb = min(ib - 1, T - 1)
            evg[rb] = gsc
            node[rb] = NODE_PLACE[place]
            n_rel = 3 if asp else (6 if cls == "affr" else 0)
            g = 0.4 * gsc if asp else 0.5 * gsc
            for k in range(1, n_rel + 1):
                if rb + k < T:
                    evg[rb + k] = g
                    node[rb + k] = node[rb]
                    voiceless[rb + k] = True
    return evg, node, voiceless


def render_44k(seq44, f0_track, evg, node, voiceless):
    """Lattice-rate (86491 Hz) waveguide frame loop -> 44.1 kHz resample."""
    from scipy.signal import butter, sosfilt, resample

    T = seq44.shape[0]
    n_lat = T * N_LAT_F
    u_g = lf_flow_f0t(np.maximum(f0_track, 0.0), n_lat,
                      sample_rate=bb.wg.sample_rate,
                      tension=bb.SPEECH["tension"], airflow=bb.SPEECH["airflow"],
                      omega=bb.SPEECH["omega"], larynx_r=bb.SPEECH["larynx_r"],
                      attack=bb.SPEECH["attack"], aspiration=ASPIRATION)
    mu = u_g.detach().cpu().numpy().reshape(T, N_LAT_F)
    mu[voiceless] = 0.0                                  # mute glottis

    sos = butter(4, [300.0 / (bb.wg.sample_rate / 2.0),
                     7500.0 / (bb.wg.sample_rate / 2.0)],
                 btype="band", output="sos")
    ev = np.zeros((T, N_LAT_F), dtype=np.float32)
    for t in np.nonzero(evg > 0)[0]:
        rng = np.random.RandomState(7 + int(t) * 3)
        yy = sosfilt(sos, rng.standard_normal(N_LAT_F))
        ev[t] = evg[t] * EVENT_GAIN * yy / (yy.std() + 1e-12)

    out = np.zeros((T, N_LAT_F), dtype=np.float64)
    groups = {}
    for t in range(T):
        g = int(node[t]) if evg[t] > 0 else 33
        groups.setdefault(g if g in (19, 30, 33, 41) else 33, []).append(t)
    for g, idxs in groups.items():
        idxs = np.asarray(idxs)
        areas = torch.from_numpy(seq44[idxs].astype(np.float32))
        src = torch.from_numpy(mu[idxs].astype(np.float32))
        kw = {}
        if g in (19, 30, 33, 41):
            kw = dict(event_source=torch.from_numpy(ev[idxs]),
                      event_node=int(g))
        p = bb.wg(areas, src, **kw)                     # (B, N_LAT_F)
        out[idxs] = p.detach().cpu().numpy()

    y_lat = out.reshape(-1)                              # lattice rate
    y44 = resample(y_lat, int(round(T * bb.FRAME_S * SR_OUT)))
    return y44


def build_ir_from_metadata(meta):
    t0 = float(meta["time"][0]) / 1000.0
    texts = str(meta["text"]).split()
    jps = str(meta["phoneme"]).split()
    durs = [float(x) for x in str(meta["duration"]).split()]
    pitches = [int(x) for x in str(meta["note_pitch"]).split()]
    n = len(texts)
    assert len(jps) == len(durs) == len(pitches) == n
    notes, phn, syllables = [], [], []
    t = t0
    for text, jp, dur, midi in zip(texts, jps, durs, pitches):
        s, e = t, t + dur
        t = e
        if text == "<SP>":
            notes.append(si.Note(None, s, e))
            phn.append(("SP", s, e))
            continue
        notes.append(si.Note(float(midi) if midi > 0 else None, s, e))
        ini, fin = split_jyutping(jp)
        syllables.append(si.Syllable(text, ini, fin, s, e))
        if not ini:
            phn.append((fin, s, e))
        else:
            mid = s + 0.25 * (e - s)
            phn.append((ini, s, mid))
            phn.append((fin, mid, e))
    return si.ScoreIR(notes=notes, syllables=syllables, name="yue_1988"), t


def main() -> int:
    t_start = time.time()
    import librosa
    import soundfile as sf
    from scipy.signal import butter, sosfilt
    from t3_reference_compare import phone_median_formants, parse_textgrid

    torch.manual_seed(0)
    meta = json.load(io.open(os.path.join(REF_DIR, "tg", "metadata.json"),
                             encoding="utf-8"))[0]
    ir, t_end = build_ir_from_metadata(meta)
    T = int(math.ceil(t_end * si.FPS))
    ids, tokens, segs = si.build_phn_timeline(ir, T, fps=si.FPS)
    f0_track = si.build_f0(ir, T)
    anc = load_anchors()
    a19, slot = schedule_19_yue(segs, T, anc)
    seq44 = np.asarray([b4.up44(a19[k]) for k in range(T)])
    evg, node, voiceless = build_cons_layer(segs, T)
    voiced = (f0_track > 0) & (~voiceless)
    y44 = render_44k(seq44, np.where(voiced, f0_track, 0.0), evg, node, voiceless)
    peak = float(np.abs(y44).max()) or 1.0
    y44 = 0.9 * y44 / peak
    os.makedirs(os.path.dirname(WAV_OUT), exist_ok=True)
    bb.write_wav16(y44, WAV_OUT, SR_OUT)

    y_ref, sr_ref = sf.read(os.path.join(REF_DIR, f"{STEM}.wav"),
                            dtype="float64")
    if y_ref.ndim > 1:
        y_ref = y_ref.mean(1)
    n_cmp = min(y44.size, y_ref.size)

    # ---- C1 f0 --------------------------------------------------------------
    import tract.source_interface as sio
    est_t, est_f0 = [], []
    for i in range(0, n_cmp - 4000, N44_F):
        seg = y44[i:i + 4000]
        if np.sqrt(np.mean(seg ** 2)) < 1e-4:
            continue
        f = sio.estimate_f0(seg, SR_OUT, 80.0, 600.0)
        if f and f > 0:
            est_t.append((i + 2000) / SR_OUT)
            est_f0.append(f)
    est_t = np.asarray(est_t)
    est_f0 = np.asarray(est_f0)
    tgt = np.interp(est_t, np.arange(T) / si.FPS, f0_track)
    ok = tgt > 0
    c1c = 1200.0 * np.log2(est_f0[ok] / np.maximum(tgt[ok], 1e-3)) \
        if ok.any() else np.array([])
    c1 = {"n_frames_estimated": int(est_f0.size),
          "n_voiced_target": int(ok.sum()),
          "median_cents_error": round(float(np.median(c1c)), 1) if c1c.size else None,
          "median_abs_cents_error": round(float(np.median(np.abs(c1c))), 1) if c1c.size else None,
          "p90_abs_cents_error": round(float(np.percentile(np.abs(c1c), 90)), 1) if c1c.size else None}

    # ---- C2 formants (both sides @44.1k, reference NOT resampled) -----------
    tiers = parse_textgrid(os.path.join(REF_DIR, f"{STEM}.TextGrid"))
    phones = tiers[1][1]
    c2_rows = []
    for a, b, ph in phones:
        if ph in ("SP", "AP", "", None):
            continue
        rg = phone_median_formants(y_ref, float(sr_ref), a, b)
        og = phone_median_formants(y44, float(SR_OUT), a, b)
        if rg is None or og is None:
            c2_rows.append({"phone": ph, "window": [round(a, 2), round(b, 2)],
                            "measured": False})
            continue
        r1, r2, _ = rg
        o1, o2, _ = og
        c2_rows.append({"phone": ph, "window": [round(a, 2), round(b, 2)],
                        "measured": True,
                        "ref_f1": round(r1, 1), "ref_f2": round(r2, 1),
                        "out_f1": round(o1, 1), "out_f2": round(o2, 1),
                        "delta_f1": round(o1 - r1, 1),
                        "delta_f2": round(o2 - r2, 1)})
    meas = [r for r in c2_rows if r.get("measured")]
    d1 = np.abs([r["delta_f1"] for r in meas])
    d2 = np.abs([r["delta_f2"] for r in meas])
    vowel_meas = [r for r in meas if r["phone"][0] in "ɐaɛeiouʊœy"]
    vd1 = np.abs([r["delta_f1"] for r in vowel_meas])
    vd2 = np.abs([r["delta_f2"] for r in vowel_meas])
    c2 = {"n_phones": len(c2_rows), "n_measured": len(meas),
          "median_abs_delta_f1": round(float(np.median(d1)), 1) if d1.size else None,
          "median_abs_delta_f2": round(float(np.median(d2)), 1) if d2.size else None,
          "vowel_only": {"n": len(vowel_meas),
                         "median_abs_delta_f1": round(float(np.median(vd1)), 1) if vd1.size else None,
                         "median_abs_delta_f2": round(float(np.median(vd2)), 1) if vd2.size else None},
          "segments": c2_rows}

    # ---- C3 mel-LSD @44.1k --------------------------------------------------
    words = tiers[0][1]
    kw = dict(sr=SR_OUT, n_fft=2048, hop_length=N44_F, n_mels=40, fmax=16000)
    lr = 10 * np.log10(np.maximum(
        librosa.feature.melspectrogram(y=y_ref[:n_cmp], **kw), 1e-10))
    lo = 10 * np.log10(np.maximum(
        librosa.feature.melspectrogram(y=y44[:n_cmp], **kw), 1e-10))
    c3_rows, lsds = [], []
    for a, b, w in words:
        if w in ("SP", "AP"):
            continue
        k0, k1 = int(a * 100), min(int(b * 100), lr.shape[1], lo.shape[1])
        if k1 - k0 < 3:
            continue
        lsd = float(np.sqrt(np.mean((lr[:, k0:k1] - lo[:, k0:k1]) ** 2)))
        lsds.append(lsd)
        c3_rows.append({"word": w, "window": [round(a, 2), round(b, 2)],
                        "lsd_db": round(lsd, 2)})
    c3 = {"n_words": len(c3_rows),
          "mean_lsd_db": round(float(np.mean(lsds)), 2) if lsds else None,
          "median_lsd_db": round(float(np.median(lsds)), 2) if lsds else None,
          "max_lsd_db": round(float(np.max(lsds)), 2) if lsds else None,
          "words": c3_rows}

    # ---- C4 voiceless-consonant band level (300-7500 Hz) --------------------
    sos44 = butter(4, [300.0 / (SR_OUT / 2.0), 7500.0 / (SR_OUT / 2.0)],
                   btype="band", output="sos")
    br = sosfilt(sos44, y_ref[:n_cmp])
    bo = sosfilt(sos44, y44[:n_cmp])
    c4_rows, gaps = [], []
    for (a, b, tok) in segs:
        spec = CONS_CLASS.get(tok)
        if spec is None:
            continue
        ia, ib = int(a * SR_OUT), min(int(b * SR_OUT), n_cmp)
        if ib - ia < 200:
            continue
        er = 20 * math.log10(float(np.sqrt(np.mean(br[ia:ib] ** 2))) + 1e-12)
        eo = 20 * math.log10(float(np.sqrt(np.mean(bo[ia:ib] ** 2))) + 1e-12)
        gaps.append(eo - er)
        c4_rows.append({"token": tok, "cls": spec[0], "window": [round(a, 2), round(b, 2)],
                        "ref_band_db": round(er, 1), "out_band_db": round(eo, 1),
                        "delta_db": round(eo - er, 1)})
    c4 = {"n_segments": len(c4_rows),
          "median_abs_delta_db": round(float(np.median(np.abs(gaps))), 1) if gaps else None,
          "segments": c4_rows}

    out = {
        "decision": "D-YUE-02-Stage2",
        "role": "full-chain 44.1 kHz Cantonese lyric render + comparison "
                "vs reference (certified-carrier unified path)",
        "chain": "ScoreIR -> build_phn_timeline -> schedule_19_yue "
                 "(OE + e from pcf1_yue certified carriers; YU from "
                 "pcf1_cantonese_ext; other nuclei archetype blends) -> "
                 "up44 -> 86.5k lattice waveguide "
                 "(f0t + aspiration + E0 events) -> resample -> 44.1k WAV",
        "certified_carriers": {
            "package": "pcf1_yue.json",
            "dr": "docs/design/DSS_YUE02_Normative_Closed_Loop_Pilot_"
                  "DR_2026-10-09.md §10",
            "pair": ["OE", "e"],
        },
        "supersedes_s1": {
            "wav": "audio_demos/t3_render_yue_44k.wav",
            "carrier": "OE from pcf1_cantonese_ext blend, e from "
                       "B-b-04 archetype blend (pre-adoption)",
            "note": "T3-round3 render kept as history; Stage-2 swaps the "
                    "OE/e anchors to the D-YUE-02 certified carriers "
                    "(renderer algorithm otherwise unchanged)",
        },
        "render": {"wav": WAV_OUT, "sr": SR_OUT,
                   "T_frames": T, "duration_s": round(T / si.FPS, 3),
                   "a19_finite": bool(np.isfinite(a19).all()),
                   "a19_min_m2": float(a19.min()), "a19_max_m2": float(a19.max()),
                   "render_finite": bool(np.isfinite(y44).all()),
                   "render_rms": round(float(np.sqrt(np.mean(y44 ** 2))), 4),
                   "aspiration": ASPIRATION,
                   "event_gain": EVENT_GAIN, "gain_scale": GAIN_SCALE,
                   "n_event_frames": int((evg > 0).sum()),
                   "n_voiceless_frames": int(voiceless.sum()),
                   "tokens": tokens},
        "c1_f0": c1, "c2_formants": c2, "c3_mel_lsd": c3, "c4_cons_band": c4,
        "supersedes_16k": {
            "wav": "audio_demos/t3_render_yue.wav",
            "c1_med_abs_cents": 10.0, "c3_mean_lsd_db": 35.08,
            "c2_med_abs_delta_f1": 95.4, "c2_med_abs_delta_f2": 313.7,
            "note": "16 kHz round-2 render (bridge-only consonants, no aspiration)",
        },
        "simplifications": [
            "per-syllable onset always present (no melisma onset-suppression)",
            "diphthong finals -> first-element nucleus (V1 rule)",
            "syllabic m/ng -> REST posture (no nasal branch in B-b L3 chain)",
            "consonant closure/checked-coda AREA constriction not applied (events only)",
            "consonant min-dur enforcement not applied (E0 min 45 ms)",
        ],
        "elapsed_s": round(time.time() - t_start, 1),
    }
    with io.open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)

    print(f"render T={T} finite={out['render']['render_finite']} "
          f"rms={out['render']['render_rms']} events={out['render']['n_event_frames']} "
          f"-> {WAV_OUT}")
    print(f"C1 f0   med|cents|={c1['median_abs_cents_error']} p90={c1['p90_abs_cents_error']} (n={c1['n_voiced_target']})")
    print(f"C2 form vowels med|dF1|={c2['vowel_only']['median_abs_delta_f1']} "
          f"med|dF2|={c2['vowel_only']['median_abs_delta_f2']} "
          f"(n={c2['vowel_only']['n']}; all phones n={c2['n_measured']})")
    print(f"C3 mel  mean={c3['mean_lsd_db']} dB median={c3['median_lsd_db']} max={c3['max_lsd_db']} (n={c3['n_words']})")
    print(f"C4 cons med|dB|={c4['median_abs_delta_db']} (n={c4['n_segments']})")
    print("->", OUT_JSON)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
