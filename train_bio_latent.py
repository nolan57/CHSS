"""M5.0 — Bio-Latent-VAE v2 pretraining (design doc §11 training schedule).

Four phases (doc §11 "Training Schedule Details"), same curriculum shape as
the M3.2 CGA run ("learn how to sing before how to decouple"):

  Phase I   Warm-up     0-100   L_recon + beta*L_KL (beta=0.1); L_causal OFF
  Phase II  Discovery  100-300  + L_causal (lambda=0.01), beta 0.1->0.01,
                                L_causal every 5 steps
  Phase III Constraint  300-600  ALL losses active (l_aux=l_smooth=l_bio=1.0,
                                lambda_causal=1.0, L_causal every step)
  Phase IV  Fine-tune   600+     all losses, LR x0.1

Engineering mandates carried over from the DSS axiom set:
  - GradNorm-lite per-term gradient balancing (A4) — scheduled weights are
    applied AFTER per-term gradient normalization.
  - Dynamic Jacobian frequency (D-04): L_causal is a constraint-refinement
    term, skipped entirely in warm-up.
  - Detach-mask in L_causal (R-01 guard, inherited from the CGA design).

M5.5.11 corrective release (style-collapse fix, user-approved):
  - style conditioning = GMM pseudo-style SOFT posteriors (K=8, speaker-
    normalized clustering; data_pipeline/style_clusters.npz) fed as mixture
    embeddings — NOT speaker ids (root cause of the C-category collapse:
    the old `spk_id % n_styles` label plus an unconditional random-style
    overwrite made measured-mode style conditioning pure noise).
  - true speaker ids enter via speaker_bank; a GRL speaker adversary on the
    style embedding keeps z_style speaker-free (l_spk, DANN semantics).
  - L_style = KL(posterior || style_probe(head outputs)) forces style-
    distinguishable bio/acoustic states (verify category C).
  - L_sign anchors the z_airflow polarity to the MEASURED turbulence
    (corpus airflow~turb r=-0.59; the synthetic positive hinge is OFF in
    measured mode — the two priors fighting caused the run-to-run sign flip).

Usage:
  python train_bio_latent.py --smoke          # 40-step pipeline check
  python train_bio_latent.py                  # doc schedule, 800 steps
  python train_bio_latent.py --targets measured --steps 2400 \
      --boundaries 200,600,1200               # M5.5.11 corrective retrain
  python train_bio_latent.py --targets measured \
      --corpus data_pipeline/measured_corpus_v42.npz \
      --style-clusters data_pipeline/style_clusters_v42.npz \
      --smoke                                 # V4.2-B2 19-spk AVID EGG targets
"""
import os
import sys
import json
import math
import argparse

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bio_latent import BioLatentVAE, losses, data, RANGES, A_GROUP
from bio_latent.bio_vae import grad_reverse

BASE = os.path.dirname(os.path.abspath(__file__))


class M5PhaseScheduler:
    NAMES = ["I-warmup", "II-discovery", "III-constraint", "IV-finetune"]

    def __init__(self, boundaries=(100, 300, 600),
                 beta=(0.1, "0.1:0.05", 0.05, 0.05),
                 lambda_causal=(0.0, 0.01, 1.0, 1.0),
                 lambda_aux=(0.0, 0.0, 1.0, 1.0),
                 lambda_aco=(0.0, 0.0, 1.0, 1.0),
                 lambda_smooth=(0.0, 0.0, 2.0, 2.0),   # A-category rebalance
                 lambda_bio=(0.0, 0.0, 1.0, 1.0),
                 lambda_adv=(0.0, 0.5, 2.0, 1.0),
                 lambda_style=(0.0, 1.0, 1.0, 0.5),    # M5.5.11 pseudo-style KL
                 lambda_sign=(0.0, 1.0, 1.0, 1.0),     # M5.5.11 z_airflow polarity
                 lambda_spk_adv=(0.0, 0.5, 1.0, 0.5),  # M5.5.11 style-vs-speaker GRL
                 jac_every=(0, 5, 1, 1),
                 lr_scale=(1.0, 1.0, 1.0, 0.1)):
        self.b = tuple(boundaries)
        self.beta, self.lambda_causal = beta, lambda_causal
        self.lambda_aux, self.lambda_aco = lambda_aux, lambda_aco
        self.lambda_smooth, self.lambda_bio = lambda_smooth, lambda_bio
        self.lambda_adv = lambda_adv
        self.lambda_style, self.lambda_sign = lambda_style, lambda_sign
        self.lambda_spk_adv = lambda_spk_adv
        self.jac_every, self.lr_scale = jac_every, lr_scale

    def phase(self, step):
        if step < self.b[0]:
            return 0
        if step < self.b[1]:
            return 1
        if step < self.b[2]:
            return 2
        return 3

    def config(self, step):
        ph = self.phase(step)
        beta = self.beta[ph]
        if isinstance(beta, str) and ":" in beta:
            a, z = (float(v) for v in beta.split(":"))
            lo = self.b[ph - 1] if ph > 0 else 0
            frac = (step - lo) / max(self.b[ph] - lo, 1)
            beta = a + (z - a) * frac
        return {"phase": ph, "name": self.NAMES[ph], "beta": beta,
                "lambda_causal": self.lambda_causal[ph],
                "lambda_aux": self.lambda_aux[ph],
                "lambda_aco": self.lambda_aco[ph],
                "lambda_smooth": self.lambda_smooth[ph],
                "lambda_bio": self.lambda_bio[ph],
                "lambda_adv": self.lambda_adv[ph],
                "lambda_style": self.lambda_style[ph],
                "lambda_sign": self.lambda_sign[ph],
                "lambda_spk_adv": self.lambda_spk_adv[ph],
                "jac_every": self.jac_every[ph],
                "lr_scale": self.lr_scale[ph]}


def gradnorm_step(terms, weights, params):
    """A4: per-term gradient normalized to unit norm, then scaled by the
    scheduled weight and accumulated into p.grad."""
    for p in params:
        p.grad = torch.zeros_like(p)
    for Lt, w in zip(terms, weights):
        if not torch.is_tensor(Lt) or not Lt.requires_grad or w == 0.0:
            continue
        gs = torch.autograd.grad(Lt, params, retain_graph=True,
                                 allow_unused=True)
        nrm = math.sqrt(sum((g ** 2).sum().item() for g in gs if g is not None))
        if not math.isfinite(nrm) or nrm < 1e-12:
            continue
        sc = w / nrm
        for p, g in zip(params, gs):
            if g is not None:
                p.grad += g * sc


def evaluate(model, c_val, scale, style_probs=None, speaker=None,
             bio_val=None):
    """Validation on the synthetic batch (legacy) or the held-out measured
    batch (M5.5.11: real validation basis — held-out speakers 4 & 9, their
    true pseudo-style posteriors and speaker ids)."""
    model.eval()
    st = torch.zeros(c_val.shape[0], dtype=torch.long)
    with torch.no_grad():
        if style_probs is None:
            out = model(c_val, style=st, speaker=st)
        else:
            out = model(c_val, style_probs=style_probs, speaker=speaker)
        r = losses.recon_loss(out["refined_dsp"], c_val, scale)
        kl = losses.kl_loss(out["mu"], out["logvar"])
        ev = {"recon": float(r.detach()), "kl": float(kl.detach())}
        if bio_val is not None:
            ev["closure_mae"] = float((out["bio_aux"][..., 0]
                                       - bio_val[..., 0]).abs().mean())
            ev["turb_mae"] = float((out["bio_aux"][..., 2]
                                    - bio_val[..., 2]).abs().mean())
    model.train()
    return ev


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--steps", type=int, default=800)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--T", type=int, default=100)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--boundaries", type=str, default="100,300,600")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--hidden", type=int, default=64)
    ap.add_argument("--gradnorm", type=int, default=1)
    ap.add_argument("--clip", type=float, default=5.0)
    ap.add_argument("--log-every", type=int, default=100)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--pred-steps", type=int, default=2,
                    help="extra predictor-only updates per step (D-steps)")
    ap.add_argument("--pred-lr", type=float, default=2e-3)
    ap.add_argument("--pred-noise", type=float, default=0.05)
    ap.add_argument("--n-styles", type=int, default=8,
                    help="surrogate-mode style slots (measured mode uses the "
                         "GMM cluster count K from style_clusters.npz)")
    ap.add_argument("--targets", choices=["surrogate", "measured"],
                    default="surrogate",
                    help="measured = AVID EGG-derived corpus (re-verification ①)")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--out-prefix", type=str, default="bio_latent")
    ap.add_argument("--corpus", type=str,
                    default=os.path.join(BASE, "data_pipeline",
                                         "measured_corpus.npz"),
                    help="measured-target corpus (V4.2-B2: measured_corpus_v42.npz)")
    ap.add_argument("--style-clusters", type=str,
                    default=os.path.join(BASE, "data_pipeline",
                                         "style_clusters.npz"),
                    help="GMM soft-posterior style labels for the --corpus")
    args = ap.parse_args()

    if args.smoke:
        args.steps, args.boundaries, args.log_every = 40, "10,20,30", 10

    bnd = tuple(float(x) * args.scale for x in
                (int(v) for v in args.boundaries.split(",")))
    sched = M5PhaseScheduler(boundaries=bnd)
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    POST = bio_val = p_val = s_val = None
    if args.targets == "measured":
        mc = np.load(args.corpus)
        M_CTL, M_BIO, M_ACO = mc["controls"], mc["bio"], mc["aco"]
        M_SPLIT = mc["split"]
        M_SPK = mc["speaker"].astype(np.int64)
        TRAIN_SEQ = np.where(M_SPLIT == "train")[0]
        TEST_SEQ = np.where(M_SPLIT == "test")[0]
        # M5.5.11 pseudo-style soft labels (GMM posteriors, NOT speaker ids)
        scp = args.style_clusters
        if not os.path.exists(scp):
            raise SystemExit(f"[M5] missing {scp} — run "
                             "data_pipeline/extract_style_clusters.py first")
        sc = np.load(scp, allow_pickle=True)
        POST = sc["posterior"].astype(np.float32)
        K = int(sc["k"])
        print(f"[M5] measured corpus: controls {M_CTL.shape} | "
              f"train {len(TRAIN_SEQ)} / test {len(TEST_SEQ)} seqs "
              f"(held-out speakers {sorted(set(M_SPK[TEST_SEQ].tolist()))})",
              flush=True)
        print(f"[M5] pseudo-styles: GMM K={K} | NMI(spk)={float(sc['nmi']):.3f} "
              f"<= chance p95 {float(sc['nmi_chance_p95']):.3f}", flush=True)
        model = BioLatentVAE(hidden_dim=args.hidden, n_styles=K,
                             n_speakers=int(M_SPK.max()) + 1)
        # held-out validation batch (first TEST_SEQ rows; M5.5.11: speakers 4
        # & 9, V4.2-B2 corpus: held-out {9,14,19}) — real basis (M5.5-08 #3)
        vi = TEST_SEQ[:32]
        step_v = max(1, (M_CTL.shape[1] - args.T) // max(len(vi), 1))
        vt0 = np.arange(len(vi)) * step_v
        c_val = torch.from_numpy(np.stack(
            [M_CTL[i, t:t + args.T] for i, t in zip(vi, vt0)]).astype(np.float32))
        bio_val = torch.from_numpy(np.stack(
            [M_BIO[i, t:t + args.T] for i, t in zip(vi, vt0)]).astype(np.float32))
        p_val = torch.from_numpy(POST[vi])
        s_val = torch.from_numpy(M_SPK[vi])
    else:
        model = BioLatentVAE(hidden_dim=args.hidden, n_styles=args.n_styles)
        c_val, _ = data.trajectory_batch(32, T=args.T, seed=123)
    model.group_predictors.input_noise = args.pred_noise
    model.train()
    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    # predictor-only optimizer: cross-group predictors + speaker-adversarial
    # classifier (D-steps keep both AHEAD of the encoder)
    opt_p = torch.optim.Adam([
        {"params": model.group_predictors.parameters()},
        {"params": model.spk_adv.parameters()},
    ], lr=args.pred_lr)
    scale = torch.tensor([(hi - lo) / 2 for lo, hi in RANGES])
    rng = np.random.RandomState(0)
    log = []
    print(f"[M5] steps={args.steps} boundaries={sched.b} hidden={args.hidden} "
          f"gradnorm={args.gradnorm}", flush=True)

    for step in range(args.steps):
        cfg = sched.config(step)
        for g in opt.param_groups:
            g["lr"] = args.lr * cfg["lr_scale"]
        params = [p for p in model.parameters() if p.requires_grad]

        if args.targets == "measured":
            idx = rng.choice(TRAIN_SEQ, size=args.batch,
                             replace=len(TRAIN_SEQ) < args.batch)
            t0 = rng.randint(0, M_CTL.shape[1] - args.T, size=args.batch)
            spk_id = M_SPK[idx]
            style = None
            style_probs_t = torch.from_numpy(POST[idx])      # [B,K] soft
            c = np.stack([M_CTL[i, t0[k]:t0[k] + args.T]
                          for k, i in enumerate(idx)]).astype(np.float32)
            bio_t = torch.from_numpy(
                np.stack([M_BIO[i, t0[k]:t0[k] + args.T]
                          for k, i in enumerate(idx)]).astype(np.float32))
            aco_t = torch.from_numpy(
                np.stack([M_ACO[i, t0[k]:t0[k] + args.T]
                          for k, i in enumerate(idx)]).astype(np.float32))
        else:
            c, _ = data.trajectory_batch(args.batch, T=args.T, rng=rng)
            style = torch.randint(0, model.n_styles, (args.batch,))
            style_probs_t = None
            spk_id = None
        use_causal = cfg["jac_every"] > 0 and (step % cfg["jac_every"] == 0)
        c_t = torch.from_numpy(c) if isinstance(c, np.ndarray) else c
        c_req = c_t.clone().requires_grad_(True)
        c = c_t
        spk_tgt = (torch.from_numpy(spk_id)
                   if spk_id is not None else None)
        out = model(c_req, style=style, style_probs=style_probs_t,
                    speaker=spk_tgt)
        sur = None
        aux_ov = aco_ov = None
        if args.targets == "measured":
            # measured mode: the airflow->turbulence direction hinge is OFF
            # (corpus ground truth r=-0.59 contradicts the synthetic prior);
            # L_sign anchors the latent polarity to the EGG target instead.
            aux_ov = (losses.aux_loss(out["bio_aux"], bio_t)
                      + 0.5 * losses.physics_constraint_loss(
                          out["bio_aux"], c, turb_af_prior=False))
            aco_ov = losses.acoustic_loss(out["acoustic_pred"], aco_t)
            l_style = losses.style_kl_loss(model.predict_style(out),
                                           style_probs_t)
            l_sign = losses.sign_loss(out["mu"], bio_t[..., 2])
        else:
            sur = data.surrogate_targets(c, style_idx=style)
            l_style = torch.zeros(())
            l_sign = torch.zeros(())
        # speaker adversarial (M5.5.11): GRL INSIDE — classifier params get
        # their true gradient, style_bank gets the REVERSED gradient, so the
        # style embedding is trained to be speaker-unpredictable.
        l_spk = (torch.nn.functional.cross_entropy(
            model.spk_adv(grad_reverse(out["style_vec"], 1.0)), spk_tgt)
            if spk_tgt is not None else torch.zeros(()))
        L = losses.total_loss(out, c_req, sur, scale, aux_override=aux_ov,
                              aco_override=aco_ov, beta=cfg["beta"],
                              lambda_causal=cfg["lambda_causal"],
                              lambda_aux=cfg["lambda_aux"],
                              lambda_aco=cfg["lambda_aco"],
                              lambda_smooth=cfg["lambda_smooth"],
                              lambda_bio=cfg["lambda_bio"],
                              use_causal=use_causal, ranges=RANGES)
        l_recon, l_kl, l_causal = L["recon"], L["kl"], L["causal"]
        l_aux, l_aco = L["aux"], L["aco"]
        l_smooth, l_bio, per_g = L["smooth"], L["bio"], L["causal_per_group"]

        terms = [l_recon, l_kl, l_causal, l_aux, l_aco, l_smooth, l_bio,
                 l_style, l_sign]
        weights = [1.0, cfg["beta"], cfg["lambda_causal"], cfg["lambda_aux"],
                   cfg["lambda_aco"], cfg["lambda_smooth"], cfg["lambda_bio"],
                   cfg["lambda_style"], cfg["lambda_sign"]]
        # Adversarial cross-group decoupling (M5.5-05 / review action 1):
        # the GRL inside the predictors reverses the ENCODER-side gradient;
        # predictor params receive their true gradient. Excluded from
        # GradNorm (minimax must not be per-term normalized) — added after
        # base-term balancing.
        if cfg["lambda_adv"] > 0:
            l_adv, adv_pairs = model.group_predictors(
                model.group_view(out["mu"]), out["cond"], lambd=1.0)
            pred_params = set(id(p) for p in
                              model.group_predictors.parameters())
        else:
            l_adv = torch.zeros(())
        if args.gradnorm:
            gradnorm_step(terms, weights, params)
            if cfg["lambda_adv"] > 0:
                gs = torch.autograd.grad(l_adv, params,
                                         retain_graph=True, allow_unused=True)
                # DANN semantics: PREDICTOR params take their true gradient
                # (full learning speed); ENCODER-side (GRL-reversed) gradient
                # is normalized to exactly lambda_adv, comparable to the base
                # terms (each gradnorm-normalized to unit norm).
                enc_n = math.sqrt(sum(
                    (g ** 2).sum().item()
                    for p, g in zip(params, gs)
                    if g is not None and id(p) not in pred_params))
                for p, g in zip(params, gs):
                    if g is None:
                        continue
                    if id(p) in pred_params:
                        p.grad += g
                    elif math.isfinite(enc_n) and enc_n > 1e-12:
                        p.grad += g * (cfg["lambda_adv"] / enc_n)
            if spk_tgt is not None and cfg["lambda_spk_adv"] > 0:
                # same DANN semantics for the style-vs-speaker adversarial
                spk_pred_ids = set(id(p) for p in model.spk_adv.parameters())
                gs2 = torch.autograd.grad(l_spk, params,
                                          retain_graph=True, allow_unused=True)
                enc2 = math.sqrt(sum(
                    (g ** 2).sum().item()
                    for p, g in zip(params, gs2)
                    if g is not None and id(p) not in spk_pred_ids))
                for p, g in zip(params, gs2):
                    if g is None:
                        continue
                    if id(p) in spk_pred_ids:
                        p.grad += g
                    elif math.isfinite(enc2) and enc2 > 1e-12:
                        p.grad += g * (cfg["lambda_spk_adv"] / enc2)
            if any(p.grad is not None and not torch.isfinite(p.grad).all()
                   for p in params):
                opt.zero_grad()
                print(f"[M5] {step:5d} non-finite grad -> skipped", flush=True)
                continue
        else:
            loss = (sum(w * t for w, t in zip(weights, terms))
                    + cfg["lambda_adv"] * l_adv
                    + cfg["lambda_spk_adv"] * l_spk)
            if not torch.isfinite(loss):
                print(f"[M5] {step:5d} non-finite loss -> skipped", flush=True)
                continue
            opt.zero_grad()
            loss.backward()
            gn = torch.nn.utils.clip_grad_norm_(params, args.clip)
            if not math.isfinite(float(gn)):
                opt.zero_grad()
                continue
        opt.step()

        # D-steps: keep the predictors AHEAD of the encoder (standard GAN
        # stabilization) — predictor-only updates on the detached batch.
        if cfg["lambda_adv"] > 0:
            for _ in range(args.pred_steps):
                with torch.no_grad():          # fresh forward; encoder frozen
                    o_d = model(c, style=style, style_probs=style_probs_t,
                                speaker=spk_tgt)
                opt_p.zero_grad()
                l_adv_p, _ = model.group_predictors(
                    model.group_view(o_d["mu"]), o_d["cond"], lambd=0.0)
                l_adv_p.backward()             # grads reach predictors only
                if spk_tgt is not None and cfg["lambda_spk_adv"] > 0:
                    l_spk_p = torch.nn.functional.cross_entropy(
                        model.spk_adv(o_d["style_vec"]), spk_tgt)
                    l_spk_p.backward()
                opt_p.step()

        if step % args.log_every == 0 or step == args.steps - 1:
            if args.targets == "measured":
                ev = evaluate(model, c_val, scale, style_probs=p_val,
                              speaker=s_val, bio_val=bio_val)
                with torch.no_grad():
                    _o = model(c_val, style_probs=p_val, speaker=s_val)
            else:
                ev = evaluate(model, c_val, scale)
                with torch.no_grad():
                    _o = model(c_val, style=torch.zeros(c_val.shape[0],
                                                        dtype=torch.long),
                               speaker=torch.ones(c_val.shape[0],
                                                  dtype=torch.long))
            r2 = model.group_predictors.predictability(
                model.group_view(_o["mu"]), _o["cond"])
            ev["adv_r2_mean"] = float(np.mean(r2))
            ev["adv_r2_max"] = float(np.max(r2))
            print(f"[{cfg['name']:>14} {step:5d}] recon={float(l_recon.detach()):.5f} "
                  f"kl={float(l_kl.detach()):.4f} (b={cfg['beta']:.3f}) "
                  f"causal={float(l_causal.detach()):.6f} aux={float(l_aux.detach()):.4f} "
                  f"aco={float(l_aco.detach()):.4f} smooth={float(l_smooth.detach()):.4f} "
                  f"bio={float(l_bio.detach()):.4f} adv={float(l_adv.detach()):.4f} "
                  f"style={float(l_style.detach()):.4f} sign={float(l_sign.detach()):.4f} "
                  f"spk={float(l_spk.detach()):.4f} | "
                  f"val recon={ev['recon']:.5f} "
                  + (f"cqMAE={ev.get('closure_mae', float('nan')):.4f} "
                     f"turbMAE={ev.get('turb_mae', float('nan')):.4f} "
                     if args.targets == "measured" else "")
                  + f"R2 mean={ev['adv_r2_mean']:.4f} "
                  f"max={ev['adv_r2_max']:.4f}", flush=True)
            log.append({"step": step, "phase": cfg["name"],
                        "recon": float(l_recon.detach()), "kl": float(l_kl.detach()),
                        "beta": cfg["beta"], "causal": float(l_causal.detach()),
                        "aux": float(l_aux.detach()), "aco": float(l_aco.detach()),
                        "smooth": float(l_smooth.detach()), "bio": float(l_bio.detach()),
                        "style": float(l_style.detach()),
                        "sign": float(l_sign.detach()),
                        "spk_adv": float(l_spk.detach()),
                        "causal_per_group": {k: float(v.detach())
                                             for k, v in per_g.items()},
                        "lambda_causal": cfg["lambda_causal"],
                        "lambda_aux": cfg["lambda_aux"],
                        "lambda_aco": cfg["lambda_aco"],
                        "lambda_smooth": cfg["lambda_smooth"],
                        "lambda_bio": cfg["lambda_bio"],
                        "lambda_adv": cfg["lambda_adv"],
                        "lambda_style": cfg["lambda_style"],
                        "lambda_sign": cfg["lambda_sign"],
                        "lambda_spk_adv": cfg["lambda_spk_adv"],
                        "adv_r2_mean": ev["adv_r2_mean"],
                        "adv_r2_max": ev["adv_r2_max"],
                        "val": ev})

    ckpt = os.path.join(BASE, "checkpoints", f"{args.out_prefix}_final.pth")
    torch.save({"model": model.state_dict(), "args": vars(args),
                "A_group": A_GROUP.numpy().tolist(),
                "boundaries": list(sched.b)}, ckpt)
    with open(os.path.join(BASE, f"{args.out_prefix}_train_log.json"), "w",
              encoding="utf-8") as f:
        json.dump(log, f, indent=1, default=float)
    print(f"[M5] saved {ckpt}", flush=True)


if __name__ == "__main__":
    main()
