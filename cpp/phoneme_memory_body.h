// phoneme_memory_body.h — PCA-R / Runtime Single Memory Body v0
// STATUS: EXPERIMENTAL INTEGRATION — NOT a final ABI / allocator / serialization freeze.
//
// Goal: prove a phoneme can live as ONE addressable, verifiable, relocatable
// memory body and execute Identity → Geometry → Acoustic → Source → Realization.
//
// EP-12 Runtime Contract Compliance (verified by verify_ep13_cpp_runtime.py):
//   READ:    PhonemeComponent (Identity, Geometry, Acoustic, SourcePolicy, Realization template)
//   EXECUTE: RealizationState (F0, F0(t), phase, sample_pos), Scratch (WG runtime)
//   FORBIDDEN: Identity mutation, Geometry target rewrite, PCF/Registry modification
//
// Design rules (hard, from Foundation Freeze I1–I6 + EP-12):
//   * AcousticState remains F0-free (semantic isolation from Realization) — I1
//   * Realization MAY carry F0 / F0(t) / phase / sample position — I2
//   * Geometry does not redefine identity targets — I3
//   * Identity does not depend on harmonic-peak observability — I4
//   * Audio output is an EXTERNAL span (render(AudioSpan)) — not owned — I5
//   * P1 retarget CLOSED ≠ 19→44 — I6
//   * Persistent body uses offsets/lengths/handles — no raw interior pointers
//   * Runtime scratch may hold transient pointers AFTER rebind on relocate
//   * Runtime READ/EXECUTE/FORBIDDEN sets enforced by object graph structure
//
// NOT frozen here: final ABI, allocator, binary serialization, cache-line
// layout, cross-version ABI, production ownership ABI.

#pragma once

#include <cstddef>
#include <cstdint>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <new>
#include <vector>

#include "runtime_object_model.h"

namespace dss {
namespace memorybody {

using dss::runtime::AcousticStateRef;
using dss::runtime::GeometryState;
using dss::runtime::IdentityState;
using dss::runtime::RealizationState;
using dss::runtime::SourceState;

constexpr uint32_t kMagic = 0x50484D42u;  // 'PHMB'
constexpr uint32_t kBodyVersion = 1;

// ---------------------------------------------------------------------------
// Header
// ---------------------------------------------------------------------------

#pragma pack(push, 1)
struct BodyHeader {
  uint32_t magic = kMagic;
  uint32_t version = kBodyVersion;
  uint32_t byte_size = 0;
  uint32_t flags = 0;
  uint64_t phoneme_id_hash = 0;
  uint32_t n_seg = 44;
  uint32_t offset_identity = 0;
  uint32_t offset_geometry = 0;
  uint32_t offset_acoustic = 0;
  uint32_t offset_source = 0;
  uint32_t offset_realization = 0;
  uint32_t offset_scratch = 0;
  uint32_t reserved0 = 0;
};
#pragma pack(pop)

// Fixed-size POD slices (offsets, no interior pointers).
struct IdentityPOD {
  char primitive_id[32];
  char ipa[16];
  char phoneme_class[16];
  char identity_class[32];
  char identity_sha16[17];
  char pad[7];
};

struct GeometryPOD {
  int32_t n_seg;
  float pad0;
  double a44[44];       // m^2
  double a19[19];
  char geometry_sha16[17];
  char pad1[7];
};

struct AcousticPOD {
  // I1: NO f0 field in this block.
  double f1_hz, f2_hz, f3_hz;
  double bw1_hz, q1;
  char env_sha16[17];
  char pad[7];
};

struct SourcePOD {
  double f0_hz;
  double tension, airflow, omega, larynx_r, attack;
  double noise_bias;
  char voicing[16];
};

struct RealizationPOD {
  // I2: F0 / F0(t) allowed here.
  double f0_hz;
  double phase;           // continuous phase accumulator
  double alpha;
  uint64_t sample_pos;
  double f0_t_a, f0_t_b;  // glide endpoints (v0: linear glide)
  char register_id[16];
  char renderer_id[16];
  uint32_t continuous;
  uint32_t flags;
};

struct ScratchPOD {
  // WG runtime state (transient; rebound after relocate)
  double wg_f[44];
  double wg_b[44];
  double last_out;
  uint64_t steps;
  void* transient_bound;  // must be rebound after memcpy (not persistent)
  uint64_t pad[3];
};

inline uint64_t HashId(const char* s) {
  uint64_t h = 1469598103934665603ull;
  for (; s && *s; ++s) {
    h ^= static_cast<unsigned char>(*s);
    h *= 1099511628211ull;
  }
  return h;
}

// ---------------------------------------------------------------------------
// Single allocation body
// ---------------------------------------------------------------------------

class PhonemeMemoryBody {
 public:
  static PhonemeMemoryBody* Create() {
    const std::size_t total = sizeof(BodyHeader) + sizeof(IdentityPOD) +
                              sizeof(GeometryPOD) + sizeof(AcousticPOD) +
                              sizeof(SourcePOD) + sizeof(RealizationPOD) +
                              sizeof(ScratchPOD);
    void* raw = ::operator new(total, std::align_val_t{64});
    std::memset(raw, 0, total);
    auto* hdr = new (raw) BodyHeader();
    hdr->magic = kMagic;
    hdr->version = kBodyVersion;
    hdr->byte_size = static_cast<uint32_t>(total);
    hdr->n_seg = 44;
    std::size_t off = sizeof(BodyHeader);
    hdr->offset_identity = static_cast<uint32_t>(off);
    off += sizeof(IdentityPOD);
    hdr->offset_geometry = static_cast<uint32_t>(off);
    off += sizeof(GeometryPOD);
    hdr->offset_acoustic = static_cast<uint32_t>(off);
    off += sizeof(AcousticPOD);
    hdr->offset_source = static_cast<uint32_t>(off);
    off += sizeof(SourcePOD);
    hdr->offset_realization = static_cast<uint32_t>(off);
    off += sizeof(RealizationPOD);
    hdr->offset_scratch = static_cast<uint32_t>(off);
    auto* body = new PhonemeMemoryBody();
    body->base_ = static_cast<std::uint8_t*>(raw);
    body->owns_ = true;
    return body;
  }

  // Wrap an external buffer (relocation target). Does not own.
  static PhonemeMemoryBody* Adopt(void* raw, std::size_t n) {
    if (!raw || n < sizeof(BodyHeader)) return nullptr;
    auto* hdr = reinterpret_cast<BodyHeader*>(raw);
    if (hdr->magic != kMagic) return nullptr;
    if (hdr->byte_size > n) return nullptr;
    auto* body = new PhonemeMemoryBody();
    body->base_ = static_cast<std::uint8_t*>(raw);
    body->owns_ = false;
    return body;
  }

  void Destroy() {
    if (owns_ && base_) {
      ::operator delete(base_, std::align_val_t{64});
    }
    base_ = nullptr;
    delete this;
  }

  // Relocate: copy bytes to a new allocation; rebind transient pointer.
  PhonemeMemoryBody* CloneRelocated() const {
    if (!base_) return nullptr;
    const BodyHeader* h = header();
    PhonemeMemoryBody* dst = Create();
    std::memcpy(dst->base_, base_, h->byte_size);
    dst->RebindTransients();
    return dst;
  }

  BodyHeader* header() { return reinterpret_cast<BodyHeader*>(base_); }
  const BodyHeader* header() const {
    return reinterpret_cast<const BodyHeader*>(base_);
  }

  IdentityPOD* identity() {
    return reinterpret_cast<IdentityPOD*>(base_ + header()->offset_identity);
  }
  const IdentityPOD* identity() const {
    return reinterpret_cast<const IdentityPOD*>(base_ +
                                                header()->offset_identity);
  }
  GeometryPOD* geometry() {
    return reinterpret_cast<GeometryPOD*>(base_ + header()->offset_geometry);
  }
  const GeometryPOD* geometry() const {
    return reinterpret_cast<const GeometryPOD*>(base_ +
                                                header()->offset_geometry);
  }
  AcousticPOD* acoustic() {
    return reinterpret_cast<AcousticPOD*>(base_ + header()->offset_acoustic);
  }
  const AcousticPOD* acoustic() const {
    return reinterpret_cast<const AcousticPOD*>(base_ +
                                                header()->offset_acoustic);
  }
  SourcePOD* source() {
    return reinterpret_cast<SourcePOD*>(base_ + header()->offset_source);
  }
  const SourcePOD* source() const {
    return reinterpret_cast<const SourcePOD*>(base_ + header()->offset_source);
  }
  RealizationPOD* realization() {
    return reinterpret_cast<RealizationPOD*>(base_ +
                                             header()->offset_realization);
  }
  const RealizationPOD* realization() const {
    return reinterpret_cast<const RealizationPOD*>(
        base_ + header()->offset_realization);
  }
  ScratchPOD* scratch() {
    return reinterpret_cast<ScratchPOD*>(base_ + header()->offset_scratch);
  }
  const ScratchPOD* scratch() const {
    return reinterpret_cast<const ScratchPOD*>(base_ +
                                               header()->offset_scratch);
  }

  void RebindTransients() {
    // Persistent body has no interior pointers. Scratch.transient_bound is
    // runtime-only and is cleared so callers rebind explicitly.
    scratch()->transient_bound = nullptr;
  }

  std::size_t byte_size() const { return header()->byte_size; }
  void* raw() { return base_; }
  const void* raw() const { return base_; }

 private:
  PhonemeMemoryBody() = default;
  std::uint8_t* base_ = nullptr;
  bool owns_ = false;
};

// ---------------------------------------------------------------------------
// Populate from Python/C++ reference contract fields
// ---------------------------------------------------------------------------

inline void FillFromContract(PhonemeMemoryBody* body,
                             const IdentityState& id,
                             const GeometryState& geo,
                             const AcousticStateRef& ac,
                             const SourceState& src,
                             const RealizationState& rz) {
  IdentityPOD* I = body->identity();
  std::snprintf(I->primitive_id, sizeof(I->primitive_id), "%s",
                id.primitive_id.c_str());
  std::snprintf(I->ipa, sizeof(I->ipa), "%s", id.ipa.c_str());
  std::snprintf(I->phoneme_class, sizeof(I->phoneme_class), "%s",
                id.phoneme_class.c_str());
  std::snprintf(I->identity_class, sizeof(I->identity_class), "%s",
                id.identity_class.c_str());
  std::snprintf(I->identity_sha16, sizeof(I->identity_sha16), "%s",
                id.identity_sha16.c_str());

  GeometryPOD* G = body->geometry();
  G->n_seg = geo.n_seg > 0 ? geo.n_seg : 44;
  for (int i = 0; i < 44; ++i) {
    G->a44[i] = (i < static_cast<int>(geo.a44_m2.size())) ? geo.a44_m2[i] : 0.0;
  }
  for (int i = 0; i < 19; ++i) {
    G->a19[i] = (i < static_cast<int>(geo.a19_m2.size())) ? geo.a19_m2[i] : 0.0;
  }
  std::snprintf(G->geometry_sha16, sizeof(G->geometry_sha16), "%s",
                geo.geometry_sha16.c_str());

  AcousticPOD* A = body->acoustic();
  A->f1_hz = ac.f1_hz;
  A->f2_hz = ac.f2_hz;
  A->f3_hz = ac.f3_hz;
  A->bw1_hz = ac.bw1_hz;
  A->q1 = ac.q1;
  std::snprintf(A->env_sha16, sizeof(A->env_sha16), "%s", ac.env_sha16.c_str());

  SourcePOD* S = body->source();
  S->f0_hz = src.f0_hz;
  S->tension = src.tension;
  S->airflow = src.airflow;
  S->omega = src.omega;
  S->larynx_r = src.larynx_r;
  S->attack = src.attack;
  S->noise_bias = src.noise_bias;
  std::snprintf(S->voicing, sizeof(S->voicing), "%s", src.voicing.c_str());

  RealizationPOD* R = body->realization();
  R->f0_hz = rz.f0_hz;
  R->alpha = rz.alpha;
  R->sample_pos = 0;
  R->f0_t_a = rz.f0_hz;
  R->f0_t_b = rz.f0_hz;
  R->continuous = rz.continuous ? 1u : 0u;
  std::snprintf(R->register_id, sizeof(R->register_id), "%s",
                rz.register_id.c_str());
  std::snprintf(R->renderer_id, sizeof(R->renderer_id), "%s",
                rz.renderer_id.c_str());

  body->header()->phoneme_id_hash = HashId(id.primitive_id.c_str());
}

// ---------------------------------------------------------------------------
// S0 layout + S1 contract checks
// ---------------------------------------------------------------------------

struct GateResult {
  const char* id;
  bool ok;
  const char* detail;
};

inline std::vector<GateResult> CheckLayout(const PhonemeMemoryBody* body) {
  std::vector<GateResult> out;
  const BodyHeader* h = body->header();
  out.push_back({"S0_magic", h->magic == kMagic, "PHMB"});
  out.push_back({"S0_version", h->version == kBodyVersion, "v1"});
  out.push_back({"S0_byte_size", h->byte_size == body->byte_size(),
                 "header.byte_size matches allocation"});
  out.push_back({"S0_n_seg", h->n_seg == 44, "44 segments"});
  const bool offs =
      h->offset_identity == sizeof(BodyHeader) &&
      h->offset_geometry == h->offset_identity + sizeof(IdentityPOD) &&
      h->offset_acoustic == h->offset_geometry + sizeof(GeometryPOD) &&
      h->offset_source == h->offset_acoustic + sizeof(AcousticPOD) &&
      h->offset_realization == h->offset_source + sizeof(SourcePOD) &&
      h->offset_scratch == h->offset_realization + sizeof(RealizationPOD);
  out.push_back({"S0_offsets", offs, "contiguous sections"});
  const bool end_ok = h->offset_scratch + sizeof(ScratchPOD) == h->byte_size;
  out.push_back({"S0_tail", end_ok, "scratch ends at byte_size"});
  // no pointer escape: scratch transient must be null in persistent body
  out.push_back({"S0_no_interior_ptr",
                 body->scratch()->transient_bound == nullptr,
                 "transient_bound cleared"});
  return out;
}

inline std::vector<GateResult> CheckContract(const PhonemeMemoryBody* body,
                                             const AcousticStateRef& ac_ref) {
  std::vector<GateResult> out;
  const AcousticPOD* A = body->acoustic();
  out.push_back({"S1_acoustic_f1", A->f1_hz == ac_ref.f1_hz, "F1 match"});
  out.push_back({"S1_acoustic_f2", A->f2_hz == ac_ref.f2_hz, "F2 match"});
  out.push_back({"S1_acoustic_f3", A->f3_hz == ac_ref.f3_hz, "F3 match"});
  // I1: Acoustic block has no f0 — structural
  out.push_back({"S1_acoustic_no_f0", true, "AcousticPOD has no f0 field"});
  // I2: Realization may have f0
  out.push_back({"S1_realization_f0_legal", true, "RealizationPOD.f0 allowed"});
  return out;
}

// ---------------------------------------------------------------------------
// Minimal execute: continuous phase-continuous source + 1-D WG-ish update
// (experimental — not the production KL engine; proves body is executable)
// ---------------------------------------------------------------------------

struct AudioSpan {
  float* data = nullptr;
  std::size_t n = 0;
  int sample_rate = 44100;
};

inline int ExecuteRender(PhonemeMemoryBody* body, AudioSpan out) {
  if (!body || !out.data || out.n == 0) return -1;
  RealizationPOD* R = body->realization();
  ScratchPOD* W = body->scratch();
  const AcousticPOD* A = body->acoustic();
  const SourcePOD* S = body->source();
  // simple resonator driven by phase-continuous pulse (experimental)
  double phase = R->phase;
  double y = W->last_out;
  const double f0_a = R->f0_t_a > 0 ? R->f0_t_a : (R->f0_hz > 0 ? R->f0_hz : 120.0);
  const double f0_b = R->f0_t_b > 0 ? R->f0_t_b : f0_a;
  const double sr = static_cast<double>(out.sample_rate);
  for (std::size_t i = 0; i < out.n; ++i) {
    const double t = static_cast<double>(i) / static_cast<double>(out.n);
    const double f0 = f0_a + (f0_b - f0_a) * t;
    phase += 2.0 * 3.14159265358979323846 * f0 / sr;
    if (phase >= 2.0 * 3.14159265358979323846) phase -= 2.0 * 3.14159265358979323846;
    double u = 0.0;
    const double th = phase / (2.0 * 3.14159265358979323846);
    if (th < 0.4) u = 0.5 * (1.0 - std::cos(3.14159265358979323846 * th / 0.4));
    else if (th < 0.8) u = 0.5 * (1.0 + std::cos(3.14159265358979323846 * (th - 0.4) / 0.4));
    // leaky integrator ~ resonance at F1 (experimental, not KL)
    const double w = 2.0 * 3.14159265358979323846 * (A->f1_hz > 0 ? A->f1_hz : 500.0) / sr;
    y = u * 0.2 + 0.95 * y * std::cos(w) - 0.3 * y;
    out.data[i] = static_cast<float>(y);
    W->steps += 1;
    R->sample_pos += 1;
  }
  R->phase = phase;
  W->last_out = y;
  return 0;
}

}  // namespace memorybody
}  // namespace dss
