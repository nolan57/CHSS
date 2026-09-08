"""Synthetic 6D control-trajectory corpus for M5.0 (design doc §11 Phase
M5.0: "Data: existing DSS 6D control trajectories").

Real singing data enters later via the Bio-Encoder grounding loop (M5.5/M6);
M5.0 pretrains on engine-reachable trajectories: base controls drawn from the
OpenSinger-derived distribution (same as v1.0-Control-Core tag stats) with
physiological motion — AR(1) random walks for the smooth dims, optional
vibrato (5–7.5 Hz, 15–40 cents) and glissando on the f0 trajectory, onset
ramps on attack. Frame rate 100 fps (10 ms frames, stream-schema aligned).
"""
import torch

from dss_config import F0_MIN, F0_MAX

FPS = 100.0


def _ar1(base, T, tau, sigma, lo, hi, rng):
    x = torch.empty(T)
    x[0] = base
    for t in range(1, T):
        x[t] = x[t - 1] + (base - x[t - 1]) / tau + sigma * rng.standard_normal()
        x[t] = min(max(float(x[t]), lo), hi)
    return x


def make_trajectory(T=100, rng=None, p_vibrato=0.5, p_glissando=0.3):
    """One [T,6] trajectory (f0, tension, airflow, larynx, omega, attack)."""
    import numpy as np
    rng = rng or np.random.RandomState()
    base_f0 = float(np.clip(rng.standard_normal() * 50.0 + 440.0, F0_MIN, F0_MAX))
    t = torch.arange(T, dtype=torch.float64) / FPS

    # f0: base + optional vibrato + optional glissando (physiological motion)
    f0 = torch.full((T,), base_f0, dtype=torch.float64)
    has_vibrato = rng.rand() < p_vibrato
    if has_vibrato:
        rate = rng.uniform(5.0, 7.5)
        depth_cents = rng.uniform(15.0, 40.0)
        start = int(rng.uniform(0, 0.3) * T)
        env = torch.clamp((torch.arange(T) - start) / max(T - start, 1), 0.0, 1.0)
        f0 = f0 * 2.0 ** ((depth_cents / 1200.0) * env * torch.sin(
            2 * torch.pi * rate * t))
    has_gliss = rng.rand() < p_glissando
    if has_gliss:
        semis = rng.uniform(-4.0, 4.0)
        f0 = f0 * (2.0 ** (semis * t / max(T / FPS, 1e-9)))
    f0 = f0.clamp(F0_MIN, F0_MAX)

    tension = _ar1(rng.rand(), T, tau=30, sigma=0.02, lo=0.0, hi=1.0, rng=rng)
    airflow = _ar1(rng.rand(), T, tau=40, sigma=0.02, lo=0.0, hi=1.0, rng=rng)
    larynx = _ar1(rng.rand(), T, tau=50, sigma=0.015, lo=0.0, hi=1.0, rng=rng)
    omega = _ar1(rng.uniform(0.3, 0.9), T, tau=80, sigma=0.01,
                 lo=0.0785, hi=1.1781, rng=rng)
    # attack: held values with occasional onset ramps
    attack = _ar1(rng.rand(), T, tau=60, sigma=0.02, lo=0.0, hi=1.0, rng=rng)
    if rng.rand() < 0.4:                       # onset ramp on the first frames
        n = int(rng.uniform(3, 10))
        attack[:n] = torch.linspace(0.0, float(attack[n]), n)

    traj = torch.stack([f0, tension, airflow, larynx, omega, attack], dim=-1)
    return traj.float(), {"has_vibrato": has_vibrato, "has_glissando": has_gliss}


# Style-conditioned target offsets (M5.0): styles must produce distinct
# biological/acoustic outcomes (design doc §12C). Fixed, documented table —
# rows = style slot, cols = [cq, collision, turb, posture | tilt, h1h2, cpp,
# jitter, shimmer]. Neutral slot 0.
STYLE_OFFSETS = torch.tensor([
    [ 0.00,  0.00,  0.00,  0.00,  0.00,  0.00,  0.00,  0.00,  0.00],  # neutral
    [-0.12, -0.10,  0.18,  0.00,  0.10,  0.60, -0.20,  0.30,  0.20],  # breathy
    [ 0.15,  0.18, -0.12,  0.00, -0.10, -0.60,  0.30, -0.10, -0.10],  # pressed
    [ 0.00,  0.00, -0.05,  0.10, -0.60,  0.10,  0.10,  0.00,  0.00],  # dark
    [ 0.00,  0.00,  0.00, -0.10,  0.60,  0.20, -0.10,  0.00,  0.00],  # bright
    [ 0.10,  0.10, -0.10,  0.00, -0.20, -0.30,  0.50, -0.20, -0.20],  # operatic
    [-0.15, -0.15,  0.10,  0.00,  0.00,  0.30, -0.30,  0.40,  0.40],  # weak
    [ 0.05,  0.05, -0.05,  0.20,  0.30,  0.00,  0.20, -0.10, -0.10],  # nasal
])


def surrogate_targets(controls, style_idx=None):
    """M5.0-stage biological (Head B) + acoustic (Head C) ground-truth
    surrogate, derived from v6 engine physics and design doc §12 couplings:
      tension -> closure/collision (Ra, fold stiffness), airflow -> A0/noise,
      larynx -> tract posture/tilt, omega -> vibrato-rate regularity.
    Style offsets (§5: style modulates the biological TRAJECTORY, not just
    the waveform) are added when style_idx is given.
    Design doc §10 explicitly allows this when no EGG/biological ground
    truth exists; real extracted features replace it after DATA-03.
    Head B outputs in (0,1); Head C outputs standardized (z-space).
    """
    tn = controls[..., 1]
    af = controls[..., 2]
    lr = controls[..., 3]
    om = controls[..., 4]
    cq = (0.25 + 0.55 * tn - 0.15 * af).clamp(0.02, 0.98)      # closure quotient
    collision = (0.15 + 0.60 * tn - 0.10 * af).clamp(0.02, 0.98)
    turb = (0.15 + 0.60 * af - 0.20 * tn).clamp(0.02, 0.98)    # breathiness
    posture = (0.20 + 0.60 * lr).clamp(0.02, 0.98)
    bio = torch.stack([cq, collision, turb, posture], dim=-1)

    tilt = ((0.40 * lr + 0.20 * tn - 0.30) / 0.25)
    h1h2 = ((0.50 - cq) / 0.25)                 # higher closure -> lower H1-H2
    cpp = ((cq - 0.40) / 0.30 - 1.0 * (turb - 0.5))
    om_std = (om - 0.6) / 0.3
    jitter = ((0.55 - cq) * 2.0 + 1.0 * (turb - 0.5) + 0.15 * om_std)
    shimmer = ((0.55 - cq) * 1.8 + 0.8 * (turb - 0.5) + 0.10 * om_std)
    aco = torch.stack([tilt, h1h2, cpp, jitter, shimmer], dim=-1)

    if style_idx is not None:
        off = STYLE_OFFSETS.to(controls.device)[style_idx]     # [B, 9]
        bio = (bio + off[..., :4].unsqueeze(1)).clamp(0.02, 0.98)
        aco = aco + off[..., 4:].unsqueeze(1)
    return {"bio": bio, "aco": aco}


def trajectory_batch(B, T=100, seed=0, rng=None):
    """[B,T,6] controls + per-sample metadata list."""
    import numpy as np
    rng = rng or np.random.RandomState(seed)
    trajs, meta = [], []
    for _ in range(B):
        tr, m = make_trajectory(T=T, rng=rng)
        trajs.append(tr)
        meta.append(m)
    return torch.stack(trajs), meta
