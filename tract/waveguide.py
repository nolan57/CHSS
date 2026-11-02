"""Differentiable Kelly–Lochbaum vocal-tract waveguide (V4.0-A1).

Implementation
--------------
Transmission-line model: the tract is N=44 uniform segments; between
adjacent segments a lossless scattering junction implements pressure-wave
Kelly–Lochbaum scattering. Junction coefficient, fully determined by the
local area ratio:

    R_j = (A_{j-1} - A_j) / (A_{j-1} + A_j),   T_j = 1 + R_j

with plane-wave right-going wave f and left-going wave b scattered as

    f_new[j]   =  T_j * f[j-1] - R_j * b[j]
    b_new[j-1] =  R_j * f[j-1] + T_j * b[j]

Propagation is exactly physical: each segment carries one sample of delay,
so the internal lattice sample rate is chosen as

    SR_lattice = N * c / L   (= 44 * 344 / 0.175 ~= 86.5 kHz)

which fixes the resonant scale at the true formant frequencies
(uniform tube -> F1 = c/(4L) ~ 492 Hz), matching the independent
frequency-domain reference solver in `ref_fd_solver.py`. The engine-facing
16 kHz interface (resampling) is a V4.0-A5 task; A1 ships the lattice at its
natural rate and validates it against the closed-form spectral solution
(A16-style two-solver cross-validation).

Boundary conditions (identical in both solvers):

Glottis (flow source with shunt impedance Z_g, Z = rho*c/A):
    p+ = Rg * p- + K * U_s
    Rg = (Z_g - Z_c0)/(Z_g + Z_c0),   K = Z_c0*Z_g/(Z_c0 + Z_g)
    Z_g >> Z_c0 (narrow glottal slit) => Rg ~ +1 (velocity-node-like).

Lips (open-end, pressure near-release):
    p-_lip = r_lip * p+_lip,   r_lip = -0.95,
    radiated output p_out = (1 + r_lip) * p+_lip.

Wall absorption: uniform e^(-alpha*dx) per segment traversal
(alpha = 0.5 m^-1, chosen so formant-range resonances have Q ~ 5-20),
identical in both solvers.

All operations are differentiable torch ops, so the module backpropagates to
the input area profile and to the source signal.
"""
import math

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

C = 344.0                 # speed of sound, m/s
RHO = 1.21                # air density, kg/m^3
N_SEG = 44                # tract segments
TRACT_LEN = 0.175         # m (typical adult male vocal tract)
A_GLOTTIS = 5e-6          # glottal slit area, m^2 (0.05 cm^2)
LOSS_ALPHA = 0.5           # wall-absorption coefficient, m^-1
R_LIP = -0.95             # lip-plane pressure reflection coefficient
SR_LATTICE = N_SEG * C / TRACT_LEN     # ~ 86.5 kHz, one sample per segment


class TractConstants:
    """Shared physical constants (single source of truth for both solvers)."""
    c = C
    rho = RHO
    n_seg = N_SEG
    tract_len = TRACT_LEN
    a_glottis = A_GLOTTIS
    loss_alpha = LOSS_ALPHA
    r_lip = R_LIP
    dx = TRACT_LEN / N_SEG
    sample_rate = SR_LATTICE
    engine_rate = 16000


class TractWaveguide(nn.Module):
    """Differentiable Kelly–Lochbaum waveguide, batch-friendly (B, N) areas.

    The lattice runs at sample_rate = N*c/L (one-sample-per-segment). For the
    engine timeline (16 kHz), resample around this filter (V4.0-A5).

    forward inputs:
        areas:  (B, N_SEG) positive area profile, m^2, index 0 = glottis end.
        source: (B, S) glottal volume-velocity signal (m^3/s) at lattice rate.
        damping: (B, N_SEG) optional spatial damping.
        nasal_areas: (B, N_NASAL) optional nasal tract area profile.
        velum_idx: index in oral tract where velum couples (default 22).
        event_source: (B, S) optional LOCALIZED aperiodic flow source (m^3/s)
            at lattice rate, injected at the scattering junction `event_node`
            (P3-H1 articulation-event topo: constriction-localized noise).
            Sign convention: a positive flow adds +rho*c*U/(A_k + A_{k+1}) to
            BOTH outgoing pressure waves at that junction, i.e. the source
            launches waves up- and down-stream from the constriction site.
            Default None keeps the pre-P3-H1 behaviour bit-identical.
        event_node: int, junction index k in [1, N_SEG-2], i.e. the junction
            BETWEEN segment k and k+1 where the event source enters.
    returns:
        (B, S) radiated pressure p_out = (1 + r_lip) * f_plus at the lips 
               (+ nasal radiated output if nasal tract is active).
    """

    def __init__(self, n_seg=N_SEG, tract_len=TRACT_LEN,
                 a_glottis=A_GLOTTIS, loss_alpha=LOSS_ALPHA, r_lip=R_LIP,
                 eps=1e-9, velum_thresh=1e-9, piriform_thresh=1e-9):
        super().__init__()
        self.n_seg = n_seg
        self.tract_len = tract_len
        self.a_glottis = a_glottis
        self.loss_alpha = loss_alpha
        self.r_lip = r_lip
        self.eps = eps
        self.dx = tract_len / n_seg
        self.sample_rate = n_seg * C / tract_len
        self._loss = math.exp(-loss_alpha * self.dx)
        self.r_nostril = -0.95  # similar reflection to lips
        # below this velar-port area (m^2) the nasal branch is OFF (A4):
        # physically a closed velum detaches the nasal cavity — no coupling,
        # no nostril radiation. Makes the 3-way junction reduce exactly to
        # the 2-way oral scattering (A4 G1).
        self.velum_thresh = velum_thresh
        # piriform-fossa branch port threshold (Hypopharynx DR 2026-11-02):
        # same detach semantics as the velum port — below it the fossa
        # branch injects nothing and the 3-way junction reduces to the
        # 2-way oral scattering (bit-exact closed-port gate).
        self.piriform_thresh = piriform_thresh

    def _glottal_params(self, areas):
        """Per-batch glottal boundary coefficients (differentiable)."""
        zc0 = RHO * C / areas[:, 0:1]
        zg = RHO * C / self.a_glottis
        rg = (zg - zc0) / (zg + zc0 + self.eps)
        k = RHO * C / (areas[:, 0:1] + self.a_glottis)
        return rg, k

    def forward(self, areas, source, damping=None, nasal_areas=None, velum_idx=22,
                event_source=None, event_node=None,
                piriform_areas=None, piriform_idx=4):
        areas = areas.unsqueeze(0) if areas.dim() == 1 else areas
        B, N = areas.shape
        S = source.shape[1]
        eps = self.eps

        has_nasal = nasal_areas is not None
        has_piri = piriform_areas is not None
        if event_source is not None:
            if event_node is None:
                raise ValueError("event_source given but event_node is None")
            if not (0 <= event_node <= N - 2):
                raise ValueError(f"event_node {event_node} out of range for N={N}")
            if event_node == velum_idx - 1:
                raise ValueError("event_node must differ from the velum 3-way junction")
            if has_piri and event_node == piriform_idx - 1:
                raise ValueError(
                    "event_node must differ from the piriform 3-way junction")
            if event_source.shape != source.shape:
                raise ValueError(
                    f"event_source shape {tuple(event_source.shape)} != source "
                    f"shape {tuple(source.shape)}")
        if has_nasal:
            nasal_areas = nasal_areas.unsqueeze(0) if nasal_areas.dim() == 1 else nasal_areas
            N_nas = nasal_areas.shape[1]
        if has_piri:
            piriform_areas = piriform_areas.unsqueeze(0) \
                if piriform_areas.dim() == 1 else piriform_areas
            N_pir = piriform_areas.shape[1]
            if not (1 <= piriform_idx <= N - 1):
                raise ValueError(
                    f"piriform_idx {piriform_idx} out of range for N={N}")
            if has_nasal and piriform_idx == velum_idx:
                raise ValueError(
                    "piriform_idx must differ from the velum junction "
                    "(one 3-way override per junction)")
            # bit-exact closed-port gate (Hypopharynx DR, N-G1 pattern):
            # when EVERY batch row has a closed port, the junction
            # override is skipped entirely (bit-identical to no-branch);
            # mixed open/closed batches keep the 3-way formula, which
            # reduces to the 2-way scattering within eps as A_piri -> 0.
            piri_open_any = bool((piriform_areas[:, 0]
                                  > self.piriform_thresh).any())

        r_j = (areas[:, :-1] - areas[:, 1:]) / (areas[:, :-1] + areas[:, 1:] + eps)
        t_f = 1.0 + r_j
        t_b = 1.0 - r_j
        rg, k = self._glottal_params(areas)

        f = torch.zeros(B, N, dtype=areas.dtype, device=areas.device)
        b = torch.zeros(B, N, dtype=areas.dtype, device=areas.device)
        
        if has_nasal:
            fn = torch.zeros(B, N_nas, dtype=areas.dtype, device=areas.device)
            bn = torch.zeros(B, N_nas, dtype=areas.dtype, device=areas.device)
            r_jn = (nasal_areas[:, :-1] - nasal_areas[:, 1:]) / (nasal_areas[:, :-1] + nasal_areas[:, 1:] + eps)
            t_fn = 1.0 + r_jn
            t_bn = 1.0 - r_jn
        if has_piri:
            fp = torch.zeros(B, N_pir, dtype=areas.dtype, device=areas.device)
            bp = torch.zeros(B, N_pir, dtype=areas.dtype, device=areas.device)
            r_jp = (piriform_areas[:, :-1] - piriform_areas[:, 1:]) \
                / (piriform_areas[:, :-1] + piriform_areas[:, 1:] + eps)
            t_fp = 1.0 + r_jp
            t_bp = 1.0 - r_jp

        r_lip = self.r_lip
        
        if damping is not None:
            damping = damping.unsqueeze(0) if damping.dim() == 1 else damping
            loss = torch.exp(-damping * self.dx)
            if has_nasal:
                # for now, assume uniform damping in nasal tract if not provided
                loss_n = torch.full((B, N_nas), self._loss, dtype=areas.dtype, device=areas.device)
        else:
            loss = self._loss
            if has_nasal:
                loss_n = self._loss
                
        out = torch.empty(B, S, dtype=areas.dtype, device=areas.device)
        for t in range(S):
            fj = f[:, :-1]                        # right-going at junctions 0..N-2
            bj = b[:, 1:]                         # left-going at junctions 0..N-2
            f_right = t_f * fj - r_j * bj         # into segments 1..N-1
            b_left = r_j * fj + t_b * bj          # into segments 0..N-2

            if event_source is not None:
                # P3-H1: constriction-localized flow source. A positive flow
                # source injects +rho*c*U/(A_k + A_{k+1}) into BOTH outgoing
                # pressure waves at the junction between segment event_node
                # and event_node+1, launching the event up- and down-stream.
                A_k = areas[:, event_node]
                A_k1 = areas[:, event_node + 1]
                delta = (RHO * C * event_source[:, t]) / (A_k + A_k1 + eps)
                f_right[:, event_node] += delta
                b_left[:, event_node] += delta
            
            if has_nasal:
                # 3-way junction at velum_idx
                # Incoming waves: f_in = f[:, velum_idx-1], b_in = b[:, velum_idx], bn_in = bn[:, 0]
                A_in = areas[:, velum_idx-1]
                A_out = areas[:, velum_idx]
                A_nas = nasal_areas[:, 0]
                A_tot = A_in + A_out + A_nas + eps
                
                p_in_plus = f[:, velum_idx-1]
                p_out_plus = b[:, velum_idx]
                p_nas_plus = bn[:, 0]
                
                # node pressure
                P = (2.0 / A_tot) * (A_in * p_in_plus + A_out * p_out_plus + A_nas * p_nas_plus)
                
                # override the standard 2-way scattering at velum_idx
                f_right[:, velum_idx-1] = P - p_out_plus
                b_left[:, velum_idx-1] = P - p_in_plus
                # closed port (A_nas below threshold): detach the nasal branch,
                # which stays silent instead of coupling its cavity resonance
                # through the near-zero port (A4 G1 two-way reduction).
                nasal_open = (A_nas > self.velum_thresh).float()
                f_nas_0 = (P - p_nas_plus) * nasal_open
                
                fn_j = fn[:, :-1]
                bn_j = bn[:, 1:]
                fn_right = t_fn * fn_j - r_jn * bn_j
                bn_left = r_jn * fn_j + t_bn * bn_j
                
                bn_last = self.r_nostril * fn[:, -1]
                fn = torch.cat([f_nas_0.unsqueeze(1), fn_right], dim=1) * loss_n
                bn = torch.cat([bn_left, bn_last.unsqueeze(1)], dim=1) * loss_n
            
            if has_piri and piri_open_any:
                # piriform-fossa 3-way junction (Hypopharynx DR 2026-11-02),
                # same pressure-node formula as the velum junction at its
                # own piriform_idx. Closed port (A_piri <= piriform_thresh):
                # the fossa branch injects nothing and rings down through
                # wall loss; with A_piri -> 0 the 3-way formula reduces
                # exactly to the 2-way oral scattering (A4 G1 reduction).
                A_in_p = areas[:, piriform_idx - 1]
                A_out_p = areas[:, piriform_idx]
                A_piri = piriform_areas[:, 0]
                A_tot_p = A_in_p + A_out_p + A_piri + eps

                p_in_plus_p = f[:, piriform_idx - 1]
                p_out_plus_p = b[:, piriform_idx]
                # wave ARRIVING at the junction from inside the fossa
                # (left-going) — same convention as the nasal p_nas_plus
                p_piri_plus = bp[:, 0]

                P_p = (2.0 / A_tot_p) * (A_in_p * p_in_plus_p
                                         + A_out_p * p_out_plus_p
                                         + A_piri * p_piri_plus)
                f_right[:, piriform_idx - 1] = P_p - p_out_plus_p
                b_left[:, piriform_idx - 1] = P_p - p_in_plus_p
                piri_open = (A_piri > self.piriform_thresh).float()
                f_piri_0 = (P_p - p_piri_plus) * piri_open

                fp_j = fp[:, :-1]
                bp_j = bp[:, 1:]
                fp_right = t_fp * fp_j - r_jp * bp_j
                bp_left = r_jp * fp_j + t_bp * bp_j
                # closed mucosal end: hard-wall reflection r = +1
                bp_last = fp[:, -1]
                fp = torch.cat([f_piri_0.unsqueeze(1), fp_right], dim=1) \
                    * self._loss
                bp = torch.cat([bp_left, bp_last.unsqueeze(1)], dim=1) \
                    * self._loss

            f_in0 = rg[:, 0] * b[:, 0] + k[:, 0] * source[:, t]
            b_last = r_lip * f[:, -1]
            f = torch.cat([f_in0.unsqueeze(1), f_right], dim=1) * loss
            b = torch.cat([b_left, b_last.unsqueeze(1)], dim=1) * loss
            
            rad = (1.0 + r_lip) * f[:, -1]
            if has_nasal:
                rad = rad + (1.0 + self.r_nostril) * fn[:, -1]
            out[:, t] = rad

        return out

    def forward_varying(self, areas_t, source, update_every=64,
                        event_source=None, event_node=None,
                        nasal_areas_t=None, velum_idx=22,
                        piriform_areas_t=None, piriform_idx=4):
        """Time-varying geometry: areas_t is (S, N_SEG) or (1, S, N_SEG).

        Scattering coefficients are refreshed every `update_every` lattice
        samples from the instantaneous area row (piecewise-constant areas).
        This is the trajectory-faithful path used by KLRenderer — not a
        phoneme wav concat.

        Nasal branch (DR DSS_Nasal_Branch_Sentence_Extension_DR_2026-10-30
        §3.1, additive): `nasal_areas_t` is (S, N_NASAL) lattice-rate nasal
        profile rows, row 0 = velar-port area.  Port row <= velum_thresh
        detaches the branch (NO junction override, nasal state rings down
        through wall loss, nostril radiation adds exactly 0) so an all-zero
        `nasal_areas_t` is bit-identical to the no-nasal call (gate N-G1).
        Port open -> the same 3-way pressure-node override as the static
        `forward` at `velum_idx`, and the nostril radiation
        (1 + r_nostril) * fn[:, -1] sums with the lip output.

        Piriform branch (Hypopharynx DR 2026-11-02, additive): `piriform_
        areas_t` is (S, N_PIRIFORM) rows, row 0 = fossa port area, closed
        mucosal end (r = +1) at the last segment, NO radiation term. Port
        row <= piriform_thresh detaches the branch (no injection, rings
        down) so an all-zero `piriform_areas_t` is bit-identical to the
        no-piriform call. The override sits at its own `piriform_idx`
        junction (must differ from velum_idx).
        """
        if areas_t.dim() == 3:
            areas_t = areas_t[0]
        if areas_t.dim() != 2:
            raise ValueError("areas_t must be (S, N) or (1, S, N)")
        S, N = areas_t.shape
        src = source.unsqueeze(0) if source.dim() == 1 else source
        if src.shape[-1] != S:
            # resample source to S
            src = F.interpolate(src.unsqueeze(1), size=S, mode="linear",
                                align_corners=False).squeeze(1)
        B = src.shape[0]
        if B != 1:
            raise ValueError("forward_varying supports batch=1")
        if nasal_areas_t is not None:
            if nasal_areas_t.dim() == 3:
                nasal_areas_t = nasal_areas_t[0]
            if nasal_areas_t.dim() != 2 or nasal_areas_t.shape[0] != S:
                raise ValueError(
                    "nasal_areas_t must be (S, N_NASAL) matching areas_t "
                    f"length {S}, got {tuple(nasal_areas_t.shape)}")
            N_nas = nasal_areas_t.shape[1]
            if not (1 <= velum_idx <= N - 1):
                raise ValueError(f"velum_idx {velum_idx} out of range for N={N}")
        has_piri = piriform_areas_t is not None
        if has_piri:
            if piriform_areas_t.dim() == 3:
                piriform_areas_t = piriform_areas_t[0]
            if piriform_areas_t.dim() != 2 or piriform_areas_t.shape[0] != S:
                raise ValueError(
                    "piriform_areas_t must be (S, N_PIRIFORM) matching "
                    f"areas_t length {S}, got {tuple(piriform_areas_t.shape)}")
            N_pir = piriform_areas_t.shape[1]
            if not (1 <= piriform_idx <= N - 1):
                raise ValueError(
                    f"piriform_idx {piriform_idx} out of range for N={N}")
            if nasal_areas_t is not None and piriform_idx == velum_idx:
                raise ValueError(
                    "piriform_idx must differ from the velum junction "
                    "(one 3-way override per junction)")
        eps = self.eps
        update_every = max(1, int(update_every))
        r_lip = self.r_lip
        loss = self._loss

        f = torch.zeros(1, N, dtype=areas_t.dtype, device=areas_t.device)
        b = torch.zeros(1, N, dtype=areas_t.dtype, device=areas_t.device)
        out = torch.empty(1, S, dtype=areas_t.dtype, device=areas_t.device)

        has_nasal = nasal_areas_t is not None
        if has_nasal:
            fn = torch.zeros(1, N_nas, dtype=areas_t.dtype,
                             device=areas_t.device)
            bn = torch.zeros(1, N_nas, dtype=areas_t.dtype,
                             device=areas_t.device)
            loss_n = self._loss
        if has_piri:
            fp = torch.zeros(1, N_pir, dtype=areas_t.dtype,
                             device=areas_t.device)
            bp = torch.zeros(1, N_pir, dtype=areas_t.dtype,
                             device=areas_t.device)
            loss_p = self._loss

        # cached coefficients
        r_j = t_f = t_b = rg = k = None
        r_jn = t_fn = t_bn = None
        r_jp = t_fp = t_bp = None

        # normalize event_node once: scalar int -> per-sample constant;
        # (S,) array/tensor -> per-sample junction (-1 = silent)
        ev_node_arr = None
        ev_node_scalar = None
        if event_source is not None and event_node is not None:
            if torch.is_tensor(event_node):
                ev_node_arr = event_node.detach().cpu().numpy().reshape(-1) \
                    if event_node.numel() > 1 else None
                if ev_node_arr is None:
                    ev_node_scalar = int(event_node.item())
            else:
                try:
                    if hasattr(event_node, "ndim") and event_node.ndim == 1:
                        ev_node_arr = np.asarray(event_node).reshape(-1)
                    else:
                        ev_node_scalar = int(event_node)
                except (TypeError, ValueError):
                    ev_node_scalar = int(event_node)
            if ev_node_scalar is not None and not (
                    0 <= ev_node_scalar <= N - 2):
                raise ValueError(
                    f"event_node {ev_node_scalar} out of range for N={N}")

        def refresh(a_row):
            a = a_row.clamp(min=1e-9).view(1, -1)
            r = (a[:, :-1] - a[:, 1:]) / (a[:, :-1] + a[:, 1:] + eps)
            rg, k = self._glottal_params(a)
            return r, 1.0 + r, 1.0 - r, rg, k

        r_j, t_f, t_b, rg, k = refresh(areas_t[0])
        if has_nasal:
            def refresh_nasal(n_row):
                a = n_row.clamp(min=1e-9).view(1, -1)
                r = (a[:, :-1] - a[:, 1:]) / (a[:, :-1] + a[:, 1:] + eps)
                return r, 1.0 + r, 1.0 - r
            r_jn, t_fn, t_bn = refresh_nasal(nasal_areas_t[0])
        if has_piri:
            def refresh_piriform(p_row):
                a = p_row.clamp(min=1e-9).view(1, -1)
                r = (a[:, :-1] - a[:, 1:]) / (a[:, :-1] + a[:, 1:] + eps)
                return r, 1.0 + r, 1.0 - r
            r_jp, t_fp, t_bp = refresh_piriform(piriform_areas_t[0])

        for t in range(S):
            if t % update_every == 0:
                r_j, t_f, t_b, rg, k = refresh(areas_t[t])
                if has_nasal:
                    r_jn, t_fn, t_bn = refresh_nasal(nasal_areas_t[t])
                if has_piri:
                    r_jp, t_fp, t_bp = refresh_piriform(piriform_areas_t[t])
            fj = f[:, :-1]
            bj = b[:, 1:]
            f_right = t_f * fj - r_j * bj
            b_left = r_j * fj + t_b * bj

            if ev_node_arr is not None:
                node_t = int(ev_node_arr[t])
                if node_t >= 0:
                    A_k = areas_t[t, node_t]
                    A_k1 = areas_t[t, node_t + 1]
                    delta = (RHO * C * event_source[0, t]) / (A_k + A_k1 + eps)
                    f_right[:, node_t] += delta
                    b_left[:, node_t] += delta
            elif ev_node_scalar is not None:
                A_k = areas_t[t, ev_node_scalar]
                A_k1 = areas_t[t, ev_node_scalar + 1]
                delta = (RHO * C * event_source[0, t]) / (A_k + A_k1 + eps)
                f_right[:, ev_node_scalar] += delta
                b_left[:, ev_node_scalar] += delta

            # nasal 3-way junction (same formula as static forward)
            if has_nasal:
                A_nas = nasal_areas_t[t, 0]
                if A_nas > self.velum_thresh:
                    A_in = areas_t[t, velum_idx - 1]
                    A_out = areas_t[t, velum_idx]
                    A_tot = A_in + A_out + A_nas + eps
                    p_in_plus = f[:, velum_idx - 1]
                    p_out_plus = b[:, velum_idx]
                    p_nas_plus = bn[:, 0]
                    P = (2.0 / A_tot) * (A_in * p_in_plus
                                         + A_out * p_out_plus
                                         + A_nas * p_nas_plus)
                    f_right[:, velum_idx - 1] = P - p_out_plus
                    b_left[:, velum_idx - 1] = P - p_in_plus
                    f_nas_0 = (P - p_nas_plus).unsqueeze(1)
                else:
                    f_nas_0 = None   # branch detached: no energy injected

                fn_j = fn[:, :-1]
                bn_j = bn[:, 1:]
                fn_right = t_fn * fn_j - r_jn * bn_j
                bn_left = r_jn * fn_j + t_bn * bn_j
                bn_last = self.r_nostril * fn[:, -1]
                f0_nas = (f_nas_0 if f_nas_0 is not None
                          else torch.zeros(1, 1, dtype=areas_t.dtype,
                                           device=areas_t.device))
                fn = torch.cat([f0_nas, fn_right], dim=1) * loss_n
                bn = torch.cat([bn_left, bn_last.unsqueeze(1)], dim=1) * loss_n
            # piriform-fossa 3-way junction (same formula as static forward)
            if has_piri:
                A_piri = piriform_areas_t[t, 0]
                if A_piri > self.piriform_thresh:
                    A_in = areas_t[t, piriform_idx - 1]
                    A_out = areas_t[t, piriform_idx]
                    A_tot = A_in + A_out + A_piri + eps
                    p_in_plus = f[:, piriform_idx - 1]
                    p_out_plus = b[:, piriform_idx]
                    # wave arriving from inside the fossa (left-going)
                    p_piri_plus = bp[:, 0]
                    P = (2.0 / A_tot) * (A_in * p_in_plus
                                         + A_out * p_out_plus
                                         + A_piri * p_piri_plus)
                    f_right[:, piriform_idx - 1] = P - p_out_plus
                    b_left[:, piriform_idx - 1] = P - p_in_plus
                    f_piri_0 = (P - p_piri_plus).unsqueeze(1)
                else:
                    f_piri_0 = None   # branch detached: no energy injected

                fp_j = fp[:, :-1]
                bp_j = bp[:, 1:]
                fp_right = t_fp * fp_j - r_jp * bp_j
                bp_left = r_jp * fp_j + t_bp * bp_j
                # closed mucosal end: hard-wall reflection r = +1
                bp_last = fp[:, -1]
                f0_pir = (f_piri_0 if f_piri_0 is not None
                          else torch.zeros(1, 1, dtype=areas_t.dtype,
                                           device=areas_t.device))
                fp = torch.cat([f0_pir, fp_right], dim=1) * loss_p
                bp = torch.cat([bp_left, bp_last.unsqueeze(1)], dim=1) * loss_p

            f_in0 = rg[:, 0] * b[:, 0] + k[:, 0] * src[0, t]
            b_last = r_lip * f[:, -1]
            f = torch.cat([f_in0.unsqueeze(1), f_right], dim=1) * loss
            b = torch.cat([b_left, b_last.unsqueeze(1)], dim=1) * loss
            rad = (1.0 + r_lip) * f[:, -1]
            if has_nasal:
                rad = rad + (1.0 + self.r_nostril) * fn[:, -1]
            out[0, t] = rad
        return out

    def impulse_response(self, areas, n_samples=None, damping=None, nasal_areas=None, velum_idx=22,
                         piriform_areas=None, piriform_idx=4):
        """Tract impulse response: unit-flow impulse at the glottis at t=0."""
        if n_samples is None:
            n_samples = int(round(self.sample_rate))
        B = 1 if areas.dim() == 1 else areas.shape[0]
        dev = areas.device
        src = torch.zeros(B, n_samples, dtype=areas.dtype, device=dev)
        src[:, 0] = 1.0
        return self.forward(areas, src, damping=damping, nasal_areas=nasal_areas, velum_idx=velum_idx,
                            piriform_areas=piriform_areas, piriform_idx=piriform_idx)

    def render_vowel(self, vowel, n_samples=None):
        """Convenience: impulse response for a canonical vowel area profile."""
        from .tract_geometry import vowel_tract_areas
        import numpy as np
        areas_np = vowel_tract_areas(vowel)
        areas = torch.from_numpy(areas_np).float().unsqueeze(0)
        y = self.impulse_response(areas, n_samples)
        return y, areas_np

    def energy(self, areas, source):
        """Scalar energy surrogate for gradient checks."""
        y = self.forward(areas, source)
        return (y ** 2).sum()


if __name__ == '__main__':
    from .tract_geometry import vowel_tract_areas
    import numpy as np

    wg = TractWaveguide()
    print(f"lattice sample rate = {wg.sample_rate:.0f} Hz")
    for v in ('a', 'u'):
        areas = torch.from_numpy(vowel_tract_areas(v)).float().unsqueeze(0)
        y = wg.impulse_response(areas, n_samples=8192)
        print(f"vowel /{v}/: impulse response shape={tuple(y.shape)} "
              f"peak={y.abs().max().item():.3e}")