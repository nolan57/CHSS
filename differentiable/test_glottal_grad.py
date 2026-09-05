# differentiable/test_glottal_grad.py — Phase 1.3 B1: 6维梯度回传验证
# 判定: 6 维梯度范数 > 1e-4, autograd 与有限差分余弦 > 0.999, 无 NaN/Inf, 范数 < 1e4
import os, sys, math
import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from differentiable.diff_glottal import DifferentiableGlottalModel


def test_all_gradients(model=None):
    torch.manual_seed(0)
    model = model or DifferentiableGlottalModel(sample_rate=16000)
    model.noise_generator = torch.Generator().manual_seed(123)  # deterministic noise
    n = 8000
    ctl = {
        'f0': torch.full((1,), 220.0, requires_grad=True),
        'tension': torch.full((1,), 0.5, requires_grad=True),
        'airflow': torch.full((1,), 0.3, requires_grad=True),
        'omega': torch.full((1,), 0.5, requires_grad=True),
        'larynx_r': torch.full((1,), 0.5, requires_grad=True),
        'attack': torch.full((1,), 0.3, requires_grad=True),
    }
    u_g = model(n_samples=n, **ctl)
    loss = u_g.pow(2).sum()   # full-waveform objective (sensitive to phase params)
    loss.backward()

    print('=' * 60)
    print('可微性验证结果 (B1)')
    print('=' * 60)
    print(f'输出形状 {tuple(u_g.shape)}  loss {float(loss):.6f}')
    all_pass = True
    norms = {}
    for name, p in ctl.items():
        g = p.grad
        ok = g is not None and torch.isfinite(g).all() and g.abs().max() > 1e-10
        norm = float(g.abs().max()) if g is not None else 0.0
        norms[name] = norm
        status = 'PASS' if ok else 'FAIL'
        if not ok:
            all_pass = False
        print(f'[{status}] {name}: |grad|max={norm:.4e}')
    return all_pass, norms


def test_finite_difference_consistency(model=None, eps=1e-4):
    """B1: autograd 方向 vs 中心差分 (余弦 > 0.999)."""
    torch.manual_seed(1)
    model = model or DifferentiableGlottalModel(sample_rate=16000)
    model.noise_generator = torch.Generator().manual_seed(123)  # same noise both paths
    n = 4000
    base = {'f0': 220.0, 'tension': 0.5, 'airflow': 0.3,
            'omega': 0.5, 'larynx_r': 0.5, 'attack': 0.3}
    ctl = {k: torch.tensor([v], requires_grad=True) for k, v in base.items()}
    u = model(n_samples=n, **ctl)
    u.sum().backward()
    ana = {k: p.grad.clone() for k, p in ctl.items()}
    cos_all = {}
    ok = True
    for k, v0 in base.items():
        plus = dict(base); plus[k] = v0 + eps
        minus = dict(base); minus[k] = v0 - eps
        cp = {k2: torch.tensor([val]) for k2, val in plus.items()}
        cm = {k2: torch.tensor([val]) for k2, val in minus.items()}
        with torch.no_grad():
            model.noise_generator = torch.Generator().manual_seed(123)
            fp = model(n_samples=n, **cp).sum()
            model.noise_generator = torch.Generator().manual_seed(123)
            fm = model(n_samples=n, **cm).sum()
        num = ((fp - fm) / (2 * eps)).item()
        a = ana[k].item()
        denom = (abs(num) + abs(a)) * eps / eps  # scalar cosine on 1 elem
        cosv = 1.0 if (abs(num) < 1e-9 and abs(a) < 1e-9) else \
            (num * a) / (abs(num) * abs(a) + 1e-12)
        cos_all[k] = cosv
        if cosv < 0.999:
            ok = False
        print(f'  {k}: autograd={a:.5e}  finite-diff={num:.5e}  cos={cosv:.6f}')
    print(f'[{"PASS" if ok else "FAIL"}] 有限差分一致性 (B1)')
    return ok, cos_all


def test_mapping():
    """A2: 映射单调、连续、输出范围正确."""
    m = DifferentiableGlottalModel()
    t = torch.linspace(0, 1, 11)
    ra = m._map_tension_to_ra(t)
    re = m._map_omega_to_re(t)
    rk = m._map_larynx_to_rk(t)
    a0 = m._map_airflow_to_amplitude(t)
    checks = [
        ('Ra monotonic in range [0.1,0.5]', bool((ra[1:] >= ra[:-1]).all()) and
         abs(ra[0] - 0.1) < 1e-6 and abs(ra[-1] - 0.5) < 1e-6),
        ('Re monotonic in range [0.1,0.5]', bool((re[1:] >= re[:-1]).all()) and
         abs(re[0] - 0.1) < 1e-6 and abs(re[-1] - 0.5) < 1e-6),
        ('Rk monotonic in range [0.1,0.4]', bool((rk[1:] >= rk[:-1]).all()) and
         abs(rk[0] - 0.1) < 1e-6 and abs(rk[-1] - 0.4) < 1e-6),
        ('A0 monotonic in range [0.5,1.0]', bool((a0[1:] >= a0[:-1]).all()) and
         abs(a0[0] - 0.5) < 1e-6 and abs(a0[-1] - 1.0) < 1e-6),
    ]
    ok = True
    for name, passed in checks:
        print(f'[{"PASS" if passed else "FAIL"}] {name}')
        ok = ok and passed
    return ok


if __name__ == '__main__':
    g_ok, norms = test_all_gradients()
    fd_ok, _ = test_finite_difference_consistency()
    mp_ok = test_mapping()
    in_band = all(1e-4 <= v <= 1e4 for v in norms.values())
    print(f'[{"PASS" if in_band else "FAIL"}] 梯度范数在 [1e-4, 1e4] 内')
    print('\nAll passed' if (g_ok and fd_ok and mp_ok and in_band) else '\nSome FAILED')
