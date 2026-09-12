"""Physical stability gates for the waveguide renderer (V4.0-A6).

The lattice recurrence is a passive transmission-line system, so with
reflection coefficients |R| <= 1 and bounded gains it cannot diverge -- but a
training run can nonetheless feed in non-physical parameters (NaN, extreme or
sign-flipped areas, absurd damping) that break the numerics. A6 wraps the
renderer with four guards:

    bounded_squash      tanh-squash raw parameters into the physical range
                        (keeps the gradient flowing; |R_j| stays < 1).
    guard_nan           detect and zero NaN/inf outputs (auto-recovery).
    anti_clip_limiter   soft peak limiter (limit * tanh(y/limit)) so extreme
                        inputs never hard-clip or overflow.
    stability_sweep     invasive 60 s sweep: any NaN / clip / divergence is a
                        gate failure.

Acceptance (WBS V4.0-A6, see verify_v40_a6_stability.py):
    G1  tanh squash keeps any input inside [lo, hi].
    G2  NaN guard nulls poisoned outputs and flags the event.
    G3  anti-clip limiter bounds |y| <= ~limit even for adversarial gain.
    G4  60 s invasive parameter sweep -> zero NaN / clipping / divergence.
"""
import torch


def bounded_squash(x, lo, hi):
    """Differentiable tanh-squash of the raw parameter into (lo, hi).

    y = mid + half * tanh((x - mid)/half)  with mid/half from (lo, hi):
    slope at center = 1, saturates symmetrically toward the bounds. Areas stay
    strictly positive, so junction reflection coefficients stay < 1 and the
    passive recurrence remains energy-bounded -- the analytic basis for the
    stability guarantee (A6 G1).
    """
    lo = torch.as_tensor(lo, dtype=x.dtype, device=x.device) if not isinstance(lo, torch.Tensor) else lo
    hi = torch.as_tensor(hi, dtype=x.dtype, device=x.device) if not isinstance(hi, torch.Tensor) else hi
    mid = 0.5 * (lo + hi)
    half = 0.5 * (hi - lo)
    z = (x - mid) / half
    return mid + half * torch.tanh(z)


def guard_nan(y):
    """Zero-out non-finite samples; return (clean_y, nan_count)."""
    bad = ~torch.isfinite(y)
    n_bad = int(bad.sum().item())
    return torch.where(bad, torch.zeros_like(y), y), n_bad


def anti_clip_limiter(y, limit):
    """Soft peak limiter: y -> limit * tanh(y/limit) (max |y| == limit)."""
    limit = float(limit)
    return limit * torch.tanh(y / limit)


AREA_LO, AREA_HI = 1e-6, 25e-4       # m^2  (0.01 cm^2 .. 25 cm^2)
DAMP_LO, DAMP_HI = 0.0, 2.0           # m^-1 (LOSS_ALPHA = 0.5 nominal)


def _tanh_bounded(x, lo, hi):
    return bounded_squash(x.float(), lo, hi)


def stability_sweep(wg, probes, limiter_limit=1e6, guard=True, velum_idx=22,
                    progress=None):
    """Run a battery of invasive renderings; collect stability metrics.

    Args:
        probes: iterable of dicts:
            areas_raw, source, damping_raw or None, nasal_areas or None,
            label.
        limiter_limit: soft limiter ceiling (Pa); None disables.
        guard: apply NaN guard (auto-recovery).
        progress: optional callable(label, probe_index, n_probes) called
            BEFORE each heavy render (for streaming progress).
    Returns:
        dict with per-probe metrics and the sum of rendered acoustic seconds.
    """
    results = []
    total_s = 0.0
    n_probes = len(list(probes)) if not isinstance(probes, list) else len(probes)
    probes = list(probes)
    for i, pr in enumerate(probes):
        if progress is not None:
            progress(pr["label"], i, n_probes)
        areas = pr["areas_raw"]
        source = pr["source"]
        nasal = pr.get("nasal_areas")
        damping = pr.get("damping_raw")
        label = pr["label"]
        # MEASUREMENT path: never build an autograd graph here. With a
        # per-sample lattice loop the graph spans every step, retaining tens of
        # MiB per step for backward, which blew up to ~19 GB on a 10 s probe
        # and froze the machine (allocator cached the whole 865k-step graph).
        # no_grad keeps peak memory at tens of MB regardless of probe length.
        with torch.no_grad():
            # clamp physical parameters into range
            areas_c = _tanh_bounded(areas, AREA_LO, AREA_HI)
            if damping is not None:
                dmat = _tanh_bounded(damping, DAMP_LO, DAMP_HI)
            else:
                dmat = None
            y = wg(areas_c, source, damping=dmat, nasal_areas=nasal,
                   velum_idx=velum_idx)
            if guard:
                y, n_nan = guard_nan(y)
            else:
                n_nan = 0
            if limiter_limit is not None:
                y = anti_clip_limiter(y, limiter_limit)
        y_np = y.detach().numpy().ravel()
        n = y_np.shape[0]
        total_s += n / wg.sample_rate
        n4 = max(n // 4, 1)
        e_head = float((y_np[:n4] ** 2).mean()) if n >= n4 else 0.0
        e_tail = float((y_np[-n4:] ** 2).mean())
        finite = bool(torch.isfinite(y).all().item())
        results.append({
            "label": label,
            "duration_s": n / wg.sample_rate,
            "finite": finite,
            "nan_count": n_nan,
            "max_abs": float(np_maxabs(y_np)),
            "e_head": e_head,
            "e_tail": e_tail,
            "tail_growth": (e_tail / (e_head + 1e-30)),
        })
    return {"probes": results, "total_s": total_s, "n_probes": len(results)}


def np_maxabs(x):
    import numpy as np
    return float(np.max(np.abs(x))) if x.size else 0.0


__all__ = ["bounded_squash", "guard_nan", "anti_clip_limiter",
           "stability_sweep", "AREA_LO", "AREA_HI", "DAMP_LO", "DAMP_HI"]