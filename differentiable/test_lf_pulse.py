# differentiable/test_lf_pulse.py — Phase 1.3 B2/B3: LF 脉冲形态 + 连续性验证
import os, sys, math
import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from differentiable.diff_glottal import DifferentiableGlottalModel

SR = 16000


def spectrum_centroid(y):
    S = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    fr = np.fft.rfftfreq(len(y), 1 / SR)
    return float((S * fr).sum() / (S.sum() + 1e-10))


def h2h1_db(y, f0):
    S = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    fr = np.fft.rfftfreq(len(y), 1 / SR)
    def amp(f):
        i = np.argmin(np.abs(fr - f)); return S[max(i - 2, 0):i + 3].max()
    return 20 * np.log10((amp(2 * f0) + 1e-12) / (amp(f0) + 1e-12))


def render(model, f0=220.0, tension=0.5, airflow=0.0, omega=0.5,
           larynx_r=0.5, attack=0.0, n=16000, seed=0):
    torch.manual_seed(seed)
    t = lambda v: torch.tensor([v], dtype=torch.float32)
    with torch.no_grad():
        return model(n_samples=n, f0=t(f0), tension=t(tension),
                     airflow=t(airflow), omega=t(omega),
                     larynx_r=t(larynx_r), attack=t(attack)).numpy()[0]


def test_pulse_shape():
    model = DifferentiableGlottalModel(sample_rate=SR)
    print('B3: Ra (tension) 扫描 — 脉冲宽度/质心')
    widths, cents = [], []
    for tn in [0.0, 0.25, 0.5, 0.75, 1.0]:
        y = render(model, tension=tn, seed=3)
        # FWHM of max pulse within first 2 periods
        T0 = SR / 220
        seg = y[:int(2 * T0)]
        pk = int(np.argmax(np.abs(seg)))
        half = np.abs(seg[pk]) / 2
        l = pk
        while l > 0 and abs(seg[l]) > half:
            l -= 1
        r = pk
        while r < len(seg) - 1 and abs(seg[r]) > half:
            r += 1
        widths.append(r - l)
        cents.append(spectrum_centroid(y))
        print(f'  tension={tn:.2f} (Ra={0.1+0.4*tn:.2f}): FWHM={r-l} samples '
              f'({(r-l)/SR*1000:.2f} ms), centroid={cents[-1]:.0f} Hz')
    width_monotonic = all(widths[i + 1] >= widths[i] - 2 for i in range(len(widths) - 1))

    print('B3: Re (omega) 扫描 — 频谱质心 (亮度)')
    cents_re = []
    for om in [0.0, 0.25, 0.5, 0.75, 1.0]:
        y = render(model, omega=om, seed=4)
        cents_re.append(spectrum_centroid(y))
        print(f'  omega={om:.2f} (Re={0.1+0.4*om:.2f}): centroid={cents_re[-1]:.0f} Hz')
    re_effect = (max(cents_re) - min(cents_re))

    print('B3: Rk (larynx) 扫描 — 关相衰减')
    slopes = []
    for lr in [0.0, 0.33, 0.66, 1.0]:
        y = render(model, larynx_r=lr, seed=5)
        T0 = SR / 220
        pk = int(np.argmax(np.abs(y[:int(T0)])))
        closing = np.abs(y[pk:pk + int(0.3 * T0)])
        logc = np.log(closing + 1e-10)
        slope = np.polyfit(np.arange(len(logc)), logc, 1)[0]
        slopes.append(slope)
        print(f'  larynx={lr:.2f} (Rk={0.1+0.3*lr:.2f}): closing slope={slope:.4f}')
    rk_effect = (slopes[0] - slopes[-1]) if slopes[0] > slopes[-1] else 0.0

    print('B3/E1-5: H2/H1 权限 (tension 全量程)')
    hs = []
    for tn in [0.0, 1.0]:
        y = render(model, tension=tn, seed=6)
        hs.append(h2h1_db(y, 220.0))
        print(f'  tension={tn}: H2/H1 = {hs[-1]:.2f} dB')
    h2h1_range = abs(hs[1] - hs[0])

    print('E1-3: MOS 预检用 τ 全量程扫描 WAV')
    import soundfile as sf
    os.makedirs('v3lf_precheck', exist_ok=True)
    for i, tn in enumerate(np.linspace(0, 1, 10)):
        y = render(model, tension=float(tn), seed=7)
        sf.write(f'v3lf_precheck/tau_{i}.wav', y, SR)
    peaks = [np.abs(render(model, tension=float(t), seed=8)).max()
             for t in np.linspace(0, 1, 5)]

    return {
        'width_monotonic': width_monotonic,
        're_centroid_range_hz': re_effect,
        'rk_slope_range': rk_effect,
        'h2h1_range_db': h2h1_range,
        'max_peak': float(max(peaks)),
    }


def test_continuity():
    """B2: LF 脉冲接合点连续度. 呼吸噪声(随机)隔离为 0 以测量脉冲本身 —
    判据针对 LF 波形接合, 不针对随机噪声的逐采样实现."""
    model = DifferentiableGlottalModel(sample_rate=SR)
    model._breath_noise = lambda b, n, d, dt: torch.zeros(b, n, device=d, dtype=dt)
    y = render(model, tension=0.5, seed=9, airflow=0.0)     # Ra = 0.3, pure pulse
    T0 = SR / 220.0
    Ra = 0.3
    j1 = int(Ra * T0)
    j2 = int(T0)
    scale = np.abs(y).max() + 1e-12
    d1 = abs(y[j1 - 1] - y[j1]) / scale
    d2 = abs(y[j2 - 1] - y[j2]) / scale
    print(f'B2: 开/关相连接点不连续度 = {d1:.2e} (峰值相对), 周期边界 = {d2:.2e}')
    ok = d1 < 1e-2 and d2 < 1e-1
    print(f'[{"PASS" if ok else "FAIL"}] 连续性 (阈值: 连接点 <1e-2·峰值, 周期边界 <0.1·峰值)')
    return ok, d1, d2


if __name__ == '__main__':
    res = test_pulse_shape()
    cont_ok, d1, d2 = test_continuity()
    print('\n--- 汇总 ---')
    print(f"Ra 脉冲宽度单调: {res['width_monotonic']}")
    print(f"Re 质心权限: {res['re_centroid_range_hz']:.0f} Hz")
    print(f"Rk 衰减斜率变化: {res['rk_slope_range']:.3f}")
    print(f"H2/H1 全量程: {res['h2h1_range_db']:.2f} dB (目标 >= 3 dB; 规格 6.1 期望 >= 10 dB)")
    print(f"最大峰值: {res['max_peak']:.3f} (要求 < 1.0)")
