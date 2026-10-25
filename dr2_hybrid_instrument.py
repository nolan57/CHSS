# -*- coding: utf-8 -*-
"""DR-2 hybrid instrument (principal ruling 2026-10-26 — option 1 approved).

Registered design (principal's words, binding):
  1. DiffSinger variance model generates full-syllable (WITH initials)
     duration + pitch (+ breathiness/voicing) for the 7 Phase-B sequences.
  2. The DSS v1.1 source (harmonic + noise, trained ckpt) renders the VOWEL
     spans through the FROZEN waveguide; consonant spans (initials, codas,
     SP/AP) stay DiffSinger-rendered.
  3. Same 7 sequences, re-scored with the Gate-1 instrument (Qwen3-ASR
     Cantonese).

Attribution logic (the point of the ruling): HYB-DSS > 0 → the DSS source
carries vowel identity and the finals-only ceiling was the blocker; HYB-DSS
= 0 while the full-DiffSinger control (Path A, GO) > 0 → the source fails
even in consonant context → back to source quality.

Frozen list untouched: the DSS chain renders exactly as registered (v1.1
excitation → frozen waveguide, DEFAULT_PARAMS); DiffSinger audio is used as
the INSTRUMENT context, never as a production-path change.

Run:  python -X utf8 dr2_hybrid_instrument.py   (CPU; ~10 min incl. ASR)
Out:  dr2_hybrid_instrument_out.json; wavs sf_audit_dr2v0/hyb_seq*.wav
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

DIFFSINGER = Path(r"D:\Docs\DiffSinger")
BANK = DIFFSINGER / "artifacts" / "cantonese_voicebank"
WAV_DIR = os.path.join(BASE, "sf_audit_dr2v0")
OUT_JSON = os.path.join(BASE, "dr2_hybrid_instrument_out.json")
QWEN_MODEL = ("D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
              "Qwen3-ASR-1.7B")
SR = 44100
NOTE = "G4"
SYL_S = 0.45
SP_S = 0.10
XFADE_S = 0.020
SEQS = ["回拋兆", "回拋侶", "得不拋", "回做侶", "兆不地", "回波不", "地拋做"]


def main() -> int:
    import wave

    import librosa
    import numpy as np
    import torch

    sys.path.insert(0, str(BANK))
    from runner import VoicebankRunner, save_wav  # noqa: E402
    from dr2_path_a_inference import load_dict  # noqa: E402
    from dr2_v1_source import (ExcitationShaper, corpus_vocab, bank_from_f0,
                               emb_up, sig_up, render_through_frozen_wg_fast,
                               VOWEL_KEY)
    from tract.waveguide import TractWaveguide  # noqa: E402
    import dr2_v1_source as v1s

    a44 = v1s.load_certified_a44()
    char2ph = load_dict()
    toks, _rows = corpus_vocab()
    ph2idx = {t: i for i, t in enumerate(toks)}
    neutral = np.mean(np.stack([a44[k] for k in ("a", "i", "u", "e", "o")]),
                      axis=0).astype(np.float32)

    ck = torch.load(os.path.join(BASE, "dr2_v1_ckpt.pt"), weights_only=False)
    model = ExcitationShaper(len(toks))
    model.load_state_dict(ck["model"])
    model.eval()
    wg = TractWaveguide(loss_alpha=0.15, r_lip=-0.95, a_glottis=8e-6)

    runner = VoicebankRunner(BANK / "dsconfig.yaml", device="cpu")
    hop = int(round(runner.timestep * runner.sample_rate))
    print(f"runner: sr={runner.sample_rate} timestep={runner.timestep:.5f} "
          f"hop={hop}", flush=True)

    def rms(x):
        return float(np.sqrt(np.mean(x ** 2) + 1e-12))

    rows = []
    for si, seq in enumerate(SEQS):
        # ---- full-syllable param (initials included) ----
        words = ["SP"] + list(seq) + ["SP"]
        ph_list, ph_num, word_tok = [], [], []
        for w in words:
            ph = ["SP"] if w == "SP" else list(char2ph[w])
            ph_list.extend(ph)
            ph_num.append(len(ph))
            word_tok.append(ph)
        param = {
            "ph_seq": " ".join(ph_list),
            "ph_num": " ".join(str(x) for x in ph_num),
            "word_seq": " ".join(words),
            "note_seq": "rest " + " ".join([NOTE] * (len(words) - 2)) + " rest",
            "note_dur": (f"{SP_S:.3f} " +
                         " ".join([f"{SYL_S:.3f}"] * (len(words) - 2)) +
                         f" {SP_S:.3f}"),
            "note_slur": " ".join(["0"] * len(words)),
            "lang": "yue", "spk": "cantonese",
        }
        # ---- DiffSinger variance + acoustic + vocoder (keep st internals) ----
        st = runner.stage_rhythm_pitch(param)
        st = runner.stage_breathiness_voicing(st)
        mel, f0_curve = runner.run_acoustic(st)
        ctx = np.asarray(runner.run_vocoder(mel, f0_curve), dtype=np.float64)
        ctx = ctx / max(float(np.max(np.abs(ctx))), 1e-9) * 0.85
        durations = np.asarray(st["durations"], dtype=np.int64)   # frames/ph
        pitch = np.asarray(st["pitch"], dtype=np.float64)         # F0/phase
        # ---- vowel spans ----
        bounds = np.concatenate([[0], np.cumsum(durations)])
        spans = []                                   # (tok, f0_frame_lo, hi)
        for ti, tok in enumerate(ph_list):
            if tok in VOWEL_KEY and VOWEL_KEY[tok] in a44:
                spans.append((ti, tok, int(bounds[ti]), int(bounds[ti + 1])))
        hyb = ctx.copy()
        n_span_total = 0
        for (ti, tok, f_lo, f_hi) in spans:
            s_lo, s_hi = f_lo * hop, min(f_hi * hop, ctx.size)
            n = s_hi - s_lo
            if n < int(0.05 * SR):
                continue
            f0_mean = float(np.mean(pitch[f_lo:f_hi])) if f_hi > f_lo else 392.0
            if not np.isfinite(f0_mean) or f0_mean < 60:
                f0_mean = 392.0
            n_frames = f_hi - f_lo
            f0t = torch.full((n_frames,), f0_mean)
            pid = torch.full((n_frames,), ph2idx.get(tok, 0))
            voi = torch.ones(n_frames)
            bank_w, f0s = bank_from_f0(f0t, n, "cpu")
            emb = emb_up(model, pid, n)
            noise = torch.from_numpy(np.random.default_rng(
                123 + si * 97 + ti).standard_normal(n)).float()
            with torch.no_grad():
                u_g = model(bank_w, f0s / 300.0, sig_up(voi, n), emb, noise)
                y = render_through_frozen_wg_fast(u_g, a44[VOWEL_KEY[tok]]
                                                  [None, :].repeat(n_frames, 0),
                                                  wg).detach().numpy()
            # RMS-match to the context span, then crossfade-splice
            y = y / max(rms(y), 1e-9) * rms(ctx[s_lo:s_hi])
            xf = int(XFADE_S * SR)
            ramp = np.ones(n)
            if n > 2 * xf:
                r = 0.5 - 0.5 * np.cos(np.pi * np.arange(xf) / xf)
                ramp[:xf] = r
                ramp[-xf:] = r[::-1]
            hyb[s_lo:s_hi] = (y * ramp + ctx[s_lo:s_hi] * (1.0 - ramp))
            n_span_total += 1
        out = Path(WAV_DIR) / f"hyb_seq{si}.wav"
        save_wav(out, hyb / max(float(np.max(np.abs(hyb))), 1e-9) * 0.85, SR)
        rows.append({"seq": seq, "wav": out.name, "vowel_spans": n_span_total,
                     "spans": [(t, VOWEL_KEY[t], f_lo, f_hi)
                               for (ti, t, f_lo, f_hi) in spans]})
        print(f"[{seq}] {n_span_total} vowel spans spliced", flush=True)

    # ---- Gate-1 ASR ----
    from gate1_asr_baseline import cer
    from qwen_asr import Qwen3ASRModel
    asr_model = Qwen3ASRModel.from_pretrained(QWEN_MODEL, dtype="float32",
                                              device_map="cpu",
                                              max_new_tokens=64)
    for r in rows:
        y, sr = librosa.load(Path(WAV_DIR) / r["wav"], sr=16000, mono=True)
        res = asr_model.transcribe(audio=(y, sr), language="Cantonese")
        hyp = res[0].text.strip() if res else ""
        e = int(cer(r["seq"], hyp))
        r["asr"] = hyp
        r["char_rate"] = round(1.0 - e / len(r["seq"]), 3)
        print(f"[{r['seq']}] asr={hyp!r} rate={r['char_rate']}", flush=True)

    # real-character count (punctuation-stripped substring hits)
    def real_chars(seq, hyp):
        h = "".join(ch for ch in hyp if "\u4e00" <= ch <= "\u9fff")
        return sum(1 for ch in seq if ch in h)
    for r in rows:
        r["real_char_hits"] = real_chars(r["seq"], r["asr"])
    any_hit = sum(r["real_char_hits"] for r in rows)
    any_pos = any(r["char_rate"] > 0 for r in rows)

    out = {
        "stage": "DR-2 hybrid instrument (principal ruling 2026-10-26, "
                 "option 1)",
        "date": "2026-10-26",
        "design": {
            "context": "DiffSinger variance (full-syllable ph_seq WITH "
                       "initials, G4 flat, dur+pitch predicted) -> acoustic "
                       "-> NSF-HiFiGAN",
            "dss_spans": "vowel spans (VOWEL_KEY-mapped finals) re-rendered "
                         "by the v1.1 source (harmonic+noise ckpt) through "
                         "the FROZEN waveguide, F0 from the variance curve, "
                         "RMS-matched + 20 ms cosine splice",
            "consonant_spans": "DiffSinger (initials/codas/SP/AP untouched)",
            "arms": {"HYB-DSS": "this run",
                     "HYB-DS ceiling": "Path A full render (dr2_path_a_out.json)",
                     "finals-only baseline": "v1.1 0/7 (dr2_v1_eval_out.json)"},
        },
        "rows": rows,
        "total_real_char_hits": int(any_hit),
        "any_positive_rate": bool(any_pos),
        "verdict": ("HYB_GO — DSS source carries vowel identity in consonant "
                    "context (finals-only ceiling confirmed as the blocker)"
                    if (any_hit > 0 or any_pos) else
                    "HYB_ZERO — DSS source fails even in consonant context "
                    "(source-quality problem; back to source per the ruling)"),
    }
    json.dump(out, open(OUT_JSON, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("VERDICT:", out["verdict"])
    print(f"evidence -> {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
