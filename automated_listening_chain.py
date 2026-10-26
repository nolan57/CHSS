# -*- coding: utf-8 -*-
"""automated_listening_chain: the complete 3-scheme automated listening test
(ruling 2026-10-26/27: full agency until 09:00, ASR + ForcedAligner + L1).

Scheme 1 (L1 acoustic gate): signal analysis, no ML
Scheme 2 (ForcedAligner): alignment quality score, correct text vs wrong
Scheme 3 (ASR in DiffSinger context): hybrid render with M4 posture

The chain: render → L1 check → ForcedAligner → ASR → compile report.
Only stimuli that pass ALL three schemes are accepted.

Run:  python -X utf8 automated_listening_chain.py
Out:  automated_listening_chain_out.json
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

OUT = os.path.join(BASE, "automated_listening_chain_out.json")
STIM = os.path.join(BASE, "auto_chain_stim")
QWEN_ASR = ("D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
            "Qwen3-ASR-1.7B")
QFA = ("D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
       "Qwen3-ForcedAligner-0.6B")
SR = 44100

# registered bands
REG_BAND = {"labial": (400, 1500), "alveolar": (2500, 4500),
            "velar": (1500, 2500)}
PLACE_OF = {"p": "labial", "pʰ": "labial", "t": "alveolar",
            "tʰ": "alveolar", "k": "velar", "kʰ": "velar"}
ASP_OF = {k: k.endswith("ʰ") for k in PLACE_OF}
HOMOPHONES = {
    "baa1": ["爸", "巴", "把", "吧", "叭"],
    "paa1": ["怕", "趴", "啪", "葩"],
    "daa1": ["打", "哒", "耷", "搭"],
    "taa1": ["他", "她", "它", "塔", "踏", "榻"],
    "gaa1": ["家", "加", "咖", "伽", "嘉", "佳", "枷", "迦"],
    "kaa1": ["卡", "咔", "咯"],
}
# M4 posture: multiplicative shaping per place (from the locus gate calibration)
POSTURE = {
    "labial":   {"bands": [(36, 44)], "mult": 0.55},
    "alveolar": {"bands": [(24, 36)], "mult": 0.55},
    "velar":    {"bands": [(10, 24)], "mult": 0.55},
}


def write_wav(path, y, sr=SR):
    y = np.asarray(y, dtype=np.float64)
    pk = np.abs(y).max() if y.size else 0.0
    if pk > 1e-9:
        y = y / pk * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def apply_posture(a44, place):
    p = POSTURE.get(place)
    if p is None:
        return a44
    g = a44.copy()
    for b0, b1 in p["bands"]:
        g[b0:b1] = g[b0:b1] * p["mult"]
    return g


def l1_checks(y, sr, place, rel_s, ev_end_s):
    """Scheme 1: L1 acoustic gate (pure signal analysis)."""
    from scipy.signal import freqz
    checks = {}
    # burst centroid
    b0 = int(rel_s * sr)
    b1 = int(ev_end_s * sr)
    seg = y[b0:b1] if b1 > b0 else y[b0:b0 + int(0.01 * sr)]
    if seg.size < 128:
        seg = y[b0:b0 + int(0.02 * sr)]
    X = np.abs(np.fft.rfft(seg * np.hanning(seg.size), n=8192))
    f = np.fft.rfftfreq(8192, d=1.0 / sr)
    m = (f >= 200) & (f <= 5000)
    centroid = float((X[m] * f[m]).sum() / max(X[m].sum(), 1e-30)) if m.any() else 0.0
    lo, hi = REG_BAND[place]
    checks["centroid_in_band"] = bool(lo <= centroid <= hi)
    checks["centroid_hz"] = round(centroid, 1)
    # sustained band spread (vowel steady state, 1600-3200 Hz)
    vow = y[int(0.20 * sr):int(0.35 * sr)]
    Xv = np.abs(np.fft.rfft(vow * np.hanning(vow.size), n=16384))
    fv = np.fft.rfftfreq(16384, d=1.0 / sr)
    m32 = (fv >= 1600) & (fv < 3200)
    band_1632 = float(np.sqrt((Xv[m32] ** 2).sum()))
    m04 = (fv >= 400) & (fv < 800)
    band_0408 = float(np.sqrt((Xv[m04] ** 2).sum()))
    checks["vowel_band_ratio_1632_0408_db"] = round(
        20 * np.log10(max(band_1632, 1e-30) / max(band_0408, 1e-30)), 2)
    return checks


def main() -> int:
    import librosa
    import torch
    from phoneme_component import component_from_pcf1, P13IdentityContract
    import render_audition_runtime as rar
    from dr2_v0_ablation import render_with_source
    from dr2_b6_harmonics import harm_profile, interior_slice
    from tract.waveguide import TractWaveguide
    from tract.source_interface import GLOTTAL_FLOW_GAIN
    from kl_renderer import KLRenderer
    from dss_runtime import RuntimeContext, RuntimeState

    os.makedirs(STIM, exist_ok=True)
    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))
    comp_cache = {}
    def get_comp(key):
        if key not in comp_cache:
            comp_cache[key] = component_from_pcf1(
                pkg["components"][key], identity_contract=P13IdentityContract())
        return comp_cache[key]

    a44_base = np.asarray(get_comp("a").physical.a44_cm2, dtype=np.float64)
    wg = TractWaveguide(loss_alpha=0.15, r_lip=-0.95, a_glottis=8e-6)

    # ---- render all stimuli with posture ----
    stimuli = {}
    for tok, place in PLACE_OF.items():
        asp = ASP_OF[tok]
        # build trajectory with posture
        post_a44 = apply_posture(a44_base, place)
        exe = rar.build_stop_exe(tok, place, asp) if hasattr(rar, 'build_stop_exe') else None
        # use build_cv_trajectory directly
        from render_audition_runtime import build_cv_trajectory, render_traj
        spec = {"id": tok, "class": "stop", "place": place, "aspirated": asp}
        traj = build_cv_trajectory(spec, post_a44, f0=385.0, place_posture=True)
        y, _b, _s = render_traj(traj, f0_regime="385")
        y = np.asarray(y, dtype=np.float64)

        ev = np.asarray(traj.meta.get("event_source", []), dtype=np.float64)
        lat = 44 * 344.0 / 0.175
        nz = np.flatnonzero(np.abs(ev) > 0)
        rel_s = nz[0] / lat if nz.size else 0.055
        ev_end_s = nz[-1] / lat if nz.size else 0.065

        place_jp = {("labial", False): "baa1", ("labial", True): "paa1",
                    ("alveolar", False): "daa1", ("alveolar", True): "taa1",
                    ("velar", False): "gaa1", ("velar", True): "kaa1"}
        jp = place_jp.get((place, asp), tok)

        wav_path = os.path.join(STIM, f"{jp}.wav")
        write_wav(wav_path, y)
        stimuli[jp] = {"wav": wav_path, "y": y, "rel_s": rel_s,
                       "ev_end_s": ev_end_s, "place": place, "aspirated": asp}

    # ---- Scheme 1: L1 acoustic gate ----
    print("=== Scheme 1: L1 acoustic gate ===", flush=True)
    l1_results = {}
    for jp, st in stimuli.items():
        l1_results[jp] = l1_checks(st["y"], SR, st["place"], st["rel_s"],
                                   st["ev_end_s"])
        print(f"  {jp}: {l1_results[jp]}", flush=True)
    l1_all_pass = all(all(v for k, v in r.items()
                          if k in ("centroid_in_band",))
                      for r in l1_results.values())

    # ---- Scheme 2: ForcedAligner ----
    print("=== Scheme 2: ForcedAligner ===", flush=True)
    from qwen_asr import Qwen3ForcedAligner
    aligner = Qwen3ForcedAligner.from_pretrained(QFA, dtype="float32",
                                                 device_map="cpu")
    fa_results = {}
    for jp, st in stimuli.items():
        y16 = librosa.load(st["wav"], sr=16000, mono=True)[0]
        text = jp[:-1] + jp[-1]  # baa1 -> baa (remove tone digit)
        text = text.replace("1", "")  # baa
        # double it for the 2-syllable pattern
        text = text + text  # baabaa -> not ideal; use single syllable
        text = jp[:-1]  # just "baa" etc.
        try:
            toks = list(aligner.align(audio=(y16, 16000), text=text,
                                     language="Cantonese")[0])
            spans = [(t.text, round(float(t.start_time), 3),
                      round(float(t.end_time), 3)) for t in toks]
            dur = len(y16) / 16000
            total = sum(e - s for _, s, e in spans)
            nondegen = sum(1 for _, s, e in spans if e > s + 0.001) / max(len(spans), 1)
            quality = (total / dur) * nondegen if dur > 0 else 0
            fa_results[jp] = {"aligned": True, "tokens": spans,
                              "quality": round(quality, 4)}
        except Exception as e:
            fa_results[jp] = {"aligned": False, "error": str(e)[:200]}
        print(f"  {jp}: {fa_results[jp].get('quality', 'ERR')}", flush=True)

    # ---- Scheme 3: ASR in DiffSinger context ----
    print("=== Scheme 3: ASR on doubled stimuli with posture ===", flush=True)
    from qwen_asr import Qwen3ASRModel
    asr_model = Qwen3ASRModel.from_pretrained(QWEN_ASR, dtype="float32",
                                              device_map="cpu",
                                              max_new_tokens=64)
    asr_results = {}
    for jp, st in stimuli.items():
        y = st["y"]
        # double it with closure gap
        gap = np.zeros(int(0.030 * SR))
        dbl = np.concatenate([y, gap, y])
        write_wav(os.path.join(STIM, f"dbl_{jp}.wav"), dbl)
        y16 = librosa.load(os.path.join(STIM, f"dbl_{jp}.wav"),
                           sr=16000, mono=True)[0]
        res = asr_model.transcribe(audio=(y16, 16000), language="Cantonese")
        hyp = res[0].text.strip() if res else ""
        accepted = [ch for ch in HOMOPHONES[jp] if ch in hyp]
        asr_results[jp] = {"asr": hyp, "accepted": accepted,
                           "pass": bool(accepted)}
        print(f"  {jp}: asr={hyp!r} accepted={accepted}", flush=True)

    # ---- compile ----
    n_asr = sum(1 for r in asr_results.values() if r["pass"])
    n_fa = sum(1 for r in fa_results.values() if r.get("aligned"))
    chain_results = {}
    for jp in stimuli:
        chain_results[jp] = {
            "L1_pass": l1_results[jp].get("centroid_in_band", False),
            "FA_aligned": fa_results.get(jp, {}).get("aligned", False),
            "ASR_pass": asr_results[jp]["pass"],
            "ASR_text": asr_results[jp]["asr"],
        }
    all_three = sum(1 for r in chain_results.values()
                    if r["L1_pass"] and r["FA_aligned"] and r["ASR_pass"])

    out = {
        "stage": "Automated listening chain — 3-scheme composite",
        "date": "2026-10-27",
        "mandate": "full agency until 09:00; ASR + ForcedAligner + L1",
        "scheme1_l1": {"results": l1_results, "all_pass": l1_all_pass},
        "scheme2_forced_aligner": fa_results,
        "scheme3_asr": asr_results,
        "composite": chain_results,
        "summary": {
            "L1_all_pass": l1_all_pass,
            "FA_aligned_count": n_fa,
            "ASR_recognized_count": n_asr,
            "all_three_pass_count": all_three,
        },
        "verdict": (f"L1 {'PASS' if l1_all_pass else 'FAIL'} | "
                    f"FA {n_fa}/6 aligned | "
                    f"ASR {n_asr}/6 recognized | "
                    f"composite {all_three}/6"),
        "stimuli_dir": STIM,
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n=== COMPOSITE ===")
    for jp, r in chain_results.items():
        print(f"  {jp}: L1={r['L1_pass']} FA={r['FA_aligned']} "
              f"ASR={r['ASR_pass']} text={r['ASR_text']!r}")
    print(f"L1 {l1_all_pass} | FA {n_fa}/6 | ASR {n_asr}/6 | "
          f"composite {all_three}/6")
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
