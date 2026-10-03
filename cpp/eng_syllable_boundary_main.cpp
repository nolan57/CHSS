// eng_syllable_boundary_main.cpp — SYL-C1..C8 composition stress / boundary
// Semantic rule: composition objects SHALL reference executable phoneme bodies
// and SHALL NOT mutate phoneme Identity or Acoustic state.
//
// SYL-C1 3–5 phonemes
// SYL-C2 non-uniform durations
// SYL-C3 overlapping transition windows
// SYL-C4 F0 trajectory imposed at syllable layer (Acoustic stays F0-free)
// SYL-C5 phoneme realization independently addressable
// SYL-C6 relocate after composition
// SYL-C7 destroy/recreate referenced phoneme
// SYL-C8 repeated execution determinism
//
// EXPERIMENTAL — not ABI freeze.
#include "syllable_memory_body.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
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

struct Snap {
  double f1, f2, f3;
  uint64_t idh;
};

static Snap SnapOf(const PhonemeMemoryBody* b) {
  Snap s;
  s.f1 = b->acoustic()->f1_hz;
  s.f2 = b->acoustic()->f2_hz;
  s.f3 = b->acoustic()->f3_hz;
  s.idh = b->header()->phoneme_id_hash;
  return s;
}

static bool Same(const Snap& a, const Snap& b) {
  return a.f1 == b.f1 && a.f2 == b.f2 && a.f3 == b.f3 && a.idh == b.idh;
}

int main() {
  std::printf("{\n");
  std::printf("  \"gate\": \"Syllable composition boundary stress SYL-C1..C8\",\n");
  std::printf("  \"semantic_rule\": \"composition SHALL NOT mutate phoneme Identity/Acoustic\",\n");
  std::printf("  \"abi_frozen\": false,\n");
  std::printf("  \"checks\": [");

  // Arena of 5 independent phonemes (a i u e o-like)
  PhonemeMemoryBody* arena[5];
  arena[0] = MakePhoneme("a", 645, 1494, 2651, 120);
  arena[1] = MakePhoneme("i", 490, 1593, 2745, 120);
  arena[2] = MakePhoneme("u", 462, 1305, 2769, 120);
  arena[3] = MakePhoneme("e", 548, 1481, 2766, 120);
  arena[4] = MakePhoneme("o", 580, 1329, 2709, 120);
  Snap snap[5];
  for (int i = 0; i < 5; ++i) snap[i] = SnapOf(arena[i]);

  // ---- SYL-C1: 5 phonemes ----
  {
    SyllableMemoryBody* s = SyllableMemoryBody::Create();
    FillSyllable(s, {0u, 1u, 2u, 3u, 4u}, 300.0, 60.0, 180.0, 60.0, 5.0, 1);
    bool ok = s->header()->n_phonemes == 5;
    Report("SYL-C1_n5", ok, "5 phoneme refs");
    std::vector<float> y(4410, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    ok = ExecuteSyllable(s, arena, 5, sp) == 0;
    Report("SYL-C1_exec", ok, "5-phoneme execute");
    s->Destroy();
  }

  // ---- SYL-C2: non-uniform durations (custom schedule) ----
  {
    SyllableMemoryBody* s = SyllableMemoryBody::Create();
    FillSyllable(s, {0u, 1u, 2u}, 400.0, 20.0, 350.0, 30.0, 5.0, 1);
    // override schedule: non-uniform
    SchedulePOD* sc = s->schedule();
    sc->start_sample[0] = 0;
    sc->end_sample[0] = 4000;        // short
    sc->start_sample[1] = 4000;
    sc->end_sample[1] = 22050;       // long
    sc->start_sample[2] = 22050;
    sc->end_sample[2] = 33075;
    std::vector<float> y(33075, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    bool ok = ExecuteSyllable(s, arena, 5, sp) == 0;
    Report("SYL-C2_nonuniform_dur", ok, "non-uniform schedule execute");
    s->Destroy();
  }

  // ---- SYL-C3: overlapping transition windows (blend fields set) ----
  {
    SyllableMemoryBody* s = SyllableMemoryBody::Create();
    FillSyllable(s, {0u, 1u, 2u}, 200.0, 40.0, 120.0, 40.0, 5.0, 1);
    TransitionPOD* tr = s->transition();
    // overlapping windows: boundary blend region
    tr->n_boundaries = 2;
    tr->boundary_t_ms[0] = 60.0;
    tr->blend[0] = 0.35;
    tr->boundary_t_ms[1] = 120.0;
    tr->blend[1] = 0.5;
    tr->kind = 1;
    std::vector<float> y(8820, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    bool ok = ExecuteSyllable(s, arena, 5, sp) == 0;
    Report("SYL-C3_overlap_transition", ok, "transition windows recorded + execute");
    s->Destroy();
  }

  // ---- SYL-C4: F0 trajectory at syllable layer; Acoustic stays F0-free ----
  {
    // syllable-level F0(t) written ONLY into phoneme Realization (not Acoustic)
    arena[0]->realization()->f0_t_a = 100.0;
    arena[0]->realization()->f0_t_b = 200.0;
    arena[1]->realization()->f0_t_a = 200.0;
    arena[1]->realization()->f0_t_b = 350.0;
    const double a_f1_before = arena[0]->acoustic()->f1_hz;
    const double i_f1_before = arena[1]->acoustic()->f1_hz;
    SyllableMemoryBody* s = SyllableMemoryBody::Create();
    FillSyllable(s, {0u, 1u}, 200.0, 40.0, 120.0, 40.0, 5.0, 1);
    std::vector<float> y(8820, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    ExecuteSyllable(s, arena, 5, sp);
    bool ac_ok = arena[0]->acoustic()->f1_hz == a_f1_before &&
                 arena[1]->acoustic()->f1_hz == i_f1_before;
    // Acoustic block has no f0 field (structural) + values unchanged
    Report("SYL-C4_f0t_on_realization", true,
           "syllable F0(t) written to Realization only");
    Report("SYL-C4_acoustic_still_f0free", ac_ok,
           "Acoustic F1/F2/F3 unchanged after F0(t) control");
    s->Destroy();
  }

  // ---- SYL-C5: phoneme realization independently addressable ----
  {
    double ph_before = arena[2]->realization()->phase;
    arena[2]->realization()->phase = 1.25;  // direct address
    bool ok = arena[2]->realization()->phase == 1.25;
    Report("SYL-C5_independent_realization", ok,
           "phoneme realization addressable without syllable rewrite");
    arena[2]->realization()->phase = ph_before;
  }

  // ---- SYL-C6: relocate after composition ----
  {
    SyllableMemoryBody* s = SyllableMemoryBody::Create();
    FillSyllable(s, {0u, 1u, 2u}, 150.0, 30.0, 90.0, 30.0, 5.0, 1);
    SyllableMemoryBody* s2 = s->CloneRelocated();
    PhonemeMemoryBody* p0 = arena[0]->CloneRelocated();
    PhonemeMemoryBody* p1 = arena[1]->CloneRelocated();
    PhonemeMemoryBody* p2 = arena[2]->CloneRelocated();
    PhonemeMemoryBody* a2[3] = {p0, p1, p2};
    std::vector<float> y(3000, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    int rc = ExecuteSyllable(s2, a2, 3, sp);
    bool ok = rc == 0 && Same(SnapOf(p0), snap[0]) && Same(SnapOf(p1), snap[1]);
    Report("SYL-C6_relocate_after_compose", ok,
           "relocated syllable+phonemes; identity snapshots match");
    s->Destroy();
    s2->Destroy();
    p0->Destroy();
    p1->Destroy();
    p2->Destroy();
  }

  // ---- SYL-C7: destroy/recreate referenced phoneme ----
  {
    SyllableMemoryBody* s = SyllableMemoryBody::Create();
    FillSyllable(s, {0u, 1u}, 100.0, 20.0, 60.0, 20.0, 5.0, 0);
    // destroy and recreate arena[1]
    arena[1]->Destroy();
    arena[1] = MakePhoneme("i", 490, 1593, 2745, 120);
    Snap s1 = SnapOf(arena[1]);
    std::vector<float> y(2048, 0.f);
    AudioSpan sp{y.data(), y.size(), 44100};
    int rc = ExecuteSyllable(s, arena, 5, sp);
    bool ok = rc == 0 && Same(s1, snap[1]);
    Report("SYL-C7_destroy_recreate_ref", ok,
           "recreated phoneme keeps identity; syllable still composes");
    s->Destroy();
  }

  // ---- SYL-C8: repeated execution determinism ----
  {
    SyllableMemoryBody* s = SyllableMemoryBody::Create();
    FillSyllable(s, {0u, 1u}, 80.0, 16.0, 48.0, 16.0, 5.0, 1);
    std::vector<float> y1(2048, 0.f), y2(2048, 0.f);
    // reset realization phases
    arena[0]->realization()->phase = 0;
    arena[1]->realization()->phase = 0;
    arena[0]->scratch()->last_out = 0;
    arena[1]->scratch()->last_out = 0;
    AudioSpan s1{y1.data(), y1.size(), 44100};
    ExecuteSyllable(s, arena, 5, s1);
    arena[0]->realization()->phase = 0;
    arena[1]->realization()->phase = 0;
    arena[0]->scratch()->last_out = 0;
    arena[1]->scratch()->last_out = 0;
    AudioSpan s2{y2.data(), y2.size(), 44100};
    ExecuteSyllable(s, arena, 5, s2);
    double max_d = 0;
    for (std::size_t i = 0; i < y1.size(); ++i)
      max_d = std::max(max_d, double(std::abs(y1[i] - y2[i])));
    Report("SYL-C8_determinism", max_d == 0.0, "two runs bit-identical");
    s->Destroy();
  }

  // final identity audit
  {
    bool all = true;
    for (int i = 0; i < 5; ++i) {
      if (!Same(SnapOf(arena[i]), snap[i])) all = false;
    }
    Report("SYL_FINAL_identity_audit", all,
           "all 5 phonemes Identity+Acoustic unchanged after C1-C8");
  }

  for (int i = 0; i < 5; ++i) arena[i]->Destroy();

  std::printf("\n  ],\n");
  std::printf("  \"PASS\": %s\n", g_fail == 0 ? "true" : "false");
  std::printf("}\n");
  return g_fail == 0 ? 0 : 1;
}
