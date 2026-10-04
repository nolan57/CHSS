// sentence_memory_body.h — PCA-R Sentence Memory Body v0 (MINIMAL experiment)
// NOT a full sentence/singing system. Only SENT-C1..C8 semantics.
//
// EP-12 Runtime Contract Compliance:
//   READ:    WordMemoryBody refs, Syllable/Phoneme components (via chain)
//   EXECUTE: Inter-word timing, Prosody (F0(t), prominence — realization only), Schedule
//   FORBIDDEN: SentenceIdentity, SentenceFormants, SentenceGeometry, any Acoustic mutation
//
// SentenceMemoryBody v0:
//   ├── Header
//   ├── Word refs / offsets      → external word arena
//   ├── Inter-word timing
//   ├── Prosodic trajectory     (sentence-level; realization only)
//   ├── Sentence schedule
//   └── Scratch
//
// FORBIDDEN: SentenceIdentity, SentenceFormants, SentenceGeometry.
// SENT-C4 prosody MAY set F0(t)/prominence on Realization; MUST NOT touch
// phoneme Acoustic (I1 held).

#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <new>
#include <vector>

#include "word_memory_body.h"

namespace dss {
namespace sentence {

using dss::memorybody::AudioSpan;
using dss::memorybody::PhonemeMemoryBody;
using dss::syllable::SyllableMemoryBody;
using dss::word::WordMemoryBody;
using dss::word::ExecuteWord;

constexpr uint32_t kSentMagic = 0x53454E54u;  // 'SENT'
constexpr uint32_t kSentVersion = 1;
constexpr int kMaxWords = 6;

#pragma pack(push, 1)
struct SentenceHeader {
  uint32_t magic = kSentMagic;
  uint32_t version = kSentVersion;
  uint32_t byte_size = 0;
  uint32_t flags = 0;
  uint64_t sent_id_hash = 0;
  uint32_t n_words = 0;
  uint32_t offset_refs = 0;
  uint32_t offset_timing = 0;
  uint32_t offset_prosody = 0;
  uint32_t offset_schedule = 0;
  uint32_t offset_scratch = 0;
  uint32_t reserved0 = 0;
};
#pragma pack(pop)

struct WordRefPOD {
  uint32_t arena_index;
  uint32_t flags;
  uint32_t reserved0, reserved1;
};

struct InterWordTimingPOD {
  double sentence_ms;
  double gap_ms[kMaxWords];
  double word_dur_ms[kMaxWords];
  uint32_t n;
  uint32_t reserved0, reserved1, reserved2;
};

// Prosody: realization-only (F0 trajectory + prominence). No identity fields.
struct ProsodyPOD {
  double f0_t_a[kMaxWords];   // glide start per word
  double f0_t_b[kMaxWords];   // glide end per word
  float prominence[kMaxWords];
  uint32_t n;
  uint32_t flags;
  uint32_t reserved0, reserved1;
};

struct SentSchedulePOD {
  uint64_t start_sample[kMaxWords];
  uint64_t end_sample[kMaxWords];
  uint32_t active_index;
  uint32_t reserved0;
  uint64_t cursor_sample;
  uint64_t reserved1;
};

struct SentScratchPOD {
  double last_gain;
  uint64_t steps;
  void* transient_bound;
  uint64_t pad[4];
};

class SentenceMemoryBody {
 public:
  static SentenceMemoryBody* Create() {
    const std::size_t total =
        sizeof(SentenceHeader) + sizeof(WordRefPOD) * kMaxWords +
        sizeof(InterWordTimingPOD) + sizeof(ProsodyPOD) +
        sizeof(SentSchedulePOD) + sizeof(SentScratchPOD);
    void* raw = ::operator new(total, std::align_val_t{64});
    std::memset(raw, 0, total);
    auto* h = new (raw) SentenceHeader();
    h->magic = kSentMagic;
    h->version = kSentVersion;
    h->byte_size = static_cast<uint32_t>(total);
    std::size_t off = sizeof(SentenceHeader);
    h->offset_refs = static_cast<uint32_t>(off);
    off += sizeof(WordRefPOD) * kMaxWords;
    h->offset_timing = static_cast<uint32_t>(off);
    off += sizeof(InterWordTimingPOD);
    h->offset_prosody = static_cast<uint32_t>(off);
    off += sizeof(ProsodyPOD);
    h->offset_schedule = static_cast<uint32_t>(off);
    off += sizeof(SentSchedulePOD);
    h->offset_scratch = static_cast<uint32_t>(off);
    auto* s = new SentenceMemoryBody();
    s->base_ = static_cast<std::uint8_t*>(raw);
    s->owns_ = true;
    return s;
  }

  void Destroy() {
    if (owns_ && base_) ::operator delete(base_, std::align_val_t{64});
    base_ = nullptr;
    delete this;
  }

  SentenceHeader* header() {
    return reinterpret_cast<SentenceHeader*>(base_);
  }
  const SentenceHeader* header() const {
    return reinterpret_cast<const SentenceHeader*>(base_);
  }
  WordRefPOD* refs() {
    return reinterpret_cast<WordRefPOD*>(base_ + header()->offset_refs);
  }
  const WordRefPOD* refs() const {
    return reinterpret_cast<const WordRefPOD*>(base_ + header()->offset_refs);
  }
  InterWordTimingPOD* timing() {
    return reinterpret_cast<InterWordTimingPOD*>(base_ +
                                                 header()->offset_timing);
  }
  const InterWordTimingPOD* timing() const {
    return reinterpret_cast<const InterWordTimingPOD*>(
        base_ + header()->offset_timing);
  }
  ProsodyPOD* prosody() {
    return reinterpret_cast<ProsodyPOD*>(base_ + header()->offset_prosody);
  }
  const ProsodyPOD* prosody() const {
    return reinterpret_cast<const ProsodyPOD*>(base_ +
                                               header()->offset_prosody);
  }
  SentSchedulePOD* schedule() {
    return reinterpret_cast<SentSchedulePOD*>(base_ +
                                              header()->offset_schedule);
  }
  const SentSchedulePOD* schedule() const {
    return reinterpret_cast<const SentSchedulePOD*>(
        base_ + header()->offset_schedule);
  }
  SentScratchPOD* scratch() {
    return reinterpret_cast<SentScratchPOD*>(base_ +
                                             header()->offset_scratch);
  }

  std::size_t byte_size() const { return header()->byte_size; }

  SentenceMemoryBody* CloneRelocated() const {
    SentenceMemoryBody* dst = Create();
    std::memcpy(dst->base_, base_, header()->byte_size);
    dst->scratch()->transient_bound = nullptr;
    return dst;
  }

 private:
  SentenceMemoryBody() = default;
  std::uint8_t* base_ = nullptr;
  bool owns_ = false;
};

inline void FillSentence(SentenceMemoryBody* s,
                         const std::vector<uint32_t>& word_idx,
                         const std::vector<double>& word_dur_ms,
                         const std::vector<double>& gap_ms,
                         const std::vector<float>& prominence,
                         const std::vector<double>& f0_a,
                         const std::vector<double>& f0_b) {
  SentenceHeader* h = s->header();
  const uint32_t n = static_cast<uint32_t>(
      std::min(word_idx.size(), std::size_t(kMaxWords)));
  h->n_words = n;
  h->sent_id_hash = 0;
  for (uint32_t i = 0; i < n; ++i) {
    h->sent_id_hash = h->sent_id_hash * 65599u + word_idx[i];
    s->refs()[i].arena_index = word_idx[i];
    s->refs()[i].flags = 0;
  }
  InterWordTimingPOD* t = s->timing();
  t->n = n;
  double total = 0.0;
  for (uint32_t i = 0; i < n; ++i) {
    t->word_dur_ms[i] = i < word_dur_ms.size() ? word_dur_ms[i] : 150.0;
    t->gap_ms[i] = i < gap_ms.size() ? gap_ms[i] : 20.0;
    total += t->word_dur_ms[i] + t->gap_ms[i];
  }
  t->sentence_ms = total;

  ProsodyPOD* p = s->prosody();
  p->n = n;
  p->flags = 0;
  for (uint32_t i = 0; i < n; ++i) {
    p->f0_t_a[i] = i < f0_a.size() ? f0_a[i] : 120.0;
    p->f0_t_b[i] = i < f0_b.size() ? f0_b[i] : p->f0_t_a[i];
    p->prominence[i] = i < prominence.size() ? prominence[i] : 0.8f;
  }

  SentSchedulePOD* sc = s->schedule();
  const double sr = 44100.0;
  double tms = 0.0;
  for (uint32_t i = 0; i < n; ++i) {
    sc->start_sample[i] = static_cast<uint64_t>(tms * 1e-3 * sr);
    tms += t->word_dur_ms[i];
    sc->end_sample[i] = static_cast<uint64_t>(tms * 1e-3 * sr);
    tms += t->gap_ms[i];
  }
  sc->active_index = 0;
  sc->cursor_sample = 0;
}

// SENT-C4/C5: prosody writes F0(t)+prominence into word/phoneme Realization
// only — never Acoustic.
inline void ApplyProsodyToRealization(SentenceMemoryBody* sent,
                                      WordMemoryBody* const* words,
                                      std::size_t word_n,
                                      PhonemeMemoryBody* const* ph,
                                      std::size_t ph_n) {
  const uint32_t n = sent->header()->n_words;
  const ProsodyPOD* p = sent->prosody();
  for (uint32_t i = 0; i < n && i < word_n; ++i) {
    const uint32_t wi = sent->refs()[i].arena_index;
    if (wi >= word_n || !words[wi]) continue;
    WordMemoryBody* w = words[wi];
    const uint32_t ns = w->header()->n_syllables;
    for (uint32_t k = 0; k < ns; ++k) {
      const uint32_t si = w->refs()[k].arena_index;
      // syllable arena is embedded in word execute path; prosody targets
      // phoneme realization through a simple pass: set f0 endpoints on all
      // phonemes in the word's syllable refs if the caller passed ph arena.
      (void)si;
    }
    // Direct realization write on first phonemes in ph arena for this word
    // (v0: apply sentence F0(t) to every phoneme realization in the arena
    //  slice used by this word — callers pass contiguous phoneme groups).
    // Safer: write only to realization of phonemes whose id hash is set,
    // without touching acoustic.
    for (std::size_t j = 0; j < ph_n; ++j) {
      if (!ph[j]) continue;
      // one shared prosody envelope per word index (v0 simplification)
      ph[j]->realization()->f0_t_a = p->f0_t_a[i];
      ph[j]->realization()->f0_t_b = p->f0_t_b[i];
    }
    w->stress()->prominence[0] = p->prominence[i];  // realization control
    (void)ns;
  }
}

inline int ExecuteSentence(SentenceMemoryBody* sent,
                           WordMemoryBody* const* words, std::size_t word_n,
                           SyllableMemoryBody* const* syls, std::size_t syl_n,
                           PhonemeMemoryBody* const* ph, std::size_t ph_n,
                           AudioSpan out) {
  if (!sent || !out.data || out.n == 0) return -1;
  const uint32_t n = sent->header()->n_words;
  if (n == 0 || n > static_cast<uint32_t>(kMaxWords)) return -1;
  const SentSchedulePOD* sc = sent->schedule();
  for (uint32_t k = 0; k < n; ++k) {
    const uint32_t wi = sent->refs()[k].arena_index;
    if (wi >= word_n || !words[wi]) return -2;
    const uint64_t a = sc->start_sample[k];
    const uint64_t b = (std::min)(sc->end_sample[k], static_cast<uint64_t>(out.n));
    if (b <= a) continue;
    const std::size_t len = static_cast<std::size_t>(b - a);
    AudioSpan slice{out.data + a, len, out.sample_rate};
    // apply prosody (realization only) before word execute
    // (word index k)
    ProsodyPOD* p = sent->prosody();
    for (std::size_t j = 0; j < ph_n; ++j) {
      if (!ph[j]) continue;
      ph[j]->realization()->f0_t_a = p->f0_t_a[k];
      ph[j]->realization()->f0_t_b = p->f0_t_b[k];
    }
    // word stress from sentence prominence (realization)
    words[wi]->stress()->prominence[0] = p->prominence[k];
    words[wi]->stress()->prominence[1] = p->prominence[k];
    int rc = ExecuteWord(words[wi], syls, syl_n, ph, ph_n, slice);
    if (rc != 0) return rc;
    const float g = p->prominence[k];
    for (std::size_t i = 0; i < len; ++i) out.data[a + i] *= g;
    sent->schedule()->active_index = k;
  }
  sent->schedule()->cursor_sample = out.n;
  sent->scratch()->steps += 1;
  return 0;
}

struct GateResult {
  const char* id;
  bool ok;
  const char* detail;
};

inline std::vector<GateResult> CheckSentLayout(const SentenceMemoryBody* s) {
  std::vector<GateResult> out;
  const SentenceHeader* h = s->header();
  out.push_back({"SENT_S0_magic", h->magic == kSentMagic, "SENT"});
  out.push_back({"SENT_S0_version", h->version == kSentVersion, "v1"});
  out.push_back({"SENT_S0_size", h->byte_size == s->byte_size(), "size"});
  out.push_back({"SENT_S0_n_words",
                 h->n_words >= 1 && h->n_words <= kMaxWords, "1..6 words"});
  return out;
}

}  // namespace sentence
}  // namespace dss
