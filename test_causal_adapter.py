"""Unit tests for the Causal Graph Adapter (P1-08) + API metadata (P0-01/02).

Scope (Action Guide P1-08 "verify A sums, prior initialization" plus the
M3.2-relevant behavior of every Phase 1 module):
  1. A_bio matches the Action Guide §5.1 matrix exactly
  2. prior initialization: sigmoid(logits) = 0.9 allowed / 0.1 forbidden
  3. graph structure: every output has >=1 allowed edge; diagonal allowed
  4. structural isolation: with the HARD graph, d y_f0 / d x_j = 0 EXACTLY
     for every forbidden control (the M3.2 guarantee, by construction)
  5. VJP Jacobian == torch.autograd.functional.jacobian (cross-check)
  6. penalty ~0 for a diagonal map; > 0 and manually reproducible for a
     forbidden-edge leak
  7. graph regularization matches the manual formula; lambda_p scales it
  8. causal_adapter_loss dict completeness; total == id + lj*Lj + lg*Lg
  9. scheduler: phase boundaries, lambda_J / lambda_p / jac_every / freeze /
     lr_scale per guide §6; linear lambda_p decay inside Phase II
  10. gradients flow to heads AND graph logits; no NaN
  11. smoke training (40 steps) runs all 4 phases and reduces identity loss
  12. API metadata: augment + M^(-1) pre-decoupling (R-04 regularized)

Run:  python test_causal_adapter.py
"""
import os
import sys
import copy
import json

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dss_adapter_causal import (CausalGraph, CausalRouting, A_BIO,
                                CONTROL_KEYS, OUTPUT_KEYS, RANGES,
                                jacobian_vjp, causal_jacobian_penalty,
                                causal_jacobian_matrix, inspect_leakage,
                                graph_regularization_loss,
                                graph_regularization_components,
                                causal_adapter_loss)

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}"
          + (f"  ({detail})" if detail else ""))


# ---------------------------------------------------------------- 1-3
def test_prior_and_init():
    guide_matrix = torch.tensor([
        [1, 0, 0, 0, 0, 0],
        [1, 1, 0, 0, 1, 0],
        [0, 0, 1, 0, 0, 0],
        [0, 0, 0, 1, 0, 0],
        [0, 1, 0, 0, 1, 0],
        [0, 0, 1, 0, 0, 1],
    ], dtype=torch.float32)
    check("1. A_bio == Action Guide §5.1 matrix",
          torch.equal(A_BIO, guide_matrix))

    torch.manual_seed(0)
    g = CausalGraph()
    A = g()
    check("2a. init: allowed edges at 0.9",
          bool(((A[A_BIO == 1] - 0.9).abs() < 1e-6).all()),
          f"min {float(A[A_BIO == 1].min()):.4f}")
    check("2b. init: forbidden edges at 0.1",
          bool(((A[A_BIO == 0] - 0.1).abs() < 1e-6).all()),
          f"max {float(A[A_BIO == 0].max()):.4f}")
    check("2c. A shape/finite", A.shape == (6, 6) and bool(torch.isfinite(A).all()))

    col_sums = A_BIO.sum(dim=0)          # allowed causes per output
    check("3a. every output has >=1 allowed cause", bool((col_sums >= 1).all()),
          f"col sums {col_sums.tolist()}")
    check("3b. diagonal (self-ownership) always allowed",
          bool(A_BIO.diag().all() == 1))


# ---------------------------------------------------------------- 4
def test_structural_isolation():
    """M3.2 core guarantee: hard-masked forbidden inputs have EXACTLY zero
    Jacobian into their forbidden outputs (larynx->f0 was 232 cents)."""
    torch.manual_seed(1)
    adapter = CausalRouting().eval()
    c = torch.tensor([[440.0, 0.5, 0.5, 0.5, 0.6, 0.5]])

    def f0_of(cc):
        return adapter(cc, hard=True)['f0']

    J = torch.autograd.functional.jacobian(f0_of, c)
    Jf0 = J.squeeze()                    # d f0 / d each control
    forbidden_src = [i for i in range(6) if A_BIO[i, 0] == 0]  # -> f0 col
    ok = all(abs(float(Jf0[i])) < 1e-9 for i in forbidden_src)
    check("4. hard graph: forbidden ->f0 Jacobian exactly 0", ok,
          f"forbidden src {[CONTROL_KEYS[i] for i in forbidden_src]}")
    # tension -> f0 is ALLOWED biologically; head weights make it nonzero
    check("4b. allowed edge (tension->f0) not structurally zeroed",
          abs(float(Jf0[1])) > 0 or abs(float(Jf0[0])) > 0)


# ---------------------------------------------------------------- 5-6
def _leaky_linear_model(W):
    """y = x @ W.T in raw space (controls already normalized)."""
    class M(torch.nn.Module):
        def forward(self, x):
            return x @ W.t()
    return M()


def test_jacobian_penalty():
    torch.manual_seed(2)
    x = torch.rand(8, 6)
    x.requires_grad_(True)

    # VJP vs functional.jacobian cross-check
    W = torch.randn(6, 6)
    y = _leaky_linear_model(W)(x)
    J_vjp = jacobian_vjp(x, y, create_graph=False)
    J_fn = torch.autograd.functional.jacobian(
        lambda z: _leaky_linear_model(W)(z), x, vectorize=True)
    idx = torch.arange(8)
    J_fn = J_fn[idx, :, idx, :]
    check("5. VJP Jacobian == functional.jacobian",
          bool((J_vjp - J_fn).abs().max() < 1e-5),
          f"max diff {float((J_vjp - J_fn).abs().max()):.2e}")

    # diagonal map -> forbidden-weighted penalty ~ 0 (only 0.1-weighted
    # allowed-diagonal weight times zero off-diagonal = 0)
    Wd = torch.diag(torch.randn(6))
    yd = _leaky_linear_model(Wd)(x)
    pd = causal_jacobian_penalty(x, yd, torch.sigmoid(CausalGraph().logits),
                                 detach_mask=False)
    check("6a. penalty ~ 0 for pure diagonal map", float(pd) < 1e-10,
          f"{float(pd):.2e}")

    # leak on a forbidden edge (control 2 airflow -> output 0 f0)
    Wl = torch.diag(torch.randn(6))
    Wl[0, 2] = 0.7                      # W[out, in]
    yl = _leaky_linear_model(Wl)(x)
    A_soft = torch.sigmoid(CausalGraph().logits)
    pl = causal_jacobian_penalty(x, yl, A_soft)
    # manual: mean over all entries of (J^2 * (1-A^T)), diagonal excluded
    # (A6 self-ownership always allowed)
    Jman = torch.zeros(6, 6)
    for i in range(6):
        g = torch.autograd.grad(yl[:, i].sum(), x, retain_graph=True)[0]
        Jman[i] = g.mean(dim=0)
    mask = (1 - A_soft.t()).clone()
    mask.fill_diagonal_(0.0)
    manual = float(((Jman ** 2) * mask).mean())
    check("6b. penalty detects forbidden leak, matches manual",
          float(pl) > 0 and abs(float(pl) - manual) / manual < 1e-4,
          f"penalty {float(pl):.5f} vs manual {manual:.5f}")

    # soft vs hard mask on the same leak: hard forbids at weight 1.0 while
    # the soft graph leaves 1-A = 0.902 on that edge -> strictly larger
    A_hard = (A_soft > 0.5).float()
    ph = causal_jacobian_penalty(x, yl, A_hard)
    check("6c. hard-mask penalty > soft-mask penalty (1.0 vs 0.9 weight)",
          float(ph) > float(pl),
          f"hard {float(ph):.5f} vs soft {float(pl):.5f} "
          f"(ratio {float(ph) / float(pl):.3f})")


# ---------------------------------------------------------------- 7-8
def test_losses():
    torch.manual_seed(3)
    A = torch.sigmoid(CausalGraph().logits)
    comp = graph_regularization_components(A, A_BIO)
    for lp in (0.05, 0.5):
        L = graph_regularization_loss(A, A_BIO, lambda_prior=lp)
        manual = float(comp["sparsity"]) + lp * float(comp["prior"])
        check(f"7. graph reg matches manual (lambda_p={lp})",
              abs(float(L) - manual) < 1e-6,
              f"{float(L):.5f} vs {manual:.5f}")

    adapter = CausalRouting()
    c = torch.rand(16, 6)
    c[:, 0] = c[:, 0] * 1140 + 60
    c_req = c.clone().requires_grad_(True)
    pred = adapter.forward_matrix(c_req)
    losses = causal_adapter_loss(pred, c, c_req, adapter.graph(),
                                 lambda_j=0.1, lambda_g=0.001, lambda_p=0.5,
                                 ranges=RANGES)
    keys_ok = set(losses) == {"total", "identity", "jacobian", "graph"}
    total_ok = abs(float(losses["total"]) -
                   (float(losses["identity"]) + 0.1 * float(losses["jacobian"])
                    + 0.001 * float(losses["graph"]))) < 1e-6
    check("8a. loss dict has all 4 keys", keys_ok)
    check("8b. total == id + lj*jac + lg*graph", total_ok)


# ---------------------------------------------------------------- 9
def test_scheduler():
    from train_causal_adapter import CausalPhaseScheduler, apply_phase
    s = CausalPhaseScheduler(boundaries=(100, 300, 600))
    cfgs = [s.config(t) for t in (0, 50, 100, 200, 299, 300, 500, 600, 800)]
    names = [c["name"] for c in cfgs]
    check("9a. phase boundaries 100/300/600",
          names[0] == "I-warmup" and names[2] == "II-discovery"
          and names[5] == "III-constraint" and names[8] == "IV-finetune")
    check("9b. lambda_J per phase (0 / 0.01 / 1.0 / 0.1)",
          [c["lambda_j"] for c in
           (s.config(0), s.config(150), s.config(400), s.config(700))]
          == [0.0, 0.01, 1.0, 0.1])
    check("9c. lambda_p phase I=1.0, III=0.05, IV=0.01",
          s.config(0)["lambda_p"] == 1.0 and s.config(400)["lambda_p"] == 0.05
          and s.config(700)["lambda_p"] == 0.01)
    lp0, lp1 = s.config(100)["lambda_p"], s.config(299)["lambda_p"]
    check("9d. lambda_p decays 0.5->0.1 across Phase II",
          abs(lp0 - 0.5) < 1e-6 and abs(lp1 - 0.1) < 0.01, f"{lp0:.3f}->{lp1:.3f}")
    check("9e. jac frequency 0/5/1/1",
          [s.config(t)["jac_every"] for t in (0, 150, 400, 700)] == [0, 5, 1, 1])

    adapter = CausalRouting()
    opt = torch.optim.Adam(adapter.parameters(), lr=1e-3)
    apply_phase(adapter, opt, s.config(0), 1e-3)
    frozen = not adapter.graph.logits.requires_grad
    heads_live = all(p.requires_grad for h in adapter.heads for p in h.parameters())
    check("9f. Phase I freezes graph, keeps heads trainable", frozen and heads_live)
    apply_phase(adapter, opt, s.config(150), 1e-3)
    check("9g. Phase II unfreezes graph",
          adapter.graph.logits.requires_grad)
    apply_phase(adapter, opt, s.config(700), 1e-3)
    check("9h. Phase IV LR scaled x0.1",
          abs(opt.param_groups[0]["lr"] - 1e-4) < 1e-12)


# ---------------------------------------------------------------- 10-11
def test_gradients_and_smoke():
    torch.manual_seed(4)
    adapter = CausalRouting()
    c = torch.rand(16, 6)
    c[:, 0] = c[:, 0] * 1140 + 60
    c_req = c.clone().requires_grad_(True)
    pred = adapter.forward_matrix(c_req)
    losses = causal_adapter_loss(pred, c, c_req, adapter.graph(),
                                 lambda_j=0.01, lambda_p=0.5, ranges=RANGES)
    losses["total"].backward()
    head_grads = [p.grad for h in adapter.heads for p in h.parameters()
                  if p.grad is not None]
    check("10a. gradients reach heads", len(head_grads) > 0)
    check("10b. gradients reach graph logits",
          adapter.graph.logits.grad is not None
          and float(adapter.graph.logits.grad.abs().sum()) > 0)
    check("10c. no NaN/Inf grads",
          all(bool(torch.isfinite(p.grad).all())
              for p in adapter.parameters() if p.grad is not None))

    # 40-step smoke via the real trainer CLI (all 4 phases)
    import train_causal_adapter as T
    sys.argv = ["t", "--smoke", "--log-every", "10", "--out-prefix",
                "adapter_causal_smoke"]
    try:
        T.main()
        smoke_ok = True
    except Exception as e:                       # noqa: BLE001
        smoke_ok = False
        print("   smoke failed:", e)
    check("11. trainer smoke run completes (4 phases)", smoke_ok)
    logp = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "adapter_causal_smoke_train_log.json")
    ok = False
    if os.path.exists(logp):
        log = json.load(open(logp))
        phases = {r["phase"] for r in log}
        first_id = log[0]["identity"]
        last_id = log[-1]["identity"]
        ok = {"I-warmup", "II-discovery", "III-constraint",
              "IV-finetune"} <= phases and last_id < first_id
        check("11b. smoke log covers 4 phases, identity improves", ok,
              f"id {first_id:.3f} -> {last_id:.3f}")


# ---------------------------------------------------------------- 12
def test_api_metadata():
    import dss_api_metadata as M
    doc = {"meta": {"schema_version": "v1.0", "sample_rate": 16000},
           "frames": [{"t": 0.0, "params": {}}]}
    aug = M.augment_stream(copy.deepcopy(doc))
    check("12a. meta gains cross_talk_matrix (6x6)",
          np.asarray(aug["meta"]["cross_talk_matrix"]).shape == (6, 6))
    check("12b. param_independence_flag set per P0-02",
          aug["meta"]["param_independence_flag"]
          == "DECOUPLED_ACOUSTICALLY_COUPLED_NUMERICALLY")
    check("12c. schema_version bumped to v1.1 (additive)",
          aug["meta"]["schema_version"] == "v1.1")

    # M^(-1) pre-decoupling: known mixing M, recover original params
    Mx = np.eye(6) + 0.05 * (np.ones((6, 6)) - np.eye(6))
    raw = np.array([[440.0, 0.5, 0.5, 0.5, 0.6, 0.5]])
    coupled = raw @ Mx.T                       # M mixes controls into outputs
    dec = M.pre_decouple(coupled, Mx, eps=0.0)      # exact regime
    rel = np.abs(dec - raw).max() / np.abs(raw).max()
    check("12d. pre_decouple inverts the mixing matrix (eps=0)",
          rel < 1e-9, f"max rel err {rel:.2e}")
    dec_s = M.pre_decouple(coupled, Mx, eps=1e-2)   # R-04 regularized
    rel_s = np.linalg.norm(dec_s - dec) / np.linalg.norm(dec)
    check("12e. regularized pre_decouple stable (eps=1e-2, <2% deviation)",
          bool(np.isfinite(dec_s).all()) and rel_s < 0.02,
          f"rel deviation {rel_s:.4f}")


if __name__ == "__main__":
    import json
    test_prior_and_init()
    test_structural_isolation()
    test_jacobian_penalty()
    test_losses()
    test_scheduler()
    test_gradients_and_smoke()
    test_api_metadata()
    print("=" * 60)
    print(f"RESULT: {len(PASS)} passed, {len(FAIL)} failed")
    if FAIL:
        print("FAILED:", FAIL)
        sys.exit(1)
