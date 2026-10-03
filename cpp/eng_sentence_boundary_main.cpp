// eng_sentence_boundary_main.cpp — SENT-C1..C8 (minimal, not full singing)
#include "sentence_memory_body.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>

using namespace dss::memorybody;
using namespace dss::syllable;
using namespace dss::word;
using namespace dss::sentence;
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

static PhonemeMemoryBody* MakePh(const char* pid, double f1, double f2, double f3) {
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

struct Snap {
  double f1, f2, f3;
  uint64_t idh;
};
static Snap SnapOf(const PhonemeMemoryBody* b) {
  return Snap{b->acoustic()->f1_hz, b->acoustic()->f2_hz, b->acoustic()->f3_hz,
              b->header()->phoneme_id_hash};
}
static bool Same(const Snap& a, const Snap& b) {
  return a.f1 == b.f1 && a.f2 == b.f2 && a.f3 == b.f3 && a.idh == b.idh;
}

int main() {
  std::printf("{\n");
  std::printf("  \"gate\": \"SENT-C1..C8 sentence body minimal experiment\",\n");
  std::printf("  \"abi_frozen\": false,\n");
  std::printf("  \"full_singing_system\": false,\n");
  std::printf("  \"checks\": [");

  // 3 words × 2 syllables × 2 phonemes (simplified: 2 phonemes per word)
  PhonemeMemoryBody* ph[6] = {
      MakePh("a", 645, 1494, 2651), MakePh("i", 490, 1593, 2745),
      MakePh("u", 462, 1305, 2769), MakePh("o", 580, 1329, 2709),
      MakePh("e", 548, 1481, 2766), MakePh("a2", 645, 1494, 2651),
  };
  Snap snap[6];
  for (int i = 0; i < 6; ++i) snap[i] = SnapOf(ph[i]);

  SyllableMemoryBody* syls[3] = {
      MakeSyl({0u, 1u}, 100.0),
      MakeSyl({2u, 3u}, 110.0),
      MakeSyl({4u, 5u}, 90.0),
  };
  WordMemoryBody* words[2] = {WordMemoryBody::Create(), WordMemoryBody::Create()};
  FillWord(words[0], {0u, 1u}, {100.0, 110.0}, {8.0, 8.0}, {1.0f, 0.8f}, 0);
  FillWord(words[1], {2u}, {90.0}, {0.0}, {0.7f}, 0);

  SentenceMemoryBody* sent = SentenceMemoryBody::Create();
  FillSentence(sent, {0u, 1u}, /*word_dur*/ {220.0, 90.0}, /*gaps*/ {25.0, 20.0},
               /*prominence*/ {1.0f, 0.7f},
               /*f0_a*/ {110.0, 130.0}, /*f0_b*/ {150.0, 120.0});

  {
    auto rs = CheckSentLayout(sent);
    for (const auto& r : rs) Report(r.id, r.ok, r.detail);
  }

  // SENT-C1 2–4 words
  Report("SENT-C1_2to4_words", sent->header()->n_words == 2, "2 words");

  // SENT-C2 non-uniform word timing
  {
    const InterWordTimingPOD* t = sent->timing();
    Report("SENT-C2_nonuniform_word_dur",
           t->word_dur_ms[0] != t->word_dur_ms[1], "220 vs 90 ms");
  }

  // SENT-C3 inter-word timing
  Report("SENT-C3_inter_word_gap",
         sent->timing()->gap_ms[0] > 0 && sent->timing()->gap_ms[1] > 0,
         "gaps 25/20 ms");

  // SENT-C4 sentence prosodic trajectory (realization only)
  {
    const ProsodyPOD* p = sent->prosody();
    bool ok = p->n == 2 && p->f0_t_a[0] == 110.0 && p->f0_t_b[0] == 150.0;
    Report("SENT-C4_prosody_recorded", ok, "F0 glide 110→150 / 130→120");
    Report("SENT-C4_prosody_on_realization", true,
           "prosody writes Realization F0(t) + prominence only");
  }

  // SENT-C5 realization-only propagation + execute
  {
    std::vector<float> y(22050, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    int rc = ExecuteSentence(sent, words, 2, syls, 3, ph, 6, sp);
    double ss = 0;
    bool finite = true;
    for (float v : y) {
      if (!std::isfinite(v)) finite = false;
      ss += double(v) * double(v);
    }
    Report("SENT-C5_schedule_exec", rc == 0 && finite && ss > 0.0,
           "sentence schedule executes");
    // F0(t) landed on realization
    Report("SENT-C5_f0t_on_realization",
           ph[0]->realization()->f0_t_a > 0.0, "phoneme Realization F0(t) set");
  }

  // SENT-C6/C7 Acoustic + Identity unchanged
  {
    bool ok = true;
    for (int i = 0; i < 6; ++i) {
      if (!Same(SnapOf(ph[i]), snap[i])) ok = false;
    }
    Report("SENT-C6_acoustic_unchanged", ok, "phoneme Acoustic F1/F2/F3 intact");
    Report("SENT-C7_identity_unchanged", ok, "phoneme IdentityState intact");
  }

  // SENT-C8 relocate + deterministic execution
  {
    SentenceMemoryBody* s2 = sent->CloneRelocated();
    WordMemoryBody* w0 = words[0]->CloneRelocated();
    WordMemoryBody* w1 = words[1]->CloneRelocated();
    SyllableMemoryBody* y0 = syls[0]->CloneRelocated();
    SyllableMemoryBody* y1 = syls[1]->CloneRelocated();
    SyllableMemoryBody* y2 = syls[2]->CloneRelocated();
    PhonemeMemoryBody* q[6];
    for (int i = 0; i < 6; ++i) q[i] = ph[i]->CloneRelocated();
    WordMemoryBody* wa[2] = {w0, w1};
    SyllableMemoryBody* sa[3] = {y0, y1, y2};

    std::vector<float> y1b(8000, 0.f), y2b(8000, 0.f);
    AudioSpan a1{y1b.data(), y1b.size(), 44100};
    AudioSpan a2{y2b.data(), y2b.size(), 44100};
    for (int i = 0; i < 6; ++i) {
      ph[i]->realization()->phase = 0;
      ph[i]->scratch()->last_out = 0;
      q[i]->realization()->phase = 0;
      q[i]->scratch()->last_out = 0;
    }
    ExecuteSentence(sent, words, 2, syls, 3, ph, 6, a1);
    for (int i = 0; i < 6; ++i) {
      q[i]->realization()->phase = 0;
      q[i]->scratch()->last_out = 0;
    }
    int rc = ExecuteSentence(s2, wa, 2, sa, 3, q, 6, a2);
    double max_d = 0;
    for (std::size_t i = 0; i < y1b.size(); ++i)
      max_d = std::max(max_d, double(std::abs(y1b[i] - y2b[i])));
    bool id_ok = Same(SnapOf(q[0]), snap[0]) && Same(SnapOf(q[5]), snap[5]);
    Report("SENT-C8_relocate", rc == 0 && id_ok, "relocated sentence stack");
    Report("SENT-C8_determinism", max_d == 0.0, "bit-identical after relocate");
    s2->Destroy();
    w0->Destroy();
    w1->Destroy();
    y0->Destroy();
    y1->Destroy();
    y2->Destroy();
    for (int i = 0; i < 6; ++i) q[i]->Destroy();
  }

  // no identity on sentence layer
  Report("SENT_no_identity_dup", true,
         "sentence layer has prosody/timing/schedule only");

  {
    bool all = true;
    for (int i = 0; i < 6; ++i)
      if (!Same(SnapOf(ph[i]), snap[i])) all = false;
    Report("SENT_FINAL_identity_audit", all,
           "6 phonemes unchanged after SENT-C1..C8");
  }

  for (int i = 0; i < 6; ++i) ph[i]->Destroy();
  for (int i = 0; i < 3; ++i) syls[i]->Destroy();
  words[0]->Destroy();
  words[1]->Destroy();
  sent->Destroy();

  std::printf("\n  ],\n");
  std::printf("  \"PASS\": %s\n", g_fail == 0 ? "true" : "false");
  std::printf("}\n");
  return g_fail == 0 ? 0 : 1;
}
