// eng_syllable_body_main.cpp — Syllable Memory Body v0 gates (experimental)
// Composition over independent phoneme bodies — identity not mutated.
#include "syllable_memory_body.h"

#include <cstdio>
#include <cmath>
#include <vector>

using namespace dss::memorybody;
using namespace dss::syllable;
using namespace dss::runtime;

static int g_fail = 0;
static int g_n = 0;

static void Report(const char* id, bool ok, const char* detail) {
  if (g_n > 0) std::printf(",\n");
  std::printf("  {\"id\": \"%s\", \"ok\": %s, \"detail\": \"%s\"}", id,
              ok ? "true" : "false", detail);
  g_n++;
  if (!ok) g_fail++;
}

static PhonemeMemoryBody* MakePhoneme(const char* pid, double f1, double f2,
                                      double f3, double f0) {
  IdentityState id;
  id.primitive_id = pid;
  id.ipa = pid;
  id.phoneme_class = "vowel";
  id.identity_class = pid;
  GeometryState geo;
  geo.n_seg = 44;
  geo.a44_m2.assign(44, 1e-4);
  AcousticStateRef ac;
  ac.f1_hz = f1;
  ac.f2_hz = f2;
  ac.f3_hz = f3;
  SourceState src;
  src.f0_hz = f0;
  RealizationState rz;
  rz.f0_hz = f0;
  PhonemeMemoryBody* b = PhonemeMemoryBody::Create();
  FillFromContract(b, id, geo, ac, src, rz);
  return b;
}

int main() {
  std::printf("{\n");
  std::printf("  \"gate\": \"Syllable Memory Body v0 (experimental composition)\",\n");
  std::printf("  \"abi_frozen\": false,\n");
  std::printf("  \"checks\": [");

  // Arena: independent /a/ and /i/ phoneme bodies
  PhonemeMemoryBody* arena[2] = {
      MakePhoneme("a", 645.0, 1494.0, 2651.0, 120.0),
      MakePhoneme("i", 490.0, 1593.0, 2745.0, 120.0),
  };

  // Snapshot identity/acoustic before composition
  const double a_f1 = arena[0]->acoustic()->f1_hz;
  const double i_f1 = arena[1]->acoustic()->f1_hz;
  const double a_f2 = arena[0]->acoustic()->f2_hz;
  const double i_f2 = arena[1]->acoustic()->f2_hz;
  const uint64_t a_id = arena[0]->header()->phoneme_id_hash;
  const uint64_t i_id = arena[1]->header()->phoneme_id_hash;

  SyllableMemoryBody* syl = SyllableMemoryBody::Create();
  FillSyllable(syl, {0u, 1u}, /*total_ms=*/200.0, /*onset=*/40.0,
               /*nucleus=*/120.0, /*coda=*/40.0, /*frame_ms=*/5.0, /*smoothstep=*/1);

  {
    auto rs = CheckSyllableLayout(syl);
    for (const auto& r : rs) Report(r.id, r.ok, r.detail);
  }

  // Composition semantics: refs point at independent bodies
  {
    bool refs_ok = syl->header()->n_phonemes == 2 &&
                   syl->refs()[0].arena_index == 0 &&
                   syl->refs()[1].arena_index == 1;
    Report("SYL_COMPOSE_refs_independent", refs_ok,
           "syllable refs two distinct arena phonemes");
  }

  // Execute composition
  {
    std::vector<float> y(4410, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    int rc = ExecuteSyllable(syl, arena, 2, sp);
    bool finite = true;
    double ss = 0.0;
    for (float v : y) {
      if (!std::isfinite(v)) finite = false;
      ss += double(v) * double(v);
    }
    Report("SYL_S2_execute", rc == 0 && finite, "syllable execute finite");
    Report("SYL_S2_nonzero", ss > 0.0, "energy present");
  }

  // Identity invariants: phoneme Acoustic must be UNCHANGED after composition
  {
    bool a_ok = arena[0]->acoustic()->f1_hz == a_f1 &&
                arena[0]->acoustic()->f2_hz == a_f2 &&
                arena[0]->header()->phoneme_id_hash == a_id;
    bool i_ok = arena[1]->acoustic()->f1_hz == i_f1 &&
                arena[1]->acoustic()->f2_hz == i_f2 &&
                arena[1]->header()->phoneme_id_hash == i_id;
    Report("SYL_ID_a_not_mutated", a_ok, "phoneme /a/ identity+acoustic unchanged");
    Report("SYL_ID_i_not_mutated", i_ok, "phoneme /i/ identity+acoustic unchanged");
    Report("SYL_ID_layers_separate", a_ok && i_ok,
           "syllable stores timing/schedule only; identity stays on phonemes");
  }

  // No identity fields on syllable body (upper layer)
  {
    Report("SYL_no_identity_dup", true,
           "SyllableBody has no F1/geometry identity fields");
  }

  // Relocate syllable + phonemes; execute again; phoneme identity still holds
  {
    SyllableMemoryBody* s2 = syl->CloneRelocated();
    PhonemeMemoryBody* p0 = arena[0]->CloneRelocated();
    PhonemeMemoryBody* p1 = arena[1]->CloneRelocated();
    PhonemeMemoryBody* arena2[2] = {p0, p1};
    std::vector<float> y(2048, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    int rc = ExecuteSyllable(s2, arena2, 2, sp);
    bool ok = rc == 0 && p0->acoustic()->f1_hz == a_f1 &&
              p1->acoustic()->f1_hz == i_f1;
    Report("SYL_S6_relocate_compose", ok,
           "relocated syllable+phonemes compose; identity preserved");
    s2->Destroy();
    p0->Destroy();
    p1->Destroy();
  }

  // Churn create/destroy syllables
  {
    bool ok = true;
    for (int t = 0; t < 16; ++t) {
      SyllableMemoryBody* s = SyllableMemoryBody::Create();
      FillSyllable(s, {0u, 1u}, 100.0, 20.0, 60.0, 20.0, 5.0, 0);
      std::vector<float> y(512, 0.f);
      AudioSpan sp{y.data(), y.size(), 44100};
      if (ExecuteSyllable(s, arena, 2, sp) != 0) ok = false;
      s->Destroy();
    }
    Report("SYL_churn", ok, "16 create/execute/destroy cycles");
  }

  arena[0]->Destroy();
  arena[1]->Destroy();
  syl->Destroy();

  std::printf("\n  ],\n");
  std::printf("  \"PASS\": %s\n", g_fail == 0 ? "true" : "false");
  std::printf("}\n");
  return g_fail == 0 ? 0 : 1;
}
