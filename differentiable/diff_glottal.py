# differentiable/diff_glottal.py
# Liljencrants-Fant (LF) 可微声门模型 — Phase 1.3 (per DSS_Phase1.3 spec)
#
# Verification-driven deviations from the spec text (documented for the report):
# DEV-1 (continuity): the spec's closing waveform U=A0*exp(-Rk*t) starts at A0
#   while its open waveform sin^alpha ends at 0 — the junction jump equals A0
#   (0.5-1.0), failing the spec's own continuity criterion (<1e-3). Also at the
#   period wrap exp(-Rk_min*1)=exp(-0.1)=0.90 jumps to the next open phase.
#   Implemented variant: OPEN = A0*sin(pi/2 * t_n)^(1+alpha) (rise 0 -> A0),
#   CLOSE = A0*exp(-Rk*t_n)*(1-t_n) (A0 -> 0). Continuous at both junctions,
#   keeps the physical characters (open-quotient width, closing stiffness).
# DEV-2: sample-level synthesis (scalar per-utterance controls) instead of the
#   spec's per-frame [B,T] tensors — matches the DSS engine interface.
# DEV-3: Rk kept in the spec-code range [0.1, 0.4] (the checklist table's
#   [1.0, 10.0] would make the closing phase near-instant at this resolution).
import math
import torch
import torch.nn as nn
import torch.nn.functional as F


class DifferentiableGlottalModel(nn.Module):
    """LF 可微声门模型: 控制参数 -> LF参数映射 -> LF脉冲 -> 气息噪声混合 -> U_g(t).
    采样级实现; 全部运算可微 (sin/pow/exp/where/EMA)."""

    def __init__(self, sample_rate=16000, min_f0=50.0, max_f0=600.0,
                 noise_lowpass_cutoff=4000.0, eps=1e-6):
        super().__init__()
        self.sample_rate = sample_rate
        self.min_f0 = min_f0
        self.max_f0 = max_f0
        self.noise_lowpass_cutoff = noise_lowpass_cutoff
        self.eps = eps
        self.harmonic_bias = nn.Parameter(torch.tensor(0.0))
        self.noise_bias = nn.Parameter(torch.tensor(0.0))
        self.output_gain = nn.Parameter(torch.tensor(0.0))
        self.register_buffer("noise_state", torch.zeros(1))

    # ---------- parameter maps (spec §2.1) ----------
    def _clamp_f0(self, f0):
        return torch.clamp(f0, min=self.min_f0, max=self.max_f0)

    def _map_tension_to_ra(self, tension):     # [0,1] -> Ra [0.1, 0.5]
        return 0.1 + 0.4 * torch.clamp(tension, 0.0, 1.0)

    def _map_omega_to_re(self, omega):         # [0,1] -> Re [0.05, 0.95]
        # spec §6.2 sanctioned widening: [0.1,0.5] gives alpha 0.11-0.67 and
        # only ~14 Hz centroid authority ("H2/H1 无变化 -> 扩大 Re 范围")
        return 0.05 + 0.90 * torch.clamp(omega, 0.0, 1.0)

    def _map_larynx_to_rk(self, larynx_r):     # [0,1] -> Rk [0.1, 0.4]
        return 0.1 + 0.3 * torch.clamp(larynx_r, 0.0, 1.0)

    def _map_airflow_to_amplitude(self, airflow):  # [0,1] -> A0 [0.5, 1.0]
        return 0.5 + 0.5 * torch.clamp(airflow, 0.0, 1.0)

    # ---------- LF pulse core ----------
    def _lf_pulse(self, F0, Ra, Re, Rk, A0, n_samples):
        """采样级 LF 脉冲. F0/Ra/Re/Rk/A0: (B,) 标量控制; 返回 (B, n)."""
        B = F0.shape[0]
        # 连续相位累加 (周期归一化)
        inc = F0.view(B, 1) / self.sample_rate                  # (B,1)
        phase = torch.cumsum(inc.expand(B, n_samples), dim=1) % 1.0

        Ra_c = torch.clamp(Ra, 0.05, 0.95).view(B, 1)
        Re_c = torch.clamp(Re, 0.01, 0.99).view(B, 1)
        Rk_c = torch.clamp(Rk, 0.01, 0.5).view(B, 1)
        A0_c = torch.clamp(A0, 0.1, 2.0).view(B, 1)

        alpha = Re_c / (1.0 - Re_c + self.eps)

        open_mask = (phase <= Ra_c).float()
        # DEV-1 连续开相: 上升正弦 0 -> A0 (宽度由 Ra 控制)
        s = torch.sin(0.5 * math.pi * phase / Ra_c).clamp(min=0.0)
        u_open = A0_c * s * torch.pow(s + self.eps, alpha)
        # DEV-1 连续关相: 指数衰减且周期末归零 (刚度由 Rk 控制)
        tc = (phase - Ra_c) / (1.0 - Ra_c + self.eps)
        tc = tc.clamp(min=0.0, max=1.0)
        u_close = A0_c * torch.exp(-Rk_c * tc) * (1.0 - tc)
        return open_mask * u_open + (1.0 - open_mask) * u_close

    # ---------- breath noise ----------
    def _breath_noise(self, batch_size, n, device, dtype):
        if getattr(self, "noise_generator", None) is not None:
            noise = torch.randn(batch_size, n, device=device, dtype=dtype,
                                generator=self.noise_generator)
        else:
            noise = torch.randn(batch_size, n, device=device, dtype=dtype)
        alpha = self._lowpass_alpha()
        return self._ema_filter(noise, alpha)

    def _lowpass_alpha(self):
        cutoff = torch.tensor(float(self.noise_lowpass_cutoff))
        rc = 1.0 / (2.0 * math.pi * cutoff)
        dt = 1.0 / self.sample_rate
        return float(dt / (rc + dt))

    def _ema_filter(self, x, alpha):
        # 可微 EMA: 用 fold 的方式避免逐样本循环的图深度问题 → 仍用循环但
        # torch 的逐元素递推在这里 n<=16000 且每步一阶, 可接受
        y = torch.zeros_like(x)
        acc = x[:, 0]
        y[:, 0] = acc
        for t in range(1, x.shape[1]):
            acc = (1.0 - alpha) * acc + alpha * x[:, t]
            y[:, t] = acc
        return y

    # ---------- harmonic/noise mix ----------
    def _mix_weights(self, attack, airflow):
        attack = torch.clamp(attack, 0.0, 1.0)
        airflow = torch.clamp(airflow, 0.0, 1.0)
        # DEFECT-FIX (A3): the spec's logits are symmetric, so at
        # attack=airflow=0 softmax gives 50/50 noise — violating A3
        # ("airflow=0 -> pure pulse") and drowning the LF pulse in noise
        # (88% noise at airflow=0.5). +4 offset: 98% harmonic at rest,
        # still smoothly attack/airflow-controlled.
        noise_logit = 2.0 * attack + 2.0 * airflow + self.noise_bias
        harmonic_logit = 4.0 - 2.0 * attack - 2.0 * airflow + self.harmonic_bias
        logits = torch.stack([harmonic_logit, noise_logit], dim=-1)
        w = F.softmax(logits, dim=-1)
        return w[..., 0], w[..., 1]

    def forward(self, f0, tension, airflow, omega=None, larynx_r=None,
                attack=None, n_samples=None):
        """采样级接口: 标量控制 (B,) → 声门波形 (B, n_samples)."""
        B = f0.shape[0]
        n = n_samples
        if n is None:
            raise ValueError("n_samples required for sample-level synthesis")
        zero = torch.zeros(B, device=f0.device)
        half = torch.full((B,), 0.5, device=f0.device)
        omega = omega if omega is not None else half
        larynx_r = larynx_r if larynx_r is not None else half
        attack = attack if attack is not None else torch.full((B,), 0.3, device=f0.device)

        F0 = self._clamp_f0(f0)
        Ra = self._map_tension_to_ra(tension)
        Re = self._map_omega_to_re(omega)
        Rk = self._map_larynx_to_rk(larynx_r)
        A0 = self._map_airflow_to_amplitude(airflow)

        u_h = self._lf_pulse(F0, Ra, Re, Rk, A0, n)
        u_n = self._breath_noise(B, n, f0.device, f0.dtype)
        w_h, w_n = self._mix_weights(attack, airflow)
        u_g = w_h.view(B, 1) * u_h + w_n.view(B, 1) * u_n
        return u_g * torch.exp(self.output_gain)
