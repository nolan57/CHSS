# -*- coding: utf-8 -*-
"""dA9_r2v6_zwv1: ZW-V1 + V1-VOWEL-INVENTORY on the R2-v6
(REC-K1 split + C1(b) on geometry head) backend.

Same protocol as r2v5_zwv1. Also writes a texture F1/F2 audit:
formants of geo-only vs geo+tex (texture must not re-smooth identity).

Run:  python -X utf8 dA9_r2v6_zwv1.py [--geolib|--inventory]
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
from dA9_r2v6_train import A44ToMelSplit        # noqa: E402
from dA9_r2v3_zwv1 import env_formants, render_r2v1  # noqa: E402

GEOLIB = "--geolib" in sys.argv
INVENTORY = ("--inventory" in sys.argv) or ("--heldout" in sys.argv)
SMOKE = "--smoke" in sys.argv
CKPT = os.environ.get(
    "R2V6_CKPT",
    "r2v6_smoke_renderer.pt" if SMOKE else "r2v6_renderer.pt")
F0 = 120.0
T = 60
ZW_VOWELS = ["i", "a", "u"]
INVENTORY_VOWELS = ["a", "i", "u", "e", "o"]
SEPARATION_HZ = 80.0


def pairwise_separation(forms):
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


def render_v2(vae, r2, vowel, f0_track, T, mode="sum"):
    """mode: 'sum' (geo+tex) or 'geo' (geometry head only)."""
    import dA9_primitives as P
    import dA9_r2v3_zwv1 as r2v3z
    P.VOCAB = VOCAB
    if GEOLIB:
        lib = np.load(os.path.join(BASE, "data_pipeline",
                                   "dA9_vowel_geo_lib.npz"),
                      allow_pickle=True)["a44"].item()
        a_cm2 = (np.asarray(lib[vowel]) * 1e4).astype(np.float32)
        a_cm2 = np.tile(a_cm2[None, :], (T, 1))
    else:
        phones = [vowel] * T
        a_by = P.solve_targets([vowel], r2v3z.core, r2v3z.mean_emb, F0)
        a44 = np.clip(P.trajectory(phones, a_by, T), 0.3e-4, None)
        a_cm2 = (a44 * 1e4).astype(np.float32)
    Tz = 118
    with torch.no_grad():
        mu, _ = vae.encode(torch.zeros(Tz, 1, 6), torch.zeros(Tz, 32))
        zz = mu.squeeze(1).numpy().astype(np.float32)
    X = np.concatenate([a_cm2.T, f0_chan(f0_track, T)[:1, :T]])[None]
    Z = np.array([np.interp(np.arange(T) / 86.133,
                            np.arange(Tz) / 100.0, zz[:, c])
                  for c in range(32)], dtype=np.float32).T[None]
    with torch.no_grad():
        y_hat, geo_h, tex_h = r2(torch.from_numpy(X).float(),
                                 torch.from_numpy(Z).float())
        mel = (geo_h if mode == "geo" else y_hat).numpy()[0]
    sys.path.insert(0, r"D:\Docs\DDSP-SVC")
    from nsf_hifigan.models import load_model
    cfg = json.load(open(os.path.join(NSF_DIR, "config.json"),
                         encoding="utf-8"))
    hop_fps = 44100 / cfg["hop_size"]
    tt = np.arange(mel.shape[1]) / hop_fps
    fv = np.interp(tt, np.arange(len(f0_track)) / 100.0, f0_track)
    fv = np.where(fv > 0, fv, 0.0)
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(a).max()) * 0.8


def main():
    import dA9_r2v3_zwv1 as r2v3z
    core, mean_emb, vae, ad, _ = load_models()
    r2v3z.core = core
    r2v3z.mean_emb = mean_emb
    ck = torch.load(CKPT, map_location="cpu")
    r2 = A44ToMelSplit()
    r2.load_state_dict(ck["state"])
    r2.eval()
    tag = "inventory" if INVENTORY else ("geolib" if GEOLIB else "coreartic")

    if INVENTORY:
        forms = {}
        for v in INVENTORY_VOWELS:
            audio = render_v2(vae, r2, v, np.full(T, F0), T)
            sf.write(f"dA9_zwv1_r2v6_{tag}_{v}.wav", audio, 44100)
            forms[v] = env_formants(audio)
            print(v, [round(f) for f in forms[v]], flush=True)
        pairs = pairwise_separation(forms)
        n_ok = sum(1 for p in pairs.values() if p["sep_ok"])
        out = {
            "gate": "V1-VOWEL-INVENTORY — R2-v6 REC-K1+C1(b)",
            "backend": f"r2v6 ({CKPT})",
            "scope": "closed CN/HK inventory; NOT open-set generalization",
            "formants": {v: [round(f) for f in forms[v]]
                         for v in INVENTORY_VOWELS},
            "pairwise": pairs,
            "n_pairs_ok": n_ok,
            "n_pairs": len(pairs),
            "verdict": ("PASS" if n_ok == len(pairs) else
                        "FAIL/PARTIAL — claimed inventory not fully covered"),
        }
        json.dump(out, open("dA9_r2v6_inventory_out.json", "w",
                            encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print(out["verdict"])
        return

    # ZW-V1 + texture audit
    forms, forms_geo = {}, {}
    for v in ZW_VOWELS:
        audio = render_v2(vae, r2, v, np.full(T, F0), T, mode="sum")
        audio_g = render_v2(vae, r2, v, np.full(T, F0), T, mode="geo")
        sf.write(f"dA9_zwv1_r2v6_{tag}_{v}.wav", audio, 44100)
        forms[v] = env_formants(audio)
        forms_geo[v] = env_formants(audio_g)
        print(v, "sum", [round(f) for f in forms[v]],
              "geo", [round(f) for f in forms_geo[v]], flush=True)
    d1 = forms["a"][0] > forms["i"][0] and forms["a"][0] > forms["u"][0]
    d2 = forms["i"][1] > forms["a"][1] > forms["u"][1]
    # texture audit: |sum - geo| per vowel on F1/F2
    audit = {}
    for v in ZW_VOWELS:
        audit[v] = {
            "dF1_sum_minus_geo": round(forms[v][0] - forms_geo[v][0], 1),
            "dF2_sum_minus_geo": round(
                forms[v][1] - forms_geo[v][1]
                if len(forms[v]) > 1 and len(forms_geo[v]) > 1 else 0.0, 1),
        }
    out = {
        "gate": f"ZW-V1 — R2-v6 REC-K1+C1(b) ({tag} inputs)",
        "backend": f"r2v6 split ({CKPT})",
        "formants_sum": {v: [round(f) for f in forms[v]]
                         for v in ZW_VOWELS},
        "formants_geo_only": {v: [round(f) for f in forms_geo[v]]
                              for v in ZW_VOWELS},
        "texture_audit_F1F2": audit,
        "texture_resmooth_risk": any(
            abs(a["dF1_sum_minus_geo"]) > 40 or
            abs(a["dF2_sum_minus_geo"]) > 40 for a in audit.values()),
        "direction_1_F1(a)_max": bool(d1),
        "direction_2_F2(i)>F2(a)>F2(u)": bool(d2),
        "verdict": ("PASS" if d1 and d2 else "FAIL/PARTIAL — registered"),
    }
    fname = ("dA9_zw_v1_r2v6_geolib_out.json" if GEOLIB
             else "dA9_zw_v1_r2v6_out.json")
    json.dump(out, open(fname, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("d1", d1, "d2", d2, "texture_resmooth", out["texture_resmooth_risk"])
    print(out["verdict"])


if __name__ == "__main__":
    main()
