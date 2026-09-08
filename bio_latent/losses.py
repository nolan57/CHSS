"""M5 loss functions (design doc §10) — six losses wired for Bio-Latent-VAE v2.

L_total = L_recon + beta*L_KL + l_aux*L_aux + l_smooth*L_smooth
          + l_bio*L_bio + l_causal*L_causal

M5.0 stand-ins (documented):
  - L_aux: physics-based soft constraints (doc §10 fallback when no EGG
    ground truth): high tension -> closure quotient must not collapse;
    turbulence must track airflow (one-directional hinge).
  - L_smooth: acceleration energy OUTSIDE the physiological vibrato band
    (vibrato is a signal, not noise — the notch implements the doc's
    "does not over-penalize controlled oscillations").
  - L_bio: floor on band-limited (vibrato-band) energy of the Z_expression
    trajectories — actively promotes physiological oscillation (anti
    over-smoothing, R-04).
  - L_causal: masked Jacobian of the grouped latent wrt input controls using
    the M3.2 causal structure. Same machinery as dss_adapter_causal
    (VJP + forbidden mask + detach), lifted to sequences: for each group g
    the total influence of control j on group g is
    d( sum_{t,i in g} mu_i ) / d x_j — zero total influence implies every
    per-pair derivative is zero, so the summed VJP is a valid leakage probe.
"""
import torch

from .bio_vae import A_GROUP, VIBRATO_BAND, FRAME_RATE, Z_GROUP_DIM


# ---------------------------------------------------------------- L_recon / KL
def recon_loss(refined_dsp, controls, scale):
    """Range-normalized MSE between Head A output and input controls (§10:
    Head A must reconstruct the control trajectory within physiological
    bounds). Normalized per-dim so all 6 dims weigh equally (A4)."""
    return (((refined_dsp - controls) / scale.view(1, 1, -1)) ** 2).mean()


def kl_loss(mu, logvar):
    """D_KL(q(z|x) || N(0,I)) per element, mean over B,T,32 (§7: mandatory)."""
    return (-0.5 * (1 + logvar - mu ** 2 - torch.exp(logvar))).mean()


# ---------------------------------------------------------------- L_aux / L_aco
def physics_constraint_loss(bio_aux, controls, turb_af_prior=True):
    """Explicit bio-physics DIRECTION constraints (doc §10 L_aux fallback),
    evaluated directly on Head B outputs vs controls — independent of the
    surrogate targets:
      - high tension must not collapse closure/collision (floor hinge);
      - closure & collision must co-move POSITIVELY with tension;
      - turbulence must co-move POSITIVELY with airflow — SYNTHETIC-CORPUS
        PRIOR ONLY. The measured (AVID EGG) corpus has airflow~turbulence
        r = −0.59 (louder = more pressed = less turbulent leakage), so with
        measured supervision this hinge actively FIGHTS the ground truth
        (root cause of the run-to-run airflow-polarity flip); pass
        turb_af_prior=False there and let the supervised MSE own direction.
    Direction-only: magnitudes are owned by the surrogate/EGG supervision."""
    cq, coll, turb = bio_aux[..., 0], bio_aux[..., 1], bio_aux[..., 2]
    tn, af = controls[..., 1], controls[..., 2]
    hi = (tn > 0.7).float()
    l_floor = ((hi * torch.relu(0.15 - cq)).sum() / (hi.sum() + 1.0)) + \
              ((hi * torch.relu(0.15 - coll)).sum() / (hi.sum() + 1.0))

    def neg_corr(a, b):
        a = a - a.mean()
        b = b - b.mean()
        return -(a * b).mean() / (a.std(unbiased=False) *
                                  b.std(unbiased=False) + 1e-6)

    terms = [torch.relu(neg_corr(cq, tn)), torch.relu(neg_corr(coll, tn))]
    if turb_af_prior:
        terms.append(torch.relu(neg_corr(turb, af)))
    l_dir = sum(terms) / len(terms)
    return l_floor + l_dir


def aux_loss(bio_aux, bio_target):
    """L_aux (§10): supervised MSE between Head B and biological ground
    truth (M5.0: documented surrogate maps; EGG-derived closure quotient
    after DATA-03) PLUS the explicit physics direction constraints."""
    return ((bio_aux - bio_target) ** 2).mean()


PHYSICS_WEIGHT = 0.5


def aux_total(bio_aux, bio_target, controls):
    """L_aux = supervised + PHYSICS_WEIGHT * physics_constraint_loss."""
    return ((bio_aux - bio_target) ** 2).mean() + \
        PHYSICS_WEIGHT * physics_constraint_loss(bio_aux, controls)


def acoustic_loss(acoustic_pred, aco_target):
    """Head C grounding loss (§8: 'acoustic regularizer' — Zbio must explain
    acoustic outcomes). MSE in standardized feature space; M5.0 surrogate
    targets, real extracted tilt/H1-H2/CPP/jitter/shimmer after DATA-03."""
    return ((acoustic_pred - aco_target) ** 2).mean()


# ------------------------------------------------- L_style / L_sign (M5.5.11)
def style_kl_loss(style_logits, target_posterior):
    """L_style (pseudo-style soft supervision): KL(posterior || prediction).
    Soft-label distillation direction — the prediction must cover every mode
    of the GMM posterior, matching the fuzzy co-existence of vocal styles;
    feeds the AdaLN mixture embedding so style conditioning stays continuous.
    style_logits [B,K]; target_posterior [B,K] (rows sum to 1)."""
    log_pred = torch.log_softmax(style_logits, dim=-1)
    kl = (target_posterior *
          (torch.log(target_posterior.clamp_min(1e-8)) - log_pred)).sum(-1)
    return kl.mean()


def sign_loss(mu, turbulence_target):
    """L_sign (airflow-latent polarity anchor): relu(−corr(z_airflow, turb)).

    VAE latent signs are arbitrary; without an anchor the orientation flips
    between runs (① +0.999 vs 2400-step −0.998 on the same data). Anchors the
    z_airflow group mean to the MEASURED (EGG) turbulence — ground truth, not
    the airflow-label convention (the corpus itself has airflow~turb r=−0.59).
    mu [B,T,32]; turbulence_target [B,T] measured."""
    z = mu[..., Z_GROUP_DIM:2 * Z_GROUP_DIM].mean(dim=-1)     # airflow group
    a = z - z.mean()
    b = turbulence_target - turbulence_target.mean()
    r = (a * b).mean() / (a.std(unbiased=False) *
                          b.std(unbiased=False) + 1e-6)
    return torch.relu(-r)


# ---------------------------------------------------------------- L_smooth
def _band_split(signal, fps=FRAME_RATE, band=VIBRATO_BAND, eps=1e-8):
    """Hann-windowed band split of a [B,T,C] signal. Returns
    (in_band_fraction [B,C], total_power [B,C]); a zero-energy (constant)
    signal is degenerate-safe: in_band_fraction = 0, flagged by total ~ 0."""
    B, T, C = signal.shape
    window = torch.hann_window(T, device=signal.device,
                               dtype=signal.dtype).view(1, T, 1)
    spec = torch.fft.rfft(signal * window, dim=1)
    freqs = torch.fft.rfftfreq(T, d=1.0 / fps)
    in_band = ((freqs >= band[0]) & (freqs <= band[1])).float().view(1, -1, 1)
    power = spec.real ** 2 + spec.imag ** 2
    total = power.sum(dim=1)                             # [B,C]
    frac = (power * in_band).sum(dim=1) / (total + eps)
    frac = torch.where(total < eps, torch.zeros_like(frac), frac)
    return frac, total


def smooth_loss(refined_dsp, scale, fps=FRAME_RATE,
                band=VIBRATO_BAND, eps=1e-8):
    """Out-of-vibrato-band acceleration energy as a power fraction
    (scale-free, per dim, mean over dims). Constant/slow trajectories -> 0
    (no energy anywhere); vibrato-band oscillation -> exempt; high-frequency
    jitter -> penalized."""
    xn = refined_dsp / scale.view(1, 1, -1)              # [B,T,6]
    acc = xn[:, 2:] - 2 * xn[:, 1:-1] + xn[:, :-2]       # [B,T-2,6]
    frac_in, total = _band_split(acc, fps=fps, band=band, eps=eps)
    out_frac = torch.where(total > eps, 1.0 - frac_in,
                           torch.zeros_like(frac_in))
    return out_frac.mean()


# ---------------------------------------------------------------- L_bio
def bio_loss(mu_grouped, fps=FRAME_RATE, band=VIBRATO_BAND, floor=0.02,
             eps=1e-8):
    """Anti-over-smoothing guard (§10 L_bio, R-04): the Z_expression group
    must retain band-limited periodic energy. Penalizes only the shortfall
    below `floor` fraction of variance, so ordinary (already oscillatory)
    latents are untouched."""
    mu_expr = mu_grouped[..., 3, :]                       # [B,T,8]
    centered = mu_expr - mu_expr.mean(dim=1, keepdim=True)
    frac, _total = _band_split(centered, fps=fps, band=band, eps=eps)
    return torch.relu(floor - frac).mean()


# ---------------------------------------------------------------- total
def total_loss(out, controls, targets, scale, beta=0.1, lambda_causal=0.0,
               lambda_aux=0.0, lambda_aco=0.0, lambda_smooth=0.0,
               lambda_bio=0.0, use_causal=False, ranges=None,
               a_group=A_GROUP, a_bio=None, aux_override=None,
               aco_override=None):
    """Single source of truth for the M5 training objective (doc §10 + §8
    Head C grounding + physics constraints):

      L = L_recon + beta*L_KL + lambda_causal*L_causal + lambda_aux*L_aux
          + lambda_aco*L_aco + lambda_smooth*L_smooth + lambda_bio*L_bio

      L_recon   = ||DSP_out - control||^2        (range-normalized, A4)
      L_KL      = D_KL(q(z|x) || N(0,1))
      L_aux     = supervised Head-B MSE + 0.5 * physics direction constraints
      L_aco     = Head-C acoustic grounding MSE
      L_causal  = A_bio-masked Jacobian penalty on Zbio AND on the refined
                  stream (M3.2 inheritance, §A1)
      L_smooth  = out-of-vibrato-band acceleration fraction
      L_bio     = expression-group vibrato-band floor

    Returns a dict of scalar tensors; `total` is the plain weighted sum (the
    trainer may re-balance term gradients via GradNorm-lite without changing
    this assembly). `controls` must carry requires_grad for the causal terms.
    """
    from .bio_vae import RANGES as _R
    dev = controls.device
    zero = torch.zeros((), device=dev)
    l_recon = recon_loss(out["refined_dsp"], controls, scale)
    l_kl = kl_loss(out["mu"], out["logvar"])
    per_group = {}
    if use_causal:
        l_cl, per_group = causal_loss_latent(out["mu"], controls,
                                             a_group=a_group)
        l_cr = causal_loss_refined(out["refined_dsp"], controls,
                                   a_bio=a_bio, ranges=ranges or _R)
        l_causal = l_cl + l_cr
    else:
        l_causal = zero
    l_aux = (aux_override if aux_override is not None
             else aux_total(out["bio_aux"], targets["bio"], controls))
    l_aco = (acoustic_loss(out["acoustic_pred"], targets["aco"])
             if aco_override is None else aco_override)
    l_smooth = smooth_loss(out["refined_dsp"], scale)
    mu_grouped = out["mu"].view(*out["mu"].shape[:-1], 4, Z_GROUP_DIM)
    l_bio = bio_loss(mu_grouped)
    total = (l_recon + beta * l_kl + lambda_causal * l_causal +
             lambda_aux * l_aux + lambda_aco * l_aco +
             lambda_smooth * l_smooth + lambda_bio * l_bio)
    return {"total": total, "recon": l_recon, "kl": l_kl, "causal": l_causal,
            "aux": l_aux, "aco": l_aco, "smooth": l_smooth, "bio": l_bio,
            "causal_per_group": per_group}


# ---------------------------------------------------------------- L_causal
def causal_loss_refined(refined_dsp, controls, a_bio=None, ranges=None):
    """M3.2 inheritance at the OUTPUT interface (§A1 + M3.2 regression gate
    F): masked input-Jacobian penalty on the Head A refined stream,
    L = mean ||(1-A_bio)⊙(∂refined/∂x)||², diagonal excluded (A6), mask
    detached (R-01). With the hard A_bio this is exactly the M3.2
    forbidden-leakage semantics, applied to every frame of the stream.
    NOTE: differentiates against the ORIGINAL `controls` tensor the model
    consumed — reshaping the leaf first would detach the graph path.
    """
    import sys as _sys
    from pathlib import Path as _Path
    _root = str(_Path(__file__).resolve().parent.parent)
    if _root not in _sys.path:
        _sys.path.insert(0, _root)
    from dss_adapter_causal import A_BIO
    from .bio_vae import RANGES as _R
    A = a_bio if a_bio is not None else A_BIO
    if ranges is None:
        ranges = _R
    scale = torch.tensor([(hi - lo) / 2 for lo, hi in ranges],
                         device=controls.device, dtype=controls.dtype)
    B, T, _ = refined_dsp.shape
    N = B * T
    ref = refined_dsp.reshape(N, -1)                     # [N,6] graph node
    pen = 0.0
    for i in range(ref.shape[-1]):
        go = torch.zeros(N, ref.shape[-1], device=ref.device, dtype=ref.dtype)
        go[:, i] = 1.0
        g = torch.autograd.grad(ref, controls, grad_outputs=go,
                                create_graph=True, retain_graph=True)[0]
        g = g.reshape(N, -1) / scale.view(1, -1)         # [N, in]
        mask_i = (1.0 - A[:, i]).view(1, -1).to(g.dtype).detach()
        pen = pen + (g ** 2 * mask_i).mean()
    return pen / float(ref.shape[-1])


def causal_loss_latent(mu, controls, a_group=A_GROUP, detach_mask=True):
    """L_causal (§10/§A1): forbidden ∂Z_i/∂X_j via the M3.2 causal structure.

    mu: [B,T,32]; controls: [B,T,6] with requires_grad. a_group:
    [6 controls, 4 groups], 1 = allowed. Per group g, one VJP computes the
    TOTAL influence of each control coordinate on group g:
        grad_j[b,t] = d( sum_{t',i in g} mu[b,t',i] ) / d x[b,t,j]
    Forbidden (mask=1) entries enter the mean; the mask is detached by
    default (R-01 guard inherited from the CGA implementation). Diagonal /
    self terms do not arise here (controls vs latents are distinct spaces).
    """
    pen, per_group = 0.0, {}
    for g in range(4):
        grad = torch.autograd.grad(mu[..., g * Z_GROUP_DIM:(g + 1) * Z_GROUP_DIM].sum(),
                                   controls, create_graph=True,
                                   retain_graph=True)[0]        # [B,T,6]
        mask = (1.0 - a_group[:, g]).view(1, 1, -1).to(grad.dtype)
        if detach_mask:
            mask = mask.detach()
        p = (grad ** 2 * mask).mean()
        per_group[g] = p
        pen = pen + p
    return pen / 4.0, per_group
