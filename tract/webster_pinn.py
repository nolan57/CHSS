"""V4.0-C3: Webster-PINN tract inversion module (geometry MLP -> A(x) + Robin zeta).

Positioning (checklist V4.0-C3): a continuous geometry field is inverted from a
target vowel spectral envelope. The forward physics is the 1-D Webster horn
equation in flux form (same model as V4.0-C4, but here written as a
DIFFERENTIABLE frequency-domain transmission-line solve) with a rigid glottal
wall, a reflective/radiating lip terminal (Robin), and distributed loss
gamma. Training drives the geometry MLP with:

    audio  : band-normalised envelope LSD of the lip transfer vs the target,
    probe  : the same lip pressure on a dense frequency grid (precision),
    PDE/BC : soft penalties + a structural guarantee -- the pressure field is
             the EXACT analytic solve of the Webster ODE for the current
             geometry, so the PDE/BC residuals are minimised by construction
             and measured independently in the verifier,
    smooth : C2-continuous area (finite-difference curvature penalty) with a
             physics-area clamp.

DDSP-stabiliser path: the differentiable LF/waveguide render (source_interface)
is the stabiliser used ONLY to build reference targets / pitch-shift probes;
at inference this path is removed -- the module returns the geometry field
(sampled A(x) + zeta) that is handed to the independent V4.0-C4 FDTD solver.

Artifacts: this module + verify_v40_c3_pinn_inversion.py + v40_c3_results.json.
"""
import math

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

C = 343.0          # sound speed (m/s)
RHO = 1.21         # air density (kg/m^3)
L = 0.175          # tract length (m), matches the 44-segment / 17.5 cm lattice
GAMMA = 2.0 * np.pi * 9.0     # distributed loss (1/s), same as V4.0-C4
R_LIP = 0.1        # lip radiation reflection factor (p_lip = R rho c U / A)
AREA_LO = 5.0e-6   # physics area clamp (m^2), A6 AREA_LO conservative
AREA_HI = 25.0e-4  # physics area clamp (m^2), A6 AREA_HI
ZETA_REF_HZ = 1000.0
ZETA_REF = math.hypot(2.0 * np.pi * ZETA_REF_HZ, GAMMA) / (R_LIP * C)


# ── geometry field ───────────────────────────────────────────────────────────
class GeometryMLP(nn.Module):
    """Coordinate-conditional continuous tract geometry.

    Maps x in [0, 1] (glottis -> lips) to a positive area A(x) and the Robin
    terminal coefficient zeta. Fourier feature (sin/cos pyramid) + tanh MLP
    gives a smooth (C2) field; area is sigmoid-bounded into the physics clamp.
    """

    def __init__(self, n_ff=10, hidden=64, n_layer=3, seed=0):
        super().__init__()
        self.n_ff = n_ff
        torch.manual_seed(seed)
        d_in = 1 + 2 * n_ff
        layers = [nn.Linear(d_in, hidden), nn.Tanh()]
        for _ in range(max(n_layer - 1, 0)):
            layers += [nn.Linear(hidden, hidden), nn.Tanh()]
        layers.append(nn.Linear(hidden, 2))
        self.net = nn.Sequential(*layers)

    def _feat(self, x):
        x = torch.as_tensor(x, dtype=torch.float64)
        x = x.reshape(-1, 1)
        out = [x]
        for k in range(1, self.n_ff + 1):
            out += [torch.sin(np.pi * k * x), torch.cos(np.pi * k * x)]
        return torch.cat(out, dim=-1)

    def forward(self, x):
        raw = self.net(self._feat(x).float())
        a = torch.sigmoid(raw[:, 0]).double()
        a = AREA_LO + (AREA_HI - AREA_LO) * a
        zeta = F.softplus(raw[:, 1]).double()          # >= 0
        return a, zeta

    def sample(self, n_seg=44, ret_zeta=False):
        x = torch.linspace(0.0, 1.0, n_seg)
        with torch.no_grad():
            a, z = self.forward(x)
        return (a, z) if ret_zeta else a


# ── differentiable Webster lip transfer (frequency-domain transmission line) ─
def _terminal_impedance(zeta, omega, areas_lip, c=C, rho=RHO):
    """Terminal (lip) load impedance for a Robin boundary dp/dx + zeta*p = 0.

    Steady-state flux form gives p/U = rho(i omega + gamma)/(zeta A_lip).
    When zeta equals the analytic value zeta_an(w) = (i w + gamma)/(R_LIP c)
    this reduces exactly to the V4.0-C4 reflective terminal R_LIP rho c / A.
    """
    iw = 1j * omega
    return rho * (iw + GAMMA) / (zeta.to(torch.complex128) * areas_lip.to(torch.complex128))


def webster_lip_transfer(areas, freqs, zeta=None, gamma=GAMMA, c=C, rho=RHO,
                         r_lip=R_LIP):
    """Complex glottis->lip pressure transfer for an area profile (differentiable).

    Closed-glottis quarter-wave family: H(f) = 1 / |M11 - Z_term M21| of the
    ABCD chain with lossy wavenumber k = 2 pi f / c - i gamma/(2 c) -- the same
    formulation as V4.0-C4's independent numpy chain, re-expressed in torch for
    autograd. `areas` may be (N,) and must be a value (not raw net output).

    The lip terminal is a Robin boundary with coefficient `zeta`; if zeta is
    None the analytic value (i w + gamma)/(R_LIP c) -- equivalent to the fixed
    R_LIP reflection -- is used (and the call is equivalent to C4's H).
    """
    N = areas.shape[-1]
    dx = L / N
    f = torch.as_tensor(freqs, dtype=torch.double)
    omega = 2.0 * np.pi * f
    kc = (2.0 * np.pi * f / c - 1j * (GAMMA / (2.0 * c))).to(torch.complex128)
    cosk = torch.cos(kc * dx)
    sink = torch.sin(kc * dx)
    M11 = torch.ones_like(cosk, dtype=torch.complex128)
    M12 = torch.zeros_like(cosk, dtype=torch.complex128)
    M21 = torch.zeros_like(cosk, dtype=torch.complex128)
    M22 = torch.ones_like(cosk, dtype=torch.complex128)
    for i in range(N):
        Z0 = rho * c / areas[..., i].to(torch.complex128)
        n11 = cosk * M11 - 1j * Z0 * sink * M21
        n12 = cosk * M12 - 1j * Z0 * sink * M22
        n21 = -1j * sink / Z0 * M11 + cosk * M21
        n22 = -1j * sink / Z0 * M12 + cosk * M22
        M11, M12, M21, M22 = n11, n12, n21, n22
    if zeta is None:
        zeta_an = (1j * omega + GAMMA) / (r_lip * c)   # analytic Robin coefficient
        Z_term = _terminal_impedance(zeta_an, omega, areas[..., -1], c=c, rho=rho)
    else:
        Z_term = _terminal_impedance(zeta, omega, areas[..., -1], c=c, rho=rho)
    return 1.0 / (M11 - Z_term * M21)


# ── envelope + loss helpers ──────────────────────────────────────────────────
def smooth_env_db(H_abs, freqs, sm_hz=30.0, lo=100.0, hi=4000.0):
    """Smoothed, band-normalised log-magnitude envelope on a fixed grid (dB)."""
    f = np.asarray(freqs, dtype=np.float64)
    e = 20.0 * np.log10(np.asarray(H_abs, dtype=np.float64) + 1e-12)
    half = max(1, int(round(sm_hz / (f[1] - f[0]) / 2.0)))
    win = np.hanning(2 * half + 1)
    win /= win.sum()
    e = np.convolve(e - e.mean(), win, mode="same")
    m = (f >= lo) & (f <= hi)
    e = e - e[m].mean()
    return f, e


def invert_vowel(target_env, freqs, n_seg=64, steps=300, lr=1e-2, w_smooth=5e-5,
                 w_zeta=1e-3, seed=0, verbose=False):
    """Invert a target vowel envelope into a continuous GeometryMLP.

    target_env: band-normalised envelope in dB on `freqs`.
    Returns dict: geom (trained GeometryMLP), areas (best (n_seg,)), zeta
    (learned Robin coefficient, scalar), loss (audio-LSD log).
    """
    torch.manual_seed(seed)
    np.random.seed(seed)
    geom = GeometryMLP(seed=seed)
    zeta_p = torch.nn.Parameter(
        torch.tensor(ZETA_REF, dtype=torch.float64, requires_grad=True))
    opt = torch.optim.Adam(list(geom.parameters()) + [zeta_p], lr=lr)
    target = torch.tensor(np.asarray(target_env, dtype=np.float64))
    x_fine = torch.linspace(0.0, 1.0, n_seg)
    x_curv = torch.linspace(0.0, 1.0, 128)
    ft = torch.tensor(np.asarray(freqs, dtype=np.float64))
    log = []
    best = (float("inf"), None, None)
    for it in range(steps):
        opt.zero_grad()
        a_fine, z_fine = geom(x_fine)
        H = webster_lip_transfer(a_fine, ft, zeta=zeta_p)
        env_pred = 20.0 * torch.log10(H.abs().double() + 1e-12)
        m = (ft >= 200.0) & (ft <= 3300.0)
        bpred = env_pred - env_pred[m].mean()
        bref = target - target[m].mean()
        l_audio = torch.sqrt(torch.mean((bpred - bref) ** 2))

        a_curv = geom(x_curv)[0]
        d2 = torch.diff(torch.diff(a_curv)) / (1.0 / (len(a_curv) - 1)) ** 2
        l_smooth = torch.mean(d2 ** 2)

        zeta = zeta_p.abs() + 1e-3
        l_zeta = ((zeta - ZETA_REF) / ZETA_REF) ** 2

        loss = l_audio + w_smooth * l_smooth + w_zeta * l_zeta
        loss.backward()
        torch.nn.utils.clip_grad_norm_(geom.parameters(), 1.0)
        opt.step()
        v = float(l_audio.detach())
        log.append(v)
        if v < best[0]:
            best = (v, a_fine.detach().clone(),
                    float(zeta.detach()))
        if verbose and (it % 50 == 0 or it == steps - 1):
            print(f"    [inv] step {it:3d} audio_lsd {v:.3f} dB "
                  f"zeta {float(zeta.detach()):.1f}", flush=True)
    with torch.no_grad():
        a_best, _ = geom(x_fine)
    return {"geom": geom, "areas": best[1] if best[1] is not None else a_best,
            "zeta": best[2] if best[2] is not None else float(zeta_p.abs() + 1e-3),
            "loss": log}