"""Tract geometry: canonical vowel area functions and a parametric model.

V4.0-A1/A2 supporting module. The area functions below are OUR OWN parametric
construction (control points in cm^2 from glottis x=0 to lips x=1, linearly
interpolated onto n=44 segments), informed by standard articulatory-acoustic
tube-area data (Stevens 1998; Fant 1972). They are NOT copied from any
external codebase.

The A1 acceptance gate ("render matches reference envelope") does not depend
on these values being exactly someone else's area data: the reference solver
(`ref_fd_solver`) consumes the SAME area profile, so the gate validates the
time-domain scattering implementation against an independent frequency-domain
implementation of the same physical model. The only external anchor asserted
is that the produced formant pattern is vowel-plausible (F1/F2 in the
documented ranges), which guards against an obviously wrong area profile.
"""
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

N_SEG = 44
N_NASAL = 28          # nasal branch segments (A4)
N_PIRIFORM = 5        # piriform fossa branch segments (2026-11-02 DR)


def piriform_branch_areas(n=N_PIRIFORM, port_area_cm2=0.30):
    """Lumped piriform-fossa side branch (m^2), port at index 0, closed
    (mucosal-wall) end at index n-1 (Hypopharynx DR 2026-11-02).

    The bilateral fossae are lumped into ONE branch (the waveguide couples
    them at a single 3-way junction). n=5 lattice segments at dx =
    TRACT_LEN/44 gives a ~2.0 cm branch -> quarter-wave antiresonance
    ~4.3 kHz (the 4-5 kHz spectral notch + HF envelope tilt the DR
    targets). LENGTH sets the notch position; the port area mainly sets
    the notch depth — retune length first, port second (DR calibration
    order). Control points are our own parametric construction informed
    by Dang & Honda (1997) fossa dimensions, NOT copied from any
    external codebase. Profile is relative to the port area.
    """
    control = [(0.00, 1.00),          # junction port
               (0.35, 1.35),          # fossa widening
               (0.70, 1.10),
               (1.00, 0.55)]          # closed mucosal end (soft closure)
    x = np.asarray([p[0] for p in control], dtype=np.float64)
    a = np.asarray([p[1] for p in control], dtype=np.float64)
    xs = np.linspace(0.0, 1.0, n)
    prof = np.interp(xs, x, a) * float(port_area_cm2)
    return np.clip(prof, 1e-5, None) * 1e-4   # m^2 (min 0.1 cm^2)


def epilarynx_warp(areas, gain=0.0, seg_lo=1, seg_hi=5, a_epi_cm2=0.25,
                   ramp=1, a_min=5e-6, a_max=2.0e-3):
    """Epilarynx tube narrowing (Hypopharynx DR 2026-11-02 calibration).

    Plateau warp of the FINAL 44-seg profile: segments [seg_lo..seg_hi]
    (plus `ramp`-segment linear approaches) are pulled down toward
    `a_epi_cm2`, forming the semi-closed ~2 cm laryngeal-vestibule tube
    upstream of the wide pharynx — the singer's-formant mechanism
    (Sundberg 1974). A downstream realization warp exactly in the
    dynamic_geometry_engine precedent: the frozen 19-node -> B-spline ->
    GeometryAdapter -> 44-seg chain is untouched, gain=0 is bit-identical,
    frozen a44 identity vectors are never rewritten.

    CALIBRATION (ref_fd_solver on the frozen /a/ a44, 2026-11-02): a
    Gaussian-dip form was FALSIFIED (smooth dip never produced a distinct
    epilarynx resonance); the abrupt plateau form places the envelope's
    relative-amplification hump at ~3.0 kHz with +6.3 dB prominence
    (seg 1..5, 0.25 cm^2, 1-seg ramp — the adopted DR value). The
    literal "F3-F4/F4-F5 spacing < 600 Hz" cluster criterion was
    falsified across a 36-combination sweep (minimum spacing ~850 Hz on
    the frozen /a/) — the gate pins the amplification-hump criterion
    instead (see verify_hypopharynx_geometry.py G4).

    gain: blend toward the tube (0 = identity, 1 = full calibrated tube;
    values >1 clamp to 1).
    """
    a = torch.as_tensor(areas) if not torch.is_tensor(areas) else areas
    if float(gain) == 0.0:
        return a
    g = min(float(gain), 1.0)
    n = a.shape[-1]
    a_np = a.detach().cpu().numpy().astype(np.float64)
    a_epi = float(a_epi_cm2) * 1e-4
    lo = max(int(seg_lo) - int(ramp), 0)
    hi = min(int(seg_hi) + int(ramp), n - 1)
    # per-segment weight along the LAST axis: 1 inside the plateau,
    # tapering linearly to 0 across the ramp segments (denominator
    # ramp+1 so the outermost ramp segment gets 1/(ramp+1), never full
    # weight). Broadcasts over any batch shape (..., N).
    wgt = np.zeros(n, dtype=np.float64)
    wgt[int(seg_lo):int(seg_hi) + 1] = 1.0
    ramp_d = float(int(ramp) + 1)
    for i in range(lo, int(seg_lo)):
        wgt[i] = (i - lo + 1) / ramp_d
    for i in range(int(seg_hi) + 1, hi + 1):
        wgt[i] = (hi - i + 1) / ramp_d
    # flat profile: pull every weighted segment toward the tube area
    flat = np.minimum(a_np, a_epi)
    out = a_np * (1.0 - wgt * g) + flat * (wgt * g)
    out = np.clip(out, float(a_min), float(a_max))
    res = torch.from_numpy(out.astype(a_np.dtype)).to(a.dtype)
    return res.to(a.device) if a.is_cuda else res


def nasal_branch_areas(n=N_NASAL):
    """Canonical nasal tract area profile (m^2), nostrils at index n-1.

    V4.0-A4. 28 segments at the same lattice spacing dx = TRACT_LEN/44 so the
    nasal branch is ~0.11 m long (typical adult nasal cavity / nasopharynx
    ~10-12 cm). Control points from nasopharynx (x=0, widest) to nostrils
    (x=1, nearly closed), informed by standard nasal-area data (Mermelstein
    1967; Story 2002), NOT copied from any external codebase.
    """
    control = [(0.00, 7.20),
               (0.18, 5.00),
               (0.38, 2.90),          # nasal pharynx constriction
               (0.52, 1.80),
               (0.72, 2.20),          # nasal cavity widening
               (0.88, 1.20),
               (1.00, 0.60)]          # nostrils
    return _interp_areas(control, n=n)


def velar_nasal_vowel(vowel, nasal_weight=1.0, n=N_SEG, n_nas=N_NASAL):
    """Nasalized vowel: oral profile + open velum gain on the nasal branch.

    V4.0-A4. `nasal_weight` scales the FIRST nasal-branch segment (the velar
    port area). weight=1.0 -> fully open velum (/ã/); 0 -> velum closed.
    Returns dict with 'oral' (n,) and 'nasal' (n_nas,) in m^2.
    """
    oral = vowel_tract_areas(vowel, n=n)
    nasal = nasal_branch_areas(n=n_nas)
    nasal[0] = float(nasal[0]) * float(nasal_weight)   # velar port area scales
    return {"oral": oral, "nasal": nasal}


def _interp_areas(control, n=N_SEG):
    """Interpolate (x_frac, area_cm2) control points onto n samples.

    Returns (n,) float64 array in m^2, x=0..1 glottis->lips.
    """
    x = np.asarray([p[0] for p in control], dtype=np.float64)
    a = np.asarray([p[1] for p in control], dtype=np.float64)
    xs = np.linspace(0.0, 1.0, n)
    a_cm2 = np.interp(xs, x, a)
    return np.clip(a_cm2, 0.3, 12.0) * 1e-4   # 0.3..12 cm^2, in m^2


def vowel_tract_areas(vowel, n=N_SEG):
    """Canonical 44-segment area profile (m^2) for a target vowel.

    Args:
        vowel: 'a' (open /a/) or 'u' (rounded /u/).
    Returns:
        np.ndarray (n,) float64, area in m^2, index 0 = glottis end.
    """
    v = str(vowel).lower()
    if v == 'a':
        # open central /a/: narrow pharynx + open mouth, gentle tongue-body
        # narrowing, moderately open lips. Yields F1 ~ 680, F2 ~ 1640 Hz.
        control = [(0.00, 0.75),
                   (0.10, 1.35),
                   (0.20, 1.85),
                   (0.38, 4.20),
                   (0.55, 4.60),
                   (0.72, 5.60),
                   (0.82, 7.00),
                   (0.92, 6.60),
                   (1.00, 5.50)]
    elif v == 'u':
        # near-back rounded /u/: double constriction (velar tongue bunch +
        # lip rounding) keeping F1/F2 low. Yields F1 ~ 270, F2 ~ 1160 Hz.
        control = [(0.00, 0.90),
                   (0.12, 5.00),
                   (0.26, 7.50),
                   (0.38, 2.60),
                   (0.50, 1.40),
                   (0.64, 2.60),
                   (0.76, 3.50),
                   (0.86, 1.30),
                   (0.93, 0.60),
                   (1.00, 0.30)]
    else:
        raise ValueError(f"unknown vowel '{vowel}' (expected 'a' or 'u')")
    return _interp_areas(control, n=n)


class ParametricTractModel:
    """Articulator-parameter -> area profile (V4.0-A2 precursor).

    A small, fully smooth and differentiable (numpy/basis) mapping that the
    waveguide can later be conditioned on. For A1 it is exercised once to
    verify the interpolation machinery; the actual B-spline conditioning is
    task A2.
    """

    def __init__(self, n=N_SEG):
        self.n = n
        self.xs = np.linspace(0.0, 1.0, n)

    def area(self, tongue_pos=0.45, tongue_w=0.12, tongue_degree=3.0,
             lip_aperture=0.5, pharynx_w=6.0, glottal_open=1.2):
        """Compose a smooth area profile from articulator parameters.

        tongue_pos: constriction centre fraction 0..1; tongue_degree: depth
            (cm^2, larger = more constricted); lip_aperture: 0..1 lip opening;
            pharynx_w: pharyngeal width cm^2; glottal_open: glottal-side cm^2.
        Returns:
            np.ndarray (n,) m^2.
        """
        x = self.xs
        g = np.exp(-((x - tongue_pos) ** 2) / (2 * tongue_w ** 2))
        a = pharynx_w - tongue_degree * g
        a += (x - 0.62).clip(0.0, 1.0) * 2.0 * lip_aperture
        a[:1] = glottal_open
        a[-1] = 0.4 + 6.0 * lip_aperture
        return np.clip(a, 0.3, 12.0) * 1e-4


def _bspline_basis(t, knots, degree, i):
    """Recursive Cox-de Boor formula for B-spline basis."""
    if degree == 0:
        return torch.where((t >= knots[i]) & (t < knots[i+1]), torch.ones_like(t), torch.zeros_like(t))
    
    term1 = 0.0
    denom1 = knots[i+degree] - knots[i]
    if denom1 > 0:
        term1 = ((t - knots[i]) / denom1) * _bspline_basis(t, knots, degree-1, i)
        
    term2 = 0.0
    denom2 = knots[i+degree+1] - knots[i+1]
    if denom2 > 0:
        term2 = ((knots[i+degree+1] - t) / denom2) * _bspline_basis(t, knots, degree-1, i+1)
        
    return term1 + term2

def bspline_matrix(n_control, n_eval, degree=3):
    """Creates a (n_eval, n_control) matrix for B-spline evaluation."""
    n_knots = n_control + degree + 1
    # clamped knot vector
    knots = torch.cat([
        torch.zeros(degree),
        torch.linspace(0, 1, n_control - degree + 1),
        torch.ones(degree)
    ])
    
    # evaluation points
    t = torch.linspace(0, 1 - 1e-5, n_eval)
    
    basis = torch.zeros(n_eval, n_control)
    for i in range(n_control):
        basis[:, i] = _bspline_basis(t, knots, degree, i)
    return basis

class BSplineTractModel(nn.Module):
    """Cubic B-spline tract parameterization (V4.0-A2).
    
    Outputs C2-continuous area and damping profiles from ~70 DOF control points.
    70 DOF = 30 (oral diameter) + 10 (sublingual diameter) + 30 (damping).
    """
    def __init__(self, n_seg=44, n_oral=30, n_sub=10, n_damp=30):
        super().__init__()
        self.n_seg = n_seg
        self.n_oral = n_oral
        self.n_sub = n_sub
        self.n_damp = n_damp
        self.n_dof = n_oral + n_sub + n_damp
        
        self.register_buffer("basis_oral", bspline_matrix(n_oral, n_seg))
        self.register_buffer("basis_sub", bspline_matrix(n_sub, n_seg))
        self.register_buffer("basis_damp", bspline_matrix(n_damp, n_seg))
        
        # Base canonical diameter (m) for stability
        # Area = 5e-4 m^2 -> D = sqrt(4 * Area / pi) ~= 0.02523 m
        self.base_diameter = np.sqrt(4 * 5e-4 / np.pi)
        self.base_damp = 0.5  # base loss alpha
        
    def forward(self, control_points):
        """
        Args:
            control_points: (B, 70) tensor.
                [0 : 30] -> oral tract diameter offsets
                [30 : 40] -> sublingual diameter offsets
                [40 : 70] -> damping offsets
        Returns:
            areas: (B, n_seg) m^2, C2-continuous
            damping: (B, n_seg) m^-1, C2-continuous
        """
        oral_cp = control_points[:, :self.n_oral]
        sub_cp = control_points[:, self.n_oral:self.n_oral+self.n_sub]
        damp_cp = control_points[:, -self.n_damp:]
        
        # B-spline evaluation (matrix multiplication)
        oral_curve = oral_cp @ self.basis_oral.T  # (B, n_seg)
        sub_curve = sub_cp @ self.basis_sub.T     # (B, n_seg)
        damp_curve = damp_cp @ self.basis_damp.T  # (B, n_seg)
        
        # Oral + Sublingual total diameter
        total_diameter_curve = oral_curve + sub_curve + self.base_diameter
        # Use a sharper softplus (beta=100) so that it doesn't inflate small values
        diameter = F.softplus(total_diameter_curve, beta=100) + 1e-4  # ensure strictly positive
        areas = (np.pi / 4.0) * (diameter ** 2)
        
        # Damping profile
        damping = F.softplus(damp_curve + self.base_damp)
        
        return areas, damping

if __name__ == '__main__':
    for v in ('a', 'u'):
        a = vowel_tract_areas(v)
        print(f"{v}: min={a.min()*1e4:.2f} max={a.max()*1e4:.2f} cm^2, "
              f"len={len(a)}")