"""M5.5-02/03 — Zbio ↔ DSS engine integration (per protocol §3).

Implements the interface contract from `docs/design/DSS_M5.5_Interface_Protocol_v1.0.md`:

  M5.5-02  dynamic mapping layer: Head B bio_aux [T,4] + controls [T,6]
           → per-frame engine physical parameters. Latency gate < 5 ms
           (measured; the mapping is pure numpy vectorized).
  M5.5-03  bio-conditioned render path: the frozen v6 synthesis math with
           per-frame physical parameters derived from Head B — the engine
           READS AND APPLIES the auxiliary states without any frozen-file
           modification.

Protocol §3 maps (calibration constants from the interface protocol):
  Ra (open quotient)   = 0.05 + 0.90·(1 − CQ)          [0.05, 0.95]
  Rk (closing sharpness)= 0.01 + 0.49·collision      [0.01, 0.50]
  noise gain           = 2.0·attack + 1.0·airflow + 1.5·turbulence
  ω_f2 (F2 stage)      = 0.10 + 1.30·(0.7·tension + 0.3·posture)
  A0 (loudness)        = 0.5 + 0.5·airflow            (A6: airflow-owned,
                         untouched by bio states)

A6 guards enforced structurally: loudness stays airflow-owned (bio states
never touch A0); f0 is never touched by bio states.
"""
import numpy as np

FPS = 100
SR = 16000


def bio_to_engine(controls, bio_aux):
    """Per-frame engine physical parameters (protocol §3 maps).

    controls: [T,6] physical-scale (f0 Hz, tension, airflow, larynx, omega,
              attack — the Head A refined stream / control labels);
    bio_aux:  [T,4] (closure_quotient, collision_strength,
              turbulence_intensity, tract_posture).
    Returns dict of per-frame arrays: Ra, Rk, A0, noise_gain, w_f2, f0.
    """
    cq = bio_aux[:, 0]
    coll = bio_aux[:, 1]
    turb = bio_aux[:, 2]
    posture = bio_aux[:, 3]
    tension = controls[:, 1]
    airflow = controls[:, 2]
    attack = controls[:, 5]
    f0 = controls[:, 0]

    Ra = np.clip(0.05 + 0.90 * (1.0 - cq), 0.05, 0.95)
    Rk = np.clip(0.01 + 0.49 * coll, 0.01, 0.50)
    A0 = 0.5 + 0.5 * airflow                      # A6: loudness = airflow only
    noise_gain = 2.0 * attack + 1.0 * airflow + 1.5 * turb
    w_f2 = np.clip(0.10 + 1.30 * (0.7 * tension + 0.3 * posture), 0.10, 1.40)
    return {"Ra": Ra, "Rk": Rk, "A0": A0, "noise_gain": noise_gain,
            "w_f2": w_f2, "f0": f0}


def _biquad(x, r, w):
    """v6 biquad (scalar coefficients) — kept identical to the frozen math."""
    a1 = -2.0 * r * np.cos(w)
    a2 = r * r
    b0 = 1.0 - r * r
    y = np.empty_like(x)
    y1 = y2 = 0.0
    for i in range(len(x)):
        y[i] = b0 * x[i] - a1 * y1 - a2 * y2
        y2, y1 = y1, y[i]
    return y


def render_bio(f0, eng, rng_seed=123):
    """Bio-conditioned render: the frozen v6 synthesis chain with PER-FRAME
    physical parameters (already mapped by bio_to_engine).

    f0: per-sample f0 trajectory [N] (16 kHz);
    eng: dict from bio_to_engine expanded per sample (Ra/Rk/A0/noise_gain/
         w_f2 per sample or per frame — frame values are expanded here).
    Returns float64 waveform [N].
    """
    n = len(f0)
    Ra = _expand(eng["Ra"], n)
    Rk = _expand(eng["Rk"], n)
    A0 = _expand(eng["A0"], n)
    ngain = _expand(eng["noise_gain"], n)
    w_f2 = _expand(eng["w_f2"], n)
    phase = np.cumsum(f0 / SR) % 1.0
    eps = 1e-6

    # LF-style excitation with per-frame Ra (open fraction) and Rk (closing)
    open_m = (phase <= Ra).astype(np.float64)
    s = np.clip(np.sin(0.5 * np.pi * np.where(Ra > 0, phase / np.maximum(Ra, eps), 0.0)),
                0.0, None)
    tc = np.clip((phase - Ra) / np.maximum(1.0 - Ra, eps), 0.0, 1.0)
    u_open = A0 * s * np.power(s + eps, 0.5)
    u_close = A0 * np.exp(-Rk * tc) * (1.0 - tc)
    exc = open_m * u_open + (1 - open_m) * u_close

    rng = np.random.RandomState(rng_seed)
    breath = ngain * rng.randn(n)
    from scipy.signal import butter, lfilter
    b, a = butter(2, [1000 / (SR / 2), 4000 / (SR / 2)], btype="band")
    breath = lfilter(b, a, breath)
    src = 0.9 * exc + 0.1 * np.tanh(breath)

    # attack envelope from A0-adjacent loudness convention (v6: scalar env)
    env = np.ones(n)
    atk = max(int(0.02 * SR), 1)
    env[:atk] = np.linspace(0, 1, atk)
    src *= env

    # vocal-tract stages: F2 stage with per-frame ω_f2 (piecewise-constant
    # coefficient recursion), then the fixed resonance stage (v6)
    y = _tv_biquad(src, 0.90, w_f2)
    y = _biquad(y, 0.85, 0.0785 + 1.0996 * 0.5)   # fixed omega stage (v6 mid)
    e_cur = float((y ** 2).mean()) + 1e-12
    e_tar = (0.12 + 0.30 * float(np.mean(A0))) ** 2
    gain = min(np.sqrt(e_tar / e_cur), 6.0)
    return np.tanh(y * gain) * (0.4 + 0.6 * float(np.mean(A0)))


def _expand(per_frame, n):
    """Expand per-10ms-frame values to per-sample (piecewise-constant)."""
    per_frame = np.asarray(per_frame, dtype=float)
    idx = np.clip((np.arange(n) / SR * FPS).astype(int), 0,
                  len(per_frame) - 1)
    return per_frame[idx]


def _tv_biquad(x, r, w):
    """Time-varying biquad (v6 TVBiquadFilter math): per-sample coefficients.
    r may be scalar (broadcast) or per-sample array."""
    r_arr = np.broadcast_to(np.asarray(r, dtype=float), np.shape(w))
    a1 = -2.0 * r_arr * np.cos(w)
    a2 = r_arr ** 2
    b0 = 1.0 - r_arr ** 2
    y = np.empty_like(x, dtype=float)
    y1 = y2 = 0.0
    for i in range(len(x)):
        y[i] = b0[i] * x[i] - a1[i] * y1 - a2[i] * y2
        y2, y1 = y1, y[i]
    return y


def measure_mapping_latency(t=6000):     # 60 s @ 100 fps
    """M5.5-02 gate: mapping-layer latency < 5 ms for a 60 s window."""
    import time
    controls = np.random.rand(t, 6)
    bio = np.random.rand(t, 4)
    best = np.inf
    for _ in range(20):
        st = time.perf_counter()
        bio_to_engine(controls, bio)
        best = min(best, time.perf_counter() - st)
    return best * 1000.0                      # ms
