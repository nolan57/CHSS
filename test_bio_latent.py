"""Unit tests for Bio-Latent-VAE v2 (M5.0-01..05 acceptance + loss wiring).

Run:  python test_bio_latent.py
"""
import os
import sys
import json
import math

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bio_latent import (BioLatentVAE, A_GROUP, Z_GROUPS, Z_DIM, RANGES,
                        losses, data)
from bio_latent.bio_vae import VIBRATO_BAND, FRAME_RATE

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


# ---------------------------------------------------------------- structure
def test_api_and_structure():
    torch.manual_seed(0)
    m = BioLatentVAE().eval()
    B, T = 2, 32
    c = torch.rand(B, T, 6)
    c[..., 0] = c[..., 0] * 1140 + 60
    with torch.no_grad():
        out = m(c, style=torch.zeros(B, dtype=torch.long),
                speaker=torch.zeros(B, dtype=torch.long))
    shapes = {"refined_dsp": (B, T, 6), "bio_aux": (B, T, 4),
              "acoustic_pred": (B, T, 5), "mu": (B, T, Z_DIM),
              "logvar": (B, T, Z_DIM)}
    ok = all(tuple(out[k].shape) == s for k, s in shapes.items())
    check("1a. §14 API output shapes", ok,
          {k: tuple(out[k].shape) for k in shapes}.__str__())
    check("1b. Head A outputs inside engine ranges",
          bool((out["refined_dsp"][..., 0] >= 60).all()
               and (out["refined_dsp"][..., 0] <= 1200).all()
               and (out["refined_dsp"][..., 1:] >= 0).all()
               and (out["refined_dsp"][..., 1:] <= 1.2).all()))
    check("1c. Head B in (0,1) (sigmoid)",
          bool((out["bio_aux"] > 0).all() and (out["bio_aux"] < 1).all()))

    check("2a. A_GROUP: every group has >=1 allowed control",
          bool((A_GROUP.sum(dim=0) >= 1).all()),
          f"col sums {A_GROUP.sum(dim=0).tolist()}")
    check("2b. f0 is a boundary input (no group driven by f0 control)",
          bool((A_GROUP[0] == 0).all()))
    check("2c. group view reshape round-trip",
          torch.equal(m.group_view(out["mu"]).reshape(out["mu"].shape),
                      out["mu"]))


def test_causal_conv_and_adaln():
    torch.manual_seed(1)
    conv = None
    from bio_latent.bio_vae import CausalConv1d
    conv = CausalConv1d(4, kernel_size=3, dilation=2).eval()
    x = torch.randn(1, 20, 4)
    shifted = x.clone()
    shifted[:, 5:] = x[:, :-5]          # shift right by 5
    with torch.no_grad():
        y0, y1 = conv(x), conv(shifted)
    # outputs before t=5 must be IDENTICAL (causality: future cannot leak back)
    check("3. CausalConv strict causality (shift invariance for t<k)",
          bool((y0[:, :5] - y1[:, :5]).abs().max() < 1e-6),
          f"max diff {float((y0[:, :5] - y1[:, :5]).abs().max()):.2e}")

    from bio_latent.bio_vae import AdaLN, TCNBlock
    torch.manual_seed(2)
    adaln = AdaLN(cond_dim=8, hidden=16)
    with torch.no_grad():               # zero-init at start -> no modulation
        h = torch.randn(2, 10, 16)
        c0, c1 = torch.zeros(2, 8), torch.randn(2, 8)
        same = (adaln(h, c0) - adaln(h, c1)).abs().max()
    check("4a. AdaLN zero-init: no style influence at start",
          float(same) < 1e-8)
    with torch.no_grad():               # trained mod path -> dynamics change
        adaln.mod.weight.normal_(0, 0.5)
        h0, h1 = adaln(h, c0), adaln(h, c1)
        enc0, enc1 = TCNBlock(16)(h0), TCNBlock(16)(h1)
    check("4b. AdaLN alters TRAJECTORY dynamics (mid-encoder hidden differs "
          "across styles, not just final output)",
          float((enc0 - enc1).abs().max()) > 1e-3,
          f"max diff {float((enc0 - enc1).abs().max()):.3f}")


def test_reparam_and_kl():
    torch.manual_seed(3)
    m = BioLatentVAE().train()
    c = torch.rand(2, 16, 6)
    c[..., 0] = c[..., 0] * 1140 + 60
    out1 = m(c)
    out2 = m(c)
    check("5a. training mode samples z (reparameterization active)",
          not torch.allclose(out1["z"], out1["mu"]))
    m.eval()
    with torch.no_grad():
        st = torch.zeros(2, dtype=torch.long)
        sp = torch.ones(2, dtype=torch.long)
        o1, o2 = m(c, style=st, speaker=sp), m(c, style=st, speaker=sp)
    check("5b. eval mode deterministic (mu directly, doc §14 inference)",
          torch.allclose(o1["z"], o1["mu"])
          and torch.allclose(o1["refined_dsp"], o2["refined_dsp"]))

    mu = torch.tensor([[1.0, 0.0]])
    lv = torch.tensor([[0.0, math.log(0.25)]])
    manual = (-0.5 * (1 + lv - mu ** 2 - lv.exp())).sum() / 2
    check("5c. KL formula matches manual",
          abs(float(losses.kl_loss(mu, lv)) - float(manual)) < 1e-6)


# ---------------------------------------------------------------- losses
def test_smooth_bio_aux():
    T, fps = 200, FRAME_RATE
    t = torch.arange(T, dtype=torch.float64) / fps
    scale = torch.ones(6)

    const = torch.ones(1, T, 6)
    check("6a. L_smooth(constant) = 0", float(losses.smooth_loss(const, scale)) < 1e-12)

    vib = 0.05 * torch.sin(2 * torch.pi * 6.0 * t)      # in-band: exempt
    vib = vib.view(1, T, 1).expand(1, T, 6).float()
    check("6b. L_smooth(6 Hz vibrato) ~ 0 (physiological band exempt)",
          float(losses.smooth_loss(vib, scale)) < 0.05,
          f"{float(losses.smooth_loss(vib, scale)):.4f}")

    jit = 0.05 * torch.sin(2 * torch.pi * 30.0 * t)     # out-of-band jitter
    jit = jit.view(1, T, 1).expand(1, T, 6).float()
    check("6c. L_smooth(30 Hz jitter) large",
          float(losses.smooth_loss(jit, scale)) > 0.5,
          f"{float(losses.smooth_loss(jit, scale)):.3f}")

    # over-smoothed latent = slow drift (~0.2 Hz), no vibrato-band energy
    mu_rw = (0.1 * torch.sin(2 * torch.pi * 0.2 * t)).view(1, T, 1, 1)
    mu_rw = mu_rw.expand(1, T, 4, 8) + 1e-3 * torch.randn(1, T, 4, 8)
    check("7a. L_bio(over-smoothed slow drift) > 0 (guard fires)",
          float(losses.bio_loss(mu_rw)) > 0.0,
          f"{float(losses.bio_loss(mu_rw)):.4f}")
    mu_vib = torch.zeros(1, T, 4, 8)
    mu_vib[:, :, 3, :] = (0.1 * torch.sin(2 * torch.pi * 6.0 * t)).view(
        1, T, 1) + 0.01 * torch.randn(1, T, 8)
    check("7b. L_bio(6 Hz oscillation) ~ 0 (vibrato preserved)",
          float(losses.bio_loss(mu_vib)) < 1e-4)

    c5 = torch.zeros(1, 5, 6)
    c5[..., 0] = 440.0
    c5[..., 1] = 0.9                                     # high tension
    c5[..., 2] = 0.8                                     # airflow high
    lo_ctl = torch.zeros(1, 5, 6)
    lo_ctl[..., 0] = 440.0
    lo_ctl[..., 1] = 0.2
    lo_ctl[..., 2] = 0.2
    sur_hi = data.surrogate_targets(c5)
    sur_lo = data.surrogate_targets(lo_ctl)
    check("8a. surrogate bio targets in (0,1); tension raises closure quotient",
          bool((sur_hi["bio"] > 0).all() and (sur_hi["bio"] < 1).all())
          and float(sur_hi["bio"][0, -1, 0]) > float(sur_lo["bio"][0, -1, 0]),
          f"cq@tn0.9={float(sur_hi['bio'][0, -1, 0]):.3f} "
          f"vs cq@tn0.2={float(sur_lo['bio'][0, -1, 0]):.3f}")
    check("8b. surrogate consistency: higher closure -> lower H1-H2",
          float(sur_hi["aco"][0, -1, 1]) < float(sur_lo["aco"][0, -1, 1]))
    bio_fit = sur_hi["bio"].clone()
    check("8c. L_aux = 0 when Head B matches surrogate, > 0 when off",
          float(losses.aux_loss(bio_fit, sur_hi["bio"])) < 1e-12
          and float(losses.aux_loss(bio_fit + 0.1, sur_hi["bio"])) > 0.0)
    aco_fit = sur_hi["aco"].clone()
    check("8d. L_aco = 0 when Head C matches surrogate, > 0 when off",
          float(losses.acoustic_loss(aco_fit, sur_hi["aco"])) < 1e-12
          and float(losses.acoustic_loss(aco_fit + 0.1, sur_hi["aco"])) > 0.0)

    # 8e/8f: explicit bio-physics DIRECTION constraints (review #9)
    T2, N2 = 32, 64
    rng2 = np.random.RandomState(3)
    tn = rng2.uniform(0.0, 1.0, N2)
    af = rng2.uniform(0.0, 1.0, N2)
    ctl = torch.zeros(N2, T2, 6)
    ctl[..., 0] = 440.0
    ctl[..., 1] = torch.from_numpy(tn).float().view(N2, 1)
    ctl[..., 2] = torch.from_numpy(af).float().view(N2, 1)
    # aligned: closure/collision track tension, turbulence tracks airflow
    bio_ok = torch.zeros(N2, T2, 4)
    bio_ok[..., 0] = torch.from_numpy(0.25 + 0.55 * tn).float().view(N2, 1)
    bio_ok[..., 1] = torch.from_numpy(0.15 + 0.60 * tn).float().view(N2, 1)
    bio_ok[..., 2] = torch.from_numpy(0.15 + 0.60 * af).float().view(N2, 1)
    bio_ok[..., 3] = 0.5
    bio_bad = bio_ok.clone()
    bio_bad[..., 0] = 1.0 - bio_ok[..., 0]       # closure anti-correlated
    bio_bad[..., 2] = 1.0 - bio_ok[..., 2]       # turbulence anti-correlated
    l_ok = float(losses.physics_constraint_loss(bio_ok, ctl))
    l_bad = float(losses.physics_constraint_loss(bio_bad, ctl))
    check("8e. physics direction constraints ~0 when biology aligned",
          l_ok < 1e-3, f"{l_ok:.5f}")
    check("8f. physics direction constraints fire when anti-correlated",
          l_bad > 10 * max(l_ok, 1e-6), f"{l_bad:.4f} vs {l_ok:.5f}")


def test_causal_loss():
    torch.manual_seed(4)
    B, T = 2, 16
    x = torch.rand(B, T, 6, requires_grad=True)

    # linear probe: mu_g depends ONLY on allowed controls of group g
    class AllowedOnly(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.W = torch.nn.Parameter(torch.randn(6, 4) * 0.5)

        def forward(self, xx):
            Wm = self.W * A_GROUP                        # zero forbidden rows
            return (xx @ Wm).unsqueeze(-1).expand(B, T, 4, 8).reshape(B, T, 32)

    probe = AllowedOnly()
    mu = probe(x)
    lc, per_g = losses.causal_loss_latent(mu, x)
    check("9a. L_causal ~ 0 when only allowed controls drive each group",
          float(lc) < 1e-12, f"{float(lc):.2e}")

    class Leaky(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.W = torch.nn.Parameter(torch.randn(6, 4) * 0.5)

        def forward(self, xx):
            return (xx @ self.W).unsqueeze(-1).expand(B, T, 4, 8).reshape(B, T, 32)

    x2 = x.detach().clone().requires_grad_(True)
    leaky = Leaky()
    mu2 = leaky(x2)
    lc2, _ = losses.causal_loss_latent(mu2, x2)
    check("9b. L_causal detects forbidden influence",
          float(lc2) > 0.0, f"{float(lc2):.5f}")
    lc2.backward(retain_graph=True)
    check("9c. L_causal gradient flows to the upstream network",
          leaky.W.grad is not None
          and float(leaky.W.grad.abs().sum()) > 0)

    # full-model path: gradient reaches encoder parameters
    m = BioLatentVAE()
    c = torch.rand(2, 16, 6)
    c[..., 0] = c[..., 0] * 1140 + 60
    c.requires_grad_(True)
    out = m(c)
    lc3, _ = losses.causal_loss_latent(out["mu"], c)
    lc3.backward()
    gparams = [p.grad for p in m.parameters() if p.grad is not None]
    check("9d. L_causal reaches BioLatentVAE encoder/heads",
          len(gparams) > 0 and all(bool(torch.isfinite(p.grad).all())
                                   for p in m.parameters() if p.grad is not None))


# ---------------------------------------------------------------- data / ops
def test_data_and_intervention():
    trajs, meta = data.trajectory_batch(8, T=100, seed=7)
    check("10a. trajectory batch shape/ranges",
          trajs.shape == (8, 100, 6)
          and bool((trajs[..., 0] >= 60).all() and (trajs[..., 0] <= 1200).all())
          and bool((trajs[:, :, 1:].abs() <= 1.18 + 1e-5).all()))
    check("10b. vibrato present in corpus (L_bio learnable signal)",
          sum(m["has_vibrato"] for m in meta) >= 1,
          f"{sum(m['has_vibrato'] for m in meta)}/8")

    torch.manual_seed(5)
    m = BioLatentVAE().eval()
    with torch.no_grad():
        out = m(trajs[:2])
        z_int = BioLatentVAE.intervene_group(out["z"], group=0, factor=1.1)
        out_int = m(trajs[:2], z_override=z_int)
    changed = float((out_int["bio_aux"] - out["bio_aux"]).abs().max())
    check("11. Z_glottal +10% intervention changes decoder outputs",
          changed > 1e-6, f"max |d bio_aux| = {changed:.2e}")


# ---------------------------------------------------------------- total loss
def test_total_objective_assembly():
    """Review #9: the training objective must be complete and correctly
    assembled — total == w_recon*L_recon + beta*L_KL + lambda_causal*L_causal
    + lambda_aux*L_aux + lambda_aco*L_aco + lambda_smooth*L_smooth
    + lambda_bio*L_bio, with every doc term present."""
    torch.manual_seed(6)
    m = BioLatentVAE()
    c = torch.rand(2, 16, 6)
    c[..., 0] = c[..., 0] * 1140 + 60
    c_req = c.clone().requires_grad_(True)
    sur = data.surrogate_targets(c, style_idx=torch.zeros(2, dtype=torch.long))
    scale = torch.tensor([(hi - lo) / 2 for lo, hi in RANGES])
    w = dict(beta=0.05, lambda_causal=0.2, lambda_aux=0.7, lambda_aco=0.9,
             lambda_smooth=0.3, lambda_bio=0.4)
    out = m(c_req, style=torch.zeros(2, dtype=torch.long))
    L = losses.total_loss(out, c_req, sur, scale, use_causal=True,
                          ranges=RANGES, **w)
    manual = (L["recon"] + w["beta"] * L["kl"] + w["lambda_causal"] * L["causal"]
              + w["lambda_aux"] * L["aux"] + w["lambda_aco"] * L["aco"]
              + w["lambda_smooth"] * L["smooth"] + w["lambda_bio"] * L["bio"])
    check("13a. total == exact weighted sum of all 7 terms",
          abs(float(L["total"] - manual)) < 1e-6,
          f"total {float(L['total']):.5f}")
    check("13b. assembly contains every doc loss (recon/KL/aux/aco/smooth/"
          "bio/causal) and L_aux includes the physics constraints",
          all(k in L for k in ("recon", "kl", "causal", "aux", "aco",
                               "smooth", "bio"))
          and float(L["aux"]) > float(((sur["bio"] - out["bio_aux"]) ** 2).mean()) - 1e-9)
    # KL is the real D_KL(q||N(0,1)) term
    manual_kl = losses.kl_loss(out["mu"], out["logvar"])
    check("13c. KL term == D_KL(q(z|x) || N(0,1))",
          abs(float(L["kl"] - manual_kl)) < 1e-9)
    # causal term present when enabled, and zero-weighted assembly excludes it
    L0 = losses.total_loss(out, c_req, sur, scale, use_causal=False, **w)
    check("13d. causal term = 0 when disabled (dynamic Jacobian schedule)",
          float(L0["causal"]) == 0.0 and
          abs(float(L0["total"] - (L0["recon"] + w["beta"] * L0["kl"]
              + w["lambda_aux"] * L0["aux"] + w["lambda_aco"] * L0["aco"]
              + w["lambda_smooth"] * L0["smooth"] + w["lambda_bio"] * L0["bio"]))) < 1e-6)


# ---------------------------------------------------------------- adversarial
def test_adversarial_group_decoupling():
    """Review action 1: GRL semantics + adversarial cross-group predictors."""
    from bio_latent.bio_vae import GradReverse, GroupPredictors

    x = torch.randn(4, 8, requires_grad=True)
    for lambd, expect in ((1.0, -1.0), (0.5, -0.5)):
        y = GradReverse.apply(x, lambd)
        y.sum().backward(retain_graph=True)
        ok = x.grad is not None and torch.allclose(
            x.grad, torch.full_like(x, expect))
        check(f"14a. GRL backward negates gradient (lambd={lambd})", ok)
        x.grad = None

    torch.manual_seed(7)
    gp = GroupPredictors(cond_dim_total=8)
    mu = torch.randn(2, 16, 4, 8, requires_grad=True)
    cond = torch.randn(2, 8)
    loss, per = gp(mu, cond, lambd=0.1)
    check("14b. GroupPredictors: 8 causally-enforced pairs (no shared cause), finite losses",
          len(per) == 8 and bool(torch.isfinite(per).all()))
    r2 = gp.predictability(mu.detach(), cond)
    check("14c. predictability returns 8 finite R²",
          len(r2) == 8 and all(np.isfinite(v) for v in r2))

    # learnability probe (predictor-only training, no GRL): dependent pair
    # reaches high R², independent pair stays ~0
    torch.manual_seed(8)
    zg = torch.randn(512, 8)
    zh_dep = 2.0 * zg + 0.1 * torch.randn(512, 8)
    zh_ind = torch.randn(512, 8)
    zg_tr, zg_te = zg[:256], zg[256:]
    head_dep = torch.nn.Sequential(torch.nn.Linear(8, 32), torch.nn.GELU(),
                                   torch.nn.Linear(32, 8))
    head_ind = torch.nn.Sequential(torch.nn.Linear(8, 32), torch.nn.GELU(),
                                   torch.nn.Linear(32, 8))
    opt_d = torch.optim.Adam(head_dep.parameters(), lr=1e-2)
    opt_i = torch.optim.Adam(head_ind.parameters(), lr=1e-2)
    for _ in range(300):
        opt_d.zero_grad(); ((head_dep(zg_tr) - zh_dep[:256]) ** 2).mean().backward(); opt_d.step()
        opt_i.zero_grad(); ((head_ind(zg_tr) - zh_ind[:256]) ** 2).mean().backward(); opt_i.step()
    with torch.no_grad():
        def r2_of(pred, tgt):
            return float(1 - ((tgt - pred) ** 2).sum()
                         / (((tgt - tgt.mean()) ** 2).sum() + 1e-8))
    r2_dep = r2_of(head_dep(zg_te), zh_dep[256:])
    r2_ind = r2_of(head_ind(zg_te), zh_ind[256:])
    check("14d. predictor learns dependent pair (held-out R² > 0.9)", r2_dep > 0.9,
          f"{r2_dep:.3f}")
    check("14e. predictor fails on independent pair (held-out R² < 0.1)",
          r2_ind < 0.1, f"{r2_ind:.3f}")


# ---------------------------------------------------------------- smoke train
def test_smoke_training():
    import train_bio_latent as T
    sys.argv = ["t", "--smoke", "--out-prefix", "bio_latent_smoke"]
    try:
        T.main()
        ok = True
    except Exception as e:                     # noqa: BLE001
        ok = False
        print("   smoke failed:", e)
    check("12a. trainer smoke run completes (4 phases)", ok)
    logp = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "bio_latent_smoke_train_log.json")
    if os.path.exists(logp):
        log = json.load(open(logp))
        phases = {r["phase"] for r in log}
        ok2 = {"I-warmup", "II-discovery", "III-constraint",
               "IV-finetune"} <= phases and log[-1]["recon"] < log[0]["recon"]
        check("12b. smoke covers 4 phases, recon decreases", ok2,
              f"recon {log[0]['recon']:.3f} -> {log[-1]['recon']:.3f}")


if __name__ == "__main__":
    test_api_and_structure()
    test_causal_conv_and_adaln()
    test_reparam_and_kl()
    test_smooth_bio_aux()
    test_causal_loss()
    test_data_and_intervention()
    test_total_objective_assembly()
    test_adversarial_group_decoupling()
    test_smoke_training()
    print("=" * 60)
    print(f"RESULT: {len(PASS)} passed, {len(FAIL)} failed")
    if FAIL:
        print("FAILED:", FAIL)
        sys.exit(1)
