"""M3.3 — Control Stream API (Control Layer output specification) + f0
trajectory-capable synthesis.

Implements the roadmap §3.3 interface contract:
  - per-frame parameter stream (JSON schema v1.0) with sample-exact timestamps
  - control_confidence per frame (Method B: per-dim KDE over the uniform
    training prior -> 1.0 in-range, exponential falloff out-of-range)
  - f0 TRAJECTORY rendering (glissando / vibrato): the capability the static
    v6 API lacked (prerequisite for roadmap TC-02 / TC-03)

The trajectory LF pulse replicates diff_glottal._lf_pulse exactly (open-phase
sin rise ^ alpha, closing exp*(1-tau), anti-alias mask, peak norm) with the
per-sample phase accumulated from the f0 trajectory.

Note: v6 engine runs at 16 kHz; the roadmap specifies 24 kHz for the Rendering
Layer — the stream carries `source_sample_rate` and resampling is the
renderer's obligation.
"""
import json
import math
import numpy as np
import torch
from scipy.signal import butter, lfilter

SCHEMA_VERSION = "v1.0"
SR = 16000
DIM_SCHEMA = ["f0", "tension", "airflow", "larynx_height",
              "resonance_omega", "attack"]
TRAIN_RANGES = [(60.0, 1200.0), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0),
                (0.0785, 1.1781), (0.0, 1.0)]
LN2 = math.log(2.0)


# ---------------- trajectory builders ----------------
def const_traj(value, n, sr=SR):
    return np.full(n, float(value), dtype=np.float64)


def glissando_traj(f_start, f_end, n, sr=SR):
    t = np.arange(n) / sr
    return f_start * (f_end / f_start) ** (t / max(n / sr, 1e-9))


def vibrato_traj(f_center, depth_cents, rate_hz, n, sr=SR):
    t = np.arange(n) / sr
    return f_center * 2.0 ** ((depth_cents / 1200.0) * np.sin(2 * np.pi * rate_hz * t))


# ---------------- confidence (Method B, per-dim KDE) ----------------
def dim_confidence(values, lo, hi, edge_decay=0.25):
    """1.0 inside the training range; halving every `edge_decay` of the range
    width outside (KDE of a uniform prior reduces to this indicator+edge)."""
    v = np.asarray(values, dtype=np.float64)
    c = np.ones_like(v)
    w = hi - lo
    below = v < lo
    above = v > hi
    c[below] = np.exp(-LN2 * (lo - v[below]) / (edge_decay * w))
    c[above] = np.exp(-LN2 * (v[above] - hi) / (edge_decay * w))
    return np.clip(c, 0.0, 1.0)


def frame_confidence(param_matrix):
    T = param_matrix.shape[0]
    conf = np.ones(T)
    for d in range(6):
        lo, hi = TRAIN_RANGES[d]
        conf *= dim_confidence(param_matrix[:, d], lo, hi)
    return conf


def export_stream(f0_traj, scalar5, sr=SR, path=None, every_n=None):
    """scalar5 dict keys: tension/airflow/larynx_height/resonance_omega/attack."""
    T = len(f0_traj)
    pm = np.zeros((T, 6))
    pm[:, 0] = f0_traj
    pm[:, 1] = scalar5["tension"]
    pm[:, 2] = scalar5["airflow"]
    pm[:, 3] = scalar5["larynx_height"]
    pm[:, 4] = scalar5["resonance_omega"]
    pm[:, 5] = scalar5["attack"]
    conf = frame_confidence(pm)
    step = every_n or 1
    frames = [{"t": round(i / sr, 6),
               "params": {"f0": float(pm[i, 0]), "tension": float(pm[i, 1]),
                          "airflow": float(pm[i, 2]),
                          "larynx_height": float(pm[i, 3]),
                          "resonance_omega": float(pm[i, 4]),
                          "attack": float(pm[i, 5])},
               "control_confidence": round(float(conf[i]), 4)}
              for i in range(0, T, step)]
    doc = {"meta": {"sample_rate": sr, "source_sample_rate": SR,
                    "frame_size": 1024,
                    "timestamp_alignment": "sample_exact",
                    "schema_version": SCHEMA_VERSION},
           "frames": frames}
    if path:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=1)
    return doc


# ---------------- trajectory LF synthesis (faithful to diff_glottal v6) ----
class StreamRenderer:
    """v6 DSP chain with a per-sample f0 trajectory. All 5 non-f0 dims are
    scalar (A6 single-owner preserved)."""

    def __init__(self, engine, seed=123):
        self.g = engine.glottal
        self.eng = engine
        self.sr = engine.sample_rate
        self.seed = seed

    def lf_pulse_traj(self, f0_traj, Ra, Re, Rk, A0):
        n = len(f0_traj)
        eps = self.g.eps
        inc = f0_traj / self.sr
        phase = np.cumsum(inc) % 1.0
        Ra_c = min(max(float(Ra), 0.05), 0.95)
        Re_c = min(max(float(Re), 0.01), 0.99)
        Rk_c = min(max(float(Rk), 0.01), 0.5)
        A0_c = min(max(float(A0), 0.1), 2.0)
        alpha = Re_c / (1.0 - Re_c + eps)
        open_m = (phase <= Ra_c).astype(np.float64)
        s = np.sin(0.5 * np.pi * phase / Ra_c)
        s = np.clip(s, 0.0, None)
        u_open = A0_c * s * np.power(s + eps, alpha)
        tc = np.clip((phase - Ra_c) / (1.0 - Ra_c + eps), 0.0, 1.0)
        u_close = A0_c * np.exp(-Rk_c * tc) * (1.0 - tc)
        return open_m * u_open + (1 - open_m) * u_close

    def breath_noise(self, n, gain):
        if gain <= 0:
            return np.zeros(n)
        rng = np.random.RandomState(self.seed)
        nse = rng.randn(n)
        b, a = butter(2, [1000 / (self.sr / 2), 4000 / (self.sr / 2)], btype="band")
        nb = lfilter(b, a, nse)
        env = lfilter([0.05], [1, -0.95], np.abs(nb))  # simple smoother
        env = env / (env.max() + 1e-12)
        return gain * env

    def render(self, f0_traj, p, length=None):
        """p: dict with normalized tension/airflow/larynx/omega_frac/attack
        (all in [0,1] semantics used by the v6 maps). Returns (T,) float64."""
        n = length or len(f0_traj)
        f0 = np.asarray(f0_traj, dtype=np.float64)[:n]
        f0 = np.clip(f0, 50.0, 1200.0)
        Ra = 0.1 + 0.4 * p["tension"]
        Re = 0.05 + 0.90 * p["omega_frac"]
        Rk = 0.1 + 0.3 * p["larynx"]
        A0 = 0.5 + 0.5 * p["airflow"]
        eps = 1e-6
        inc = f0 / self.sr
        phase = np.cumsum(inc) % 1.0
        Ra_c = min(max(Ra, 0.05), 0.95)
        Rk_c = min(max(Rk, 0.01), 0.5)
        alpha = min(max(Re, 0.01), 0.99) / (1 - min(max(Re, 0.01), 0.99) + eps)
        open_m = (phase <= Ra_c).astype(np.float64)
        s = np.sin(0.5 * np.pi * phase / Ra_c)
        s = np.clip(s, 0.0, None)
        u_open = A0 * s * np.power(s + eps, alpha)
        tc = np.clip((phase - Ra_c) / (1.0 - Ra_c + eps), 0.0, 1.0)
        u_close = A0 * np.exp(-Rk_c * tc) * (1.0 - tc)
        exc = open_m * u_open + (1 - open_m) * u_close

        nz = self.breath_noise(n, 2.0 * p["attack"] + 2.0 * p["airflow"])
        w_h = 1.0 / (1.0 + np.exp(-(4.0 - 2.0 * p["attack"] - 2.0 * p["airflow"])))
        src = w_h * exc + (1 - w_h) * nz

        # envelope (attack), main resonator, F2 stage, RMS norm, tanh, post-gain
        atk_n = max(int(p["attack"] * self.sr), 1)
        envl = np.ones(n)
        envl[:atk_n] = np.linspace(0, 1, atk_n)
        src *= envl

        def biquad(x, r, w):
            a1 = -2.0 * r * np.cos(w); a2 = r * r; b0 = 1.0 - r * r
            y = np.empty_like(x)
            y1 = y2 = 0.0
            for i in range(len(x)):
                y[i] = b0 * x[i] - a1 * y1 - a2 * y2
                y2, y1 = y1, y[i]
            return y

        x = biquad(src, 0.85, 0.0785 + 1.0996 * p["omega_frac"])
        x = biquad(x, 0.90, 0.10 + 1.30 * p["tension"])
        e_cur = float((x ** 2).mean()) + 1e-12
        e_tar = (0.12 + 0.30 * p["airflow"]) ** 2
        gain = min(math.sqrt(e_tar / e_cur), 6.0)
        y = np.tanh(x * gain)
        return y * (0.4 + 0.6 * p["airflow"])


def make_stream_renderer(engine, seed=123):
    """Build a StreamRenderer bound to the v6 engine (numpy path)."""
    return StreamRenderer(engine, seed=seed)
