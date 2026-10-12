"""Bio-Latent-VAE v2 (Project Causality M5) — structured biological latent space.

Implements the FINAL spec: docs/modules/M5_BioLatent/M5_Architecture_Design_Document_v2.0.md, on top of
the M3.2 assets already delivered (dss_adapter_causal.py: CausalGraph / A_bio /
VJP Jacobian machinery).

Pipeline position (design doc §4):
    user input -> M3.2 Causal Controller -> [causal graph A]
        -> Bio-Latent-VAE (this module, Zbio 32D grouped)
        -> Physics Renderer (DSS) -> Neural Residual Renderer (M6)

API (design doc §14):
    inputs : controls [B,T,6] (physical scale), style [B,style_dim] or style
             index, speaker_id [B]
    outputs: refined_dsp [B,T,6] (Head A), bio_aux [B,T,4] (Head B),
             acoustic_pred [B,T,5] (Head C, standardized space),
             mu/logvar [B,T,32]

M5.0 scope notes (documented deviations, all deferred-by-design):
  - Causal Transformer (design doc §6, sequences >10 s) deferred: M5.0 windows
    are T<=200 frames @ 100 fps (<=2 s); TCN+GRU covers the receptive field.
  - L_aux uses physics-based soft constraints (doc §10 allows this when no
    EGG/biological ground truth exists — the M5.0 corpus is synthetic).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from dss_adapter_v2 import scaled_softplus
from dss_adapter_causal import A_BIO
from dss_config import F0_MIN, F0_MAX

CONTROL_KEYS = ['f0', 'tension', 'airflow', 'larynx', 'omega', 'attack']
Z_GROUPS = ['glottal', 'airflow', 'resonance', 'expression']
Z_GROUP_DIM = 8
Z_DIM = Z_GROUP_DIM * 4                      # 32
BIO_AUX_KEYS = ['closure_quotient', 'collision_strength',
                'turbulence_intensity', 'tract_posture']
ACOUSTIC_KEYS = ['spectral_tilt', 'h1h2', 'cpp', 'jitter', 'shimmer']
FRAME_RATE = 100.0                           # fps of control trajectories

# Same per-dim ranges as the engine interface (CGA adapter).
RANGES = [(F0_MIN, F0_MAX), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0),
          (0.0785, 1.1781), (0.0, 1.0)]

# Group-level causal mask A_GROUP[control j, group g] = 1 -> allowed.
# Derived from A_bio (dss_adapter_causal) + v6 engine physics
# (tension->F2 tract stage, larynx->Ra glottal closing, attack->onset/airflow,
# omega->vibrato). f0 is a BOUNDARY input: the biological state CAUSES the f0
# trajectory, so no Z group may be directly driven by the f0 control
# (documented M5.0 design constant; design doc §10 L_causal / §A1).
A_GROUP = torch.tensor([
    # glottal airflow resonance expression
    [0, 0, 0, 0],   # f0       (boundary)
    [1, 0, 1, 0],   # tension
    [0, 1, 0, 0],   # airflow
    [1, 0, 1, 0],   # larynx
    [0, 0, 0, 1],   # omega
    [0, 1, 0, 1],   # attack
], dtype=torch.float32)

VIBRATO_BAND = (3.0, 9.0)   # Hz — physiological vibrato/tremolo band (§10 L_smooth/L_bio)


# --------------------------------------------------------------- building blocks
class CausalConv1d(nn.Module):
    """Strictly causal conv: left-pad only, output[t] sees inputs[<=t]."""

    def __init__(self, channels, kernel_size=3, dilation=1):
        super().__init__()
        self.pad = (kernel_size - 1) * dilation
        self.conv = nn.Conv1d(channels, channels, kernel_size, dilation=dilation)

    def forward(self, x):                      # x: [B, T, C]
        y = x.transpose(1, 2)                  # [B, C, T]
        y = F.pad(y, (self.pad, 0))
        y = self.conv(y)
        return y.transpose(1, 2)


class TCNBlock(nn.Module):
    """Residual causal TCN block: conv-GELU-conv-GELU + skip."""

    def __init__(self, channels, kernel_size=3, dilation=1):
        super().__init__()
        self.c1 = CausalConv1d(channels, kernel_size, dilation)
        self.c2 = CausalConv1d(channels, kernel_size, dilation)

    def forward(self, x):
        y = F.gelu(self.c1(x))
        y = F.gelu(self.c2(y))
        return x + y


class AdaLN(nn.Module):
    """Adaptive LayerNorm (design doc §5): conditioning modulates hidden
    features via learned scale/shift — style alters the TRAJECTORY dynamics,
    not just the final representation. Zero-init modulation = stable start;
    influence grows during training."""

    def __init__(self, cond_dim, hidden):
        super().__init__()
        self.norm = nn.LayerNorm(hidden, elementwise_affine=False)
        self.mod = nn.Linear(cond_dim, 2 * hidden)
        nn.init.zeros_(self.mod.weight)
        nn.init.zeros_(self.mod.bias)

    def forward(self, h, c):                   # h [B,T,H], c [B,C]
        gb = self.mod(c).unsqueeze(1)          # [B,1,2H]
        gamma, beta = gb.chunk(2, dim=-1)
        return self.norm(h) * (1.0 + gamma) + beta


class MLPHead(nn.Module):
    def __init__(self, in_dim, hidden, out_dim):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(in_dim, hidden), nn.GELU(),
                                 nn.Linear(hidden, out_dim))

    def forward(self, x):
        return self.net(x)


# Group masks for the decoder heads: rows = output dims, cols = Z groups
# [glottal, airflow, resonance, expression]. Style cond is never masked.
# Head B (bio aux): closure/collision <- glottal; turbulence <- airflow;
# posture <- resonance.
MASK_HEAD_B = torch.tensor([
    [1, 0, 0, 0],   # closure_quotient
    [1, 0, 0, 0],   # collision_strength
    [0, 1, 0, 0],   # turbulence_intensity
    [0, 0, 1, 0],   # tract_posture
], dtype=torch.float32)
# Head C (acoustic features): tilt <- glottal+resonance; H1-H2 & CPP <-
# glottal+airflow (closure + breathiness); jitter/shimmer <- glottal+expression.
MASK_HEAD_C = torch.tensor([
    [1, 0, 1, 0],   # spectral_tilt
    [1, 1, 0, 0],   # h1h2
    [1, 1, 0, 0],   # cpp
    [1, 0, 0, 1],   # jitter
    [1, 0, 0, 1],   # shimmer
], dtype=torch.float32)


# Head A group mask (OR semantics): output i may read group g iff some
# control j with A_GROUP[j,g]=1 is also an allowed cause of i in A_bio.
# f0:      glottal(tension), resonance(tension)        -> [1,0,1,0]
# tension: glottal, resonance, expression(omega)      -> [1,0,1,1]
# airflow: airflow, expression(attack)                -> [0,1,0,1]
# larynx:  glottal(larynx), resonance(larynx)         -> [1,0,1,0]
# omega:   glottal(tension), resonance, expression    -> [1,0,1,1]
# attack:  airflow(attack), expression(attack)        -> [0,1,0,1]
MASK_HEAD_A = torch.tensor([
    [0, 0, 0, 0],
    [1, 0, 1, 1],
    [0, 1, 0, 1],
    [1, 0, 1, 0],
    [1, 0, 1, 1],
    [0, 1, 0, 1],
], dtype=torch.float32)

# Frozen soft control mask for Head A's direct path (CGA initialization:
# allowed 0.9 / forbidden 0.1 — the structure that took the CGA itself to
# 0.3 cents forbidden ->f0 leakage).
A_SOFT_INIT = A_BIO * 0.8 + (1 - A_BIO) * 0.1


class HeadA(nn.Module):
    """Refined-control head: per-dim MLPs over
    [x_norm * A_soft[:, i] (direct causal path), Z groups allowed for i,
    style cond]. The direct path preserves the CGA's structural isolation;
    Z contributes biological refinement only through causally reachable
    groups; L_causal_refined polices the residual within-group mixing."""

    def __init__(self, control_dim=6, cond_dim=32, hidden=64,
                 group_mask=MASK_HEAD_A, group_dim=Z_GROUP_DIM):
        super().__init__()
        self.register_buffer("a_soft", A_SOFT_INIT.clone())   # [6 ctl, 6 out]
        self.register_buffer("mask", group_mask.clone())      # [6 out, 4]
        # f0 (dim 0) is a BOUNDARY output: direct causal path ONLY — no Z
        # groups, no style cond (design doc §12C: style must not move pitch).
        self.register_buffer("cond_mask", torch.tensor(
            [0.0] + [1.0] * (control_dim - 1)))
        self.heads = nn.ModuleList()
        for i in range(control_dim):
            in_dim = control_dim + int(group_mask[i].sum()) * group_dim + cond_dim
            self.heads.append(nn.Sequential(nn.Linear(in_dim, hidden), nn.GELU(),
                                            nn.Linear(hidden, 1)))

    def forward(self, x_norm, z_grouped, cond):
        B, T, _ = x_norm.shape
        cond_t = cond.unsqueeze(1).expand(B, T, -1)
        outs = []
        for i, head in enumerate(self.heads):
            direct = x_norm * self.a_soft[:, i].view(1, 1, -1)   # [B,T,6]
            sel = z_grouped[..., self.mask[i] == 1, :]
            x = torch.cat([direct, sel.reshape(B, T, -1),
                           cond_t * self.cond_mask[i]], dim=-1)
            outs.append(head(x).squeeze(-1))
        return torch.stack(outs, dim=-1)                          # raw [B,T,6]


class GradReverse(torch.autograd.Function):
    """Gradient reversal layer (DANN): identity forward, negated backward.
    The encoder is trained to make the predictors FAIL while the predictors
    train to succeed — a single backward implements the minimax."""

    @staticmethod
    def forward(ctx, x, lambd):
        ctx.lambd = lambd
        return x.view_as(x)

    @staticmethod
    def backward(ctx, grad_output):
        return -ctx.lambd * grad_output, None


def grad_reverse(x, lambd=1.0):
    return GradReverse.apply(x, lambd)


class GroupPredictors(nn.Module):
    """Adversarial cross-group predictors (M5.5-05 generalized; review
    action 1): for every ordered pair (g→h), a small MLP D_{g→h} regresses
    Z_h from Z_g. Through the GRL the encoder is trained to make each
    regression IMPOSSIBLE — decoupling success = held-out R² → 0.
    This forcibly raises within-encoder group independence beyond the
    structural output masks (which only constrain the decoder side)."""

    def __init__(self, n_groups=4, group_dim=Z_GROUP_DIM, hidden=32,
                 cond_dim_total=0, a_group=None):
        super().__init__()
        self.n_groups, self.group_dim = n_groups, group_dim
        # Mechanism-sparsity scoping: predictors are deployed ONLY on pairs
        # with NO shared cause (A_GROUP rows disjoint). Common-cause pairs
        # (e.g. glottal<->resonance sharing tension) are CAUSALLY allowed to
        # correlate — decorrelating them would fight real physiology.
        if a_group is None:
            a_group = A_GROUP
        causes = [set(np.nonzero(a_group[:, g].numpy())[0])
                  for g in range(n_groups)]
        self.pairs = [(g, h) for g in range(n_groups)
                      for h in range(n_groups)
                      if g != h and not (causes[g] & causes[h])]
        self.common_cause_pairs = [(g, h) for g in range(n_groups)
                                   for h in range(n_groups)
                                   if g != h and (causes[g] & causes[h])]
        # cond-aware: predictors receive the style/speaker conditioning as
        # extra input, so their residual predictability isolates CONTROL-
        # driven cross-group leakage from the (designed) shared style factor.
        self.heads = nn.ModuleList([
            nn.Sequential(nn.Linear(group_dim + cond_dim_total, hidden),
                          nn.GELU(), nn.Linear(hidden, group_dim))
            for _ in self.pairs])
        self.cond_dim = cond_dim_total
        self.input_noise = 0.0   # small training-time noise vs memorization

    @staticmethod
    def _std(x):
        """Batch-standardize (detached stats) — bounds both the predictor
        input and target scales so the minimax cannot run away by inflating
        latent norms (the degenerate solution that caused the KL blow-up)."""
        mu, std = x.mean(), x.std().clamp(min=1e-4)
        return (x - mu) / std

    def forward(self, mu_grouped, cond, lambd=1.0):
        """mu_grouped [B,T,4,gd], cond [B,C] → (mean loss, per-pair losses)."""
        B = mu_grouped.shape[0]
        cond_t = cond.unsqueeze(1).expand(B, mu_grouped.shape[1], -1)
        losses = []
        for (g, h), head in zip(self.pairs, self.heads):
            zin = self._std(mu_grouped[..., g, :])
            if self.training and self.input_noise > 0:
                zin = zin + self.input_noise * torch.randn_like(zin)
            tgt = self._std(mu_grouped[..., h, :]).detach()
            pred = head(torch.cat([grad_reverse(zin, lambd), cond_t], dim=-1))
            losses.append(((pred - tgt) ** 2).mean())
        return torch.stack(losses).mean(), torch.stack(losses)

    @torch.no_grad()
    def predictability(self, mu_grouped, cond):
        """Held-out cross-group predictability: per-pair R² given the style
        cond — residual R² isolates control-driven leakage (0 = decoupled)."""
        B = mu_grouped.shape[0]
        cond_t = cond.unsqueeze(1).expand(B, mu_grouped.shape[1], -1)
        r2 = []
        for (g, h), head in zip(self.pairs, self.heads):
            zin = self._std(mu_grouped[..., g, :])
            tgt = self._std(mu_grouped[..., h, :])
            pred = head(torch.cat([zin, cond_t], dim=-1))
            ss_res = ((tgt - pred) ** 2).sum()
            ss_tot = ((tgt - tgt.mean()) ** 2).sum() + 1e-8
            r2.append(float(1.0 - ss_res / ss_tot))
        return r2


class GroupMaskedHead(nn.Module):
    """Per-output-dim heads with structurally masked Z input (CGA pattern,
    dss_adapter_causal.CausalRouting): output dim d reads ONLY the Z groups
    in mask[d] plus the (unmasked) style cond — group independence is
    structural, not just penalized (§12D Independence, R-06)."""

    def __init__(self, cond_dim, hidden, group_mask, group_dim=Z_GROUP_DIM):
        super().__init__()
        self.register_buffer("mask", group_mask.clone())      # [out, 4]
        self.heads = nn.ModuleList()
        for d in range(group_mask.shape[0]):
            in_dim = int(group_mask[d].sum()) * group_dim + cond_dim
            self.heads.append(nn.Sequential(nn.Linear(in_dim, hidden), nn.GELU(),
                                            nn.Linear(hidden, 1)))

    def forward(self, z_grouped, cond):    # z_grouped [B,T,4,gd], cond [B,C]
        B, T = z_grouped.shape[0], z_grouped.shape[1]
        cond_t = cond.unsqueeze(1).expand(B, T, -1)
        outs = []
        for d, head in enumerate(self.heads):
            sel = z_grouped[..., self.mask[d] == 1, :]            # [B,T,k,gd]
            x = torch.cat([sel.reshape(B, T, -1), cond_t], dim=-1)
            outs.append(head(x).squeeze(-1))
        return torch.stack(outs, dim=-1)


# --------------------------------------------------------------- model
class GroupEncoder(nn.Module):
    """Per-group causal encoder (CGA lesson applied to M5): group g encodes
    ONLY its causally allowed controls (A_GROUP column g, soft-masked) —
    cross-group predictability for no-shared-cause pairs becomes
    structurally bounded; the adversarial predictors enforce it (M3.2:
    penalty enforcing a causally designed architecture)."""

    def __init__(self, hidden=32, cond_dim=32, control_dim=6):
        super().__init__()
        self.in_proj = nn.Linear(control_dim, hidden)
        self.tcn1 = TCNBlock(hidden, dilation=1)
        self.adaln1 = AdaLN(cond_dim, hidden)
        self.gru = nn.GRU(hidden, hidden, batch_first=True)
        self.tcn2 = TCNBlock(hidden, dilation=4)
        self.adaln2 = AdaLN(cond_dim, hidden)
        self.out = nn.Linear(hidden, hidden)

    def forward(self, x_masked, cond):
        h = self.in_proj(x_masked)
        h = self.adaln1(self.tcn1(h), cond)
        h, _ = self.gru(h)
        h = self.adaln2(self.tcn2(h), cond)
        return self.out(h)



class BioLatentVAE(nn.Module):
    """Bio-Latent-VAE v2: AdaLN conditioning -> hybrid causal encoder ->
    grouped 32D latent -> triple-head decoder."""

    def __init__(self, control_dim=6, hidden_dim=64, cond_dim=32,
                 style_dim=16, n_styles=8, n_speakers=4, z_dim=Z_DIM):
        super().__init__()
        assert z_dim == Z_DIM and z_dim % 4 == 0
        self.z_dim = z_dim
        self.n_styles, self.n_speakers = n_styles, n_speakers

        centers = torch.tensor([(lo + hi) / 2 for lo, hi in RANGES])
        scales = torch.tensor([(hi - lo) / 2 for lo, hi in RANGES])
        self.register_buffer("in_center", centers)
        self.register_buffer("in_scale", scales)

        # Conditioning block (§5): style embedding + speaker id -> cond vec
        self.style_bank = nn.Embedding(n_styles, style_dim)
        self.speaker_bank = nn.Embedding(n_speakers, style_dim)
        self.cond_mlp = nn.Sequential(nn.Linear(2 * style_dim, cond_dim), nn.GELU(),
                                      nn.Linear(cond_dim, cond_dim))

        # Temporal encoders (§6, group-causal): one per Z group, input
        # masked to the group's allowed controls (A_GROUP column).
        self.register_buffer("group_in_mask", A_GROUP.t().contiguous())  # [4,6]
        self.encoders = nn.ModuleList(
            [GroupEncoder(hidden=hidden_dim // 2, cond_dim=cond_dim)
             for _ in range(4)])
        self.to_latent = nn.ModuleList(
            [nn.Linear(hidden_dim // 2, 2 * z_dim // 4) for _ in range(4)])

        # Triple-head decoder (§8). Head B / Head C are GROUP-MASKED per
        # output dim (§12D "group independence", structural); Head A carries
        # a direct causally-masked control path (CGA-inherited) plus the
        # causally reachable Z groups; style cond is unmasked (R-02).
        self.head_a = HeadA(control_dim, cond_dim, hidden_dim)
        self.head_b = GroupMaskedHead(cond_dim, hidden_dim, MASK_HEAD_B)
        self.head_c = GroupMaskedHead(cond_dim, hidden_dim, MASK_HEAD_C)
        # Adversarial cross-group predictors (M5.5-05 / review action 1):
        # training instruments, unused at inference.
        self.group_predictors = GroupPredictors(cond_dim_total=cond_dim)
        # M5.5.11 pseudo-style instruments (training-time only):
        #  style_probe — predicts the GMM pseudo-style posterior from pooled
        #    head outputs; cooperative L_style (KL) forces the style pathway
        #    to produce distinguishable bio/acoustic states (verify category C).
        #  spk_adv — speaker classifier on the style embedding THROUGH a GRL;
        #    adversarial: keeps z_style free of speaker information while the
        #    speaker_bank pathway (true speaker ids) carries speaker identity.
        self.style_probe = nn.Sequential(
            nn.Linear(len(BIO_AUX_KEYS) + len(ACOUSTIC_KEYS), 32), nn.GELU(),
            nn.Linear(32, n_styles))
        self.spk_adv = nn.Sequential(
            nn.Linear(style_dim, 32), nn.GELU(), nn.Linear(32, n_speakers))

    # -- conditioning -----------------------------------------------------
    def condition(self, style=None, speaker=None, style_vec=None,
                  style_probs=None):
        """Returns (cond vec [B, cond_dim], style_vec [B, style_dim]).

        style: index tensor [B] or None (random per sample); speaker likewise;
        style_vec overrides the index lookup; style_probs [B, K] = GMM soft
        posterior (M5.5.11) -> style_vec = probs @ style_bank.weight, i.e. a
        soft MIXTURE embedding — continuous AdaLN conditioning matching the
        fuzzy-coexistence nature of vocal styles."""
        dev = self.in_center.device
        if style_probs is not None:
            style_vec = style_probs @ self.style_bank.weight
            B = style_probs.shape[0]
        elif style_vec is not None:
            B = style_vec.shape[0]
        else:
            B = 1 if style is None else style.shape[0]
            if style is None:
                style = torch.randint(0, self.n_styles, (B,), device=dev)
            style_vec = self.style_bank(style)
        if speaker is None:
            speaker = torch.randint(0, self.n_speakers, (B,), device=dev)
        spk = self.speaker_bank(speaker)
        return self.cond_mlp(torch.cat([style_vec, spk], dim=-1)), style_vec

    # -- encoder ----------------------------------------------------------
    def encode(self, controls, cond):
        x = (controls - self.in_center) / self.in_scale        # [B,T,6]
        mus, logvars = [], []
        for g, (enc, proj) in enumerate(zip(self.encoders, self.to_latent)):
            h = enc(x * self.group_in_mask[g], cond)           # causal mask
            mu_g, lv_g = proj(h).chunk(2, dim=-1)
            mus.append(mu_g)
            logvars.append(lv_g)
        return torch.cat(mus, dim=-1), torch.cat(logvars, dim=-1)

    # -- grouped latent helpers -------------------------------------------
    @staticmethod
    def group_view(latent):                     # [B,T,32] -> [B,T,4,8]
        return latent.view(*latent.shape[:-1], 4, Z_GROUP_DIM)

    @staticmethod
    def intervene_group(z, group, factor):
        """Latent intervention test (§12D): scale one Z group by `factor`
        (e.g. Z_glottal +10% -> factor 1.1), other groups untouched."""
        zg = BioLatentVAE.group_view(z).clone()
        zg[..., group, :] = zg[..., group, :] * factor
        return zg.reshape(z.shape)

    # -- pseudo-style probe (M5.5.11, training instrument) ----------------
    def predict_style(self, out):
        """Pseudo-style logits [B, K] from pooled head outputs — the L_style
        input. Reading the HEAD OUTPUTS (not Zbio directly) aligns the loss
        with verify category C (styles must produce distinct bio/acoustic
        states)."""
        pooled = torch.cat([out["bio_aux"].mean(dim=1),
                            out["acoustic_pred"].mean(dim=1)], dim=-1)
        return self.style_probe(pooled)

    # -- forward ----------------------------------------------------------
    def forward(self, controls, style=None, speaker=None, style_vec=None,
                sample=None, z_override=None, style_probs=None):
        """controls [B,T,6] physical scale. Returns dict per design doc §14."""
        B, T, _ = controls.shape
        cond, style_vec = self.condition(style, speaker, style_vec,
                                         style_probs)
        mu, logvar = self.encode(controls, cond)                # [B,T,32]
        if z_override is not None:
            z = z_override
        else:
            if sample is None:
                sample = self.training
            z = mu if not sample else mu + torch.exp(0.5 * logvar) * \
                torch.randn_like(mu)
        # Heads consume (a) Head A: normalized controls via the direct causal
        # mask + Z groups via per-dim masks + cond; (b) Head B/C: grouped Z
        # + cond. No unmasked [z, cond] concat exists by design.
        x_norm = (controls - self.in_center) / self.in_scale
        zg = self.group_view(z)
        refined = self.map_head_a(self.head_a(x_norm, zg, cond))
        bio_aux = torch.sigmoid(self.head_b(zg, cond))
        acoustic = self.head_c(zg, cond)
        return {"refined_dsp": refined, "bio_aux": bio_aux,
                "acoustic_pred": acoustic, "mu": mu, "logvar": logvar,
                "z": z, "cond": cond, "style_vec": style_vec}

    @staticmethod
    def map_head_a(y):
        """Raw head outputs -> engine parameter ranges (same semantics as the
        CGA adapter, so Head A feeds the frozen v6 engine unmodified)."""
        cols = [
            scaled_softplus(y[..., 0], F0_MIN, F0_MAX, 0.32).clamp(F0_MIN, F0_MAX),
            scaled_softplus(y[..., 1], 0.0, 1.0).clamp(0.0, 1.0),
            scaled_softplus(y[..., 2], 0.0, 1.0).clamp(0.0, 1.0),
            scaled_softplus(y[..., 3], 0.0, 1.0).clamp(0.0, 1.0),
            scaled_softplus(y[..., 4], 0.0785, 1.1781).clamp(0.0785, 1.1781),
            scaled_softplus(y[..., 5], 0.0, 1.0).clamp(0.0, 1.0),
        ]
        return torch.stack(cols, dim=-1)
