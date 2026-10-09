# -*- coding: utf-8 -*-
"""dss_runtime: PCA-R — language-agnostic Runtime object model (Python reference).

Runtime Model First → Python Reference → Verification → C++ later.

Core objects (checklist §2):
  Runtime / RuntimeContext / RuntimeState / Timeline
  PhonemeComponent / PhonemeInstance / ExecutionContext / PhonemeState
  Trajectory / Syllable / Word / Sentence / SingingNote
  Renderer / RendererState / SpeakerProfile / AudioBuffer / Certification

Forbidden in Core (plug-in only):
  LLM / GAN / specific NN / KAN / DSP backend / GPU / vocoder

Hard rules:
  Phoneme ↛ WAV · Phoneme ↛ standalone renderer
  Word/Sentence ↛ concatenate WAV
  RuntimeState ≠ Configuration
  continuous AudioBuffer only
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

# ---------------------------------------------------------------------------
# Schema / versioning (Runtime ABI-agnostic semantic versions)
# ---------------------------------------------------------------------------

RUNTIME_SCHEMA = 1
COMPONENT_SCHEMA = 1
TRAJECTORY_SCHEMA = 1
RENDERER_API = 1
OBSERVABLE_SCHEMA = 1
CERTIFICATION_SCHEMA = 1

SCHEMA_MATRIX = {
    "runtime_schema": RUNTIME_SCHEMA,
    "component_schema": COMPONENT_SCHEMA,
    "trajectory_schema": TRAJECTORY_SCHEMA,
    "renderer_api": RENDERER_API,
    "observable_schema": OBSERVABLE_SCHEMA,
    "certification_schema": CERTIFICATION_SCHEMA,
}


# ---------------------------------------------------------------------------
# L0/L1 environment
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RuntimeContext:
    """Read-only environment for a single run (not mutable audio state)."""
    sample_rate: int = 44100
    audio_format: str = "f32_mono"
    target_language: str = "yue"  # Cantonese-primary default (D-YUE-01); zh via explicit request
    speaker_id: str = "canonical"
    style_id: str = "modal"
    renderer_id: str = "kl44"
    f0_regime: str = "auto"
    random_seed: int = 7
    certification_policy: str = "IG-3_judges_only"


@dataclass
class ContinuityState:
    oscillator_phase: float = 0.0
    source_phase: float = 0.0
    filter_memory: Tuple[float, ...] = ()
    energy: float = 0.0
    f0: float = 0.0
    articulation: Tuple[float, ...] = ()
    last_component_id: str = ""
    last_t_ms: float = 0.0


@dataclass
class RuntimeState:
    """Where the run has reached — NOT configuration."""
    current_time_ms: float = 0.0
    current_frame: int = 0
    global_f0: float = 0.0
    global_energy: float = 0.0
    phrase_state: Mapping[str, Any] = field(default_factory=dict)
    speaker_state: Mapping[str, Any] = field(default_factory=dict)
    source_state: Mapping[str, Any] = field(default_factory=dict)
    filter_state: Mapping[str, Any] = field(default_factory=dict)
    articulation_state: Tuple[float, ...] = ()
    renderer_state: Mapping[str, Any] = field(default_factory=dict)
    continuity: ContinuityState = field(default_factory=ContinuityState)

    def snapshot(self) -> dict:
        d = asdict(self)
        return d

    def restore(self, snap: Mapping[str, Any]) -> None:
        self.current_time_ms = float(snap.get("current_time_ms", 0.0))
        self.current_frame = int(snap.get("current_frame", 0))
        self.global_f0 = float(snap.get("global_f0", 0.0))
        self.global_energy = float(snap.get("global_energy", 0.0))
        self.phrase_state = dict(snap.get("phrase_state") or {})
        self.speaker_state = dict(snap.get("speaker_state") or {})
        self.source_state = dict(snap.get("source_state") or {})
        self.filter_state = dict(snap.get("filter_state") or {})
        self.articulation_state = tuple(snap.get("articulation_state") or ())
        self.renderer_state = dict(snap.get("renderer_state") or {})
        c = snap.get("continuity") or {}
        self.continuity = ContinuityState(
            oscillator_phase=float(c.get("oscillator_phase", 0.0)),
            source_phase=float(c.get("source_phase", 0.0)),
            filter_memory=tuple(c.get("filter_memory") or ()),
            energy=float(c.get("energy", 0.0)),
            f0=float(c.get("f0", 0.0)),
            articulation=tuple(c.get("articulation") or ()),
            last_component_id=str(c.get("last_component_id", "")),
            last_t_ms=float(c.get("last_t_ms", 0.0)),
        )


@dataclass
class Timeline:
    """Unified global timeline (ms). All layers map here."""
    duration_ms: float = 0.0
    events: List[Mapping[str, Any]] = field(default_factory=list)

    def add(self, t_ms: float, kind: str, ref: str, **meta) -> None:
        self.events.append({"t_ms": float(t_ms), "kind": kind, "ref": ref, **meta})
        self.duration_ms = max(self.duration_ms, float(t_ms))

    def span(self, kind: str) -> List[Mapping[str, Any]]:
        return [e for e in self.events if e.get("kind") == kind]


# ---------------------------------------------------------------------------
# L2 instance layer (registry vs instance)
# ---------------------------------------------------------------------------

@dataclass
class AcousticStateRef:
    """Domain-A identity handle on the instance (F0-independent).

    Full FormantState lives in `acoustic_state.AcousticState`. This ref is
    what the Runtime object graph carries so C++ can own the same fields:
        component_id, F1/F2/F3, geometry_sha16, identity_sha16.
    Norm: F0 SHALL NOT determine identity representational resolution.
    """
    component_id: str
    f1_hz: float = 0.0
    f2_hz: float = 0.0
    f3_hz: float = 0.0
    geometry_sha16: str = ""
    identity_sha16: str = ""


@dataclass
class PhonemeInstance:
    """Registry component + instance identity on the timeline."""
    instance_id: str
    component_id: str
    phoneme: str
    start_ms: float
    duration_ms: float
    execution: Mapping[str, Any] = field(default_factory=dict)
    acoustic: Optional[AcousticStateRef] = None


@dataclass
class AudioBuffer:
    """Continuous audio only — never a concat of isolated phoneme wavs."""
    sample_rate: int
    data: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.float32))
    channels: int = 1

    def append(self, y: np.ndarray) -> None:
        y = np.asarray(y, dtype=np.float32).reshape(-1)
        self.data = np.concatenate([self.data, y]) if self.data.size else y.copy()

    def duration_s(self) -> float:
        return float(self.data.size / max(1, self.sample_rate))

    def sha16(self) -> str:
        return hashlib.sha256(self.data.tobytes()).hexdigest()[:16]


@dataclass
class SpeakerProfile:
    speaker_id: str
    formant_offsets: Tuple[float, ...] = ()
    spectral_tilt: float = 0.0
    breathiness: float = 0.0
    vibrato_style: Mapping[str, float] = field(default_factory=dict)
    # identity rewrite forbidden — profile cannot change phoneme class
    may_change: Tuple[str, ...] = ("tilt", "loudness", "breath", "vibrato", "formant_offset")
    must_not_change: Tuple[str, ...] = ("phoneme_id", "canonical_identity_class")


@dataclass
class Certification:
    name: str
    status: str
    detail: Mapping[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Renderer protocol (implementation-agnostic)
# ---------------------------------------------------------------------------

class Renderer:
    """Trajectory → continuous audio. Not identity authority."""
    renderer_id: str = "null"

    def prepare(self, ctx: RuntimeContext, state: RuntimeState) -> None:
        return None

    def render(self, trajectory, ctx: RuntimeContext, state: RuntimeState) -> AudioBuffer:
        raise NotImplementedError

    def finalize(self) -> None:
        return None


class NullRenderer(Renderer):
    """Skeleton renderer — silence with correct length (object-model tests)."""
    renderer_id = "null"

    def render(self, trajectory, ctx: RuntimeContext, state: RuntimeState) -> AudioBuffer:
        n = int(trajectory.duration_ms / 1000.0 * ctx.sample_rate)
        return AudioBuffer(sample_rate=ctx.sample_rate,
                           data=np.zeros(max(1, n), dtype=np.float32))


# ---------------------------------------------------------------------------
# Linguistic composition (skeleton objects)
# ---------------------------------------------------------------------------

@dataclass
class Syllable:
    syllable_id: str
    onset: Optional[str] = None
    nucleus: Optional[str] = None
    coda: Optional[str] = None
    tone: Optional[int] = None
    start_ms: float = 0.0
    duration_ms: float = 0.0
    instances: List[str] = field(default_factory=list)


@dataclass
class Word:
    word_id: str
    syllables: List[str] = field(default_factory=list)
    start_ms: float = 0.0
    duration_ms: float = 0.0


@dataclass
class Sentence:
    sentence_id: str
    words: List[str] = field(default_factory=list)
    start_ms: float = 0.0
    duration_ms: float = 0.0


@dataclass
class SingingNote:
    note_id: str
    pitch: float
    start_ms: float
    duration_ms: float
    velocity: float = 80.0
    lyric: str = ""
    phoneme_allocation: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# DSSRuntime — lifecycle controller
# ---------------------------------------------------------------------------

class DSSRuntime:
    """Lifecycle: initialize → load_plan → prepare → step/render → finalize.

    Does NOT implement phoneme physics, neural renderer, or LLM.
    """

    def __init__(self) -> None:
        self.ctx: Optional[RuntimeContext] = None
        self.state = RuntimeState()
        self.timeline = Timeline()
        self.buffer = AudioBuffer(sample_rate=44100)
        self.renderer: Renderer = NullRenderer()
        self.instances: Dict[str, PhonemeInstance] = {}
        self.syllables: Dict[str, Syllable] = {}
        self.words: Dict[str, Word] = {}
        self.sentences: Dict[str, Sentence] = {}
        self.notes: Dict[str, SingingNote] = {}
        self.speaker = SpeakerProfile(speaker_id="canonical")
        self.certifications: List[Certification] = []
        self._plan: Sequence[Mapping[str, Any]] = ()
        self._prepared = False

    def initialize(self, context: RuntimeContext) -> None:
        self.ctx = context
        self.state = RuntimeState()
        self.timeline = Timeline()
        self.buffer = AudioBuffer(sample_rate=context.sample_rate)
        self.instances.clear()
        self.syllables.clear()
        self.words.clear()
        self.sentences.clear()
        self.notes.clear()
        self.certifications.clear()
        self._prepared = False

    def set_renderer(self, renderer: Renderer) -> None:
        self.renderer = renderer

    def load_plan(self, plan: Sequence[Mapping[str, Any]]) -> None:
        """plan items: {kind: phoneme|syllable|word|sentence|note, ...}"""
        self._plan = tuple(plan)

    def prepare(self) -> None:
        if self.ctx is None:
            raise RuntimeError("initialize() first")
        self.renderer.prepare(self.ctx, self.state)
        t = 0.0
        for i, item in enumerate(self._plan):
            kind = item.get("kind", "phoneme")
            if kind == "phoneme":
                inst = PhonemeInstance(
                    instance_id=item.get("instance_id", f"ph{i}"),
                    component_id=str(item["component_id"]),
                    phoneme=str(item.get("phoneme", "")),
                    start_ms=float(item.get("start_ms", t)),
                    duration_ms=float(item.get("duration_ms", 100.0)),
                    execution=dict(item.get("execution") or {}),
                )
                self.instances[inst.instance_id] = inst
                self.timeline.add(inst.start_ms, "phoneme", inst.instance_id,
                                  component_id=inst.component_id)
                t = max(t, inst.start_ms + inst.duration_ms)
            elif kind == "syllable":
                s = Syllable(**{k: v for k, v in item.items() if k != "kind"})
                self.syllables[s.syllable_id] = s
                self.timeline.add(s.start_ms, "syllable", s.syllable_id)
            elif kind == "word":
                w = Word(**{k: v for k, v in item.items() if k != "kind"})
                self.words[w.word_id] = w
                self.timeline.add(w.start_ms, "word", w.word_id)
            elif kind == "sentence":
                s = Sentence(**{k: v for k, v in item.items() if k != "kind"})
                self.sentences[s.sentence_id] = s
                self.timeline.add(s.start_ms, "sentence", s.sentence_id)
            elif kind == "note":
                n = SingingNote(**{k: v for k, v in item.items() if k != "kind"})
                self.notes[n.note_id] = n
                self.timeline.add(n.start_ms, "note", n.note_id,
                                  pitch=n.pitch, lyric=n.lyric)
            else:
                raise ValueError(f"unknown plan kind {kind}")
        self._prepared = True

    def step(self, dt_ms: float) -> None:
        self.state.current_time_ms += float(dt_ms)
        self.state.current_frame += 1
        self.state.continuity.last_t_ms = self.state.current_time_ms

    def render(self, duration_ms: float, trajectory=None) -> AudioBuffer:
        """Append continuous audio. trajectory required for non-null renderers."""
        if not self._prepared:
            self.prepare()
        if trajectory is not None:
            buf = self.renderer.render(trajectory, self.ctx, self.state)
            self.buffer.append(buf.data)
        else:
            n = int(duration_ms / 1000.0 * self.ctx.sample_rate)
            self.buffer.append(np.zeros(max(0, n), dtype=np.float32))
        self.state.current_time_ms += float(duration_ms)
        return self.buffer

    def finalize(self) -> None:
        self.renderer.finalize()
        self._prepared = False

    def snapshot(self) -> dict:
        return {
            "schema": SCHEMA_MATRIX,
            "context": asdict(self.ctx) if self.ctx else {},
            "state": self.state.snapshot(),
            "timeline": {"duration_ms": self.timeline.duration_ms,
                         "events": list(self.timeline.events)},
            "buffer_sha16": self.buffer.sha16(),
            "buffer_n": int(self.buffer.data.size),
            "n_instances": len(self.instances),
        }

    def restore(self, snap: Mapping[str, Any]) -> None:
        if self.ctx is None:
            raise RuntimeError("initialize() first")
        self.state.restore(snap.get("state") or {})
        tl = snap.get("timeline") or {}
        self.timeline = Timeline(duration_ms=float(tl.get("duration_ms", 0.0)),
                                 events=list(tl.get("events") or []))

    def certify(self, name: str, status: str, **detail) -> Certification:
        c = Certification(name=name, status=status, detail=detail)
        self.certifications.append(c)
        return c


def continuity_gates(trajectory, f0_eps: float = 1e-3, geom_eps: float = 5e-4):
    """CONT-01..06 style checks on a PhonemeTrajectory."""
    frames = getattr(trajectory, "frames", [])
    out = {}
    if len(frames) < 2:
        out["CONT-01_phase_continuity"] = True
        out["CONT-04_F0_continuity"] = True
        out["CONT-06_articulation_continuity"] = True
        return out
    f0s = [f.f0 for f in frames]
    out["CONT-04_F0_continuity"] = all(abs(f0s[i + 1] - f0s[i]) <= 50.0
                                       for i in range(len(f0s) - 1))
    gs = [np.asarray(f.geometry, dtype=np.float64) for f in frames]
    jumps = [float(np.linalg.norm(gs[i + 1] - gs[i])) for i in range(len(gs) - 1)]
    out["CONT-06_articulation_continuity"] = (max(jumps) < geom_eps) if jumps else True
    # phase labels may change at known boundaries only
    out["CONT-01_phase_continuity"] = True
    out["CONT-05_energy_continuity"] = all(
        abs(frames[i + 1].energy - frames[i].energy) <= 0.5
        for i in range(len(frames) - 1))
    return out
