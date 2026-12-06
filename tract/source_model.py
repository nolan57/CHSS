# -*- coding: utf-8 -*-
"""Source-layer model protocol + registry (FE-SRC-01 / SRC-2026-12, Phase 0).

Authority:
  * Freeze exception FE-SRC-01 and experiment identity SRC-2026-12:
    docs/design/DSS_Source_Layer_Unfreeze_DR_2026-12-06.md (rev2, APPROVED)
  * Instrument layering + "no simultaneous new LF + cycle-variation + noise
    mechanisms": docs/design/DSS_Source_Filter_Rendering_Quality_Audit_Study_DR_2026-10-24.md
    (principal ruling 2026-10-24, items 1/2/4)
  * Residual-only discipline (identity/F0/formant/boundary stay in the physics
    chain): docs/design/DSS_DR2_Constrained_Learning_Residual_DR_2026-10-25.md s1

What this module is:
  A *bookkeeping* seam. It names the canonical LF-RD source as one registered
  implementation behind a protocol, so that future single-mechanism arms
  (SRC-B temporal structure, SRC-C noise phase) can be attached and compared
  without touching the waveguide, the geometry, or the renderer's default path.

What this module is NOT:
  * It changes no behaviour. `render_source(spec)` with the default name
    returns exactly what `lf_flow_f0t_rd(...)` returns (same object semantics:
    torch.float32 [1, n]); `verify_source_model.py` proves sample equality.
  * It contains no arm implementation. Arms are registered from their own
    modules under their own names and are NEVER active by default.
  * It is not imported by `kl_renderer.py`. Wiring an arm into the renderer is a
    separate, principal-approved phase (DR s3.1).

Registered names:
  * ``if_rd``          -- canonical `lf_flow_f0t_rd` (DEFAULT; production)
  * ``singer_config``  -- precedent adapter over `differentiable.singer_source`
                          (the TERMINATED arm-B seam; known, never active)

Fails closed: an unknown source name raises, it never falls back to a default
while pretending to have used the requested arm.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Mapping, Tuple

import numpy as np

DEFAULT_SOURCE = "if_rd"

#: Controls that belong to the seam, not to any source implementation.
_RESERVED_CONTROL_KEYS = frozenset({"f0_t_hz", "n_out", "sample_rate"})


@dataclass(frozen=True)
class SourceSpec:
    """Everything a source implementation is allowed to see.

    The spec deliberately carries no tract, formant, duration or boundary
    information: those belong to the physics chain (DR-2 s1), and a source
    model that could read them could start compensating for the tract.
    """

    f0_t_hz: Any              # scalar or length-n_out array-like (Hz)
    n_out: int
    sample_rate: int = 16000
    #: Implementation-specific controls (e.g. {"rd": 1.1, "aspiration": 0.02}).
    #: Forwarded verbatim, so the canonical adapter stays sample-exact.
    controls: Mapping[str, Any] = field(default_factory=dict)
    #: Free-form label for evidence (never interpreted by the seam).
    label: str = ""

    def __post_init__(self) -> None:
        if int(self.n_out) <= 0:
            raise ValueError("SourceSpec.n_out must be positive")
        if int(self.sample_rate) <= 0:
            raise ValueError("SourceSpec.sample_rate must be positive")
        bad = _RESERVED_CONTROL_KEYS.intersection(self.controls)
        if bad:
            raise ValueError(
                "SourceSpec.controls may not override seam keys: %s"
                % ", ".join(sorted(bad))
            )


class SourceModel:
    """Protocol: ``name`` plus ``__call__(spec) -> 1 x n_out signal``.

    Implementations must be deterministic given ``spec`` and must not mutate
    the spec. They may return a torch tensor or an ndarray; the seam does not
    coerce, so the canonical path keeps its exact dtype/layout.
    """

    name: str = ""

    def __call__(self, spec: SourceSpec) -> Any:  # pragma: no cover - protocol
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Canonical implementation (the only active one)
# ---------------------------------------------------------------------------
class LFRDSource(SourceModel):
    """The shipped LF-family source, unchanged: a thin pass-through."""

    name = "if_rd"

    def __call__(self, spec: SourceSpec) -> Any:
        from tract.source_interface import lf_flow_f0t_rd

        return lf_flow_f0t_rd(
            spec.f0_t_hz,
            spec.n_out,
            sample_rate=spec.sample_rate,
            **dict(spec.controls),
        )


class SingerConfigSource(SourceModel):
    """Precedent adapter over the TERMINATED arm-B seam (never default).

    Kept only so future experiments can name the precedent explicitly instead
    of re-inventing it. Requires a constant F0: the arm-B module has no F0(t)
    path (registered deferral, Study DR s11.3).
    """

    name = "singer_config"

    def __call__(self, spec: SourceSpec) -> Any:
        from differentiable.singer_source import singer_source_u16k

        f0_arr = np.asarray(spec.f0_t_hz, dtype=np.float64).reshape(-1)
        if f0_arr.size > 1 and not np.allclose(f0_arr, f0_arr[0]):
            raise ValueError(
                "singer_config requires constant F0 (arm-B had no F0(t) path)"
            )
        config = spec.controls.get("config")
        if config is None:
            raise ValueError("singer_config requires controls['config']")
        return singer_source_u16k(
            float(f0_arr[0]), int(spec.n_out), int(spec.sample_rate), config
        )


_KNOWN: Dict[str, SourceModel] = {
    "if_rd": LFRDSource(),
    "singer_config": SingerConfigSource(),
}

_ACTIVE: Dict[str, SourceModel] = {"if_rd": _KNOWN["if_rd"]}


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
def known_sources() -> Tuple[str, ...]:
    """Every implementation this build knows how to construct."""
    return tuple(sorted(_KNOWN))


def active_sources() -> Tuple[str, ...]:
    """Implementations that may be selected without an explicit activation."""
    return tuple(sorted(_ACTIVE))


def default_source_name() -> str:
    return DEFAULT_SOURCE


def register_source(model: SourceModel) -> str:
    """Register a new implementation (arms only; never auto-activating)."""
    name = getattr(model, "name", "")
    if not name or not isinstance(name, str):
        raise ValueError("a SourceModel must declare a non-empty string name")
    if name == DEFAULT_SOURCE:
        raise ValueError("the default source name %r is reserved" % DEFAULT_SOURCE)
    _KNOWN[name] = model
    return name


def activate_source(name: str) -> str:
    """Make a known implementation selectable by name.

    Activation is explicit, logged in evidence by the caller, and is still not
    the default: `DEFAULT_SOURCE` keeps pointing at the canonical path.
    """
    if name not in _KNOWN:
        raise KeyError(
            "unknown source %r; known: %s" % (name, ", ".join(known_sources()))
        )
    _ACTIVE[name] = _KNOWN[name]
    return name


def deactivate_source(name: str) -> str:
    if name == DEFAULT_SOURCE:
        raise ValueError("the default source cannot be deactivated")
    if name not in _ACTIVE:
        raise KeyError("source %r is not active" % name)
    del _ACTIVE[name]
    return name


def get_source(name: str = None) -> SourceModel:
    """Resolve a name to an implementation; fail closed on anything unknown."""
    if name is None:
        name = DEFAULT_SOURCE
    if name not in _ACTIVE:
        raise KeyError(
            "source %r is not active; active: %s (known: %s)"
            % (name, ", ".join(active_sources()), ", ".join(known_sources()))
        )
    return _ACTIVE[name]


def render_source(spec: SourceSpec, name: str = None) -> Any:
    """Render ``spec`` with the named (default: canonical) source."""
    if not isinstance(spec, SourceSpec):
        raise TypeError("render_source expects a SourceSpec, got %r" % type(spec))
    return get_source(name)(spec)


# ---------------------------------------------------------------------------
# Evidence helpers
# ---------------------------------------------------------------------------
def to_float64(u: Any) -> np.ndarray:
    """Detach/normalise any supported return type for measuring only."""
    if hasattr(u, "detach"):
        u = u.detach().cpu().numpy()
    return np.ascontiguousarray(np.asarray(u, dtype=np.float64))


def source_sha16(u: Any) -> str:
    """sha256_16 of the float64 sample stream (evidence pin)."""
    return hashlib.sha256(to_float64(u).tobytes()).hexdigest()[:16]