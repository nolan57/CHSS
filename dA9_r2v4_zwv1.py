# -*- coding: utf-8 -*-
"""dA9_r2v4_zwv1: ZW-V1 vowel gate + V1-VOWEL-INVENTORY on the R2-v4
(C1 Phase-1 REC-K2) neural backend.

Decision authority: docs/reports/DSS_C1_Recipe_Decision_Record.md
  * ZW-V1 (registered): i/a/u, F0=120, neutral z, only vowel varied
    — F1(a) > F1(i,u) AND F2(i) > F2(a) > F2(u).
  * V1-VOWEL-INVENTORY (closed Cantonese/Mandarin inventory coverage —
    NOT open-set / cross-lingual generalization): ZW-V1 samples i/a/u;
    every vowel the arm claims (geo-lib a/i/u/e/o) must pairwise
    separate >= 80 Hz in at least one dimension. e/o are IN TRAINING;
    the check closes the three-template overfit hole only.
  * Independent instrument (A5): acceptance is env-formants on audio
    (dA9_r2v3_zwv1.env_formants), not the training loss.

Run:  python -X utf8 dA9_r2v4_zwv1.py              # ZW-V1 CoreArtic
      python -X utf8 dA9_r2v4_zwv1.py --geolib     # ZW-V1 matched
      python -X utf8 dA9_r2v4_zwv1.py --inventory  # V1-VOWEL-INVENTORY
      (--heldout kept as a deprecated alias of --inventory)
Writes dA9_zw_v1_r2v4_out.json / _geolib_out.json / dA9_r2v4_inventory_out.json
"""
import json
import os
import sys

import numpy as np
import torch
import soundfile as sf

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from dA9_render_hybrid import NSF_DIR, VOCAB, load_models  # noqa: E402
from dA9_l4v4_train import f0_chan              # noqa: E402
from dA9_r2v1_train import A44ToMelFiLM         # noqa: E402
from dA9_r2v3_zwv1 import env_formants, render_r2v1  # noqa: E402
import dA9_primitives as P                      # noqa: E402

GEOLIB = "--geolib" in sys.argv
INVENTORY = ("--inventory" in sys.argv) or ("--heldout" in sys.argv)
SMOKE = "--smoke" in sys.argv
CKPT = os.environ.get(
    "R2V4_CKPT",
    "r2v4_smoke_renderer.pt" if SMOKE else "r2v4_renderer.pt")
SR = 16000
F0 = 120.0
T = 60
ZW_VOWELS = ["i", "a", "u"]
# Closed Cantonese/Mandarin inventory subset the arm claims (geo-lib).
# NOT an open set — no other-language vowels are in scope.
INVENTORY_VOWELS = ["a", "i", "u", "e", "o"]
SEPARATION_HZ = 80.0
core = mean_emb = None


def pairwise_separation(forms):
    """Min F1/F2 gap (Hz) in at least one dimension, per vowel pair."""
    out = {}
    keys = list(forms.keys())
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            d1 = abs(forms[a][0] - forms[b][0])
            d2 = abs(forms[a][1] - forms[b][1]) if len(forms[a]) > 1 and \
                len(forms[b]) > 1 else 0.0
            out[f"{a}-{b}"] = {"dF1": round(float(d1), 1),
                               "dF2": round(float(d2), 1),
                               "sep_ok": bool(max(d1, d2) >= SEPARATION_HZ)}
    return out


def load_r2():
    ck = torch.load(CKPT, map_location="cpu")
    r2 = A44ToMelFiLM()
    r2.load_state_dict(ck["state"])
    r2.eval()
    return r2


def render_all(vae, r2, vowels, tag):
    f0_track = np.full(T, F0)
    forms = {}
    for v in vowels:
        audio = render_r2v1(vae, r2, v, f0_track, T)
        sf.write(f"dA9_zwv1_r2v4_{tag}_{v}.wav", audio, 44100)
        forms[v] = env_formants(audio)
        print(v, [round(f) for f in forms[v]], flush=True)
    return forms


def main():
    global core, mean_emb
    import dA9_r2v3_zwv1 as r2v3z
    core, mean_emb, vae, ad, _ = load_models()
    # render_r2v1 closes over dA9_r2v3_zwv1.core / .mean_emb
    r2v3z.core = core
    r2v3z.mean_emb = mean_emb
    r2 = load_r2()
    tag = "inventory" if INVENTORY else ("geolib" if GEOLIB else "coreartic")

    if INVENTORY:
        # V1-VOWEL-INVENTORY: closed-set coverage of the claimed CN/HK
        # vowel subset (a/i/u/e/o). ZW-V1 samples i/a/u only; e/o must
        # still separate or a three-template solver can pass.
        forms = render_all(vae, r2, INVENTORY_VOWELS, tag)
        pairs = pairwise_separation(forms)
        n_ok = sum(1 for p in pairs.values() if p["sep_ok"])
        eo_pairs = {k: v for k, v in pairs.items()
                    if ("e" in k.split("-") or "o" in k.split("-"))}
        eo_ok = all(p["sep_ok"] for p in eo_pairs.values())
        out = {
            "gate": "V1-VOWEL-INVENTORY (decision record §5.2) — "
                    "R2-v4 REC-K2 NEURAL backend",
            "backend": f"r2v4 REC-K2 ({CKPT})",
            "scope": ("closed Cantonese/Mandarin inventory coverage; "
                      "NOT open-set / cross-lingual generalization"),
            "purpose": ("close the ZW-V1 three-template overfit hole: "
                        "e/o are in training but outside the ZW-V1 "
                        "gate sample"),
            "claimed_inventory": INVENTORY_VOWELS,
            "zwv1_gate_sample": ZW_VOWELS,
            "fixed": "speaker-neutral-z/F0(120)/duration/seed",
            "varied": "vowel primitive only",
            "formants": {v: [round(f) for f in forms[v]]
                         for v in INVENTORY_VOWELS},
            "separation_hz_threshold": SEPARATION_HZ,
            "pairwise": pairs,
            "n_pairs_ok": n_ok,
            "n_pairs": len(pairs),
            "eo_all_separated": bool(eo_ok),
            "verdict": (
                "PASS — claimed inventory fully separated"
                if eo_ok and n_ok == len(pairs) else
                "FAIL/PARTIAL — claimed inventory not fully covered "
                "(three-template overfit hole open)"),
        }
        json.dump(out, open("dA9_r2v4_inventory_out.json", "w",
                            encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        for k, p in pairs.items():
            print(k, p)
        print(out["verdict"])
        return

    forms = render_all(vae, r2, ZW_VOWELS, tag)
    d1 = forms["a"][0] > forms["i"][0] and forms["a"][0] > forms["u"][0]
    d2 = forms["i"][1] > forms["a"][1] > forms["u"][1]
    out = {
        "gate": "ZW-V1 vowel intervention gate — R2-v4 REC-K2 NEURAL "
                f"backend ({tag} inputs)",
        "backend": f"r2v4 REC-K2 soft formant-target pull ({CKPT})",
        "fixed": "speaker-neutral-z/F0(120)/duration/seed/no-L4/no-"
                 "reference",
        "varied": "vowel primitive only",
        "formants": {v: [round(f) for f in forms[v]] for v in ZW_VOWELS},
        "direction_1_F1(a)_max": bool(d1),
        "direction_2_F2(i)>F2(a)>F2(u)": bool(d2),
        "verdict": ("PASS — the neural renderer carries the vowel "
                    "intervention" if d1 and d2 else
                    "FAIL/PARTIAL — registered"),
    }
    fname = ("dA9_zw_v1_r2v4_geolib_out.json" if GEOLIB
             else "dA9_zw_v1_r2v4_out.json")
    json.dump(out, open(fname, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for k in ("direction_1_F1(a)_max", "direction_2_F2(i)>F2(a)>F2(u)"):
        print(k, ":", out[k])
    print(out["verdict"])


if __name__ == "__main__":
    main()
