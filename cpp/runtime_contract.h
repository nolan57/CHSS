// runtime_contract.h — EP-13 C++ Runtime Contract Alignment (extends runtime_object_model.h)
// Maps frozen Python runtime_contract.py (schema 1, freeze DSS_V4.2_Identity_Geometry_Foundation_2026-10-03)
// to C++ Core object graph. Header-only; no DSP/NN/KAN.
// 
// Authority: docs/design/DSS_ExtremePrecision_Identity_Renderer_Architecture_DR_2026-10-04.md
//            docs/design/DSS_Extreme-Precision_Execution_Checklist_v1.md §EP-13
// Parent:    Python runtime_contract.py + verify_runtime_contract_freeze.py
//            + EP-12 Runtime Contract (READ/EXECUTE/FORBIDDEN sets frozen)
// Extends:   runtime_object_model.h (Foundation Freeze I1–I6)
//
// Rules (hard, from EP-12 + Foundation Freeze I1–I6):
//   I1  AcousticStateRef MUST NOT contain instantaneous F0
//   I2  RealizationState MAY contain F0 / F0(t)
//   I3  GeometryState MUST NOT redefine frozen identity target
//   I4  IdentityState MUST NOT depend on harmonic-peak observability
//   I5  Phoneme ↛ WAV; continuous AudioBuffer only
//   I6  P1 retarget CLOSED ≠ 19→44 approved
//   EP-12: Runtime READ: PCF, IdentitySet, Geometry, Acoustic, SourcePolicy
//          Runtime EXECUTE: realization, trajectory, timing, coarticulation, rendering
//          Runtime FORBIDDEN: LEARN identity, INFER identity, OPTIMIZE identity,
//                              MODIFY PCF, MODIFY Registry

#pragma once

#include "runtime_object_model.h"

namespace dss {
namespace runtime {

// ---------------------------------------------------------------------------
// EP-12 Runtime Contract: READ / EXECUTE / FORBIDDEN sets (compile-time only)
// ---------------------------------------------------------------------------

// READ set — what Runtime may read from frozen offline artifacts
enum class ReadAuthority {
  kPCF,
  kIdentitySet,
  kGeometry,
  kAcoustic,
  kSourcePolicy,
};

// EXECUTE set — what Runtime may write/compute
enum class ExecuteAuthority {
  kRealization,
  kTrajectory,
  kTiming,
  kCoarticulation,
  kRendering,
};

// FORBIDDEN set — what Runtime must NEVER do (compile-time assertion)
enum class ForbiddenAuthority {
  kLearnIdentity,
  kInferIdentity,
  kOptimizeIdentity,
  kModifyPCF,
  kModifyRegistry,
};

// Compile-time guards: any attempt to use forbidden authorities in core
// translation units should fail to compile. Enforced by build rule:
// core sources may NOT include headers that define NN/KAN/DSP training.

// ---------------------------------------------------------------------------
// Additional member traits for the EP-13 required-field checklist (verified
// against the real structs below by eng_runtime_contract.cpp via the SFINAE
// machinery from runtime_object_model.h).
// ---------------------------------------------------------------------------

DSS_DEFINE_MEMBER_TRAIT(bw1_hz)
DSS_DEFINE_MEMBER_TRAIT(q1)
DSS_DEFINE_MEMBER_TRAIT(env_sha16)
DSS_DEFINE_MEMBER_TRAIT(tension)
DSS_DEFINE_MEMBER_TRAIT(airflow)
DSS_DEFINE_MEMBER_TRAIT(omega)
DSS_DEFINE_MEMBER_TRAIT(larynx_r)
DSS_DEFINE_MEMBER_TRAIT(attack)
DSS_DEFINE_MEMBER_TRAIT(voicing)
DSS_DEFINE_MEMBER_TRAIT(noise_bias)
DSS_DEFINE_MEMBER_TRAIT(sample_rate)
DSS_DEFINE_MEMBER_TRAIT(audio_format)
DSS_DEFINE_MEMBER_TRAIT(target_language)
DSS_DEFINE_MEMBER_TRAIT(speaker_id)
DSS_DEFINE_MEMBER_TRAIT(style_id)
DSS_DEFINE_MEMBER_TRAIT(f0_regime)
DSS_DEFINE_MEMBER_TRAIT(random_seed)
DSS_DEFINE_MEMBER_TRAIT(certification_policy)
DSS_DEFINE_MEMBER_TRAIT(current_time_ms)
DSS_DEFINE_MEMBER_TRAIT(current_frame)
DSS_DEFINE_MEMBER_TRAIT(global_f0)
DSS_DEFINE_MEMBER_TRAIT(global_energy)
DSS_DEFINE_MEMBER_TRAIT(phrase_state)
DSS_DEFINE_MEMBER_TRAIT(speaker_state)
DSS_DEFINE_MEMBER_TRAIT(source_state)
DSS_DEFINE_MEMBER_TRAIT(filter_state)
DSS_DEFINE_MEMBER_TRAIT(articulation_state)
DSS_DEFINE_MEMBER_TRAIT(renderer_state)
DSS_DEFINE_MEMBER_TRAIT(continuity)
DSS_DEFINE_MEMBER_TRAIT(oscillator_phase)
DSS_DEFINE_MEMBER_TRAIT(source_phase)
DSS_DEFINE_MEMBER_TRAIT(filter_memory)
DSS_DEFINE_MEMBER_TRAIT(energy)
DSS_DEFINE_MEMBER_TRAIT(articulation)
DSS_DEFINE_MEMBER_TRAIT(last_component_id)
DSS_DEFINE_MEMBER_TRAIT(last_t_ms)
DSS_DEFINE_MEMBER_TRAIT(duration_ms)
DSS_DEFINE_MEMBER_TRAIT(events)
DSS_DEFINE_MEMBER_TRAIT(source_policy)
DSS_DEFINE_MEMBER_TRAIT(realization_template)
DSS_DEFINE_MEMBER_TRAIT(component_id)
DSS_DEFINE_MEMBER_TRAIT(geometry_series)
DSS_DEFINE_MEMBER_TRAIT(phase_timeline_ms)
DSS_DEFINE_MEMBER_TRAIT(phases)
DSS_DEFINE_MEMBER_TRAIT(cv_kind)
DSS_DEFINE_MEMBER_TRAIT(buf_sha16)
DSS_DEFINE_MEMBER_TRAIT(component)
DSS_DEFINE_MEMBER_TRAIT(state)
DSS_DEFINE_MEMBER_TRAIT(context)

// ---------------------------------------------------------------------------
// Runtime Context (read-only environment for a single run)
// Mirrors Python RuntimeContext (dss_runtime.py)
// ---------------------------------------------------------------------------

struct RuntimeContext {
  int sample_rate = 44100;
  std::string audio_format = "f32_mono";
  std::string target_language = "yue";  // Cantonese-primary default (D-YUE-01)
  std::string speaker_id = "canonical";
  std::string style_id = "modal";
  std::string renderer_id = "kl44";
  std::string f0_regime = "auto";
  int random_seed = 7;
  std::string certification_policy = "IG-3_judges_only";
};

// ---------------------------------------------------------------------------
// Continuity State (cross-phoneme render continuity)
// Mirrors Python ContinuityState
// ---------------------------------------------------------------------------

struct ContinuityState {
  double oscillator_phase = 0.0;
  double source_phase = 0.0;
  std::vector<double> filter_memory;
  double energy = 0.0;
  double f0 = 0.0;
  std::vector<double> articulation;
  std::string last_component_id;
  double last_t_ms = 0.0;
};

// ---------------------------------------------------------------------------
// Runtime State (where the run has reached — NOT configuration)
// Mirrors Python RuntimeState
// ---------------------------------------------------------------------------

struct RuntimeState {
  double current_time_ms = 0.0;
  int current_frame = 0;
  double global_f0 = 0.0;
  double global_energy = 0.0;
  std::vector<std::pair<std::string, std::string>> phrase_state;
  std::vector<std::pair<std::string, std::string>> speaker_state;
  std::vector<std::pair<std::string, std::string>> source_state;
  std::vector<std::pair<std::string, std::string>> filter_state;
  std::vector<double> articulation_state;
  std::vector<std::pair<std::string, std::string>> renderer_state;
  ContinuityState continuity;

  // Snapshot/restore for checkpointing (mirrors Python)
  struct Snapshot {
    double current_time_ms = 0.0;
    int current_frame = 0;
    double global_f0 = 0.0;
    double global_energy = 0.0;
    std::vector<std::pair<std::string, std::string>> phrase_state;
    std::vector<std::pair<std::string, std::string>> speaker_state;
    std::vector<std::pair<std::string, std::string>> source_state;
    std::vector<std::pair<std::string, std::string>> filter_state;
    std::vector<double> articulation_state;
    std::vector<std::pair<std::string, std::string>> renderer_state;
    ContinuityState continuity;
  };

  Snapshot snapshot() const {
    Snapshot s;
    s.current_time_ms = current_time_ms;
    s.current_frame = current_frame;
    s.global_f0 = global_f0;
    s.global_energy = global_energy;
    s.phrase_state = phrase_state;
    s.speaker_state = speaker_state;
    s.source_state = source_state;
    s.filter_state = filter_state;
    s.articulation_state = articulation_state;
    s.renderer_state = renderer_state;
    s.continuity = continuity;
    return s;
  }

  void restore(const Snapshot& s) {
    current_time_ms = s.current_time_ms;
    current_frame = s.current_frame;
    global_f0 = s.global_f0;
    global_energy = s.global_energy;
    phrase_state = s.phrase_state;
    speaker_state = s.speaker_state;
    source_state = s.source_state;
    filter_state = s.filter_state;
    articulation_state = s.articulation_state;
    renderer_state = s.renderer_state;
    continuity = s.continuity;
  }
};

// ---------------------------------------------------------------------------
// Timeline (unified global timeline in ms)
// Mirrors Python Timeline
// ---------------------------------------------------------------------------

struct TimelineEvent {
  double t_ms = 0.0;
  std::string kind;
  std::string ref;
  std::vector<std::pair<std::string, std::string>> meta;
};

struct Timeline {
  double duration_ms = 0.0;
  std::vector<TimelineEvent> events;

  void add(double t_ms, const std::string& kind, const std::string& ref,
           const std::vector<std::pair<std::string, std::string>>& meta = {}) {
    events.push_back({t_ms, kind, ref, meta});
    duration_ms = std::max(duration_ms, t_ms);
  }

  std::vector<TimelineEvent> span(const std::string& kind) const {
    std::vector<TimelineEvent> out;
    for (const auto& e : events) if (e.kind == kind) out.push_back(e);
    return out;
  }
};

// ---------------------------------------------------------------------------
// L2 Instance Layer: PhonemeComponent / Instance / State / Trajectory
// Mirrors Python PCA-R L2 objects (dss_runtime.py)
// ---------------------------------------------------------------------------

// PhonemeComponent — registry entry (frozen after offline build)
struct PhonemeComponent {
  IdentityState identity;
  GeometryState geometry;
  AcousticStateRef acoustic;
  SourceState source_policy;   // allowed realization ranges (not instantaneous)
  RealizationState realization_template;  // default realization params

  int component_schema = kContractSchema;

  // Factory from offline PCF / IdentitySet (EP-01/EP-02 output)
  static PhonemeComponent FromIdentityFactory(const IdentityState& id,
                                              const GeometryState& geo,
                                              const AcousticStateRef& ac,
                                              const SourceState& src_policy,
                                              const RealizationState& rz_template);
};

// PhonemeInstance — bound to a specific run (context + mutable state)
struct PhonemeInstance {
  const PhonemeComponent* component = nullptr;  // READ-only ref to registry
  struct PhonemeState* state = nullptr;         // mutable runtime state
  struct ExecutionContext* context = nullptr;   // execution context
};

// Forward declarations
struct PhonemeState;
struct ExecutionContext;
struct PhonemeTrajectory;

// ExecutionContext — per-invocation parameters (timing, F0, etc.)
struct ExecutionContext {
  double f0_hz = 120.0;
  double duration_ms = 1000.0;
  std::string f0_regime = "auto";
  // F0(t) trajectory for glides (optional)
  std::vector<double> f0_t_hz;
  std::vector<double> f0_t_ms;

  // Coarticulation context (EP-09)
  std::string prev_phoneme;
  std::string next_phoneme;
  double boundary_ms = 0.0;
};

// PhonemeState — mutable realization state during execution
struct PhonemeState {
  // RealizationState fields (I2: F0 allowed here)
  double f0_hz = 0.0;
  std::vector<double> f0_t_hz;
  std::vector<double> f0_t_ms;
  double alpha = 0.0;
  std::string register_id = "modal";
  std::string renderer_id = "kl44";
  bool continuous = true;

  // Phase state machine (PCA-3)
  enum class Phase { kOnset, kStable, kTransition, kOffset };
  Phase phase = Phase::kOnset;
  double phase_progress = 0.0;
};

// PhonemeTrajectory — execute() output (NOT wav, per I5)
struct PhonemeTrajectory {
  std::string component_id;
  double duration_ms = 0.0;
  // Geometry series (T x 44 m^2)
  std::vector<std::vector<double>> geometry_series;
  // F0 series (Realization only, I2)
  std::vector<double> f0_series;
  // Phase timeline
  std::vector<double> phase_timeline_ms;
  std::vector<PhonemeState::Phase> phases;

  // C+V: closure → release → vowel frames (+ event_source burst via meta)
  std::vector<std::string> cv_kind;  // "closure", "release", "vowel", "burst"
};

// ---------------------------------------------------------------------------
// AudioBuffer — continuous 44.1/48 kHz output (no wav concat, I5)
// ---------------------------------------------------------------------------

struct AudioBuffer {
  std::vector<float> data;
  int sample_rate = 44100;
  std::string buf_sha16;
  std::string identity_sha16;  // nucleus identity for traceability

  std::size_t size() const { return data.size(); }
  float* begin() { return data.data(); }
  const float* begin() const { return data.data(); }
  float* end() { return data.data() + data.size(); }
  const float* end() const { return data.data() + data.size(); }
};

// ---------------------------------------------------------------------------
// Renderer — abstract interface (KLRenderer implements this)
// ---------------------------------------------------------------------------

struct Renderer {
  virtual ~Renderer() = default;
  virtual void prepare(const RuntimeContext&, RuntimeState&) = 0;
  virtual AudioBuffer render(const PhonemeTrajectory&,
                             const RuntimeContext&,
                             RuntimeState&) = 0;
  virtual void finalize() = 0;
  virtual std::string renderer_id() const = 0;
  virtual int renderer_api_version() const = 0;
};

// ---------------------------------------------------------------------------
// Runtime Object Graph: DSSRuntime — composition engine
// Mirrors Python DSSRuntime (dss_runtime.py)
// ---------------------------------------------------------------------------

struct DSSRuntime {
  // Lifecycle
  virtual bool initialize(const RuntimeContext& ctx) = 0;
  virtual bool load_plan(const std::string& plan_json) = 0;  // serialized plan
  virtual bool prepare() = 0;
  // step/render returns true if more audio expected
  virtual bool step(AudioBuffer& out) = 0;
  virtual AudioBuffer render_full() = 0;
  virtual void finalize() = 0;

  // Introspection
  virtual const RuntimeState& state() const = 0;
  virtual const Timeline& timeline() const = 0;
  virtual const std::vector<const PhonemeComponent*>& registry() const = 0;
};

// ---------------------------------------------------------------------------
// Demo object for gate verification (extends runtime_object_model.h version)
// ---------------------------------------------------------------------------

// PhonemeComponent FromIdentityFactory implementation
inline PhonemeComponent PhonemeComponent::FromIdentityFactory(const IdentityState& id,
                                                              const GeometryState& geo,
                                                              const AcousticStateRef& ac,
                                                              const SourceState& src_policy,
                                                              const RealizationState& rz_template) {
  PhonemeComponent pc;
  pc.identity = id;
  pc.geometry = geo;
  pc.acoustic = ac;
  pc.source_policy = src_policy;
  pc.realization_template = rz_template;
  return pc;
}

}  // namespace runtime
}  // namespace dss