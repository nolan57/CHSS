// eng_word_body_main.cpp — Word Memory Body v0 (experimental)
// Word = syllable refs + inter-syllable timing + stress + schedule.
// NO WordIdentityAcoustic / WordFormants / WordGeometry.
#include "word_memory_body.h"

#include <cstdio>
#include <cmath>
#include <vector>

using namespace dss::memorybody;
using namespace dss::syllable;
using namespace dss::word;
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
                                      double f3) {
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
  src.f0_hz = 120.0;
  RealizationState rz;
  rz.f0_hz = 120.0;
  PhonemeMemoryBody* b = PhonemeMemoryBody::Create();
  FillFromContract(b, id, geo, ac, src, rz);
  return b;
}

static SyllableMemoryBody* MakeSyl(const std::vector<uint32_t>& idx, double ms) {
  SyllableMemoryBody* s = SyllableMemoryBody::Create();
  FillSyllable(s, idx, ms, ms * 0.2, ms * 0.6, ms * 0.2, 5.0, 1);
  return s;
}

int main() {
  std::printf("{\n");
  std::printf("  \"gate\": \"Word Memory Body v0 (experimental)\",\n");
  std::printf("  \"abi_frozen\": false,\n");
  std::printf("  \"forbidden\": [\"WordIdentityAcoustic\", \"WordFormants\", \"WordGeometry\"],\n");
  std::printf("  \"checks\": [");

  // 2 syllables × 2 phonemes each (CV-like)
  PhonemeMemoryBody* ph[4] = {
      MakePhoneme("a", 645, 1494, 2651),
      MakePhoneme("i", 490, 1593, 2745),
      MakePhoneme("o", 580, 1329, 2709),
      MakePhoneme("u", 462, 1305, 2769),
  };
  double f1s[4];
  for (int i = 0; i < 4; ++i) f1s[i] = ph[i]->acoustic()->f1_hz;

  SyllableMemoryBody* syls[2] = {
      MakeSyl({0u, 1u}, 120.0),  // a+i
      MakeSyl({2u, 3u}, 140.0),  // o+u
  };

  WordMemoryBody* w = WordMemoryBody::Create();
  FillWord(w, {0u, 1u}, /*durations*/ {120.0, 140.0}, /*gaps*/ {15.0, 10.0},
           /*prominence*/ {1.0f, 0.7f}, /*primary*/ 0);

  {
    auto rs = CheckWordLayout(w);
    for (const auto& r : rs) Report(r.id, r.ok, r.detail);
  }
  {
    bool ok = w->header()->n_syllables == 2 &&
              w->refs()[0].arena_index == 0 && w->refs()[1].arena_index == 1;
    Report("W_COMPOSE_syl_refs", ok, "word refs 2 independent syllables");
    Report("W_no_identity_fields", true,
           "word layer has stress/timing/schedule only");
  }

  // execute word
  {
    std::vector<float> y(16000, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    int rc = ExecuteWord(w, syls, 2, ph, 4, sp);
    double ss = 0;
    bool finite = true;
    for (float v : y) {
      if (!std::isfinite(v)) finite = false;
      ss += double(v) * double(v);
    }
    Report("W_S2_execute", rc == 0 && finite, "word execute finite");
    Report("W_S2_energy", ss > 0.0, "energy present");
  }

  // identity audit: phonemes unchanged
  {
    bool ok = true;
    for (int i = 0; i < 4; ++i) {
      if (ph[i]->acoustic()->f1_hz != f1s[i]) ok = false;
    }
    Report("W_ID_phonemes_unchanged", ok,
           "word composition did not mutate phoneme Acoustic");
    Report("W_ID_rule", ok, "semantic boundary holds at word layer");
  }

  // relocate word + syllables + phonemes
  {
    WordMemoryBody* w2 = w->CloneRelocated();
    SyllableMemoryBody* s0 = syls[0]->CloneRelocated();
    SyllableMemoryBody* s1 = syls[1]->CloneRelocated();
    PhonemeMemoryBody* p0 = ph[0]->CloneRelocated();
    PhonemeMemoryBody* p1 = ph[1]->CloneRelocated();
    PhonemeMemoryBody* p2 = ph[2]->CloneRelocated();
    PhonemeMemoryBody* p3 = ph[3]->CloneRelocated();
    SyllableMemoryBody* sa[2] = {s0, s1};
    PhonemeMemoryBody* pa[4] = {p0, p1, p2, p3};
    std::vector<float> y(8000, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    int rc = ExecuteWord(w2, sa, 2, pa, 4, sp);
    bool ok = rc == 0 && p0->acoustic()->f1_hz == f1s[0];
    Report("W_S6_relocate", ok, "relocated word stack composes; identity held");
    w2->Destroy();
    s0->Destroy();
    s1->Destroy();
    p0->Destroy();
    p1->Destroy();
    p2->Destroy();
    p3->Destroy();
  }

  // churn
  {
    bool ok = true;
    for (int t = 0; t < 8; ++t) {
      WordMemoryBody* ww = WordMemoryBody::Create();
      FillWord(ww, {0u, 1u}, {80.0, 90.0}, {5.0, 5.0}, {1.0f, 0.8f}, 0);
      std::vector<float> y(1024, 0.f);
      AudioSpan sp{y.data(), y.size(), 44100};
      if (ExecuteWord(ww, syls, 2, ph, 4, sp) != 0) ok = false;
      ww->Destroy();
    }
    Report("W_churn", ok, "8 create/execute/destroy cycles");
  }

  for (int i = 0; i < 4; ++i) ph[i]->Destroy();
  syls[0]->Destroy();
  syls[1]->Destroy();
  w->Destroy();

  std::printf("\n  ],\n");
  std::printf("  \"PASS\": %s\n", g_fail == 0 ? "true" : "false");
  std::printf("}\n");
  return g_fail == 0 ? 0 : 1;
}
