# -*- coding: utf-8 -*-
"""path_b_e2e: Path B end-to-end — parametric glottal source → frozen waveguide
→ doubled syllable → Qwen3-ASR. The minimum viable test of the Path B approach.

If ASR recognizes the doubled stops from Path B source, the parametric approach
decouples place/aspiration successfully. If not, the waveguide (not the source)
is the bottleneck.

Parameter sweep: OQ × SKEW (the two parameters that control aspiration and
place respectively), with TILT fixed at a reasonable default.

Run:  python -X utf8 path_b_e2e.py
Out:  path_b_e2e_out.json
"""
from __future__ import annotations

import itertools
import json
import os
import sys
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from path_b_source import ParametricGlottal
from tract.waveguide import TractWaveguide
from tract.source_interface import GLOTTAL_FLOW_GAIN
from phoneme_component import component_from_pcf1, P13IdentityContract

OUT = os.path.join(BASE, "path_b_e2e_out.json")
STIM = os.path.join(BASE, "path_b_e2e_stim")
QWEN_MODEL = ("D:/Docs/SoulX-Singer/pretrained_models/SoulX-Singer-Preprocess/"
              "Qwen3-ASR-1.7B")
SR = 44100
F0 = 385.0

HOMOPHONES = {
    "baa1": ["爸", "巴", "把", "吧", "叭"],
    "paa1": ["怕", "趴", "啪", "葩"],
    "daa1": ["打", "哒", "耷", "搭"],
    "taa1": ["他", "她", "它", "塔", "踏", "榻"],
    "gaa1": ["家", "加", "咖", "伽", "嘉", "佳", "枷", "迦"],
    "kaa1": ["卡", "咔", "咯"],
}
STOPS = [("p", "baa1", "labial", False), ("pʰ", "paa1", "labial", True),
         ("t", "daa1", "alveolar", False), ("tʰ", "taa1", "alveolar", True),
         ("k", "gaa1", "velar", False), ("kʰ", "kaa1", "velar", True)]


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


def main() -> int:
    import librosa
    from qwen_asr import Qwen3ASRModel

    os.makedirs(STIM, exist_ok=True)
    src_gen = ParametricGlottal(sr=SR)

    pkg = json.load(open(os.path.join(BASE, "pcf1_canonical_phonemes.json"),
                         encoding="utf-8"))

    def get_a44(key):
        c = component_from_pcf1(pkg["components"][key],
                                identity_contract=P13IdentityContract())
        return np.asarray(c.physical.a44_cm2, dtype=np.float64)

    wg = TractWaveguide(loss_alpha=0.15, r_lip=-0.95, a_glottis=8e-6)

    import torch
    import torch.nn.functional as F

    def render_via_wg(u_np, a44, n_lat_ratio=None):
        """Render u (44.1k numpy) through the frozen waveguide."""
        wg_inst = TractWaveguide(loss_alpha=0.15, r_lip=-0.95, a_glottis=8e-6)
        n = u_np.size
        n_lat = int(round(n / SR * wg_inst.sample_rate))
        u_t = torch.from_numpy(u_np.astype(np.float32)).view(1, 1, -1)
        u_lat = F.interpolate(u_t, size=n_lat, mode="linear",
                              align_corners=False).squeeze(1) * GLOTTAL_FLOW_GAIN
        T = a44.shape[0]
        idx = np.linspace(0, T - 1, n_lat)
        i0 = np.floor(idx).astype(int)
        i1 = np.minimum(i0 + 1, T - 1)
        w = (idx - i0)[:, None]
        areas = np.clip(a44[i0] * (1.0 - w) + a44[i1] * w, 0.3e-4, None)
        areas_t = torch.from_numpy(areas.astype(np.float32))
        with torch.no_grad():
            p_lat = wg_inst.forward_varying(areas_t, u_lat, update_every=64)
        p_out = F.interpolate(p_lat.unsqueeze(1), size=n, mode="linear",
                              align_corners=False)[0, 0]
        return p_out.detach().numpy().astype(np.float64)

    # parameter sweep: OQ × SKEW (TILT fixed at -3 for naturalness)
    OQ_VALUES = [0.5, 0.6, 0.7]
    SKEW_VALUES = [0.5, 0.7, 0.85]
    TILT = -3.0

    conditions = list(itertools.product(OQ_VALUES, SKEW_VALUES))
    print(f"Parameter sweep: {len(conditions)} conditions × 6 stops")

    model = Qwen3ASRModel.from_pretrained(QWEN_MODEL, dtype="float32",
                                          device_map="cpu", max_new_tokens=64)

    rows = []
    for oq, skew in conditions:
        for tok, jp, place, asp in STOPS:
            a44 = get_a44("a")  # vowel a
            n_vow = int(0.200 * SR)  # 200 ms vowel

            # Path B glottal pulse for the voiced source
            voicing = src_gen.render(f0=F0, oq=oq, skew=skew, tilt=TILT,
                                     n_samples=n_vow, aspiration=0.3 if asp else 0.0)

            # closure: near-silence
            clo = np.zeros(int(0.040 * SR))  # 40 ms closure

            # burst: short noise impulse (10 ms)
            n_burst = int(0.010 * SR)
            burst_rng = np.random.default_rng(42 + hash(place) % 1000)
            burst = burst_rng.standard_normal(n_burst)
            burst = burst / (np.abs(burst).max() + 1e-12)

            # aspiration for aspirated stops: 30 ms of noise after burst
            if asp:
                asp_n = int(0.030 * SR)
                asp_rng = np.random.default_rng(99)
                asp_seg = asp_rng.standard_normal(asp_n)
                asp_seg = asp_seg / (np.abs(asp_seg).max() + 1e-12) * 0.3
            else:
                asp_seg = np.zeros(0)

            # assemble: closure + burst + [aspiration] + vowel
            u_g = np.concatenate([clo * 0.001, burst, asp_seg, voicing])

            # render through waveguide
            a44_full = np.tile(a44, (len(u_g) // 441 + 1, 1))[:len(u_g)]
            y = render_via_wg(u_g * GLOTTAL_FLOW_GAIN, a44_full)

            # doubled: y + gap + y
            gap = np.zeros(int(0.030 * SR))
            dbl = np.concatenate([y, gap, y])

            name = f"pb_oq{oq}_sk{skew}_{jp}.wav"
            write_wav(os.path.join(STIM, name), dbl)

            y16 = librosa.resample(dbl, orig_sr=SR, target_sr=16000)
            res = model.transcribe(audio=(y16, 16000), language="Cantonese")
            hyp = res[0].text.strip() if res else ""
            matched = [ch for ch in HOMOPHONES[jp] if ch in hyp]
            rows.append({"oq": oq, "skew": skew, "truth": jp,
                         "asr": hyp, "matched": matched,
                         "pass": bool(matched)})
            print(f"  oq={oq} skew={skew} {jp}: asr={hyp!r} "
                  f"-> {'PASS' if matched else 'NO MATCH'}", flush=True)

    # aggregate by parameter condition
    agg = {}
    for oq, skew in conditions:
        sub = [r for r in rows if r["oq"] == oq and r["skew"] == skew]
        k = sum(1 for r in sub if r["pass"])
        agg[f"oq={oq},skew={skew}"] = {"n": len(sub), "pass": k,
                                       "recognized": [r["truth"] for r in sub
                                                      if r["pass"]]}
    best = max(agg.items(), key=lambda kv: kv[1]["pass"]) if agg else (None, {})
    out = {
        "stage": "Path B end-to-end — parametric glottal + waveguide + ASR",
        "date": "2026-10-27",
        "parameter_sweep": {"OQ": OQ_VALUES, "SKEW": SKEW_VALUES, "TILT": TILT},
        "per_condition": agg,
        "best": {"condition": best[0], **best[1]} if best[0] else {},
        "rows": rows,
        "verdict": (f"PATH_B_PASS — best condition {best[0]}: "
                    f"{best[1].get('pass', 0)}/{best[1].get('n', 0)} recognized"
                    if best[1].get("pass", 0) > 0 else
                    "PATH_B_NO_RECOGNITION — ASR cannot identify any condition; "
                    "the waveguide render does not carry enough identity for "
                    "ASR regardless of source parameters"),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\nper condition:")
    for c, st in agg.items():
        print(f"  {c}: {st['pass']}/{st['n']} -> {st['recognized']}")
    print("VERDICT:", out["verdict"])
    print("evidence ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
