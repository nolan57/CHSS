"""dss_kan.targets: synthetic L0 reference battery for the KAN operator.

The 19-node coarse vocal-cavity area (CSA) is the paper's acoustic-inversion
target. To exercise the operator we build a *synthetic* matched dataset AND
keep the honest semantics: A1-1 L0 mapping = implementation-correctness of the
spline fit, NOT physical validity.

Battery construction (reference-side, fully auditable):
  1. random articulator draw -> 44-segment area (ParametricTractModel);
  2. independent frequency-domain solver `reference_tract_transfer` -> H(f);
  3. features  : 20 log-band spectral weights of |H(f)|^2 (unit-L2);
  4. target    : 19-node coarse CSA = least-squares projection of the 44-seg
     profile onto the shared 19->44 B-spline column matrix.
"""
import numpy as np
from scipy.linalg import lstsq

from tract.ref_fd_solver import reference_tract_transfer
from tract.tract_geometry import ParametricTractModel, bspline_matrix

N_CAP = 20          # log-band descriptor dim
N_F = 96            # solver frequency points
F_GRID = np.geomspace(80.0, 8000.0, N_F)
BAND = np.geomspace(80.0, 8000.0, N_CAP + 1)


def random_area(rng):
    return ParametricTractModel().area(
        tongue_pos=rng.uniform(0.25, 0.75),
        tongue_w=rng.uniform(0.04, 0.28),
        tongue_degree=rng.uniform(1.0, 6.0),
        lip_aperture=rng.uniform(0.1, 0.9),
        pharynx_w=rng.uniform(3.0, 9.0),
        glottal_open=rng.uniform(0.8, 2.0),
    )


def band_weights(h_abs, f_grid=F_GRID, bands=BAND):
    """20 log-band weights of |H| on a geometric band partition (unit L2)."""
    p = np.abs(h_abs) ** 2
    p[np.isnan(p)] = 0.0
    w = []
    for lo, hi in zip(bands[:-1], bands[1:]):
        sel = (f_grid >= lo) & (f_grid < hi)
        if sel.sum():
            w.append(np.mean(p[sel]))
        else:
            w.append(0.0)
    w = np.asarray(w, dtype=np.float64)
    n = np.linalg.norm(w)
    return (w / n) if n > 0 else w


def coarse_projection(area_44, n_csa=19):
    """19-node coarse CSA as the least-squares 19->44 spline project of a 44
    profile (glottis->lips)."""
    B = bspline_matrix(n_control=n_csa, n_eval=44, degree=3)
    c, *_ = lstsq(B, area_44)
    return np.asarray(c, dtype=np.float64)


def make_battery(n_train=1200, n_val=300, seed=7):
    """Return dict with train/val NPZ arrays + f grid."""
    rng = np.random.RandomState(seed)
    n = n_train + n_val
    feats96 = np.zeros((n, N_F), dtype=np.float64)
    feats96_raw = np.zeros((n, N_F), dtype=np.float64)
    feats = np.zeros((n, N_CAP), dtype=np.float64)
    area19 = np.zeros((n, 19), dtype=np.float64)
    area44 = np.zeros((n, 44), dtype=np.float64)
    for i in range(n):
        a44 = random_area(rng)
        H = reference_tract_transfer(a44, F_GRID)
        feats[i] = band_weights(H)
        lmag = np.log10(np.maximum(np.abs(H), 1e-9))
        feats96_raw[i] = lmag                        # raw log-mag (dB-ish scale)
        lmag = lmag - lmag.mean()
        lmag = lmag / (np.linalg.norm(lmag) + 1e-12)
        feats96[i] = lmag
        area19[i] = coarse_projection(a44)
        area44[i] = a44
    return {
        "feats": feats,
        "feats96": feats96,
        "feats96_raw": feats96_raw,
        "area19": area19,
        "area44": area44,
        "f_grid": F_GRID,
        "train": slice(0, n_train),
        "val": slice(n_train, n),
        "seed": seed,
    }


def spectral_decoder_pairs(battery):
    """(log10 area19 -> 96 log-mag spectrum) solver-labelled surrogate pairs.

    Used ONLY as a differentiable spectral-consistency loss for L0 training;
    every VALIDATION metric still uses the independent ``reference_tract_\
    transfer`` directly."""
    a = np.clip(battery["area19"], 1e-6, None)
    X = np.log10(a)                       # (n, 19)
    Y = battery["feats96"]                # (n, 96) centered unit-L2 log-mag
    return X, Y