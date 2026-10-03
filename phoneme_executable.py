# -*- coding: utf-8 -*-
"""phoneme_executable: PCA-3 — Component as executable articulation unit.

NOT a mini-renderer. Component generates **trajectory state**, Renderer makes audio.

    PhonemeComponent  — "who I am" (identity atom, frozen)
    ExecutionContext  — "under what conditions I am articulated"
    PhonemeState      — instantaneous articulation/source state S(t)
    PhonemeTrajectory — how S evolves over time (onset→stable→offset)
    Renderer          — trajectory → continuous waveform (external)

Hard rules:
  * Component NEVER outputs WAV
  * execute() returns PhonemeTrajectory only
  * F0 / speaker / register change ExecutionContext, NOT component_id
  * vibrato / emotion live on trajectory/context, not identity
  * continuous state — no per-phoneme wav concat

API (executable protocol):
  initialize(context) → PhonemeState
  plan(duration_ms, context) → PhonemeTrajectory
  step(state, dt, context) → PhonemeState
  transition(next_component, state, context) → PhonemeTrajectory
  validate(state) → PhysicalContract result
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from phoneme_component import (
    ArticulationSpec,
    PhonemeComponent,
    PhysicalContract,
    instantiate,
)


class Phase(str, Enum):
    ONSET = "onset"
    STABLE = "stable"
    TRANSITION = "transition"
    OFFSET = "offset"


@dataclass(frozen=True)
class ExecutionContext:
    """How to articulate now — not identity."""
    f0: float
    duration_ms: float = 200.0
    energy: float = 0.8
    register: str = "modal"          # modal | falsetto | chest | head
    speaker_id: str = "canonical"
    alpha: float = 0.0               # A12 residual budget (realization)
    context_left: Optional[str] = None
    context_right: Optional[str] = None
    # style axes — trajectory-owned, never Component fields
    vibrato_rate_hz: float = 0.0
    vibrato_depth_cents: float = 0.0
    breath: float = 0.0
    note: Optional[Mapping[str, Any]] = None   # musical score binding


@dataclass
class PhonemeState:
    """Instantaneous articulation/source state S(t)."""
    component_id: str
    phase: Phase
    t_ms: float
    geometry: Tuple[float, ...]          # a44
    f0: float
    energy: float
    articulation: Tuple[float, ...] = ()  # optional low-D articulator coords
    source: str = "voiced"                # voiced | fricated | silence | mixed
    alpha: float = 0.0
    register: str = "modal"

    def with_updates(self, **kw) -> "PhonemeState":
        d = {
            "component_id": self.component_id,
            "phase": self.phase,
            "t_ms": self.t_ms,
            "geometry": self.geometry,
            "f0": self.f0,
            "energy": self.energy,
            "articulation": self.articulation,
            "source": self.source,
            "alpha": self.alpha,
            "register": self.register,
        }
        d.update(kw)
        return PhonemeState(**d)


@dataclass
class PhonemeTrajectory:
    """How the phoneme is produced over time — input to Renderer, not WAV."""
    component_id: str
    duration_ms: float
    frames: List[PhonemeState]
    context: ExecutionContext
    kind: str = "steady"                 # steady | transition
    meta: Mapping[str, Any] = field(default_factory=dict)

    def geometry_series(self) -> np.ndarray:
        return np.stack([np.asarray(f.geometry, dtype=np.float64) for f in self.frames])

    def f0_series(self) -> np.ndarray:
        return np.asarray([f.f0 for f in self.frames], dtype=np.float64)

    def phase_timeline(self) -> List[Tuple[str, float, float]]:
        """[(phase, t0_ms, t1_ms), ...] merged runs."""
        out = []
        if not self.frames:
            return out
        cur = self.frames[0].phase
        t0 = self.frames[0].t_ms
        for fr in self.frames[1:]:
            if fr.phase != cur:
                out.append((cur.value, t0, fr.t_ms))
                cur = fr.phase
                t0 = fr.t_ms
        out.append((cur.value, t0, self.frames[-1].t_ms))
        return out


class ExecutablePhoneme:
    """Component as executable articulation unit (not a renderer)."""

    def __init__(self, component: PhonemeComponent,
                 frame_ms: float = 10.0,
                 onset_frac: float = 0.15,
                 offset_frac: float = 0.15):
        self.component = component
        self.frame_ms = float(frame_ms)
        self.onset_frac = float(onset_frac)
        self.offset_frac = float(offset_frac)
        self._physical = PhysicalContract()

    # ---- protocol ----
    def initialize(self, context: ExecutionContext) -> PhonemeState:
        self._check_context(context)
        st = instantiate(self.component, f0=context.f0,
                         duration_ms=context.duration_ms, alpha=context.alpha)
        return PhonemeState(
            component_id=self.component.component_id,
            phase=Phase.ONSET,
            t_ms=0.0,
            geometry=st.geometry,
            f0=float(context.f0),
            energy=float(context.energy),
            alpha=float(context.alpha),
            register=context.register,
        )

    def plan(self, duration_ms: float, context: ExecutionContext) -> PhonemeTrajectory:
        """Generate S(t) for a steady hold of this phoneme."""
        if duration_ms <= 0:
            raise ValueError("duration_ms must be > 0")
        ctx = ExecutionContext(
            f0=context.f0,
            duration_ms=float(duration_ms),
            energy=context.energy,
            register=context.register,
            speaker_id=context.speaker_id,
            alpha=context.alpha,
            context_left=context.context_left,
            context_right=context.context_right,
            vibrato_rate_hz=context.vibrato_rate_hz,
            vibrato_depth_cents=context.vibrato_depth_cents,
            breath=context.breath,
            note=context.note,
        )
        n = max(2, int(round(duration_ms / self.frame_ms)))
        geom = tuple(float(x) for x in self.component.physical.a44_cm2)
        frames: List[PhonemeState] = []
        n_on = max(1, int(round(n * self.onset_frac)))
        n_off = max(1, int(round(n * self.offset_frac)))
        n_st = max(1, n - n_on - n_off)
        t = 0.0
        # energy ramp on onset/offset (amplitude trajectory, not identity)
        for i in range(n_on):
            e = ctx.energy * (i + 1) / n_on
            frames.append(self._frame(ctx, geom, Phase.ONSET, t, e))
            t += self.frame_ms
        for _ in range(n_st):
            frames.append(self._frame(ctx, geom, Phase.STABLE, t, ctx.energy))
            t += self.frame_ms
        for i in range(n_off):
            e = ctx.energy * (1.0 - (i + 1) / n_off)
            frames.append(self._frame(ctx, geom, Phase.OFFSET, t, e))
            t += self.frame_ms
        return PhonemeTrajectory(
            component_id=self.component.component_id,
            duration_ms=duration_ms,
            frames=frames,
            context=ctx,
            kind="steady",
            meta={"n_frames": len(frames), "frame_ms": self.frame_ms},
        )

    def step(self, state: PhonemeState, dt_ms: float, context: ExecutionContext) -> PhonemeState:
        """Advance one step in the current phase (holds geometry; F0/E from context)."""
        self._check_context(context)
        t = state.t_ms + dt_ms
        return state.with_updates(
            t_ms=t,
            f0=float(context.f0),
            energy=float(context.energy),
            alpha=float(context.alpha),
            register=context.register,
        )

    def transition(self, next_component: "PhonemeComponent | ExecutablePhoneme",
                   state: PhonemeState,
                   context: ExecutionContext,
                   duration_ms: Optional[float] = None) -> PhonemeTrajectory:
        """Coarticulation: C_i → C_j geometry interpolation under identity constraint.

        Contextual deviation may move articulation trajectory; MUST NOT change
        either component's identity (two components stay two identities).
        """
        if isinstance(next_component, ExecutablePhoneme):
            nxt = next_component.component
        else:
            nxt = next_component
        dur = float(duration_ms if duration_ms is not None else context.duration_ms)
        self._check_context(context)
        g0 = np.asarray(self.component.physical.a44_cm2, dtype=np.float64)
        g1 = np.asarray(nxt.physical.a44_cm2, dtype=np.float64)
        n = max(2, int(round(dur / self.frame_ms)))
        frames: List[PhonemeState] = []
        for i in range(n):
            u = (i + 1) / n
            # smoothstep (bounded, continuous)
            s = u * u * (3 - 2 * u)
            g = tuple((1 - s) * g0 + s * g1)
            phase = Phase.TRANSITION
            frames.append(PhonemeState(
                component_id=f"{self.component.component_id}->{nxt.component_id}",
                phase=phase,
                t_ms=i * self.frame_ms,
                geometry=g,
                f0=float(context.f0),
                energy=float(context.energy),
                alpha=float(context.alpha),
                register=context.register,
            ))
        return PhonemeTrajectory(
            component_id=f"{self.component.component_id}->{nxt.component_id}",
            duration_ms=dur,
            frames=frames,
            context=context,
            kind="transition",
            meta={"from": self.component.component_id, "to": nxt.component_id},
        )

    def validate(self, state: PhonemeState) -> Mapping[str, Any]:
        """Physical constraints on a state — identity package untouched."""
        return self._physical.evaluate(self.component, state=None) | {
            "state_f0_in_range": (
                self.component.articulation.valid_f0_range[0]
                <= state.f0
                <= self.component.articulation.valid_f0_range[1]
            ),
            "state_id": state.component_id,
        }

    def execute(self, context: ExecutionContext) -> PhonemeTrajectory:
        """Primary API: Component + context → trajectory (NOT wav)."""
        return self.plan(context.duration_ms, context)

    # ---- helpers ----
    def _check_context(self, context: ExecutionContext) -> None:
        lo, hi = self.component.articulation.valid_f0_range
        if not (lo <= float(context.f0) <= hi):
            raise ValueError(
                f"f0 {context.f0} outside singing range {lo}-{hi} "
                f"(80-700 Hz coverage freeze)")
        if context.alpha > self.component.articulation.a12_alpha_max + 1e-9:
            raise ValueError("alpha exceeds A12 cap")

    def _frame(self, ctx: ExecutionContext, geom, phase: Phase, t_ms: float,
               energy: float) -> PhonemeState:
        return PhonemeState(
            component_id=self.component.component_id,
            phase=phase,
            t_ms=t_ms,
            geometry=geom,
            f0=float(ctx.f0),
            energy=float(energy),
            alpha=float(ctx.alpha),
            register=ctx.register,
        )


# ---------------------------------------------------------------------------
# Composition helpers (word-level planning — still no wav)
# ---------------------------------------------------------------------------

def plan_sequence(
    units: Sequence[ExecutablePhoneme],
    contexts: Sequence[ExecutionContext],
    transition_ms: float = 60.0,
) -> List[PhonemeTrajectory]:
    """phoneme_i plan + transition_i→i+1  (never wav concat)."""
    if len(units) != len(contexts):
        raise ValueError("units/contexts length mismatch")
    out: List[PhonemeTrajectory] = []
    for i, (u, c) in enumerate(zip(units, contexts)):
        out.append(u.plan(c.duration_ms, c))
        if i + 1 < len(units):
            tc = ExecutionContext(
                f0=c.f0,
                duration_ms=transition_ms,
                energy=c.energy,
                register=c.register,
                speaker_id=c.speaker_id,
                alpha=c.alpha,
                context_left=u.component.phoneme,
                context_right=units[i + 1].component.phoneme,
            )
            out.append(u.transition(units[i + 1], u.initialize(c), tc,
                                    duration_ms=transition_ms))
    return out
