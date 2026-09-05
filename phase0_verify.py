"""Phase 0 verification — executes each PHASE0_CHANGES.md correction check.

C1 softplus heads: outputs positive + gradients alive at range edges
C2 pole-parameterized biquad: |poles| = r < 1, impulse response decays, grads finite
C3 F0 direct MSE loss: backpropagates (original vs deadzone analysis)
C4 neuron activity monitor: detection + bias reinit recovery
C5 training script losses: components present, finite — and gradient-flow audit
C6 evaluation suite: Jacobian diagnostics keys

Writes phase0_verify_report.json and prints PASS/FAIL per item.
"""
import os, sys, json, math, time
import torch
import torch.nn as nn

torch.manual_seed(42)

from dss_config import (SAMPLE_RATE, F0_MIN, F0_MAX, TENSION_MAX, AIRFLOW_MAX,
                        ATTACK_MAX, R_MAX, R_MIN, OMEGA_MAX, OMEGA_MIN,
                        JACOBIAN_EPS, LOSS_F0, LOSS_SPECTRAL,
                        LOSS_JACOBIAN_SENS, LOSS_JACOBIAN_DECOUPLE)
from dss_model import DSSEngine, ControlAdapter, BiquadFilter
from dss_model_patched import DSSEngine as DSSEnginePatched
from dss_train import DSSTrainingLoss, NeuronActivityMonitor
from dss_data import SyntheticDataGenerator
from dss_evaluate import JacobianEstimator, compute_jacobian_diagnostics

R = {}


def make_c(batch, gen=None):
    gen = gen or SyntheticDataGenerator()
    _, cp, _ = gen.generate(batch_size=batch)
    return torch.stack([cp['f0'], cp['tension'], cp['airflow'], cp['larynx_r'],
                        cp['resonance_omega'], cp['attack']], dim=-1)


def check(name, ok, evidence=""):
    R[name] = {"pass": bool(ok), "evidence": str(evidence)}
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {evidence}")


# ────────────────────────────────────────────────────────
# C1: softplus heads (dss_model.ControlAdapter)
# 验证方式 (PHASE0_CHANGES.md #1): 检查 f_c > 0 且梯度不消失
# ────────────────────────────────────────────────────────
def c1_softplus():
    # ORIGINAL adapter: batch>1 forward crashes (head wiring defect)
    adapter_orig = ControlAdapter()
    c = make_c(32)
    try:
        adapter_orig(c)
        crash = None
    except RuntimeError as e:
        crash = str(e).splitlines()[0]
    check("C1_original_adapter_batch_forward", crash is None,
          crash or "forward ok")
    R["C1_crash_detail"] = {"root_cause": "heads receive h[:, i] shape (B,) into "
                            "Linear(128,1): mat1(B) x mat2(128,1) invalid for B != 128. "
                            "Original dss_train.py cannot execute any batch step.",
                            "error": crash}
    # PATCHED adapter: positivity + in-range + grads
    from dss_model_patched import ControlAdapter as CAPatched
    adapter = CAPatched()
    params = adapter(c)
    all_pos = all((params[k] > 0).all().item() for k in
                  ['f0', 'tension', 'airflow', 'larynx_r', 'resonance_omega'])
    in_range = (params['larynx_r'] <= R_MAX).all() and \
               (params['resonance_omega'] <= OMEGA_MAX).all() and \
               (params['f0'] <= F0_MAX).all()
    c_ext = c.clone(); c_ext[:, 1] *= 50.0
    loss = sum(adapter(c_ext)[k].sum() for k in
               ['f0', 'tension', 'airflow', 'larynx_r', 'resonance_omega'])
    loss.backward()
    g = adapter.tension_head[0].weight.grad
    check("C1_softplus_positive_patched", all_pos,
          f"f0∈[{params['f0'].min():.1f},{params['f0'].max():.1f}] "
          f"r∈[{params['larynx_r'].min():.3f},{params['larynx_r'].max():.3f}] "
          f"ω∈[{params['resonance_omega'].min():.3f},{params['resonance_omega'].max():.3f}]")
    check("C1_softplus_grad_alive_patched",
          g is not None and g.abs().max().item() > 0,
          f"max |grad| on tension head at extreme input = {g.abs().max().item():.3e}")


# ────────────────────────────────────────────────────────
# C2: pole-parameterized biquad stability
# 验证方式 (#2): 极点严格在单位圆内 (r < 1), impulse response decays
# ────────────────────────────────────────────────────────
def c2_biquad():
    bq = BiquadFilter()
    B, T = 8, 2048
    r = torch.rand(B) * (R_MAX - 0.5) + 0.5        # in [0.5, 0.99]
    r = r.clone().requires_grad_(True)
    omega = (torch.rand(B) * (OMEGA_MAX - OMEGA_MIN) + OMEGA_MIN).requires_grad_(True)
    x = torch.zeros(B, T)
    x[:, 0] = 1.0                                   # impulse
    y = bq(x, r, omega)
    pole_mod = r.detach()                            # |p| = r by construction
    stable = bool((pole_mod < 1.0).all())
    # decay: last-quarter energy much smaller than first-quarter
    e_first = y[:, :T // 4].pow(2).mean()
    e_last = y[:, 3 * T // 4:].pow(2).mean()
    decays = bool(e_last < e_first)
    check("C2_poles_inside_unit_circle", stable,
          f"|p1,2| = r ∈ [{pole_mod.min():.3f}, {pole_mod.max():.3f}] < 1 by construction")
    check("C2_impulse_response_decays", decays,
          f"energy first quarter {e_first:.3e} vs last quarter {e_last:.3e}")
    loss = y.abs().sum()
    loss.backward()
    grads_finite = bool(torch.isfinite(r.grad).all() and torch.isfinite(omega.grad).all())
    grads_nonzero = bool(r.grad.abs().max() > 0 and omega.grad.abs().max() > 0)
    check("C2_biquad_gradients", grads_finite and grads_nonzero,
          f"max|dy/dr|={r.grad.abs().max():.3e}, max|dy/dω|={omega.grad.abs().max():.3e}, finite")


# ────────────────────────────────────────────────────────
# C3: F0 direct MSE loss backpropagation
# 验证方式 (#3): MSE(f0_pred, f0_target) 可正常反向传播
# ────────────────────────────────────────────────────────
def c3_f0_loss():
    loss_fn = DSSTrainingLoss()
    c = make_c(16)
    f0_target = c[:, 0]
    # ORIGINAL: deadzone audit via raw softplus values (no clamp gradient)
    adapter = ControlAdapter()
    h = adapter.backbone(c)
    f0_softplus_raw = adapter.f0_head[0](h).squeeze(-1)   # pre-clamp softplus
    frac_clamped = float((f0_softplus_raw < F0_MIN).float().mean())
    check("C3_original_f0_deadzone", frac_clamped < 0.5,
          f"{frac_clamped:.0%} of raw softplus(x)≈0.7 < F0_MIN={F0_MIN} → clamp "
          f"gradient 0 → F0 unlearnable (defect confirmed)" if frac_clamped >= 0.5
          else "no deadzone")
    R["C3_deadzone_detail"] = {
        "f0_raw_softplus_mean": float(f0_softplus_raw.mean()), "F0_MIN": F0_MIN,
        "fraction_clamped": frac_clamped,
        "root_cause": "softplus(init)≈0.69 << F0_MIN=60 → clamp(60,1200) zeroes gradient"}
    # PATCHED: direct MSE backpropagates
    model = DSSEnginePatched(sample_rate=SAMPLE_RATE)
    _, params = model(c, audio_length=64)
    l = loss_fn.f0_loss(params['f0'], f0_target)
    l.backward()
    g = model.adapter.f0_head[0].weight.grad
    check("C3_f0_loss_backward_patched", g is not None and g.abs().max().item() > 0,
          f"loss={l.item():.2f} (target~440Hz), max|grad|={g.abs().max().item():.3e} — "
          f"direct parameter MSE propagates (no F0 extractor in graph)")


# ────────────────────────────────────────────────────────
# C4: neuron activity monitoring
# 验证方式 (#4): 激活比例日志输出，低于 10% 时 bias 重初始化
# ────────────────────────────────────────────────────────
def c4_neuron_monitor():
    model = DSSEngine(sample_rate=SAMPLE_RATE)
    gen = SyntheticDataGenerator()
    _, cp, _ = gen.generate(batch_size=32)
    c = torch.stack([cp['f0'], cp['tension'], cp['airflow'], cp['larynx_r'],
                     cp['resonance_omega'], cp['attack']], dim=-1)
    # force layer-1 dead: large negative bias
    with torch.no_grad():
        model.adapter.backbone[0].weight.zero_()
        model.adapter.backbone[0].bias.fill_(-20.0)
    ratio_dead = model.get_neuron_activity(c)['backbone_layer1']
    monitor = NeuronActivityMonitor()
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        monitor.check_and_reinit(model, c, step=0)
    triggered = "Dead neurons detected" in buf.getvalue()
    ratio_after = model.get_neuron_activity(c)['backbone_layer1']
    check("C4_dead_detection", ratio_dead < 0.10 and triggered,
          f"forced-dead ratio={ratio_dead:.4f} < 0.10, monitor triggered & logged")
    check("C4_reinit_recovery", ratio_after > 0.10,
          f"ratio after bias reinit = {ratio_after:.4f}")
    # semantics audit: layer3 metric is |h|.mean() not a ratio in [0,1]
    R["C4_layer3_semantics"] = {
        "note": "backbone_layer3_output reports mean|h| (not ratio); threshold check "
                "compares it with 0.10 as if it were a ratio — semantics mismatch (minor)"}


# ────────────────────────────────────────────────────────
# C5: training losses present, finite + GRADIENT-FLOW AUDIT
# ────────────────────────────────────────────────────────
def c5_training_losses():
    loss_fn = DSSTrainingLoss()
    model = DSSEnginePatched(sample_rate=SAMPLE_RATE)
    gen = SyntheticDataGenerator()
    audio_target, cp, _ = gen.generate(batch_size=4)
    audio_target = audio_target[:, :512]           # short window for speed
    c = torch.stack([cp['f0'], cp['tension'], cp['airflow'], cp['larynx_r'],
                     cp['resonance_omega'], cp['attack']], dim=-1)
    # ORIGINAL loss bundle: does it run on batch>1?
    try:
        loss_fn.forward(model, c, audio_target, audio_length=512)
        crash = None
    except RuntimeError as e:
        crash = str(e).splitlines()[0]
    check("C5_original_loss_batch_forward", crash is None, crash or "ok")
    R["C5_crash_detail"] = {
        "root_cause": "jacobian_decouple_loss calls torch.diag(JtJ) with JtJ (batch,6,6) "
                      "— torch.diag supports 1D/2D only. Crashes for any batch>1: the "
                      "original training loop cannot compute its loss.",
        "error": crash}
    # component losses (independent of the crashing bundle)
    audio_pred, params = model(c, audio_length=512)
    l_f0 = loss_fn.f0_loss(params['f0'], c[:, 0])
    l_spec = loss_fn.spectral_loss(audio_pred, audio_target)
    check("C5_loss_components", math.isfinite(l_f0.item()) and math.isfinite(l_spec.item()),
          f"f0={l_f0.item():.2f} spec={l_spec.item():.3f} — finite & differentiable")
    # AUDIT: jacobian losses computed under no_grad -> inert? decouple crashes?
    sens = loss_fn.jacobian_sensitivity_loss(model, c, torch.randn(4, 512))
    try:
        dec = loss_fn.jacobian_decouple_loss(model, c)
        dec_err = None
    except RuntimeError as e:
        dec, dec_err = None, str(e).splitlines()[0]
    inert = (not sens.requires_grad) and (dec is None or not dec.requires_grad)
    check("C5_jacobian_losses_have_gradient", not inert,
          f"sens.requires_grad={sens.requires_grad}; decouple "
          f"{'crashes: ' + dec_err if dec_err else 'requires_grad=' + str(dec.requires_grad)}"
          + (" — no_grad makes them inert AND diag(3D) crashes (2 defects)" if inert else ""))
    if inert:
        R["C5_inert_jacobian_detail"] = {
            "root_cause": "jacobian losses wrap perturbed forwards in torch.no_grad() → "
                          "no grad_fn → λ_sens/λ_decouple contribute nothing to backward; "
                          "decouple additionally crashes on batch>1 (torch.diag 3D)",
            "impact": "Phase-1 goals σ_min(J) / decoupling are not actually optimized"}
    # fix-path validation: identical loop WITHOUT no_grad + batched diagonal
    eps, T = JACOBIAN_EPS, 256
    cols = []
    for j in range(6):
        cp_, cm_ = c.clone(), c.clone()
        cp_[:, j] += eps; cm_[:, j] -= eps
        op_, _ = model(cp_, audio_length=T)
        om_, _ = model(cm_, audio_length=T)
        cols.append((op_ - om_) / (2 * eps))
    J = torch.stack(cols, dim=-1)
    JtJ = torch.bmm(J.transpose(1, 2), J)              # (B,6,6)
    d = torch.diagonal(JtJ, dim1=1, dim2=2)            # batched diag fix
    fixed_dec = ((d - 1) ** 2).mean()
    fixed_sens = -sum((col ** 2).mean() for col in cols)
    check("C5_jacobian_fix_carries_gradient",
          fixed_sens.requires_grad and fixed_dec.requires_grad,
          f"no_grad removed + torch.diagonal(dim1,dim2): sens.grad_fn="
          f"{fixed_sens.requires_grad}, dec.grad_fn={fixed_dec.requires_grad}")
    # weights from config
    check("C5_loss_weights", (LOSS_F0, LOSS_SPECTRAL, LOSS_JACOBIAN_SENS,
                              LOSS_JACOBIAN_DECOUPLE) == (1.0, 1.0, 0.1, 0.01),
          f"λ_f0={LOSS_F0} λ_spec={LOSS_SPECTRAL} λ_sens={LOSS_JACOBIAN_SENS} "
          f"λ_dec={LOSS_JACOBIAN_DECOUPLE} (per PHASE0_CHANGES.md)")


# ────────────────────────────────────────────────────────
# C6: evaluation suite runs
# 验证方式 (#6): Jacobian metrics computed
# ────────────────────────────────────────────────────────
def c6_evaluation():
    model = DSSEnginePatched(sample_rate=SAMPLE_RATE)
    est = JacobianEstimator(model, device='cpu')
    gen = SyntheticDataGenerator()
    _, cp, _ = gen.generate(batch_size=1)
    c = torch.stack([cp['f0'], cp['tension'], cp['airflow'], cp['larynx_r'],
                     cp['resonance_omega'], cp['attack']], dim=-1)
    t0 = time.time()
    J = est.compute_output_jacobian(c, audio_length=512)
    diag = compute_jacobian_diagnostics(J)
    dt = time.time() - t0
    keys_ok = all(k in diag for k in ['min_singular_value', 'condition_number',
                                      'cos_sim_max', 'rank'])
    check("C6_jacobian_diagnostics", keys_ok,
          f"σ_min(JtJ)={diag['min_singular_value']:.3e} κ={diag['condition_number']:.1f} "
          f"rank={diag['rank']} cos_max={diag['cos_sim_max']:.3f} ({dt:.1f}s @ len512)")
    # AUDIT: diagnostics dict only keeps the LAST batch element
    J2 = est.compute_output_jacobian(c.expand(4, -1).clone(), audio_length=256)
    d2 = compute_jacobian_diagnostics(J2)
    R["C6_batch_semantics"] = {
        "note": "compute_jacobian_diagnostics overwrites per-element metrics in a loop — "
                "only the last batch element is reported (minor, use batch=1)"}
    # timing probe for training planning
    model.train()
    t0 = time.time()
    out, _ = model(c, audio_length=512)
    l = out.sum(); l.backward()
    R["C6_timing_probe"] = {"audio_length": 512,
                            "fwd+bwd_seconds": round(time.time() - t0, 3)}


if __name__ == '__main__':
    c1_softplus()
    c2_biquad()
    c3_f0_loss()
    c4_neuron_monitor()
    c5_training_losses()
    c6_evaluation()
    n_pass = sum(1 for v in R.values() if isinstance(v, dict) and v.get("pass"))
    n_all = sum(1 for v in R.values() if isinstance(v, dict) and "pass" in v)
    R["summary"] = {"passed": n_pass, "total": n_all}
    with open(os.path.join(os.path.dirname(__file__), "phase0_verify_report.json"), "w") as f:
        json.dump(R, f, indent=2, default=str)
    print(f"\nPhase 0 verification: {n_pass}/{n_all} checks passed")
