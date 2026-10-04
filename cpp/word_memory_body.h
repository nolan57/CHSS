// word_memory_body.h — PCA-R Word Memory Body v0
// STATUS: EXPERIMENTAL — not ABI. Semantic boundary frozen at syllable layer.
//
// EP-12 Runtime Contract Compliance:
//   READ:    SyllableMemoryBody refs, PhonemeComponent (via syllable→phoneme chain)
//   EXECUTE: Inter-syllable timing, Stress/prominence (realization gain only), Schedule
//   FORBIDDEN: WordIdentityAcoustic, WordFormants, WordGeometry, Phoneme identity mutation
//
// WordMemoryBody v0 (disciplined):
//   ├── Header
//   ├── Syllable refs / offsets   → external syllable arena
//   ├── Inter-syllable timing
//   ├── Stress / prominence
//   ├── Word-level schedule
//   └── Scratch
//
// FORBIDDEN on this layer: WordIdentityAcoustic, WordFormants, WordGeometry.
// Identity lives on phoneme bodies; composition layers never absorb it.
//
// Semantic rule (frozen SYL-C):
//   Composition SHALL reference executable bodies; SHALL NOT mutate
//   phoneme Identity or Acoustic state.

#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <new>
#include <vector>

#include "syllable_memory_body.h"

namespace dss {
namespace word {

using dss::memorybody::AudioSpan;
using dss::memorybody::PhonemeMemoryBody;
using dss::syllable::SyllableMemoryBody;
using dss::syllable::ExecuteSyllable;

constexpr uint32_t kWordMagic = 0x57524442u;  // 'WRDB'
constexpr uint32_t kWordVersion = 1;
constexpr int kMaxSyllables = 6;

#pragma pack(push, 1)
struct WordHeader {
  uint32_t magic = kWordMagic;
  uint32_t version = kWordVersion;
  uint32_t byte_size = 0;
  uint32_t flags = 0;
  uint64_t word_id_hash = 0;
  uint32_t n_syllables = 0;
  uint32_t offset_refs = 0;
  uint32_t offset_timing = 0;
  uint32_t offset_stress = 0;
  uint32_t offset_schedule = 0;
  uint32_t offset_scratch = 0;
  uint32_t reserved0 = 0;
};
#pragma pack(pop)

struct SylRefPOD {
  uint32_t arena_index;
  uint32_t flags;
  uint32_t reserved0, reserved1;
};

struct InterSylTimingPOD {
  double word_ms;
  double gap_ms[kMaxSyllables];  // gap after each syllable
  double syl_dur_ms[kMaxSyllables];
  uint32_t n;
  uint32_t reserved0, reserved1, reserved2;
};

struct StressPOD {
  float prominence[kMaxSyllables];  // 0..1
  uint32_t primary_index;
  uint32_t n;
  uint32_t reserved0, reserved1;
};

struct WordSchedulePOD {
  uint64_t start_sample[kMaxSyllables];
  uint64_t end_sample[kMaxSyllables];
  uint32_t active_index;
  uint32_t reserved0;
  uint64_t cursor_sample;
  uint64_t reserved1;
};

struct WordScratchPOD {
  double last_gain;
  uint64_t steps;
  void* transient_bound;
  uint64_t pad[4];
};

class WordMemoryBody {
 public:
  static WordMemoryBody* Create() {
    const std::size_t total =
        sizeof(WordHeader) + sizeof(SylRefPOD) * kMaxSyllables +
        sizeof(InterSylTimingPOD) + sizeof(StressPOD) +
        sizeof(WordSchedulePOD) + sizeof(WordScratchPOD);
    void* raw = ::operator new(total, std::align_val_t{64});
    std::memset(raw, 0, total);
    auto* h = new (raw) WordHeader();
    h->magic = kWordMagic;
    h->version = kWordVersion;
    h->byte_size = static_cast<uint32_t>(total);
    std::size_t off = sizeof(WordHeader);
    h->offset_refs = static_cast<uint32_t>(off);
    off += sizeof(SylRefPOD) * kMaxSyllables;
    h->offset_timing = static_cast<uint32_t>(off);
    off += sizeof(InterSylTimingPOD);
    h->offset_stress = static_cast<uint32_t>(off);
    off += sizeof(StressPOD);
    h->offset_schedule = static_cast<uint32_t>(off);
    off += sizeof(WordSchedulePOD);
    h->offset_scratch = static_cast<uint32_t>(off);
    auto* w = new WordMemoryBody();
    w->base_ = static_cast<std::uint8_t*>(raw);
    w->owns_ = true;
    return w;
  }

  void Destroy() {
    if (owns_ && base_) ::operator delete(base_, std::align_val_t{64});
    base_ = nullptr;
    delete this;
  }

  WordHeader* header() { return reinterpret_cast<WordHeader*>(base_); }
  const WordHeader* header() const {
    return reinterpret_cast<const WordHeader*>(base_);
  }
  SylRefPOD* refs() {
    return reinterpret_cast<SylRefPOD*>(base_ + header()->offset_refs);
  }
  const SylRefPOD* refs() const {
    return reinterpret_cast<const SylRefPOD*>(base_ + header()->offset_refs);
  }
  InterSylTimingPOD* timing() {
    return reinterpret_cast<InterSylTimingPOD*>(base_ +
                                                header()->offset_timing);
  }
  const InterSylTimingPOD* timing() const {
    return reinterpret_cast<const InterSylTimingPOD*>(
        base_ + header()->offset_timing);
  }
  StressPOD* stress() {
    return reinterpret_cast<StressPOD*>(base_ + header()->offset_stress);
  }
  const StressPOD* stress() const {
    return reinterpret_cast<const StressPOD*>(base_ + header()->offset_stress);
  }
  WordSchedulePOD* schedule() {
    return reinterpret_cast<WordSchedulePOD*>(base_ +
                                              header()->offset_schedule);
  }
  const WordSchedulePOD* schedule() const {
    return reinterpret_cast<const WordSchedulePOD*>(
        base_ + header()->offset_schedule);
  }
  WordScratchPOD* scratch() {
    return reinterpret_cast<WordScratchPOD*>(base_ +
                                             header()->offset_scratch);
  }

  std::size_t byte_size() const { return header()->byte_size; }

  WordMemoryBody* CloneRelocated() const {
    WordMemoryBody* dst = Create();
    std::memcpy(dst->base_, base_, header()->byte_size);
    dst->scratch()->transient_bound = nullptr;
    return dst;
  }

 private:
  WordMemoryBody() = default;
  std::uint8_t* base_ = nullptr;
  bool owns_ = false;
};

inline void FillWord(WordMemoryBody* w,
                     const std::vector<uint32_t>& syl_indices,
                     const std::vector<double>& syl_dur_ms,
                     const std::vector<double>& gap_ms,
                     const std::vector<float>& prominence,
                     uint32_t primary = 0) {
  WordHeader* h = w->header();
  const uint32_t n = static_cast<uint32_t>(
      std::min(syl_indices.size(), std::size_t(kMaxSyllables)));
  h->n_syllables = n;
  h->word_id_hash = 0;
  for (uint32_t i = 0; i < n; ++i) {
    h->word_id_hash = h->word_id_hash * 16777619u + syl_indices[i];
  }
  for (uint32_t i = 0; i < n; ++i) {
    w->refs()[i].arena_index = syl_indices[i];
    w->refs()[i].flags = 0;
  }
  InterSylTimingPOD* t = w->timing();
  t->n = n;
  double total = 0.0;
  for (uint32_t i = 0; i < n; ++i) {
    t->syl_dur_ms[i] = i < syl_dur_ms.size() ? syl_dur_ms[i] : 100.0;
    t->gap_ms[i] = i < gap_ms.size() ? gap_ms[i] : 10.0;
    total += t->syl_dur_ms[i] + t->gap_ms[i];
  }
  t->word_ms = total;
  StressPOD* st = w->stress();
  st->n = n;
  st->primary_index = primary < n ? primary : 0;
  for (uint32_t i = 0; i < n; ++i) {
    st->prominence[i] = i < prominence.size() ? prominence[i] : 0.5f;
  }
  WordSchedulePOD* sc = w->schedule();
  const double sr = 44100.0;
  double tms = 0.0;
  for (uint32_t i = 0; i < n; ++i) {
    sc->start_sample[i] = static_cast<uint64_t>(tms * 1e-3 * sr);
    tms += t->syl_dur_ms[i];
    sc->end_sample[i] = static_cast<uint64_t>(tms * 1e-3 * sr);
    tms += t->gap_ms[i];
  }
  sc->active_index = 0;
  sc->cursor_sample = 0;
}

// Execute word: schedule syllables → each syllable schedules phonemes.
// Word layer applies stress gain to output — does NOT touch phoneme acoustic.
inline int ExecuteWord(WordMemoryBody* w,
                       SyllableMemoryBody* const* syl_arena, std::size_t syl_n,
                       PhonemeMemoryBody* const* ph_arena, std::size_t ph_n,
                       AudioSpan out) {
  if (!w || !out.data || out.n == 0) return -1;
  const uint32_t n = w->header()->n_syllables;
  if (n == 0 || n > static_cast<uint32_t>(kMaxSyllables)) return -1;
  const SylRefPOD* refs = w->refs();
  const WordSchedulePOD* sc = w->schedule();
  const StressPOD* stress = w->stress();

  // render each syllable into its slice, apply prominence gain
  for (uint32_t k = 0; k < n; ++k) {
    const uint32_t idx = refs[k].arena_index;
    if (idx >= syl_n || !syl_arena[idx]) return -2;
    const uint64_t a = sc->start_sample[k];
    const uint64_t b = (std::min)(sc->end_sample[k], static_cast<uint64_t>(out.n));
    if (b <= a) continue;
    const std::size_t len = static_cast<std::size_t>(b - a);
    AudioSpan slice{out.data + a, len, out.sample_rate};
    int rc = ExecuteSyllable(syl_arena[idx], ph_arena, ph_n, slice);
    if (rc != 0) return rc;
    const float g = stress->prominence[k];
    for (std::size_t i = 0; i < len; ++i) {
      out.data[a + i] *= g;
    }
    w->schedule()->active_index = k;
  }
  w->schedule()->cursor_sample = out.n;
  w->scratch()->steps += 1;
  return 0;
}

struct GateResult {
  const char* id;
  bool ok;
  const char* detail;
};

inline std::vector<GateResult> CheckWordLayout(const WordMemoryBody* w) {
  std::vector<GateResult> out;
  const WordHeader* h = w->header();
  out.push_back({"W_S0_magic", h->magic == kWordMagic, "WRDB"});
  out.push_back({"W_S0_version", h->version == kWordVersion, "v1"});
  out.push_back({"W_S0_size", h->byte_size == w->byte_size(), "size"});
  out.push_back({"W_S0_n_syl", h->n_syllables >= 1 && h->n_syllables <= kMaxSyllables,
                 "1..6 syllables"});
  const bool offs =
      h->offset_refs == sizeof(WordHeader) &&
      h->offset_timing == h->offset_refs + sizeof(SylRefPOD) * kMaxSyllables &&
      h->offset_stress == h->offset_timing + sizeof(InterSylTimingPOD) &&
      h->offset_schedule == h->offset_stress + sizeof(StressPOD) &&
      h->offset_scratch == h->offset_schedule + sizeof(WordSchedulePOD);
  out.push_back({"W_S0_offsets", offs, "contiguous"});
  return out;
}

}  // namespace word
}  // namespace dss
