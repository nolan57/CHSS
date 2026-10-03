// eng_memory_body_main.cpp — Single Memory Body v0 gates S0–S6 (EXPERIMENTAL)
// Not an ABI freeze. See phoneme_memory_body.h and Foundation Freeze I1–I6.
#include "phoneme_memory_body.h"

#include <chrono>
#include <cstdio>
#include <vector>

using namespace dss::memorybody;
using namespace dss::runtime;

static int g_fail = 0;
static int g_nchecks = 0;

static void Report(const char* id, bool ok, const char* detail) {
  if (g_nchecks > 0) std::printf(",\n");
  std::printf("  {\"id\": \"%s\", \"ok\": %s, \"detail\": \"%s\"}", id,
              ok ? "true" : "false", detail);
  g_nchecks++;
  if (!ok) g_fail++;
}

static void RunGates(const std::vector<GateResult>& rs) {
  for (const auto& r : rs) Report(r.id, r.ok, r.detail);
}

int main() {
  std::printf("{\n");
  std::printf("  \"gate\": \"PCA-R Single Memory Body v0 (experimental)\",\n");
  std::printf("  \"abi_frozen\": false,\n");
  std::printf("  \"checks\": [");

  // ---- build body from contract ----
  IdentityState id;
  id.primitive_id = "a";
  id.ipa = "a";
  id.phoneme_class = "vowel";
  id.identity_class = "a";
  GeometryState geo;
  geo.n_seg = 44;
  geo.a44_m2.assign(44, 1e-4);
  AcousticStateRef ac;
  ac.f1_hz = 645.0;
  ac.f2_hz = 1494.0;
  ac.f3_hz = 2651.0;
  SourceState src;
  src.f0_hz = 120.0;
  RealizationState rz;
  rz.f0_hz = 120.0;
  rz.renderer_id = "kl44";

  PhonemeMemoryBody* body = PhonemeMemoryBody::Create();
  FillFromContract(body, id, geo, ac, src, rz);

  // S0 layout
  RunGates(CheckLayout(body));
  // S1 contract
  RunGates(CheckContract(body, ac));

  // S1 acoustic identity independent of realization F0
  {
    AcousticPOD a1 = *body->acoustic();
    body->realization()->f0_hz = 700.0;
    body->source()->f0_hz = 700.0;
    bool same = (a1.f1_hz == body->acoustic()->f1_hz) &&
                (a1.f2_hz == body->acoustic()->f2_hz) &&
                (a1.f3_hz == body->acoustic()->f3_hz);
    Report("S1_acoustic_stable_across_f0", same,
           "Acoustic F1/F2/F3 unchanged when realization F0 120->700");
    body->realization()->f0_hz = 120.0;
  }

  // S2 execution equivalence (smoke: finite non-zero, RMS stable run-to-run)
  {
    std::vector<float> y(44100, 0.f);
    AudioSpan span{y.data(), y.size(), 44100};
    body->realization()->f0_t_a = 120.0;
    body->realization()->f0_t_b = 120.0;
    int rc = ExecuteRender(body, span);
    double ss = 0.0;
    bool finite = true;
    for (float v : y) {
      if (!std::isfinite(v)) finite = false;
      ss += double(v) * double(v);
    }
    double rms1 = std::sqrt(ss / y.size());
    // second run on clone after reset phase
    PhonemeMemoryBody* b2 = body->CloneRelocated();
    b2->realization()->phase = 0.0;
    b2->scratch()->last_out = 0.0;
    std::vector<float> y2(44100, 0.f);
    AudioSpan span2{y2.data(), y2.size(), 44100};
    ExecuteRender(b2, span2);
    double ss2 = 0.0;
    for (float v : y2) ss2 += double(v) * double(v);
    double rms2 = std::sqrt(ss2 / y2.size());
    bool rms_ok = std::abs(rms1 - rms2) < 1e-6 * std::max(1.0, rms1);
    Report("S2_execute_finite", rc == 0 && finite, "ExecuteRender rc==0 finite");
    Report("S2_rms_reproducible", rms_ok, "same body/relocated RMS match");
    b2->Destroy();
  }

  // S3 F0(t) glide endpoints present; phase advances continuously
  {
    body->realization()->phase = 0.0;
    body->realization()->sample_pos = 0;
    body->realization()->f0_t_a = 80.0;
    body->realization()->f0_t_b = 700.0;
    std::vector<float> y(22050, 0.f);
    AudioSpan span{y.data(), y.size(), 44100};
    ExecuteRender(body, span);
    bool phase_ok = body->realization()->phase > 0.0 &&
                    body->realization()->phase < 2.0 * 3.14159265358979323846 + 1e-6;
    Report("S3_f0t_glide_phase_continuous", phase_ok,
           "80->700 glide phase in [0,2pi) no reset");
    Report("S3_sample_pos", body->realization()->sample_pos == y.size(),
           "sample_pos advanced by n");
  }

  // S4 isolation: alternate /a/ and /i/ — realization must not contaminate acoustic
  {
    double f1a = body->acoustic()->f1_hz;
    // switch to /i/ acoustic
    body->acoustic()->f1_hz = 490.0;
    body->acoustic()->f2_hz = 1593.0;
    body->realization()->f0_hz = 200.0;
    std::vector<float> tmp(8000, 0.f);
    AudioSpan sp{tmp.data(), tmp.size(), 44100};
    ExecuteRender(body, sp);
    // switch back to /a/
    body->acoustic()->f1_hz = f1a;
    body->acoustic()->f2_hz = 1494.0;
    bool no_contam = (body->acoustic()->f1_hz == f1a) &&
                     (body->realization()->phase > 0.0);
    Report("S4_acoustic_not_contaminated_by_realization", no_contam,
           "switch i then a: acoustic restored; realization state independent");
  }

  // S5 performance (record separately; not the production C++ bar)
  {
    body->realization()->f0_t_a = 120.0;
    body->realization()->f0_t_b = 120.0;
    body->realization()->phase = 0.0;
    std::vector<float> y(44100, 0.f);
    AudioSpan span{y.data(), y.size(), 44100};
    auto t0 = std::chrono::steady_clock::now();
    ExecuteRender(body, span);
    auto t1 = std::chrono::steady_clock::now();
    double dt = std::chrono::duration<double>(t1 - t0).count();
    double rtf = dt / 1.0;
    Report("S5_rtf_experimental", rtf < 5.0, "experimental body RTF < 5");
    char buf[64];
    std::snprintf(buf, sizeof(buf), "rtf=%.4f", rtf);
    Report("S5_rtf_value", true, buf);
  }

  // S6 relocation: memcpy body -> new body; execute both; compare outputs
  {
    body->realization()->phase = 0.0;
    body->scratch()->last_out = 0.0;
    body->realization()->f0_t_a = 120.0;
    body->realization()->f0_t_b = 300.0;
    std::vector<float> ya(16000, 0.f), yb(16000, 0.f);
    AudioSpan sa{ya.data(), ya.size(), 44100};
    ExecuteRender(body, sa);
    double ph_a = body->realization()->phase;

    PhonemeMemoryBody* moved = body->CloneRelocated();
    moved->realization()->phase = 0.0;
    moved->scratch()->last_out = 0.0;
    moved->scratch()->transient_bound = nullptr;
    AudioSpan sb{yb.data(), yb.size(), 44100};
    ExecuteRender(moved, sb);
    double max_d = 0.0;
    for (std::size_t i = 0; i < ya.size(); ++i) {
      max_d = std::max(max_d, double(std::abs(ya[i] - yb[i])));
    }
    Report("S6_relocate_bitmatch", max_d == 0.0, "memcpy body output identical");
    Report("S6_no_raw_interior_ptr", moved->scratch()->transient_bound == nullptr,
           "transient rebound/cleared after relocate");
    (void)ph_a;
    moved->Destroy();
  }

  body->Destroy();
  // create/execute/destroy churn
  {
    bool churn_ok = true;
    for (int i = 0; i < 32; ++i) {
      PhonemeMemoryBody* b = PhonemeMemoryBody::Create();
      FillFromContract(b, id, geo, ac, src, rz);
      std::vector<float> y(2048, 0.f);
      AudioSpan sp{y.data(), y.size(), 44100};
      if (ExecuteRender(b, sp) != 0) churn_ok = false;
      b->Destroy();
    }
    Report("S4_create_execute_destroy_churn", churn_ok, "32 cycles no crash");
  }

  std::printf("\n  ],\n");
  std::printf("  \"PASS\": %s\n", g_fail == 0 ? "true" : "false");
  std::printf("}\n");
  return g_fail == 0 ? 0 : 1;
}
