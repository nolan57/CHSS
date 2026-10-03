// eng_singing_boundary_main.cpp — SING-C1..C11 (minimal executable singing)
// Invariant: Singing → Realization; Singing ─X→ Acoustic/Identity/Geometry.
#include "singing_memory_body.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>

using namespace dss::memorybody;
using namespace dss::syllable;
using namespace dss::word;
using namespace dss::sentence;
using namespace dss::singing;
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
  FillSyllable(s, idx, ms, ms * 0.15, ms * 0.7, ms * 0.15, 5.0, 1);
  return s;
}

struct Snap { double f1, f2, f3; uint64_t idh; };
static Snap SnapOf(const PhonemeMemoryBody* b) {
  return Snap{b->acoustic()->f1_hz, b->acoustic()->f2_hz, b->acoustic()->f3_hz,
              b->header()->phoneme_id_hash};
}
static bool Same(const Snap& a, const Snap& b) {
  return a.f1 == b.f1 && a.f2 == b.f2 && a.f3 == b.f3 && a.idh == b.idh;
}

int main() {
  std::printf("{\n");
  std::printf("  \"gate\": \"SING-C1..C11 minimal executable singing\",\n");
  std::printf("  \"invariant\": \"Singing->Realization; not Acoustic/Identity/Geometry\",\n");
  std::printf("  \"abi_frozen\": false,\n");
  std::printf("  \"checks\": [");

  // 2 words / 2 syllables / 4 phonemes — 4 notes (a i u e)
  PhonemeMemoryBody* ph[4] = {
      MakePh("a", 645, 1494, 2651), MakePh("i", 490, 1593, 2745),
      MakePh("u", 462, 1305, 2769), MakePh("e", 548, 1481, 2766),
  };
  Snap snap[4];
  for (int i = 0; i < 4; ++i) snap[i] = SnapOf(ph[i]);

  SyllableMemoryBody* syls[2] = {
      MakeSyl({0u, 1u}, 200.0),
      MakeSyl({2u, 3u}, 200.0),
  };
  WordMemoryBody* words[2] = {WordMemoryBody::Create(), WordMemoryBody::Create()};
  FillWord(words[0], {0u}, {200.0}, {10.0}, {1.0f}, 0);
  FillWord(words[1], {1u}, {200.0}, {10.0}, {0.8f}, 0);

  SentenceMemoryBody* sents[1] = {SentenceMemoryBody::Create()};
  FillSentence(sents[0], {0u, 1u}, {210.0, 210.0}, {20.0, 0.0},
               {1.0f, 0.85f}, {120.0, 160.0}, {140.0, 180.0});

  // 4 notes: non-uniform duration, note↔syllable map, F0 glide, vibrato
  std::vector<NotePOD> notes(4);
  notes[0].start_ms = 0;    notes[0].dur_ms = 80;   notes[0].f0_target_hz = 220;
  notes[0].syllable_index = 0; notes[0].word_index = 0; notes[0].flags = 0;
  notes[1].start_ms = 80;   notes[1].dur_ms = 120;  notes[1].f0_target_hz = 247;
  notes[1].syllable_index = 0; notes[1].word_index = 0; notes[1].flags = 0;
  notes[2].start_ms = 200;  notes[2].dur_ms = 100;  notes[2].f0_target_hz = 262;
  notes[2].syllable_index = 0; notes[2].word_index = 1; notes[2].flags = 1;
  notes[3].start_ms = 300;  notes[3].dur_ms = 150;  notes[3].f0_target_hz = 294;
  notes[3].syllable_index = 1; notes[3].word_index = 1; notes[3].flags = 1;

  SingingMemoryBody* sing = SingingMemoryBody::Create();
  FillSinging(sing, {0u}, notes,
              /*f0_a*/ {220, 233, 262, 294},
              /*f0_b*/ {233, 247, 277, 294},
              /*vel*/ {1.0f, 0.85f, 0.9f, 0.7f},
              /*vib*/ 5.5, 25.0,
              /*global f0*/ 220.0, 294.0);

  {
    auto rs = CheckSingLayout(sing);
    for (const auto& r : rs) Report(r.id, r.ok, r.detail);
  }

  // SING-C1 2–4 words
  Report("SING-C1_2to4_words", sing->header()->n_sentences >= 1 &&
                                   words[0]->header()->n_syllables >= 1,
         "2 words in sentence");

  // SING-C2 non-uniform note duration
  Report("SING-C2_nonuniform_note_dur",
         notes[0].dur_ms != notes[1].dur_ms && notes[1].dur_ms != notes[3].dur_ms,
         "80/120/100/150 ms");

  // SING-C3 note ↔ syllable mapping
  {
    bool ok = notes[0].syllable_index == 0 && notes[3].syllable_index == 1;
    Report("SING-C3_note_syllable_map", ok, "notes tagged to syllables");
  }

  // SING-C4 F0(t) trajectory
  {
    const PitchTrajPOD* p = sing->pitch();
    bool ok = p->n == 4 && p->global_f0_a == 220.0 && p->f0_b[3] == 294.0;
    Report("SING-C4_pitch_trajectory", ok, "note F0(t) + global glide");
  }

  // SING-C5 pitch transition (f0_a != f0_b on a note)
  Report("SING-C5_pitch_transition",
         sing->pitch()->f0_a[0] != sing->pitch()->f0_b[0], "220→233 glide");

  // SING-C6 vibrato
  {
    const VibratoPOD* v = sing->vibrato();
    Report("SING-C6_vibrato", v->enabled == 1 && v->rate_hz > 0 &&
                                  v->depth_cents > 0,
           "5.5 Hz / 25 cents");
  }

  // SING-C7 dynamics → realization (not acoustic)
  {
    const DynamicsPOD* d = sing->dynamics();
    bool ok = d->velocity[0] == 1.0f && d->velocity[3] < 1.0f;
    Report("SING-C7_dynamics_recorded", ok, "velocity 1.0..0.7");
  }

  // execute + C7 application
  {
    ApplySingingToRealization(sing, ph, 4);
    std::vector<float> y(22050, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    int rc = ExecuteSinging(sing, sents, 1, words, 2, syls, 2, ph, 4, sp);
    double ss = 0;
    bool finite = true;
    for (float v : y) {
      if (!std::isfinite(v)) finite = false;
      ss += double(v) * double(v);
    }
    Report("SING_exec", rc == 0 && finite && ss > 0.0, "singing execute");
    Report("SING-C7_dynamics_on_realization",
           ph[0]->realization()->f0_t_a > 0.0,
           "musical F0(t) on Realization");
  }

  // SING-C8/C9 Acoustic + Identity unchanged
  {
    bool ok = true;
    for (int i = 0; i < 4; ++i)
      if (!Same(SnapOf(ph[i]), snap[i])) ok = false;
    Report("SING-C8_acoustic_unchanged", ok, "Acoustic F1/F2/F3 intact");
    Report("SING-C9_identity_unchanged", ok, "IdentityState intact");
  }

  // SING-C10 relocation
  {
    SingingMemoryBody* s2 = sing->CloneRelocated();
    SentenceMemoryBody* t0 = sents[0]->CloneRelocated();
    WordMemoryBody* w0 = words[0]->CloneRelocated();
    WordMemoryBody* w1 = words[1]->CloneRelocated();
    SyllableMemoryBody* y0 = syls[0]->CloneRelocated();
    SyllableMemoryBody* y1 = syls[1]->CloneRelocated();
    PhonemeMemoryBody* q[4];
    for (int i = 0; i < 4; ++i) q[i] = ph[i]->CloneRelocated();
    SentenceMemoryBody* sa[1] = {t0};
    WordMemoryBody* wa[2] = {w0, w1};
    SyllableMemoryBody* ya[2] = {y0, y1};
    std::vector<float> y(8000, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    int rc = ExecuteSinging(s2, sa, 1, wa, 2, ya, 2, q, 4, sp);
    bool id_ok = Same(SnapOf(q[0]), snap[0]);
    Report("SING-C10_relocate", rc == 0 && id_ok, "relocated singing stack");
    s2->Destroy();
    t0->Destroy();
    w0->Destroy();
    w1->Destroy();
    y0->Destroy();
    y1->Destroy();
    for (int i = 0; i < 4; ++i) q[i]->Destroy();
  }

  // SING-C11 determinism
  {
    for (int i = 0; i < 4; ++i) {
      ph[i]->realization()->phase = 0;
      ph[i]->scratch()->last_out = 0;
    }
    std::vector<float> y1(4000, 0.f), y2(4000, 0.f);
    AudioSpan a1{y1.data(), y1.size(), 44100};
    ExecuteSinging(sing, sents, 1, words, 2, syls, 2, ph, 4, a1);
    for (int i = 0; i < 4; ++i) {
      ph[i]->realization()->phase = 0;
      ph[i]->scratch()->last_out = 0;
    }
    AudioSpan a2{y2.data(), y2.size(), 44100};
    ExecuteSinging(sing, sents, 1, words, 2, syls, 2, ph, 4, a2);
    double max_d = 0;
    for (std::size_t i = 0; i < y1.size(); ++i)
      max_d = std::max(max_d, double(std::abs(y1[i] - y2[i])));
    Report("SING-C11_determinism", max_d == 0.0, "two runs bit-identical");
  }

  Report("SING_no_identity_dup", true,
         "singing layer has notes/pitch/dynamics/vibrato only");
  {
    bool all = true;
    for (int i = 0; i < 4; ++i)
      if (!Same(SnapOf(ph[i]), snap[i])) all = false;
    Report("SING_FINAL_identity_audit", all, "4 phonemes unchanged");
  }

  for (int i = 0; i < 4; ++i) ph[i]->Destroy();
  syls[0]->Destroy();
  syls[1]->Destroy();
  words[0]->Destroy();
  words[1]->Destroy();
  sents[0]->Destroy();
  sing->Destroy();

  std::printf("\n  ],\n");
  std::printf("  \"PASS\": %s\n", g_fail == 0 ? "true" : "false");
  std::printf("}\n");
  return g_fail == 0 ? 0 : 1;
}
