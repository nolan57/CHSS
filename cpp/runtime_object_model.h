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
#include <type_traits>
#include <vector>

namespace dss {
namespace runtime {

constexpr int kContractSchema = 1;
constexpr int kN44 = 44;
constexpr int kN19 = 19;
constexpr const char* kFoundationFreeze =
    "DSS_V4.2_Identity_Geometry_Foundation_2026-10-03";

// ---------------------------------------------------------------------------
// Member-name detection traits (SFINAE, real compile-time reflection proxy).
// has_member_<name><T> is true_type iff T declares a member called <name>.
// These turn the I1-I6 checks into REAL structural checks: adding a forbidden
// member to a state struct makes the corresponding static_assert fail the
// build instead of letting an unconditional `return true` whitewash it.
// ---------------------------------------------------------------------------

#define DSS_DEFINE_MEMBER_TRAIT(member)                              \
  template <typename T, typename = void>                             \
  struct has_member_##member : std::false_type {};                   \
  template <typename T>                                              \
  struct has_member_##member<T, std::void_t<decltype(&T::member)>>   \
      : std::true_type {};

// F0 family (instantaneous + series carriers)
DSS_DEFINE_MEMBER_TRAIT(f0)
DSS_DEFINE_MEMBER_TRAIT(f0_hz)
DSS_DEFINE_MEMBER_TRAIT(f0_t_hz)
DSS_DEFINE_MEMBER_TRAIT(f0_t_ms)
DSS_DEFINE_MEMBER_TRAIT(f0_series_hz)
DSS_DEFINE_MEMBER_TRAIT(f0_series)
// Identity / formant fields (forbidden on Geometry, detector for I3/I4)
DSS_DEFINE_MEMBER_TRAIT(primitive_id)
DSS_DEFINE_MEMBER_TRAIT(ipa)
DSS_DEFINE_MEMBER_TRAIT(phoneme_class)
DSS_DEFINE_MEMBER_TRAIT(identity_class)
DSS_DEFINE_MEMBER_TRAIT(identity_sha16)
DSS_DEFINE_MEMBER_TRAIT(formants_meas)
DSS_DEFINE_MEMBER_TRAIT(f1_hz)
DSS_DEFINE_MEMBER_TRAIT(f2_hz)
DSS_DEFINE_MEMBER_TRAIT(f3_hz)
// Geometry fields (must remain present, I3)
DSS_DEFINE_MEMBER_TRAIT(n_seg)
DSS_DEFINE_MEMBER_TRAIT(a44_m2)
DSS_DEFINE_MEMBER_TRAIT(a19_m2)
DSS_DEFINE_MEMBER_TRAIT(geometry_sha16)
// Harmonic-peak family (forbidden on Identity, I4)
DSS_DEFINE_MEMBER_TRAIT(harmonic_peak_f1)
DSS_DEFINE_MEMBER_TRAIT(harmonic_peaks)
DSS_DEFINE_MEMBER_TRAIT(waveform_f1)
// WAV / buffer family (forbidden on PhonemeObject, I5)
DSS_DEFINE_MEMBER_TRAIT(wav)
DSS_DEFINE_MEMBER_TRAIT(audio)
DSS_DEFINE_MEMBER_TRAIT(audio_buffer)
DSS_DEFINE_MEMBER_TRAIT(buffer)
DSS_DEFINE_MEMBER_TRAIT(samples)
DSS_DEFINE_MEMBER_TRAIT(data)
// Parameter sub-states (must remain present, I5)
DSS_DEFINE_MEMBER_TRAIT(identity)
DSS_DEFINE_MEMBER_TRAIT(geometry)
DSS_DEFINE_MEMBER_TRAIT(acoustic)
DSS_DEFINE_MEMBER_TRAIT(source)
DSS_DEFINE_MEMBER_TRAIT(realization)
DSS_DEFINE_MEMBER_TRAIT(contract_schema)
DSS_DEFINE_MEMBER_TRAIT(component_schema)
// Realization fields (I2)
DSS_DEFINE_MEMBER_TRAIT(alpha)
DSS_DEFINE_MEMBER_TRAIT(register_id)
DSS_DEFINE_MEMBER_TRAIT(renderer_id)
DSS_DEFINE_MEMBER_TRAIT(continuous)

// Any member capable of carrying instantaneous or series F0.
template <typename T>
struct has_any_f0_member
    : std::integral_constant<
          bool,
          has_member_f0<T>::value || has_member_f0_hz<T>::value ||
              has_member_f0_t_hz<T>::value || has_member_f0_t_ms<T>::value ||
              has_member_f0_series_hz<T>::value ||
              has_member_f0_series<T>::value> {};

// Disjunction over a pack of pre-evaluated trait values.
template <bool... Bs>
struct any_true : std::integral_constant<bool, (... || Bs)> {};

// Negative control (compile-time, REAL): the forbidden-field detector must
// FIRE on a poisoned type. If the trait below ever stops detecting an injected
// f0_hz, this static_assert fails the build — the detector cannot be vacuous.
namespace ep13_negative_control {
struct AcousticStateWithF0 {
  double f1_hz = 0.0;
  double f0_hz = 0.0;  // injected I1 violation
};
static_assert(has_any_f0_member<AcousticStateWithF0>::value,
              "negative control: F0 detector failed to flag injected f0_hz");
}  // namespace ep13_negative_control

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

// I1: AcousticStateRef MUST NOT contain instantaneous F0. REAL check: the
// compile-time member scan (static_assert) fails the build if any F0-carrying
// member (f0, f0_hz, f0_t_hz, f0_t_ms, f0_series_hz, f0_series) is added to
// AcousticStateRef; the returned ok mirrors that same scan at runtime.
inline InvariantResult CheckI1(const AcousticStateRef&) {
  constexpr bool ok = !has_any_f0_member<AcousticStateRef>::value;
  static_assert(!has_any_f0_member<AcousticStateRef>::value,
                "I1 violated: AcousticStateRef defines an F0-carrying member");
  return {"I1_acoustic_no_f0", ok,
          "compile-time member scan: no f0/f0_hz/f0_t_hz/f0_t_ms/"
          "f0_series_hz/f0_series member in AcousticStateRef"};
}

inline InvariantResult CheckI2(const RealizationState& r) {
  // I2: RealizationState MAY contain F0 / F0(t). REAL check: the type must
  // actually declare the F0-carrying members the contract promises; whether
  // they are populated is legal either way and reported in the detail.
  constexpr bool can_carry_f0 =
      has_member_f0_hz<RealizationState>::value &&
      has_member_f0_t_hz<RealizationState>::value &&
      has_member_f0_t_ms<RealizationState>::value;
  static_assert(can_carry_f0,
                "I2 violated: RealizationState lost f0_hz / f0_t_hz / f0_t_ms");
  const bool has = r.f0_hz > 0.0 || !r.f0_t_hz.empty();
  return {"I2_realization_may_have_f0", can_carry_f0,
          has ? "f0_hz/f0_t_hz/f0_t_ms members present and populated (legal)"
              : "f0_hz/f0_t_hz/f0_t_ms members present, unpopulated (legal)"};
}

inline InvariantResult CheckI3(const GeometryState&) {
  // I3: GeometryState MUST NOT redefine the frozen identity target. REAL
  // check: no identity/formant field (formants_meas, f1_hz-f3_hz,
  // identity_class, primitive_id) may exist, and the geometry field set
  // (n_seg, a44_m2, a19_m2, geometry_sha16) must remain present.
  constexpr bool no_identity_fields = !any_true<
      has_member_formants_meas<GeometryState>::value,
      has_member_f1_hz<GeometryState>::value,
      has_member_f2_hz<GeometryState>::value,
      has_member_f3_hz<GeometryState>::value,
      has_member_identity_class<GeometryState>::value,
      has_member_primitive_id<GeometryState>::value>::value;
  static_assert(no_identity_fields,
                "I3 violated: GeometryState defines an identity/formant field");
  constexpr bool geometry_fields_present =
      has_member_n_seg<GeometryState>::value &&
      has_member_a44_m2<GeometryState>::value &&
      has_member_a19_m2<GeometryState>::value &&
      has_member_geometry_sha16<GeometryState>::value;
  static_assert(geometry_fields_present,
                "I3 violated: GeometryState lost a required geometry field");
  constexpr bool ok = no_identity_fields && geometry_fields_present;
  return {"I3_geometry_not_identity", ok,
          "no formants_meas/f1_hz/f2_hz/f3_hz/identity_class/primitive_id; "
          "n_seg/a44_m2/a19_m2/geometry_sha16 present"};
}

inline InvariantResult CheckI4(const IdentityState&) {
  // I4: IdentityState MUST NOT depend on harmonic-peak observability. REAL
  // check: no harmonic-peak or F0 field may exist on IdentityState, and the
  // frozen symbolic identity field set must remain present.
  constexpr bool no_peak_fields = !any_true<
      has_member_harmonic_peak_f1<IdentityState>::value,
      has_member_harmonic_peaks<IdentityState>::value,
      has_member_waveform_f1<IdentityState>::value,
      has_member_f0_hz<IdentityState>::value,
      has_member_f0<IdentityState>::value>::value;
  static_assert(no_peak_fields,
                "I4 violated: IdentityState defines a harmonic-peak/F0 field");
  constexpr bool identity_fields_present =
      has_member_primitive_id<IdentityState>::value &&
      has_member_ipa<IdentityState>::value &&
      has_member_phoneme_class<IdentityState>::value &&
      has_member_identity_class<IdentityState>::value &&
      has_member_identity_sha16<IdentityState>::value;
  static_assert(identity_fields_present,
                "I4 violated: IdentityState lost a required identity field");
  constexpr bool ok = no_peak_fields && identity_fields_present;
  return {"I4_identity_not_harmonic_peaks", ok,
          "no harmonic_peak_f1/harmonic_peaks/waveform_f1/f0_hz/f0; "
          "primitive_id/ipa/phoneme_class/identity_class/identity_sha16 present"};
}

inline InvariantResult CheckI5(const PhonemeObject&) {
  // I5: Phoneme carries parameters only; render output is a continuous
  // AudioBuffer, never a WAV member. "Does not output WAV" is expressed as a
  // documented structural proxy: PhonemeObject cannot even hold a buffer.
  constexpr bool no_wav_members = !any_true<
      has_member_wav<PhonemeObject>::value,
      has_member_audio<PhonemeObject>::value,
      has_member_audio_buffer<PhonemeObject>::value,
      has_member_buffer<PhonemeObject>::value,
      has_member_samples<PhonemeObject>::value,
      has_member_data<PhonemeObject>::value>::value;
  static_assert(no_wav_members,
                "I5 violated: PhonemeObject holds a WAV/buffer member");
  constexpr bool params_present =
      has_member_identity<PhonemeObject>::value &&
      has_member_geometry<PhonemeObject>::value &&
      has_member_acoustic<PhonemeObject>::value &&
      has_member_source<PhonemeObject>::value &&
      has_member_realization<PhonemeObject>::value &&
      has_member_contract_schema<PhonemeObject>::value;
  static_assert(params_present,
                "I5 violated: PhonemeObject lost a parameter sub-state");
  constexpr bool ok = no_wav_members && params_present;
  return {"I5_no_phoneme_wav", ok,
          "no wav/audio/audio_buffer/buffer/samples/data member; parameter "
          "sub-states present; render -> continuous AudioBuffer"};
}

inline InvariantResult CheckI6(const PhonemeObject&) {
  // I6: P1 retarget CLOSED != 19->44 approved. Not directly expressible as a
  // single type property; documented compile-time proxy: the frozen segment
  // constants are unchanged (kN44 == 44, kN19 == 19) and GeometryState still
  // defaults to the adopted 44-segment geometry (no rollback / no re-opening
  // of the 19->44 approval via this contract).
  static_assert(kN44 == 44 && kN19 == 19,
                "I6 violated: frozen segment constants were altered");
  GeometryState g{};
  const bool ok = (kN44 == 44) && (kN19 == 19) && (g.n_seg == kN44);
  return {"I6_p1_not_1944", ok,
          "kN44==44, kN19==19; GeometryState default n_seg == kN44 "
          "(structural proxy: 19->44 retarget stays CLOSED)"};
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
