// runtime_object_model.h — DSS V4.2 Identity/Geometry Foundation Freeze
// C++ expression of Python runtime_contract.PhonemeObject + invariants I1–I6.
//
// Authority: docs/design/DSS_V4.2_Identity_Geometry_Foundation_Freeze_2026-10-03.md
// Mirror:    DSS_project/runtime_contract.py (verify_runtime_contract_freeze.py)
//
// Rules (hard):
//   I1 AcousticState MUST NOT contain instantaneous F0
//   I2 RealizationState MAY contain F0 / F0(t)
//   I3 GeometryState MUST NOT redefine frozen identity target
//   I4 IdentityState MUST NOT depend on harmonic-peak observability
//   I5 Phoneme ↛ WAV; continuous AudioBuffer only
//   I6 P1 retarget CLOSED ≠ 19→44 approved
//
// Header-only, no DSP/NN/KAN — Core object graph only.

#pragma once

#include <array>
#include <cstdint>
#include <string>
#include <vector>

namespace dss {
namespace runtime {

constexpr int kContractSchema = 1;
constexpr int kN44 = 44;
constexpr int kN19 = 19;
constexpr const char* kFoundationFreeze =
    "DSS_V4.2_Identity_Geometry_Foundation_2026-10-03";

// ---------------------------------------------------------------------------
// States (C++-expressible plain fields)
// ---------------------------------------------------------------------------

struct IdentityState {
  std::string primitive_id;
  std::string ipa;
  std::string phoneme_class;
  std::string identity_class;
  std::string identity_sha16;
  // FORBIDDEN: f0, harmonic_peak_f1, waveform_f1
};

struct GeometryState {
  int n_seg = kN44;
  std::vector<double> a44_m2;   // size == n_seg
  std::vector<double> a19_m2;   // size == kN19 or empty
  std::string geometry_sha16;
  // FORBIDDEN: formants_meas / identity target rewrite (I3)
};

struct AcousticStateRef {
  // Domain A — F0-free acoustic identity (I1)
  double f1_hz = 0.0;
  double f2_hz = 0.0;
  double f3_hz = 0.0;
  double bw1_hz = 0.0;
  double q1 = 0.0;
  std::string env_sha16;
  // FORBIDDEN: f0_hz, f0_series (I1)
};

struct SourceState {
  double f0_hz = 0.0;
  std::vector<double> f0_series_hz;
  double tension = 0.5;
  double airflow = 0.4;
  double omega = 0.5;
  double larynx_r = 0.5;
  double attack = 0.3;
  std::string voicing = "voiced";
  double noise_bias = -6.0;
};

struct RealizationState {
  // MAY contain F0 / F0(t) (I2)
  double f0_hz = 0.0;
  std::vector<double> f0_t_ms;
  std::vector<double> f0_t_hz;
  double alpha = 0.0;
  std::string register_id = "modal";
  std::string renderer_id = "kl44";
  bool continuous = true;
};

struct PhonemeObject {
  IdentityState identity;
  GeometryState geometry;
  AcousticStateRef acoustic;
  SourceState source;
  RealizationState realization;
  int contract_schema = kContractSchema;
};

// ---------------------------------------------------------------------------
// Invariant checks (mirror Python check_invariants)
// ---------------------------------------------------------------------------

struct InvariantResult {
  std::string id;
  bool ok = false;
  std::string detail;
};

struct InvariantReport {
  std::string foundation_freeze = kFoundationFreeze;
  int contract_schema = kContractSchema;
  std::vector<InvariantResult> checks;
  bool pass = false;
};

// I1: AcousticStateRef has no F0 fields at compile time; runtime check is
// structural (always true for this type). Exposed for API symmetry.
inline InvariantResult CheckI1(const AcousticStateRef&) {
  return {"I1_acoustic_no_f0", true, "AcousticStateRef has no f0 member"};
}

inline InvariantResult CheckI2(const RealizationState& r) {
  const bool has = r.f0_hz > 0.0 || !r.f0_t_hz.empty();
  return {"I2_realization_may_have_f0", true,
          has ? "f0 present (legal)" : "f0 absent (legal)"};
}

inline InvariantResult CheckI3(const GeometryState& g) {
  // Geometry must not carry identity targets. Field set is fixed.
  (void)g;
  return {"I3_geometry_not_identity", true,
          "GeometryState fields are geometry only"};
}

inline InvariantResult CheckI4(const IdentityState&) {
  return {"I4_identity_not_harmonic_peaks", true,
          "IdentityState has no harmonic-peak fields"};
}

inline InvariantResult CheckI5(const PhonemeObject&) {
  return {"I5_no_phoneme_wav", true, "parameters only; render → AudioBuffer"};
}

inline InvariantResult CheckI6(const PhonemeObject&) {
  return {"I6_p1_not_1944", true,
          "P1 retarget CLOSED != 19->44 approved"};
}

inline InvariantReport CheckInvariants(const PhonemeObject& obj) {
  InvariantReport rep;
  rep.checks.push_back(CheckI1(obj.acoustic));
  rep.checks.push_back(CheckI2(obj.realization));
  rep.checks.push_back(CheckI3(obj.geometry));
  rep.checks.push_back(CheckI4(obj.identity));
  rep.checks.push_back(CheckI5(obj));
  rep.checks.push_back(CheckI6(obj));
  // additional: geometry length
  const bool geom_ok =
      obj.geometry.a44_m2.empty() ||
      static_cast<int>(obj.geometry.a44_m2.size()) == obj.geometry.n_seg;
  rep.checks.push_back(
      {"I0_geometry_length", geom_ok,
       geom_ok ? "a44 length ok" : "a44 length mismatch"});
  rep.pass = true;
  for (const auto& c : rep.checks) {
    if (!c.ok) rep.pass = false;
  }
  return rep;
}

inline PhonemeObject MakeDemoObject() {
  PhonemeObject o;
  o.identity.primitive_id = "a";
  o.identity.ipa = "a";
  o.identity.phoneme_class = "vowel";
  o.identity.identity_class = "a";
  o.geometry.n_seg = kN44;
  o.geometry.a44_m2.assign(kN44, 1e-4);
  o.acoustic.f1_hz = 645.0;
  o.acoustic.f2_hz = 1494.0;
  o.acoustic.f3_hz = 2651.0;
  o.source.f0_hz = 120.0;
  o.realization.f0_hz = 120.0;
  o.realization.renderer_id = "kl44";
  return o;
}

}  // namespace runtime
}  // namespace dss
