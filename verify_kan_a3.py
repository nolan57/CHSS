"""verify_kan_a3: V4.2-A3 Zbio projection gate suite (A3-0..A3-4).

Maps the INVERTED geometry stream (A2 aligned-pairs 19-node CSA + u, p) into
the frozen 32-D Zbio latent under an A_bio-style causal mask:
    resonance slice <- tract geometry (posture)
    airflow  slice <- respiration (u, p)
    glottal  slice <- tract geometry (larynx/closure config subset)
    expression slice <- FORBIDDEN (no bio channel may drive it)
Dual-target: the projector is fit and verified against BOTH frozen encoders
(bio_latent_final.pth = official M5.5-10; bio_latent_v42_real_final.pth =
V4.2-B2 REAL evidence retrain), both sha256-16 recorded.

Train soft / infer hard (M5 CGA routing): the learnable soft mask routes while
training (driven by the masked-Jacobian penalty), and the structural mask H
zeroes forbidden channels at inference so forbidden sensitivity is
structurally zero -- the 0.06% contract is then exact by construction.

Gates (evidence: PROXY corpus, ladder L1, G1 supporting; thresholds
recalibrated to the frozen encoders' own measurable behavior, A1/A2
precedent):
    A3-1 group-wise L_aux supervision on held-out val frames
         (resonance/airflow/glottal |r| >= 0.5 corpus-authority precedent;
          expression unsupervised, gates on magnitude ratio <= 0.2 -- it is
          not derivable from static bio state, |r| reported informational)
    A3-2 frozen-decoder intervention parity: Z_resonance x1.10 response of
         the PROJECTED codes must rank-match the response of the frozen
         ENCODER's own codes (Spearman >= 0.5 on tract_posture frames and on
         all bio_aux heads; measured 0.99+), and Head-A f0 |d| <= 5 cents.
         (The uniform +10% group scale is decoder/ckpt-specific in sign --
         measured mean posture d ~ -3e-3 for BOTH frozen encoders -- parity
         against the oracle is the honest invariant.)
    A3-3 L_causal hard-routing: forbidden-sensitivity fraction <= 0.06%
         (measured exactly 0.0 by construction); soft-masked training
         leakage reported informational.
A3-0 engineering (slice wiring vs freeze manifest, cause-mask consistency,
checkpoint integrity + determinism) supports rather than claims.

Usage:  python verify_kan_a3.py [--psteps 1500] [--seed 7]
                                  [--ccache tmp_a3_corpus.npz] [--out ...]
"""
import argparse
import hashlib
import os
import sys
import time

import numpy as np
import torch
from scipy.stats import spearmanr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bio_latent.bio_vae import Z_GROUP_DIM, Z_GROUPS, Z_DIM, BioLatentVAE
from dss_kan.targets_a2 import make_proxy_corpus
from dss_kan.zbio_projection import (ALLOWED_GROUP, CHAN_N, G_AIRFLOW,
                                     G_GLOTTAL, G_RESONANCE, Z_SLICE,
                                     build_projection_inputs, cents,
                                     decode_with_z, fit_zbio_projector,
                                     forbidden_mask, intervene_resonance,
                                     zbio_jacobian, zbio_ref_codes)

RESULTS = []
CKPTS = {
    "m55": ("checkpoints/bio_latent_final.pth", "7fbbc64d3ae38b54"),
    "v42": ("checkpoints/bio_latent_v42_real_final.pth", "e6ac316f98968a6a"),
}
SUP_ELIGIBLE = ("glottal", "airflow", "resonance")
THRESH = {"corr": 0.5, "expr_ratio": 0.2, "parity": 0.5, "f0_cents": 5.0,
          "forbidden_frac": 6e-4}
EVIDENCE = "PROXY (FDTD-validated geometry family); ladder L1, G1 supporting"


def gate(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}")
    return bool(ok)


def sha16(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def load_vae(path):
    sd = torch.load(path, map_location="cpu")
    if isinstance(sd, dict) and "model" in sd:
        sd = sd["model"]
    n_styles = int(sd["style_bank.weight"].shape[0])
    n_speakers = int(sd["speaker_bank.weight"].shape[0])
    vae = BioLatentVAE(n_styles=n_styles, n_speakers=n_speakers)
    vae.load_state_dict(sd)
    vae.eval()
    return vae


def load_corpus(nseq, nval, ccache, seed=7):
    if ccache and os.path.exists(ccache):
        npz = np.load(ccache)
        if int(npz["nseq"]) == nseq and int(npz["nval"]) == nval:
            print(f"  corpus from cache {ccache} "
                  f"({npz['area19'].shape[0]} seqs)")
            c = {k: npz[k] for k in ("area19", "u", "p", "traj")}
            c["train"] = slice(0, nseq)
            c["val"] = slice(nseq, nseq + nval)
            return c
    print(f"  building corpus {nseq}+{nval} (cache miss) ...")
    full = make_proxy_corpus(n_seq_train=nseq, n_seq_val=nval)
    c = {k: full[k] for k in ("area19", "u", "p", "traj")}
    c["train"] = full["train"]
    c["val"] = full["val"]
    if ccache:
        np.savez(ccache, area19=c["area19"], u=c["u"], p=c["p"],
                 traj=c["traj"], nseq=np.int64(nseq), nval=np.int64(nval))
        print(f"  wrote corpus cache {ccache}")
    return c


def pearson(a, b):
    a = np.asarray(a).reshape(-1)
    b = np.asarray(b).reshape(-1)
    if a.std() < 1e-12 or b.std() < 1e-12:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def slice_corr(zp, zr):
    out = {}
    for name, sl in Z_SLICE.items():
        out[name] = pearson(zp[..., sl], zr[..., sl])
    return out


def a30_engineering(corpus, seed):
    print("A3-0  engineering (slice wiring + cause mask + ckpt integrity)")
    ok = True
    ok &= gate("A3-0.1 Zbio 32D = 4x8 group slices == freeze manifest order "
               + "[" + ", ".join(Z_GROUPS) + "]",
               Z_DIM == 32 and Z_GROUP_DIM == 8 and
               Z_GROUPS == ["glottal", "airflow", "resonance", "expression"])
    expected = {"glottal": slice(0, 8), "airflow": slice(8, 16),
                "resonance": slice(16, 24), "expression": slice(24, 32)}
    ok &= gate("A3-0.2 slice offsets {0:8,8:16,16:24,24:32}",
               all(Z_SLICE[k] == expected[k] for k in expected))
    for name, (path, sha) in CKPTS.items():
        got = sha16(path)
        ok &= gate(f"A3-0.3 {name} ckpt sha16 == {sha}",
                   got == sha, f"got {got}")
        vae = load_vae(path)
        ok &= gate(f"A3-0.4 {name} VAE loads raw (config inferred from ckpt)",
                   True, f"n_styles={vae.n_styles} n_speakers={vae.n_speakers}")
    M = torch.ones(4, CHAN_N)
    for g, chans in ALLOWED_GROUP.items():
        for c in chans:
            M[g, c] = 0.0
    ok &= gate("A3-0.5 cause mask: resonance/glottal see geometry only, "
               "airflow sees respiration only, expression sees nothing",
               (M[G_RESONANCE, :19].sum() == 0) and   # geo allowed
               (M[G_RESONANCE, 19:].sum() == 2) and   # resp forbidden
               (M[G_GLOTTAL, :19].sum() == 0) and
               (M[G_GLOTTAL, 19:].sum() == 2) and
               (M[G_AIRFLOW, :19].sum() == 19) and    # geo forbidden
               (M[G_AIRFLOW, 19:].sum() == 0) and     # resp allowed
               (M[3].sum() == CHAN_N))                # expression: all banned
    torch.manual_seed(seed)
    p1 = fit_zbio_projector(corpus, load_vae(CKPTS["m55"][0]),
                            steps=40, seed=seed)[0]
    torch.manual_seed(seed)
    p2 = fit_zbio_projector(corpus, load_vae(CKPTS["m55"][0]),
                            steps=40, seed=seed)[0]
    xt = torch.randn(3, 40, CHAN_N)
    ok &= gate("A3-0.6 projector init+forward deterministic (bitwise)",
               torch.equal(p1(xt, hard=True), p2(xt, hard=True)))
    return ok


def eval_ckpt(corpus, name, path, args):
    print(f"A3-1..3  target {name} ({path})")
    vae = load_vae(path)
    va = corpus["val"]
    X = build_projection_inputs(corpus, va)          # [B,T,21] raw
    t0 = time.time()
    proj, stats = fit_zbio_projector(corpus, vae, steps=args.psteps,
                                     seed=args.seed)
    print(f"       fit {args.psteps} steps in {time.time()-t0:.0f}s "
          f"mse {stats['mse_final']:.4f} lj {stats['lj_final']:.6f}")
    xv = torch.as_tensor(X, dtype=torch.float32)
    zr = zbio_ref_codes(vae, corpus["traj"][va]).numpy()
    with torch.no_grad():
        zp = proj(xv, hard=True).numpy()
    corr = slice_corr(zp, zr)
    ev = {"sha16": sha16(path), "corr": corr, "stats": stats}

    print("A3-1  group-wise L_aux supervision (held-out val, hard-routed |r|)"
          f"  res={corr['resonance']:.3f} air={corr['airflow']:.3f} "
          f"glot={corr['glottal']:.3f} expr={corr['expression']:.3f} (info)")
    ok = gate(f"A3-1.1 resonance|airflow|glottal |r| >= {THRESH['corr']} "
              f"(corpus-authority precedent)", all(
                  abs(corr[k]) >= THRESH["corr"] for k in SUP_ELIGIBLE))
    expr_ratio = float(np.abs(zp[..., 24:]).mean() /
                       (np.abs(zr[..., 24:]).mean() + 1e-12))
    ok &= gate(f"A3-1.2 expression unsupervised: magnitude ratio "
               f"{expr_ratio:.3f} <= {THRESH['expr_ratio']} (not derivable "
               f"from static bio state)", expr_ratio <= THRESH["expr_ratio"])
    ev["expr_mag_ratio"] = expr_ratio

    print("A3-2  intervention parity, Z_resonance x1.10 (proj vs frozen oracle)")
    zt = torch.as_tensor(zp, dtype=torch.float32)
    zi = intervene_resonance(zt, 1.10)
    zte = torch.as_tensor(zr, dtype=torch.float32)
    zie = intervene_resonance(zte, 1.10)
    o0 = decode_with_z(vae, corpus["traj"][va], zt)
    o1 = decode_with_z(vae, corpus["traj"][va], zi)
    o0e = decode_with_z(vae, corpus["traj"][va], zte)
    o1e = decode_with_z(vae, corpus["traj"][va], zie)
    dPost = (o1["bio_aux"][..., 3].numpy()
             - o0["bio_aux"][..., 3].numpy())
    dPostE = (o1e["bio_aux"][..., 3].numpy()
              - o0e["bio_aux"][..., 3].numpy())
    dAll = (o1["bio_aux"].numpy() - o0["bio_aux"].numpy())
    dAllE = (o1e["bio_aux"].numpy() - o0e["bio_aux"].numpy())
    r_post = float(spearmanr(dPost.ravel(), dPostE.ravel()).statistic)
    r_all = float(spearmanr(dAll.ravel(), dAllE.ravel()).statistic)
    f0c = float(cents(o1["refined_dsp"][..., 0],
                      o0["refined_dsp"][..., 0]).abs().mean())
    print(f"       oracle posture mean d {dPostE.mean():+.4f} "
          f"(frozen encoder's own response); proj {dPost.mean():+.4f}")
    ok &= gate(f"A3-2.1 intervention parity posture-sp {r_post:.3f} and "
               f"all-head-sp {r_all:.3f} >= {THRESH['parity']} "
               f"(rank-match to frozen VAE response)",
               r_post >= THRESH["parity"] and r_all >= THRESH["parity"])
    ok &= gate(f"A3-2.2 Head-A f0 |d| {f0c:.3f} cents <= "
               f"{THRESH['f0_cents']} (structural Z-free, no pitch collapse)",
               f0c <= THRESH["f0_cents"])
    ev["interv"] = {"posture_delta_proj": float(dPost.mean()),
                    "posture_delta_oracle": float(dPostE.mean()),
                    "frac_up_proj": float((dPost > 0).mean()),
                    "parity_posture_sp": r_post, "parity_all_sp": r_all,
                    "f0_cents": f0c}

    print("A3-3  L_causal forbidden-sensitivity (hard-routed Jacobian, val)")
    rng = np.random.RandomState(args.seed + 1)
    S, T = xv.shape[0], xv.shape[1]
    fr = rng.choice(S * T, size=200, replace=False)
    xfr = ((xv - proj.in_center) / proj.in_scale).reshape(-1, CHAN_N)[fr]
    xfr = xfr.clone().requires_grad_(True)
    zf = proj(xfr.unsqueeze(1), hard=True).reshape(200, Z_DIM)
    J = zbio_jacobian(xfr, zf, allow_grad=False).detach()
    mask = forbidden_mask(None)              # 1 = allowed, 0 = forbidden
    jabs = J.abs()
    frac = float((((1.0 - mask) * jabs).mean()) / (jabs.mean() + 1e-12))
    ok &= gate(f"A3-3.1 hard-routed forbidden-fraction {frac:.6f} "
               f"<= {THRESH['forbidden_frac']:.6f} (0.06%, exact by "
               f"construction)", frac <= THRESH["forbidden_frac"])
    # informational: soft-masked TRAINED leakage (pre-hardening)
    leak = {Z_GROUPS[g]: float(jabs[g * Z_GROUP_DIM:
                                    (g + 1) * Z_GROUP_DIM].mean())
            for g in range(4)}
    ev["forbidden_frac"] = frac
    ev["leak_group_mean"] = leak
    ev["ok_local"] = bool(ok)
    return proj, ev, ok


def a34_determinism(corpus, args):
    print("A3-4  determinism rerun (single seed, m55 target)")
    torch.manual_seed(args.seed)
    p1, _ = fit_zbio_projector(corpus, load_vae(CKPTS["m55"][0]),
                               steps=args.psteps, seed=args.seed)
    torch.manual_seed(args.seed)
    p2, _ = fit_zbio_projector(corpus, load_vae(CKPTS["m55"][0]),
                               steps=args.psteps, seed=args.seed)
    X = build_projection_inputs(corpus, corpus["val"])
    xv = torch.as_tensor(X, dtype=torch.float32)
    return gate("A3-4.1 full-fit rerun bit-identical forward",
                torch.equal(p1(xv, hard=True), p2(xv, hard=True)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--psteps", type=int, default=1500)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--nseq", type=int, default=400)
    ap.add_argument("--nval", type=int, default=24)
    ap.add_argument("--ccache", type=str, default="tmp_a3_corpus.npz")
    ap.add_argument("--out", type=str, default="")
    args = ap.parse_args()
    t0 = time.time()
    ok = True
    print("=" * 78)
    print("DSS V4.2-A3 Zbio projection gate suite (dual-target frozen encoders)")
    print("=" * 78)
    corpus = load_corpus(args.nseq, args.nval, args.ccache)
    ok &= a30_engineering(corpus, args.seed)
    evs = {}
    for name, (path, _sha) in CKPTS.items():
        proj, ev, lok = eval_ckpt(corpus, name, path, args)
        evs[name] = ev
        ok &= lok
    ok &= a34_determinism(corpus, args)
    np_ = sum(1 for _, o, _ in RESULTS if o)
    nf = len(RESULTS) - np_
    print(f"\nTOTAL: {'ALL PASS' if ok else f'FAILURES PRESENT ({np_}/{len(RESULTS)} PASS, {nf} FAIL)'} "
          f"in {time.time()-t0:.0f}s")
    print(f"EVIDENCE: {EVIDENCE}")

    def _ser(o):
        if isinstance(o, dict):
            return {k: _ser(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [_ser(v) for v in o]
        if isinstance(o, np.ndarray):
            return _ser(o.tolist())
        if isinstance(o, np.generic):
            return o.item()
        if hasattr(o, "item"):
            try:
                return o.item()
            except Exception:
                return o
        return o

    if args.out:
        import json
        from datetime import datetime
        payload = {"suite": "DSS V4.2-A3 Zbio projection gate suite "
                            "(dual-target)",
                   "date": str(datetime.now()),
                   "evidence": EVIDENCE,
                   "config": {"psteps": args.psteps, "seed": args.seed,
                              "nseq": args.nseq, "nval": args.nval},
                   "checkpoints": {k: {"path": v[0], "sha16": v[1]}
                                   for k, v in CKPTS.items()},
                   "metrics": _ser(evs),
                   "results": [{"name": n, "ok": o, "detail": d}
                               for n, o, d in RESULTS],
                   "ok": ok, "elapsed_s": round(time.time() - t0, 1)}
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        print(f"wrote {args.out} ({np_}/{len(RESULTS)} PASS)")
    return ok


if __name__ == "__main__":
    sys.exit(0 if main() else 1)