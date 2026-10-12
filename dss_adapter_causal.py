"""DSS Adapter v3 (Project Causality) — Causal Graph Adapter (M3.2 root fix).

Implements the Action Guide (docs/architecture/Project_Causality_Action_Guide_v1.0.md) §5 spec
on top of the prototype from "docs/modules/M3.2_SpeechSynthesis/The ultimate solution to M3.2.md", with the
third-party review refinements adopted as decisions D-02/D-04/D-05:

  P1-01 CausalGraph          — learnable 6x6 adjacency, biological prior,
                               logits = logit(prior*0.8 + 0.1), sigmoid out.
  P1-02 CausalRouting        — 6 independent heads (Linear 6->128 -> GELU ->
                               Linear 128->1), per-head input masking
                               causal_x = x * A[:, i]; NO shared bottleneck
                               (the M3-001 root cause).
  P1-03 causal_jacobian_penalty — masked leakage penalty L_J = ||(1-A)⊙J||^2
                               computed with vector-Jacobian products (one
                               backward per output dim; D-04).
  P1-04 graph_regularization_loss — L_G = ||A||_1 + lambda_p ||A-A_bio||^2
                               (prior-aware sparsity, D-02/D-05).
  P1-05 causal_adapter_loss  — L = L_identity + lambda_J L_J + lambda_G L_G.

Interface compatibility: identical output dict keys / ranges / clamp semantics
as ControlAdapterV2 (dss_adapter_v2.py), so the frozen v6 DSP engine accepts
the adapter unmodified.

Matrix semantics (guide §5.1, prototype §1): rows = CONTROLS, columns =
OUTPUTS; A[control, output] = 1 means "control may influence output".
A_bio column 0 (f0) allows {f0, tension} -> f0; larynx/airflow/omega/attack
-> f0 are forbidden (the 232-cent / 47.9-cent / 25.2-cent M3.2 leak paths).

Detach-mask note (R-01): the penalty weight (1-A) is DETACHED by default so
the Jacobian term shapes the heads, not the graph — otherwise the penalty
rewards raising A on forbidden edges toward 1 (degenerate "everything
allowed" solution). The graph is shaped by the identity loss (through the
mask on inputs), sparsity, and the prior term; pass detach_mask=False for
the raw prototype behavior.
"""
import torch
import torch.nn as nn
import torch.nn.functional as F

from dss_config import F0_MIN, F0_MAX
from dss_adapter_v2 import scaled_softplus

# ---------------------------------------------------------------- constants
# Control axis names (graph rows, prototype ordering)
CONTROL_KEYS = ['f0', 'tension', 'airflow', 'larynx', 'omega', 'attack']
# Output dict keys (v6 engine interface, same as ControlAdapterV2.HEAD_KEYS)
OUTPUT_KEYS = ['f0', 'tension', 'airflow', 'larynx_r', 'resonance_omega', 'attack']

RANGES = [(F0_MIN, F0_MAX), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0),
          (0.0785, 1.1781), (0.0, 1.0)]

# Biological prior A_bio (Action Guide §5.1): A[control, output]
A_BIO = torch.tensor([
    # f0  tn  af  lr  om  at   (outputs ->)
    [1, 0, 0, 0, 0, 0],   # f0      control
    [1, 1, 0, 0, 1, 0],   # tension  (tension -> f0 allowed: biology)
    [0, 0, 1, 0, 0, 0],   # airflow  (airflow -> f0 FORBIDDEN: 47.9 cents)
    [0, 0, 0, 1, 0, 0],   # larynx   (larynx -> f0 FORBIDDEN: 232 cents)
    [0, 1, 0, 0, 1, 0],   # omega
    [0, 0, 1, 0, 0, 1],   # attack
], dtype=torch.float32)

INIT_CONFIDENCE = 0.8  # guide §5.1: logits = logit(prior*0.8 + 0.1)


# ---------------------------------------------------------------- P1-01
class CausalGraph(nn.Module):
    """Learnable causal adjacency matrix with a biological prior.

    A = sigmoid(logits), initialized so that prior edges sit at 0.9 and
    forbidden edges at 0.1 (soft graph). forward() returns the soft matrix;
    hard() returns the thresholded 0/1 structure (verification use).
    """

    def __init__(self, dim: int = 6, prior: torch.Tensor = None,
                 init_confidence: float = INIT_CONFIDENCE):
        super().__init__()
        prior = A_BIO if prior is None else prior
        assert prior.shape == (dim, dim), "prior must be [dim, dim]"
        self.register_buffer("prior", prior.clone())
        p = (prior * init_confidence + (1 - init_confidence) / 2).clamp(0.02, 0.98)
        self.logits = nn.Parameter(torch.logit(p))

    def forward(self) -> torch.Tensor:
        """Soft adjacency A in (0,1), shape [control, output]."""
        return torch.sigmoid(self.logits)

    def hard(self, threshold: float = 0.5) -> torch.Tensor:
        """Thresholded 0/1 adjacency (detached; structural verification)."""
        return (self.logits.detach().sigmoid() > threshold).float()


# ---------------------------------------------------------------- P1-02
class CausalRouting(nn.Module):
    """Causal Graph Adapter: per-head masked inputs, no shared bottleneck.

    forward(c) returns the v6-compatible dict {f0, tension, airflow,
    larynx_r, resonance_omega, attack} (scaled_softplus + clamp, same RANGES
    as ControlAdapterV2). forward_matrix(c) returns the stacked (B, 6)
    tensor used by the Jacobian penalty and identity loss.
    """

    def __init__(self, control_dim: int = 6, hidden_dim: int = 128):
        super().__init__()
        centers = torch.tensor([(lo + hi) / 2 for lo, hi in RANGES])
        scales = torch.tensor([(hi - lo) / 2 for lo, hi in RANGES])
        self.register_buffer("in_center", centers)
        self.register_buffer("in_scale", scales)
        self.graph = CausalGraph(control_dim)
        self.heads = nn.ModuleList([
            nn.Sequential(nn.Linear(control_dim, hidden_dim), nn.GELU(),
                          nn.Linear(hidden_dim, 1))
            for _ in range(control_dim)
        ])

    def _stack(self, c: torch.Tensor, A: torch.Tensor) -> torch.Tensor:
        xn = (c - self.in_center) / self.in_scale
        outs = []
        for i, head in enumerate(self.heads):
            causal_x = xn * A[:, i]          # guide §5.2: mask inputs per head
            outs.append(head(causal_x).squeeze(-1))
        y = torch.stack(outs, dim=-1)        # (B, 6) raw head outputs
        return self._map(y)

    @staticmethod
    def _map(y: torch.Tensor) -> torch.Tensor:
        """Raw head outputs -> engine parameter ranges (v2 semantics)."""
        cols = [
            scaled_softplus(y[:, 0], F0_MIN, F0_MAX, 0.32).clamp(F0_MIN, F0_MAX),
            scaled_softplus(y[:, 1], 0.0, 1.0).clamp(0.0, 1.0),
            scaled_softplus(y[:, 2], 0.0, 1.0).clamp(0.0, 1.0),
            scaled_softplus(y[:, 3], 0.0, 1.0).clamp(0.0, 1.0),
            scaled_softplus(y[:, 4], 0.0785, 1.1781).clamp(0.0785, 1.1781),
            scaled_softplus(y[:, 5], 0.0, 1.0).clamp(0.0, 1.0),
        ]
        return torch.stack(cols, dim=-1)

    def forward_matrix(self, c: torch.Tensor, hard: bool = False) -> torch.Tensor:
        A = self.graph.hard() if hard else self.graph()
        return self._stack(c, A)

    def forward(self, c: torch.Tensor, hard: bool = False) -> dict:
        y = self.forward_matrix(c, hard=hard)
        return {k: y[:, i] for i, k in enumerate(OUTPUT_KEYS)}


# ---------------------------------------------------------------- P1-03
def jacobian_vjp(controls: torch.Tensor, outputs: torch.Tensor,
                 create_graph: bool = True) -> torch.Tensor:
    """Full input-Jacobian via vector-Jacobian products (D-04).

    Returns J of shape (B, out_dim, in_dim) with J[b, i, j] = dy_i/dx_j.
    One backward per output dim (6 for DSS) — memory-light, no giant
    functional.jacobian tensor.
    """
    rows = []
    for i in range(outputs.shape[-1]):
        go = torch.zeros_like(outputs)
        go[:, i] = 1.0
        g = torch.autograd.grad(outputs, controls, grad_outputs=go,
                                create_graph=create_graph,
                                retain_graph=True)[0]
        rows.append(g)
    return torch.stack(rows, dim=1)


def causal_jacobian_penalty(controls: torch.Tensor, outputs: torch.Tensor,
                            A: torch.Tensor, ranges=None,
                            detach_mask: bool = True) -> torch.Tensor:
    """Masked Jacobian leakage penalty L_J = ||(1-A)⊙J||^2 (guide §5.3/§F).

    controls: (B, 6) WITH requires_grad; outputs: (B, 6) computed from them.
    A: soft adjacency [control, output]; the penalty matrix is indexed
    [output, control] so the mask is (1 - A.T).
    ranges: per-dim (lo, hi); Jacobian entries are normalized by the input
    half-range so all 6 dims contribute on a comparable scale (v2 convention).
    """
    J = jacobian_vjp(controls, outputs, create_graph=True)
    if ranges is not None:
        scale = torch.tensor([(hi - lo) / 2 for lo, hi in ranges],
                             device=controls.device, dtype=J.dtype)
        J = J / scale.view(1, 1, -1)
    forbidden = (1.0 - A.t()).unsqueeze(0).to(J.dtype)
    # A6 self-ownership: the diagonal is ALWAYS allowed. With the soft graph
    # the raw formula leaves a 1-A[i,i]=0.1 residue on the diagonal that
    # penalizes the required self-sensitivity — excluded explicitly.
    n = forbidden.shape[-1]
    eye = torch.eye(n, dtype=torch.bool, device=forbidden.device).unsqueeze(0)
    forbidden = forbidden.masked_fill(eye, 0.0)
    if detach_mask:
        forbidden = forbidden.detach()
    return (J ** 2 * forbidden).mean()


def causal_jacobian_matrix(controls: torch.Tensor, outputs: torch.Tensor,
                           ranges=None) -> torch.Tensor:
    """Detached Jacobian (B, out, in) for post-hoc leakage inspection."""
    J = jacobian_vjp(controls, outputs, create_graph=False)
    if ranges is not None:
        scale = torch.tensor([(hi - lo) / 2 for lo, hi in ranges],
                             device=controls.device, dtype=J.dtype)
        J = J / scale.view(1, 1, -1)
    return J.detach()


def inspect_leakage(adapter: 'CausalRouting', controls: torch.Tensor,
                    ranges=None) -> torch.Tensor:
    """Batch-mean |J| matrix [output, control] (prototype §7, P2-04 use)."""
    c = controls.clone().requires_grad_(True)
    out = adapter.forward_matrix(c)
    J = causal_jacobian_matrix(c, out, ranges=ranges)
    return J.abs().mean(dim=0)


# ---------------------------------------------------------------- P1-04
def graph_regularization_components(A: torch.Tensor,
                                    A_bio: torch.Tensor) -> dict:
    return {"sparsity": A.abs().mean(),
            "prior": F.mse_loss(A, A_bio.to(A.dtype))}


def graph_regularization_loss(A: torch.Tensor, A_bio: torch.Tensor,
                              lambda_prior: float = 0.5) -> torch.Tensor:
    """L_G = ||A||_1 + lambda_p * ||A - A_bio||^2 (review refinement, D-02).

    Sparsity discourages 'everything affects everything'; the prior MSE keeps
    the graph near biophysical common sense (blocks e.g. attack -> formant
    shortcuts). lambda_p decays over training so unknown-but-valid biology
    can still be discovered (D-05).
    """
    comp = graph_regularization_components(A, A_bio)
    return comp["sparsity"] + lambda_prior * comp["prior"]


# ---------------------------------------------------------------- P1-05
def causal_adapter_loss(prediction: torch.Tensor, target: torch.Tensor,
                        controls: torch.Tensor, A: torch.Tensor,
                        A_bio: torch.Tensor = None,
                        lambda_j: float = 0.1, lambda_g: float = 0.001,
                        lambda_p: float = 0.5, ranges=None,
                        detach_mask: bool = True) -> dict:
    """Full Project Causality objective (guide §5.4/§F).

    L = L_identity + lambda_J * L_J + lambda_G * (||A||_1 + lambda_p ||A-A_bio||^2)

    identity is range-normalized MSE between prediction (B, 6, engine-scale)
    and target (B, 6, control-scale) so all 6 heads weigh equally (A4).
    Returns a dict of scalar tensors: total / identity / jacobian / graph.
    """
    A_bio = A_BIO if A_bio is None else A_bio
    identity = (((prediction - target) /
                 torch.tensor([(hi - lo) / 2 for lo, hi in ranges],
                              device=prediction.device, dtype=prediction.dtype))
                ** 2).mean()
    jac = causal_jacobian_penalty(controls, prediction, A, ranges=ranges,
                                  detach_mask=detach_mask)
    graph = graph_regularization_loss(A, A_bio, lambda_prior=lambda_p)
    total = identity + lambda_j * jac + lambda_g * graph
    return {"total": total, "identity": identity, "jacobian": jac,
            "graph": graph}
