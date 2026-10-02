# -*- coding: utf-8 -*-
"""dA9_r2v8_bestofn: REC-K8 — best-of-N inference selection.

Decision authority: C1 decision record §3.2 REC-K8 (production safety
net, any phase). Does NOT retrain. Takes a trained proposal
(A44ToMelSplit from r2v6/r2v7), generates N nuisance variants per
vowel (Zbio jitter + a44 micro-jitter), renders through NSF, measures
env-formants, and SELECTS the (i,a,u) triple that maximizes the ZW-V1
direction score. Also reports inventory (a/i/u/e/o) pairwise coverage
under the best-N policy.

Perturbation model (inference-time only; a44 stays the control):
  z'   = z + N(0, sigma_z)
  a44' = a44 * (1 + N(0, sigma_a))   clipped to positive

Selection (ZW-V1 directions):
  d1: F1(a) > F1(i) and F1(a) > F1(u)
  d2: F2(i) > F2(a) > F2(u)
  score = min(F1a-Fi, F1a-Fu, Fi2-Fa2, Fa2-Fu2)   # want > 0

Run:  python -X utf8 dA9_r2v8_bestofn.py --ckpt r2v6_gpu_renderer.pt
      python -X utf8 dA9_r2v8_bestofn.py --ckpt r2v7_gpu_renderer.pt --n 24
"""
import argparse
import itertools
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
from dA9_r2v3_zwv1 import env_formants          # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--ckpt", default="r2v6_gpu_renderer.pt")
ap.add_argument("--n", type=int, default=32)
ap.add_argument("--sigma-z", type=float, default=0.15)
ap.add_argument("--sigma-a", type=float, default=0.04)
ap.add_argument("--seed", type=int, default=20261003)
ap.add_argument("--geolib", action="store_true")
ap.add_argument("--tag", default="")
args = ap.parse_args()

F0 = 120.0
T = 60
ZW_VOWELS = ["i", "a", "u"]
INV_VOWELS = ["a", "i", "u", "e", "o"]
GEO_LIB = os.path.join(BASE, "data_pipeline", "dA9_vowel_geo_lib.npz")


def soft_formants_from_mel(mel):
    """Cheap mel-envelope peak proxy (training-side check only)."""
    env = mel.mean(axis=1)
    return env


def render_mel_to_audio(mel):
    sys.path.insert(0, r"D:\Docs\DDSP-SVC")
    from nsf_hifigan.models import load_model
    import json as _json
    cfg = _json.load(open(os.path.join(NSF_DIR, "config.json"),
                          encoding="utf-8"))
    hop_fps = 44100 / cfg["hop_size"]
    tt = np.arange(mel.shape[1]) / hop_fps
    fv = np.interp(tt, np.arange(T) / 100.0, np.full(T, F0))
    gen, _ = load_model(os.path.join(NSF_DIR, "model.ckpt"), "cpu")
    with torch.no_grad():
        audio = gen(torch.from_numpy(mel[None]).float(),
                    torch.from_numpy(fv[None]).float())
    a = audio.squeeze().numpy()
    return a / max(1e-9, np.abs(a).max()) * 0.8


def a44_for(vowel, geolib):
    if geolib:
        lib = np.load(GEO_LIB, allow_pickle=True)["a44"].item()
        a = (np.asarray(lib[vowel]) * 1e4).astype(np.float32)
        return np.tile(a[None, :], (T, 1))
    import dA9_primitives as P
    P.VOCAB = VOCAB
    import dA9_r2v3_zwv1 as r2v3z
    phones = [vowel] * T
    a_by = P.solve_targets([vowel], r2v3z.core, r2v3z.mean_emb, F0)
    a44 = np.clip(P.trajectory(phones, a_by, T), 0.3e-4, None)
    return (a44 * 1e4).astype(np.float32)


def zw_score(f_i, f_a, f_u):
    """min margin of the two ZW-V1 directions (want > 0)."""
    d1 = min(f_a[0] - f_i[0], f_a[0] - f_u[0])
    d2 = min(f_i[1] - f_a[1], f_a[1] - f_u[1])
    return float(min(d1, d2)), bool(d1 > 0), bool(d2 > 0)


def main():
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    tag = args.tag or os.path.splitext(os.path.basename(args.ckpt))[0]
    print(f"[r2v8] ckpt={args.ckpt} N={args.n} "
          f"σz={args.sigma_z} σa={args.sigma_a} geolib={args.geolib}",
          flush=True)

    core, mean_emb, vae, ad, _ = load_models()
    import dA9_r2v3_zwv1 as r2v3z
    r2v3z.core = core
    r2v3z.mean_emb = mean_emb

    ck = torch.load(args.ckpt, map_location="cpu")
    r2 = A44ToMelSplit()
    r2.load_state_dict(ck["state"])
    r2.eval()

    Tz = 118
    with torch.no_grad():
        mu, _ = vae.encode(torch.zeros(Tz, 1, 6), torch.zeros(Tz, 32))
        z0 = mu.squeeze(1).numpy().astype(np.float32)   # [Tz, 32]

    def cond(a44, z100):
        X = np.concatenate([a44.T, f0_chan(np.full(T, F0), T)[:1, :T]])[None]
        Z = np.array([np.interp(np.arange(T) / 86.133,
                                np.arange(len(z100)) / 100.0, z100[:, c])
                      for c in range(32)], dtype=np.float32).T[None]
        with torch.no_grad():
            y_hat, geo_h, tex_h = r2(torch.from_numpy(X).float(),
                                     torch.from_numpy(Z).float())
        return y_hat.numpy()[0]

    # ---- generate N candidates per ZW vowel ----
    cands = {v: [] for v in ZW_VOWELS}
    for v in ZW_VOWELS:
        a44 = a44_for(v, args.geolib)
        for n in range(args.n):
            rng = np.random.RandomState(args.seed + 1000 * ZW_VOWELS.index(v) + n)
            z = z0 + rng.randn(*z0.shape).astype(np.float32) * args.sigma_z
            a = a44 * (1.0 + rng.randn(*a44.shape).astype(np.float32)
                       * args.sigma_a)
            a = np.clip(a, 0.05, None)
            mel = cond(a, z)
            audio = render_mel_to_audio(mel)
            forms = env_formants(audio)
            if len(forms) < 2:
                forms = forms + [forms[0]] if forms else [0.0, 0.0]
            cands[v].append({
                "n": n, "F1": float(forms[0]), "F2": float(forms[1]),
                "mel_path": None,
            })
            if n < 3:
                sf.write(f"r2v8_{tag}_{args.geolib}_{v}_{n}.wav",
                         audio, 44100)
            if (n + 1) % 8 == 0:
                print(f"  {v} {n+1}/{args.n}", flush=True)

    # ---- exhaustive select best (i,a,u) triple ----
    best = None
    for ii, aa, uu in itertools.product(range(args.n), repeat=3):
        fi = (cands["i"][ii]["F1"], cands["i"][ii]["F2"])
        fa = (cands["a"][aa]["F1"], cands["a"][aa]["F2"])
        fu = (cands["u"][uu]["F1"], cands["u"][uu]["F2"])
        sc, d1, d2 = zw_score(fi, fa, fu)
        if best is None or sc > best[0]:
            best = (sc, d1, d2, ii, aa, uu, fi, fa, fu)

    sc, d1, d2, ii, aa, uu, fi, fa, fu = best
    # baseline: n=0 (unperturbed-ish, first sample)
    f0i = (cands["i"][0]["F1"], cands["i"][0]["F2"])
    f0a = (cands["a"][0]["F1"], cands["a"][0]["F2"])
    f0u = (cands["u"][0]["F1"], cands["u"][0]["F2"])
    sc0, d10, d20 = zw_score(f0i, f0a, f0u)

    out = {
        "gate": "REC-K8 best-of-N + ZW-V1 acoustic selection",
        "decision_record": "docs/reports/DSS_C1_Recipe_Decision_Record.md §3.2",
        "ckpt": args.ckpt,
        "n_per_vowel": args.n,
        "sigma_z": args.sigma_z,
        "sigma_a": args.sigma_a,
        "geolib_inputs": args.geolib,
        "selection_score": "min(F1a-Fi, F1a-Fu, Fi2-Fa2, Fa2-Fu2)",
        "baseline_n0": {
            "formants": {"i": list(f0i), "a": list(f0a), "u": list(f0u)},
            "score": round(sc0, 1),
            "d1": d10, "d2": d20,
            "verdict": "PASS" if d10 and d20 else "FAIL",
        },
        "best_of_n": {
            "indices": {"i": ii, "a": aa, "u": uu},
            "formants": {"i": list(fi), "a": list(fa), "u": list(fu)},
            "score": round(sc, 1),
            "d1": bool(d1), "d2": bool(d2),
            "verdict": "PASS" if d1 and d2 else "FAIL",
        },
        "n_candidates_per_vowel": args.n,
        "search_space": args.n ** 3,
        "candidate_stats": {
            v: {
                "F1_mean": round(float(np.mean([c["F1"] for c in cands[v]])), 1),
                "F1_std": round(float(np.std([c["F1"] for c in cands[v]])), 1),
                "F2_mean": round(float(np.mean([c["F2"] for c in cands[v]])), 1),
                "F2_std": round(float(np.std([c["F2"] for c in cands[v]])), 1),
            } for v in ZW_VOWELS
        },
    }
    fname = f"dA9_r2v8_bestofn_{tag}{'_geolib' if args.geolib else ''}_out.json"
    json.dump(out, open(fname, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("baseline", out["baseline_n0"])
    print("best_of_n", out["best_of_n"])
    print("stats", out["candidate_stats"])
    print("->", fname)


if __name__ == "__main__":
    main()
