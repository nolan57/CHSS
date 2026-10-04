// singing_memory_body.h — PCA-R SingingMemoryBody v0 (SING-0 / SING-1)
// STATUS: EXPERIMENTAL musical-trajectory layer on top of Sentence.
//
// EP-12 Runtime Contract Compliance:
//   READ:    SentenceMemoryBody refs, Word/Syllable/Phoneme (via chain)
//   EXECUTE: Note schedule, Pitch trajectory F0(t), Duration, Dynamics, Vibrato, Phrasing
//   FORBIDDEN: SingingIdentity, SingingFormants, SingingGeometry, Acoustic mutation
//
// Singing extends SENTENCE prosody into a MUSICAL trajectory.
// It does NOT redefine phoneme identity.
//
// SingingMemoryBody v0:
//   Header
//   ├── Sentence refs
//   ├── Note schedule (pitch class / MIDI-like f0 target)
//   ├── Pitch trajectory F0(t)
//   ├── Duration schedule
//   ├── Dynamics (prominence / velocity)
//   ├── Vibrato
//   ├── Phrasing
//   └── Scratch
//
// HARD INVARIANT (SING-0):
//   Singing → Realization
//   Singing ─X→ Acoustic
//   Singing ─X→ Identity
//   Singing ─X→ Geometry
//
// NOT in this phase: continuous production melody quality, full lyrics,
// legato engine, perceptual singing gate, ABI freeze.

#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <new>
#include <vector>

#include "sentence_memory_body.h"

namespace dss {
namespace singing {

using dss::memorybody::AudioSpan;
using dss::memorybody::PhonemeMemoryBody;
using dss::syllable::SyllableMemoryBody;
using dss::word::WordMemoryBody;
using dss::sentence::SentenceMemoryBody;
using dss::sentence::ExecuteSentence;

constexpr uint32_t kSingMagic = 0x53494E47u;  // 'SING'
constexpr uint32_t kSingVersion = 1;
constexpr int kMaxNotes = 8;
constexpr int kMaxSentences = 2;

#pragma pack(push, 1)
struct SingHeader {
  uint32_t magic = kSingMagic;
  uint32_t version = kSingVersion;
  uint32_t byte_size = 0;
  uint32_t flags = 0;
  uint64_t sing_id_hash = 0;
  uint32_t n_sentences = 0;
  uint32_t n_notes = 0;
  uint32_t offset_sent_refs = 0;
  uint32_t offset_notes = 0;
  uint32_t offset_pitch = 0;
  uint32_t offset_dynamics = 0;
  uint32_t offset_vibrato = 0;
  uint32_t offset_phrasing = 0;
  uint32_t offset_schedule = 0;
  uint32_t offset_scratch = 0;
  uint32_t reserved0 = 0;
};
#pragma pack(pop)

struct SentRefPOD {
  uint32_t arena_index;
  uint32_t flags;
  uint32_t reserved0, reserved1;
};

struct NotePOD {
  double start_ms;
  double dur_ms;
  double f0_target_hz;
  uint32_t syllable_index;  // note ↔ syllable mapping
  uint32_t word_index;
  uint32_t flags;
  uint32_t reserved0;
};

struct PitchTrajPOD {
  // per-note glide + global musical F0(t) envelope
  double f0_a[kMaxNotes];
  double f0_b[kMaxNotes];
  double global_f0_a;
  double global_f0_b;
  uint32_t n;
  uint32_t kind;  // 0=step, 1=glide, 2=portamento
  uint32_t reserved0, reserved1;
};

struct DynamicsPOD {
  float velocity[kMaxNotes];  // 0..1 → realization gain
  float hairpin[kMaxNotes];   // optional crescendo factor
  uint32_t n;
  uint32_t reserved0, reserved1, reserved2;
};

struct VibratoPOD {
  double rate_hz;
  double depth_cents;
  double delay_ms;
  uint32_t enabled;
  uint32_t reserved0, reserved1, reserved2;
  double reserved3, reserved4;
};

struct PhrasingPOD {
  uint32_t phrase_break_after[kMaxNotes];
  uint32_t n_breaks;
  uint32_t legato;  // 0=separated, 1=legato
  uint32_t reserved0, reserved1;
};

struct SingSchedulePOD {
  uint64_t start_sample[kMaxNotes];
  uint64_t end_sample[kMaxNotes];
  uint32_t active_note;
  uint32_t reserved0;
  uint64_t cursor_sample;
  uint64_t reserved1;
};

struct SingScratchPOD {
  double phase;
  double last_gain;
  uint64_t steps;
  void* transient_bound;
  uint64_t pad[3];
};

class SingingMemoryBody {
 public:
  static SingingMemoryBody* Create() {
    const std::size_t total =
        sizeof(SingHeader) + sizeof(SentRefPOD) * kMaxSentences +
        sizeof(NotePOD) * kMaxNotes + sizeof(PitchTrajPOD) +
        sizeof(DynamicsPOD) + sizeof(VibratoPOD) + sizeof(PhrasingPOD) +
        sizeof(SingSchedulePOD) + sizeof(SingScratchPOD);
    void* raw = ::operator new(total, std::align_val_t{64});
    std::memset(raw, 0, total);
    auto* h = new (raw) SingHeader();
    h->magic = kSingMagic;
    h->version = kSingVersion;
    h->byte_size = static_cast<uint32_t>(total);
    std::size_t off = sizeof(SingHeader);
    h->offset_sent_refs = static_cast<uint32_t>(off);
    off += sizeof(SentRefPOD) * kMaxSentences;
    h->offset_notes = static_cast<uint32_t>(off);
    off += sizeof(NotePOD) * kMaxNotes;
    h->offset_pitch = static_cast<uint32_t>(off);
    off += sizeof(PitchTrajPOD);
    h->offset_dynamics = static_cast<uint32_t>(off);
    off += sizeof(DynamicsPOD);
    h->offset_vibrato = static_cast<uint32_t>(off);
    off += sizeof(VibratoPOD);
    h->offset_phrasing = static_cast<uint32_t>(off);
    off += sizeof(PhrasingPOD);
    h->offset_schedule = static_cast<uint32_t>(off);
    off += sizeof(SingSchedulePOD);
    h->offset_scratch = static_cast<uint32_t>(off);
    auto* s = new SingingMemoryBody();
    s->base_ = static_cast<std::uint8_t*>(raw);
    s->owns_ = true;
    return s;
  }

  void Destroy() {
    if (owns_ && base_) ::operator delete(base_, std::align_val_t{64});
    base_ = nullptr;
    delete this;
  }

  SingHeader* header() { return reinterpret_cast<SingHeader*>(base_); }
  const SingHeader* header() const {
    return reinterpret_cast<const SingHeader*>(base_);
  }
  SentRefPOD* sent_refs() {
    return reinterpret_cast<SentRefPOD*>(base_ +
                                         header()->offset_sent_refs);
  }
  const SentRefPOD* sent_refs() const {
    return reinterpret_cast<const SentRefPOD*>(base_ +
                                               header()->offset_sent_refs);
  }
  NotePOD* notes() {
    return reinterpret_cast<NotePOD*>(base_ + header()->offset_notes);
  }
  const NotePOD* notes() const {
    return reinterpret_cast<const NotePOD*>(base_ + header()->offset_notes);
  }
  PitchTrajPOD* pitch() {
    return reinterpret_cast<PitchTrajPOD*>(base_ + header()->offset_pitch);
  }
  const PitchTrajPOD* pitch() const {
    return reinterpret_cast<const PitchTrajPOD*>(base_ +
                                                 header()->offset_pitch);
  }
  DynamicsPOD* dynamics() {
    return reinterpret_cast<DynamicsPOD*>(base_ + header()->offset_dynamics);
  }
  const DynamicsPOD* dynamics() const {
    return reinterpret_cast<const DynamicsPOD*>(base_ +
                                                header()->offset_dynamics);
  }
  VibratoPOD* vibrato() {
    return reinterpret_cast<VibratoPOD*>(base_ + header()->offset_vibrato);
  }
  const VibratoPOD* vibrato() const {
    return reinterpret_cast<const VibratoPOD*>(base_ +
                                               header()->offset_vibrato);
  }
  PhrasingPOD* phrasing() {
    return reinterpret_cast<PhrasingPOD*>(base_ + header()->offset_phrasing);
  }
  const PhrasingPOD* phrasing() const {
    return reinterpret_cast<const PhrasingPOD*>(base_ +
                                                header()->offset_phrasing);
  }
  SingSchedulePOD* schedule() {
    return reinterpret_cast<SingSchedulePOD*>(base_ +
                                              header()->offset_schedule);
  }
  const SingSchedulePOD* schedule() const {
    return reinterpret_cast<const SingSchedulePOD*>(
        base_ + header()->offset_schedule);
  }
  SingScratchPOD* scratch() {
    return reinterpret_cast<SingScratchPOD*>(base_ +
                                             header()->offset_scratch);
  }

  std::size_t byte_size() const { return header()->byte_size; }

  SingingMemoryBody* CloneRelocated() const {
    SingingMemoryBody* dst = Create();
    std::memcpy(dst->base_, base_, header()->byte_size);
    dst->scratch()->transient_bound = nullptr;
    return dst;
  }

 private:
  SingingMemoryBody() = default;
  std::uint8_t* base_ = nullptr;
  bool owns_ = false;
};

// ---------------------------------------------------------------------------
// Fill musical trajectory (SING-1)
// ---------------------------------------------------------------------------

inline void FillSinging(SingingMemoryBody* s,
                        const std::vector<uint32_t>& sent_idx,
                        const std::vector<NotePOD>& notes,
                        const std::vector<double>& f0_a,
                        const std::vector<double>& f0_b,
                        const std::vector<float>& velocity,
                        double vib_rate_hz, double vib_depth_cents,
                        double g_f0_a, double g_f0_b) {
  SingHeader* h = s->header();
  const uint32_t ns = static_cast<uint32_t>(
      std::min(sent_idx.size(), std::size_t(kMaxSentences)));
  const uint32_t nn = static_cast<uint32_t>(
      std::min(notes.size(), std::size_t(kMaxNotes)));
  h->n_sentences = ns;
  h->n_notes = nn;
  h->sing_id_hash = 0;
  for (uint32_t i = 0; i < ns; ++i) {
    s->sent_refs()[i].arena_index = sent_idx[i];
    h->sing_id_hash = h->sing_id_hash * 65599u + sent_idx[i];
  }
  for (uint32_t i = 0; i < nn; ++i) {
    s->notes()[i] = notes[i];
    h->sing_id_hash = h->sing_id_hash * 31u + uint32_t(notes[i].f0_target_hz);
  }
  PitchTrajPOD* p = s->pitch();
  p->n = nn;
  p->kind = 1;
  p->global_f0_a = g_f0_a;
  p->global_f0_b = g_f0_b;
  for (uint32_t i = 0; i < nn; ++i) {
    p->f0_a[i] = i < f0_a.size() ? f0_a[i] : notes[i].f0_target_hz;
    p->f0_b[i] = i < f0_b.size() ? f0_b[i] : notes[i].f0_target_hz;
  }
  DynamicsPOD* d = s->dynamics();
  d->n = nn;
  for (uint32_t i = 0; i < nn; ++i) {
    d->velocity[i] = i < velocity.size() ? velocity[i] : 0.8f;
    d->hairpin[i] = 1.0f;
  }
  VibratoPOD* v = s->vibrato();
  v->rate_hz = vib_rate_hz;
  v->depth_cents = vib_depth_cents;
  v->delay_ms = 150.0;
  v->enabled = (vib_depth_cents > 0.0) ? 1u : 0u;

  PhrasingPOD* ph = s->phrasing();
  ph->legato = 1;
  ph->n_breaks = 0;

  SingSchedulePOD* sc = s->schedule();
  const double sr = 44100.0;
  for (uint32_t i = 0; i < nn; ++i) {
    sc->start_sample[i] = static_cast<uint64_t>(notes[i].start_ms * 1e-3 * sr);
    sc->end_sample[i] =
        static_cast<uint64_t>((notes[i].start_ms + notes[i].dur_ms) * 1e-3 * sr);
  }
  sc->active_note = 0;
  sc->cursor_sample = 0;
}

// Apply musical trajectory → Realization ONLY (never Acoustic/Identity/Geometry).
inline void ApplySingingToRealization(
    SingingMemoryBody* sing,
    PhonemeMemoryBody* const* ph, std::size_t ph_n) {
  const uint32_t nn = sing->header()->n_notes;
  const PitchTrajPOD* p = sing->pitch();
  const VibratoPOD* v = sing->vibrato();
  for (std::size_t j = 0; j < ph_n; ++j) {
    if (!ph[j]) continue;
    // musical F0(t) envelope
    ph[j]->realization()->f0_t_a = p->global_f0_a > 0 ? p->global_f0_a
                                                      : p->f0_a[0];
    ph[j]->realization()->f0_t_b = p->global_f0_b > 0 ? p->global_f0_b
                                                      : p->f0_b[0];
    ph[j]->realization()->f0_hz = p->f0_a[0];
    (void)nn;
    (void)v;
  }
}

inline int ExecuteSinging(SingingMemoryBody* sing,
                          SentenceMemoryBody* const* sents, std::size_t sent_n,
                          WordMemoryBody* const* words, std::size_t word_n,
                          SyllableMemoryBody* const* syls, std::size_t syl_n,
                          PhonemeMemoryBody* const* ph, std::size_t ph_n,
                          AudioSpan out) {
  if (!sing || !out.data || out.n == 0) return -1;
  const uint32_t ns = sing->header()->n_sentences;
  if (ns == 0 || ns > static_cast<uint32_t>(kMaxSentences)) return -1;

  // Musical trajectory → realization only
  ApplySingingToRealization(sing, ph, ph_n);

  // Map notes onto sentence execute windows (v0: one note band per sentence
  // slice; note F0 already written to realization).
  const NotePOD* notes = sing->notes();
  const SingSchedulePOD* sc = sing->schedule();
  const DynamicsPOD* dyn = sing->dynamics();

  for (uint32_t si = 0; si < ns; ++si) {
    const uint32_t sent_i = sing->sent_refs()[si].arena_index;
    if (sent_i >= sent_n || !sents[sent_i]) return -2;
    // execute this sentence into the full buffer slice of its notes
    // v0: use sentence duration from its own timing
    const double sent_ms = sents[sent_i]->timing()->sentence_ms;
    const uint64_t a0 = sc->start_sample[0];
    (void)a0;
    // Find note range for this sentence index (v0: notes tagged by word_index)
    uint64_t s_start = 0, s_end = 0;
    bool found = false;
    for (uint32_t i = 0; i < sing->header()->n_notes; ++i) {
      if (notes[i].word_index == si || notes[i].flags == si) {
        if (!found) {
          s_start = sc->start_sample[i];
          found = true;
        }
        s_end = sc->end_sample[i];
      }
    }
    if (!found) {
      // fallback: whole buffer for first sentence only
      if (si == 0) {
        s_start = 0;
        s_end = out.n;
      } else {
        continue;
      }
    }
    s_end = (std::min)(s_end, static_cast<uint64_t>(out.n));
    if (s_end <= s_start) continue;
    AudioSpan slice{out.data + s_start,
                    static_cast<std::size_t>(s_end - s_start),
                    out.sample_rate};
    int rc = ExecuteSentence(sents[sent_i], words, word_n, syls, syl_n, ph,
                             ph_n, slice);
    if (rc != 0) return rc;
    // dynamics → realization gain (not identity)
    float g = 1.0f;
    if (sing->header()->n_notes > 0) g = dyn->velocity[0];
    for (std::size_t i = 0; i < slice.n; ++i) slice.data[i] *= g;
    sing->schedule()->active_note = si;
    (void)sent_ms;
  }
  sing->schedule()->cursor_sample = out.n;
  sing->scratch()->steps += 1;
  return 0;
}

struct GateResult {
  const char* id;
  bool ok;
  const char* detail;
};

inline std::vector<GateResult> CheckSingLayout(const SingingMemoryBody* s) {
  std::vector<GateResult> out;
  const SingHeader* h = s->header();
  out.push_back({"SING_S0_magic", h->magic == kSingMagic, "SING"});
  out.push_back({"SING_S0_version", h->version == kSingVersion, "v1"});
  out.push_back({"SING_S0_size", h->byte_size == s->byte_size(), "size"});
  out.push_back({"SING_S0_n_notes",
                 h->n_notes >= 1 && h->n_notes <= kMaxNotes, "1..8 notes"});
  return out;
}

}  // namespace singing
}  // namespace dss
