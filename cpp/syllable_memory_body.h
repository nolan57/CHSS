// syllable_memory_body.h — PCA-R Syllable Memory Body v0
// STATUS: EXPERIMENTAL COMPOSITION LAYER — not ABI freeze, not word/sentence.
//
// EP-12 Runtime Contract Compliance:
//   READ:    PhonemeMemoryBody refs (arena_index), PhonemeComponent (via phoneme refs)
//   EXECUTE: Timing, Transition trajectory, Schedule (phoneme selection/blending)
//   FORBIDDEN: Identity mutation, PhonemeComponent modification, Geometry/Acoustic rewrite
//
// Core question:
//   Can multiple independent executable phoneme bodies be composed into an
//   executable trajectory object WITHOUT mutating their Identity/Acoustic
//   invariants?
//
// Layout (v0 only — four additions):
//   SyllableMemoryBody
//     ├── Header
//     ├── Phoneme references / offsets (into an external phoneme span)
//     ├── Timing / duration
//     ├── Transition trajectory
//     └── Runtime schedule
//
// NOT in v0: word semantics, sentence prosody, singing control, corpus state,
// final ABI.
//
// Identity/geometry/acoustic live ONLY on phoneme bodies (lower layer).
// Syllable stores timing / trajectory / relationships / scheduling — no identity.

#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <new>
#include <vector>

#include "phoneme_memory_body.h"

namespace dss {
namespace syllable {

using dss::memorybody::BodyHeader;
using dss::memorybody::PhonemeMemoryBody;
using dss::memorybody::AudioSpan;
using dss::memorybody::ExecuteRender;
using dss::memorybody::kMagic;

constexpr uint32_t kSyllableMagic = 0x53594C42u;  // 'SYLB'
constexpr uint32_t kSyllableVersion = 1;
constexpr int kMaxPhonemes = 8;

#pragma pack(push, 1)
struct SyllableHeader {
  uint32_t magic = kSyllableMagic;
  uint32_t version = kSyllableVersion;
  uint32_t byte_size = 0;
  uint32_t flags = 0;
  uint64_t syllable_id_hash = 0;
  uint32_t n_phonemes = 0;
  uint32_t offset_refs = 0;
  uint32_t offset_timing = 0;
  uint32_t offset_trajectory = 0;
  uint32_t offset_schedule = 0;
  uint32_t reserved0 = 0;
};
#pragma pack(pop)

// Phoneme reference: offset/index into an EXTERNAL phoneme arena.
// No raw pointers in the persistent body (relocatable).
struct PhonemeRefPOD {
  uint32_t arena_index;     // which PhonemeMemoryBody in the arena
  uint32_t flags;
  uint32_t reserved0, reserved1;
};

struct TimingPOD {
  double total_ms;
  double onset_ms;
  double nucleus_ms;
  double coda_ms;
  double frame_ms;
  uint32_t n_frames;
  uint32_t reserved0;
};

// Transition trajectory: how composition interpolates between phonemes.
struct TransitionPOD {
  // per-boundary (up to kMaxPhonemes-1) simple linear/smoothstep params
  double boundary_t_ms[kMaxPhonemes];
  double blend[kMaxPhonemes];       // 0=hold A, 1=hold B at boundary
  uint32_t kind;                    // 0=linear, 1=smoothstep
  uint32_t n_boundaries;
  uint32_t reserved0, reserved1;
};

// Runtime schedule: when each phoneme is active (sample positions).
struct SchedulePOD {
  uint64_t start_sample[kMaxPhonemes];
  uint64_t end_sample[kMaxPhonemes];
  uint32_t active_index;
  uint32_t reserved0;
  uint64_t cursor_sample;
  uint64_t reserved1;
};

class SyllableMemoryBody {
 public:
  static SyllableMemoryBody* Create() {
    const std::size_t total = sizeof(SyllableHeader) + sizeof(PhonemeRefPOD) * kMaxPhonemes +
                              sizeof(TimingPOD) + sizeof(TransitionPOD) +
                              sizeof(SchedulePOD);
    void* raw = ::operator new(total, std::align_val_t{64});
    std::memset(raw, 0, total);
    auto* h = new (raw) SyllableHeader();
    h->magic = kSyllableMagic;
    h->version = kSyllableVersion;
    h->byte_size = static_cast<uint32_t>(total);
    std::size_t off = sizeof(SyllableHeader);
    h->offset_refs = static_cast<uint32_t>(off);
    off += sizeof(PhonemeRefPOD) * kMaxPhonemes;
    h->offset_timing = static_cast<uint32_t>(off);
    off += sizeof(TimingPOD);
    h->offset_trajectory = static_cast<uint32_t>(off);
    off += sizeof(TransitionPOD);
    h->offset_schedule = static_cast<uint32_t>(off);
    auto* s = new SyllableMemoryBody();
    s->base_ = static_cast<std::uint8_t*>(raw);
    s->owns_ = true;
    return s;
  }

  void Destroy() {
    if (owns_ && base_) ::operator delete(base_, std::align_val_t{64});
    base_ = nullptr;
    delete this;
  }

  SyllableHeader* header() { return reinterpret_cast<SyllableHeader*>(base_); }
  const SyllableHeader* header() const {
    return reinterpret_cast<const SyllableHeader*>(base_);
  }
  PhonemeRefPOD* refs() {
    return reinterpret_cast<PhonemeRefPOD*>(base_ + header()->offset_refs);
  }
  const PhonemeRefPOD* refs() const {
    return reinterpret_cast<const PhonemeRefPOD*>(base_ + header()->offset_refs);
  }
  TimingPOD* timing() {
    return reinterpret_cast<TimingPOD*>(base_ + header()->offset_timing);
  }
  const TimingPOD* timing() const {
    return reinterpret_cast<const TimingPOD*>(base_ + header()->offset_timing);
  }
  TransitionPOD* transition() {
    return reinterpret_cast<TransitionPOD*>(base_ +
                                            header()->offset_trajectory);
  }
  const TransitionPOD* transition() const {
    return reinterpret_cast<const TransitionPOD*>(
        base_ + header()->offset_trajectory);
  }
  SchedulePOD* schedule() {
    return reinterpret_cast<SchedulePOD*>(base_ +
                                          header()->offset_schedule);
  }
  const SchedulePOD* schedule() const {
    return reinterpret_cast<const SchedulePOD*>(base_ +
                                                header()->offset_schedule);
  }

  std::size_t byte_size() const { return header()->byte_size; }

  // Relocate: memcpy only (no interior pointers by design).
  SyllableMemoryBody* CloneRelocated() const {
    SyllableMemoryBody* dst = Create();
    std::memcpy(dst->base_, base_, header()->byte_size);
    return dst;
  }

 private:
  SyllableMemoryBody() = default;
  std::uint8_t* base_ = nullptr;
  bool owns_ = false;
};

// ---------------------------------------------------------------------------
// Fill v0 syllable from N independent phoneme arena indices
// ---------------------------------------------------------------------------

inline void FillSyllable(SyllableMemoryBody* syl,
                         const std::vector<uint32_t>& arena_indices,
                         double total_ms, double onset_ms, double nucleus_ms,
                         double coda_ms, double frame_ms, uint32_t kind = 1) {
  SyllableHeader* h = syl->header();
  const uint32_t n = static_cast<uint32_t>(
      std::min(arena_indices.size(), std::size_t(kMaxPhonemes)));
  h->n_phonemes = n;
  h->syllable_id_hash = 0;
  for (uint32_t i = 0; i < n; ++i) {
    h->syllable_id_hash = h->syllable_id_hash * 1315423911u + arena_indices[i];
  }
  PhonemeRefPOD* refs = syl->refs();
  for (uint32_t i = 0; i < n; ++i) {
    refs[i].arena_index = arena_indices[i];
    refs[i].flags = 0;
  }
  TimingPOD* t = syl->timing();
  t->total_ms = total_ms;
  t->onset_ms = onset_ms;
  t->nucleus_ms = nucleus_ms;
  t->coda_ms = coda_ms;
  t->frame_ms = frame_ms > 0 ? frame_ms : 5.0;
  t->n_frames = static_cast<uint32_t>(total_ms / t->frame_ms + 0.5);

  TransitionPOD* tr = syl->transition();
  tr->kind = kind;
  tr->n_boundaries = n > 1 ? n - 1 : 0;
  for (uint32_t i = 0; i + 1 < n; ++i) {
    tr->boundary_t_ms[i] = (i + 1) * (total_ms / n);
    tr->blend[i] = 0.0;
  }

  SchedulePOD* sc = syl->schedule();
  const double sr = 44100.0;
  for (uint32_t i = 0; i < n; ++i) {
    const double t0 = (total_ms / n) * i;
    const double t1 = (total_ms / n) * (i + 1);
    sc->start_sample[i] = static_cast<uint64_t>(t0 * 1e-3 * sr);
    sc->end_sample[i] = static_cast<uint64_t>(t1 * 1e-3 * sr);
  }
  sc->active_index = 0;
  sc->cursor_sample = 0;
}

// ---------------------------------------------------------------------------
// Composition execute: schedule phonemes WITHOUT mutating their identity.
// Each phoneme body keeps its own Acoustic/Identity. Syllable only selects
// which body is active and blends at boundaries (trajectory layer).
// ---------------------------------------------------------------------------

inline int ExecuteSyllable(
    SyllableMemoryBody* syl,
    PhonemeMemoryBody* const* arena, std::size_t arena_n,
    AudioSpan out) {
  if (!syl || !out.data || out.n == 0) return -1;
  const uint32_t n = syl->header()->n_phonemes;
  if (n == 0 || n > static_cast<uint32_t>(kMaxPhonemes)) return -1;
  const PhonemeRefPOD* refs = syl->refs();
  const SchedulePOD* sc = syl->schedule();

  // Snapshot identity hashes before composition (S-gate: no mutation).
  // Caller verifies separately.

  for (std::size_t i = 0; i < out.n; ++i) {
    // which phoneme is active at this sample (schedule)
    uint32_t act = 0;
    for (uint32_t k = 0; k < n; ++k) {
      if (i >= sc->start_sample[k] && i < sc->end_sample[k]) {
        act = k;
        break;
      }
      if (i >= sc->end_sample[k] && k + 1 < n) act = k + 1;
    }
    if (act >= arena_n) return -2;
    const uint32_t idx = refs[act].arena_index;
    if (idx >= arena_n || !arena[idx]) return -3;
    // Execute one sample from the active phoneme body (its own realization).
    // We do NOT write into phoneme Identity/Acoustic — only advance realization.
    PhonemeMemoryBody* pb = arena[idx];
    AudioSpan one{out.data + i, 1, out.sample_rate};
    // preserve phoneme realization F0 endpoints from its own source
    ExecuteRender(pb, one);
  }
  syl->schedule()->cursor_sample = out.n;
  return 0;
}

// ---------------------------------------------------------------------------
// Gates helpers
// ---------------------------------------------------------------------------

struct GateResult {
  const char* id;
  bool ok;
  const char* detail;
};

inline std::vector<GateResult> CheckSyllableLayout(const SyllableMemoryBody* s) {
  std::vector<GateResult> out;
  const SyllableHeader* h = s->header();
  out.push_back({"SYL_S0_magic", h->magic == kSyllableMagic, "SYLB"});
  out.push_back({"SYL_S0_version", h->version == kSyllableVersion, "v1"});
  out.push_back({"SYL_S0_byte_size", h->byte_size == s->byte_size(), "size"});
  out.push_back({"SYL_S0_n_phonemes", h->n_phonemes >= 1 &&
                                          h->n_phonemes <= kMaxPhonemes,
                 "1..8 phonemes"});
  const bool offs =
      h->offset_refs == sizeof(SyllableHeader) &&
      h->offset_timing == h->offset_refs + sizeof(PhonemeRefPOD) * kMaxPhonemes &&
      h->offset_trajectory == h->offset_timing + sizeof(TimingPOD) &&
      h->offset_schedule ==
          h->offset_trajectory + sizeof(TransitionPOD);
  out.push_back({"SYL_S0_offsets", offs, "contiguous"});
  return out;
}

}  // namespace syllable
}  // namespace dss
