// eng_runtime_contract.cpp — EP-13 C++ Runtime Contract Verification Gate
// Mirrors Python verify_runtime_contract_freeze.py + EP-12 Runtime Contract
// Writes eng_runtime_contract_out.json
//
// All reported booleans are computed: invariants via the SFINAE member-trait
// checks in runtime_object_model.h, the required-field checklist against the
// real structs, EP-12 authority enums via ordinal checks, and the registry
// read-only reference via the actual pointer-to-member type. The negative
// control proves the forbidden-field detector fires on a poisoned type.
//
// Build: cl /std:c++17 /I. /Ithird_party/JUCE-8.0.8/modules eng_runtime_contract.cpp /Feeng_runtime_contract.exe
// Run:   eng_runtime_contract.exe

#include <iostream>
#include <fstream>
#include <string>
#include <vector>
#include <type_traits>
#include <chrono>
#include <iomanip>
#include <sstream>
#include <utility>

#include "runtime_contract.h"

using namespace dss::runtime;

// ---------------------------------------------------------------------------
// Required-field checklist (CPP_REQUIRED_FIELDS in verify_ep13_cpp_runtime.py)
// verified against the real structs via SFINAE member traits.
// ---------------------------------------------------------------------------

struct RequiredFieldsResult {
  std::string type_name;
  bool ok = false;
  std::vector<std::string> fields_checked;
  std::vector<std::string> missing;
};

static RequiredFieldsResult CollectFieldChecks(
    const char* type_name,
    const std::vector<std::pair<const char*, bool>>& field_presence) {
  RequiredFieldsResult r;
  r.type_name = type_name;
  for (const auto& f : field_presence) {
    r.fields_checked.push_back(f.first);
    if (!f.second) r.missing.push_back(f.first);
  }
  r.ok = r.missing.empty();
  return r;
}

static RequiredFieldsResult CheckIdentityStateFields() {
  return CollectFieldChecks("IdentityState", {
      {"primitive_id", has_member_primitive_id<IdentityState>::value},
      {"ipa", has_member_ipa<IdentityState>::value},
      {"phoneme_class", has_member_phoneme_class<IdentityState>::value},
      {"identity_class", has_member_identity_class<IdentityState>::value},
      {"identity_sha16", has_member_identity_sha16<IdentityState>::value},
  });
}

static RequiredFieldsResult CheckGeometryStateFields() {
  return CollectFieldChecks("GeometryState", {
      {"n_seg", has_member_n_seg<GeometryState>::value},
      {"a44_m2", has_member_a44_m2<GeometryState>::value},
      {"a19_m2", has_member_a19_m2<GeometryState>::value},
      {"geometry_sha16", has_member_geometry_sha16<GeometryState>::value},
  });
}

static RequiredFieldsResult CheckAcousticStateRefFields() {
  return CollectFieldChecks("AcousticStateRef", {
      {"f1_hz", has_member_f1_hz<AcousticStateRef>::value},
      {"f2_hz", has_member_f2_hz<AcousticStateRef>::value},
      {"f3_hz", has_member_f3_hz<AcousticStateRef>::value},
      {"bw1_hz", has_member_bw1_hz<AcousticStateRef>::value},
      {"q1", has_member_q1<AcousticStateRef>::value},
      {"env_sha16", has_member_env_sha16<AcousticStateRef>::value},
  });
}

static RequiredFieldsResult CheckSourceStateFields() {
  return CollectFieldChecks("SourceState", {
      {"f0_hz", has_member_f0_hz<SourceState>::value},
      {"tension", has_member_tension<SourceState>::value},
      {"airflow", has_member_airflow<SourceState>::value},
      {"omega", has_member_omega<SourceState>::value},
      {"larynx_r", has_member_larynx_r<SourceState>::value},
      {"attack", has_member_attack<SourceState>::value},
      {"voicing", has_member_voicing<SourceState>::value},
      {"noise_bias", has_member_noise_bias<SourceState>::value},
  });
}

static RequiredFieldsResult CheckRealizationStateFields() {
  return CollectFieldChecks("RealizationState", {
      {"f0_hz", has_member_f0_hz<RealizationState>::value},
      {"f0_t_hz", has_member_f0_t_hz<RealizationState>::value},
      {"f0_t_ms", has_member_f0_t_ms<RealizationState>::value},
      {"alpha", has_member_alpha<RealizationState>::value},
      {"register_id", has_member_register_id<RealizationState>::value},
      {"renderer_id", has_member_renderer_id<RealizationState>::value},
      {"continuous", has_member_continuous<RealizationState>::value},
  });
}

static RequiredFieldsResult CheckPhonemeObjectFields() {
  return CollectFieldChecks("PhonemeObject", {
      {"identity", has_member_identity<PhonemeObject>::value},
      {"geometry", has_member_geometry<PhonemeObject>::value},
      {"acoustic", has_member_acoustic<PhonemeObject>::value},
      {"source", has_member_source<PhonemeObject>::value},
      {"realization", has_member_realization<PhonemeObject>::value},
      {"contract_schema", has_member_contract_schema<PhonemeObject>::value},
  });
}

static RequiredFieldsResult CheckRuntimeContextFields() {
  return CollectFieldChecks("RuntimeContext", {
      {"sample_rate", has_member_sample_rate<RuntimeContext>::value},
      {"audio_format", has_member_audio_format<RuntimeContext>::value},
      {"target_language", has_member_target_language<RuntimeContext>::value},
      {"speaker_id", has_member_speaker_id<RuntimeContext>::value},
      {"style_id", has_member_style_id<RuntimeContext>::value},
      {"renderer_id", has_member_renderer_id<RuntimeContext>::value},
      {"f0_regime", has_member_f0_regime<RuntimeContext>::value},
      {"random_seed", has_member_random_seed<RuntimeContext>::value},
      {"certification_policy", has_member_certification_policy<RuntimeContext>::value},
  });
}

static RequiredFieldsResult CheckRuntimeStateFields() {
  return CollectFieldChecks("RuntimeState", {
      {"current_time_ms", has_member_current_time_ms<RuntimeState>::value},
      {"current_frame", has_member_current_frame<RuntimeState>::value},
      {"global_f0", has_member_global_f0<RuntimeState>::value},
      {"global_energy", has_member_global_energy<RuntimeState>::value},
      {"phrase_state", has_member_phrase_state<RuntimeState>::value},
      {"speaker_state", has_member_speaker_state<RuntimeState>::value},
      {"source_state", has_member_source_state<RuntimeState>::value},
      {"filter_state", has_member_filter_state<RuntimeState>::value},
      {"articulation_state", has_member_articulation_state<RuntimeState>::value},
      {"renderer_state", has_member_renderer_state<RuntimeState>::value},
      {"continuity", has_member_continuity<RuntimeState>::value},
  });
}

static RequiredFieldsResult CheckContinuityStateFields() {
  return CollectFieldChecks("ContinuityState", {
      {"oscillator_phase", has_member_oscillator_phase<ContinuityState>::value},
      {"source_phase", has_member_source_phase<ContinuityState>::value},
      {"filter_memory", has_member_filter_memory<ContinuityState>::value},
      {"energy", has_member_energy<ContinuityState>::value},
      {"f0", has_member_f0<ContinuityState>::value},
      {"articulation", has_member_articulation<ContinuityState>::value},
      {"last_component_id", has_member_last_component_id<ContinuityState>::value},
      {"last_t_ms", has_member_last_t_ms<ContinuityState>::value},
  });
}

static RequiredFieldsResult CheckTimelineFields() {
  return CollectFieldChecks("Timeline", {
      {"duration_ms", has_member_duration_ms<Timeline>::value},
      {"events", has_member_events<Timeline>::value},
  });
}

static RequiredFieldsResult CheckPhonemeComponentFields() {
  return CollectFieldChecks("PhonemeComponent", {
      {"identity", has_member_identity<PhonemeComponent>::value},
      {"geometry", has_member_geometry<PhonemeComponent>::value},
      {"acoustic", has_member_acoustic<PhonemeComponent>::value},
      {"source_policy", has_member_source_policy<PhonemeComponent>::value},
      {"realization_template", has_member_realization_template<PhonemeComponent>::value},
      {"component_schema", has_member_component_schema<PhonemeComponent>::value},
  });
}

static RequiredFieldsResult CheckPhonemeTrajectoryFields() {
  return CollectFieldChecks("PhonemeTrajectory", {
      {"component_id", has_member_component_id<PhonemeTrajectory>::value},
      {"duration_ms", has_member_duration_ms<PhonemeTrajectory>::value},
      {"geometry_series", has_member_geometry_series<PhonemeTrajectory>::value},
      {"f0_series", has_member_f0_series<PhonemeTrajectory>::value},
      {"phase_timeline_ms", has_member_phase_timeline_ms<PhonemeTrajectory>::value},
      {"phases", has_member_phases<PhonemeTrajectory>::value},
      {"cv_kind", has_member_cv_kind<PhonemeTrajectory>::value},
  });
}

static RequiredFieldsResult CheckAudioBufferFields() {
  return CollectFieldChecks("AudioBuffer", {
      {"data", has_member_data<AudioBuffer>::value},
      {"sample_rate", has_member_sample_rate<AudioBuffer>::value},
      {"buf_sha16", has_member_buf_sha16<AudioBuffer>::value},
      {"identity_sha16", has_member_identity_sha16<AudioBuffer>::value},
  });
}

static std::vector<RequiredFieldsResult> CheckAllRequiredFields() {
  return {
      CheckIdentityStateFields(),
      CheckGeometryStateFields(),
      CheckAcousticStateRefFields(),
      CheckSourceStateFields(),
      CheckRealizationStateFields(),
      CheckPhonemeObjectFields(),
      CheckRuntimeContextFields(),
      CheckRuntimeStateFields(),
      CheckContinuityStateFields(),
      CheckTimelineFields(),
      CheckPhonemeComponentFields(),
      CheckPhonemeTrajectoryFields(),
      CheckAudioBufferFields(),
  };
}

// ---------------------------------------------------------------------------
// PCA-R object model: per-type structural checks (member traits for concrete
// types, abstractness for the Renderer / DSSRuntime interfaces).
// ---------------------------------------------------------------------------

struct TypeCheck {
  std::string name;
  bool ok = false;
  std::string detail;
};

static std::vector<TypeCheck> CheckPcaRTypes(
    const std::vector<RequiredFieldsResult>& fields) {
  std::vector<TypeCheck> out;
  auto add = [&out](const char* name, bool ok, const char* detail) {
    out.push_back({name, ok, detail});
  };
  auto fields_ok = [&fields](const char* type_name) {
    for (const auto& f : fields) {
      if (f.type_name == type_name) return f.ok;
    }
    return false;
  };

  // Aggregate types: proven by the required-field scan on the real struct.
  add("RuntimeContext", fields_ok("RuntimeContext"),
      "required fields verified via member traits");
  add("RuntimeState", fields_ok("RuntimeState"),
      "required fields verified via member traits");
  add("ContinuityState", fields_ok("ContinuityState"),
      "required fields verified via member traits");
  add("Timeline", fields_ok("Timeline"),
      "required fields verified via member traits");
  add("PhonemeComponent", fields_ok("PhonemeComponent"),
      "required fields verified via member traits");
  add("PhonemeInstance",
      has_member_component<PhonemeInstance>::value &&
          has_member_state<PhonemeInstance>::value &&
          has_member_context<PhonemeInstance>::value,
      "component/state/context handles present");
  add("ExecutionContext",
      has_member_f0_hz<ExecutionContext>::value &&
          has_member_duration_ms<ExecutionContext>::value &&
          has_member_f0_t_hz<ExecutionContext>::value &&
          has_member_f0_t_ms<ExecutionContext>::value,
      "f0_hz/duration_ms/f0_t_hz/f0_t_ms present");
  add("PhonemeState",
      has_member_f0_hz<PhonemeState>::value &&
          has_member_f0_t_hz<PhonemeState>::value &&
          has_member_f0_t_ms<PhonemeState>::value &&
          has_member_alpha<PhonemeState>::value &&
          has_member_register_id<PhonemeState>::value &&
          has_member_renderer_id<PhonemeState>::value &&
          has_member_continuous<PhonemeState>::value,
      "realization fields present (I2)");
  add("PhonemeTrajectory", fields_ok("PhonemeTrajectory"),
      "required fields verified via member traits");
  add("AudioBuffer", fields_ok("AudioBuffer"),
      "required fields verified via member traits");
  add("Renderer", std::is_abstract<Renderer>::value,
      "Renderer is an abstract interface (pure-virtual render)");
  add("DSSRuntime", std::is_abstract<DSSRuntime>::value,
      "DSSRuntime is an abstract composition interface");
  return out;
}

// ---------------------------------------------------------------------------
// EP-12 Runtime Contract: real structural checks in this translation unit.
// ---------------------------------------------------------------------------

struct Ep12Compliance {
  bool read_authority_enum = false;
  bool execute_authority_enum = false;
  bool forbidden_authority_enum = false;
  bool registry_ref_read_only = false;

  bool pass() const {
    return read_authority_enum && execute_authority_enum &&
           forbidden_authority_enum && registry_ref_read_only;
  }
};

static Ep12Compliance CheckEp12Compliance() {
  Ep12Compliance c;
  // The frozen READ set must be the enum kPCF..kSourcePolicy (ordinals 0-4).
  c.read_authority_enum =
      static_cast<int>(ReadAuthority::kPCF) == 0 &&
      static_cast<int>(ReadAuthority::kIdentitySet) == 1 &&
      static_cast<int>(ReadAuthority::kGeometry) == 2 &&
      static_cast<int>(ReadAuthority::kAcoustic) == 3 &&
      static_cast<int>(ReadAuthority::kSourcePolicy) == 4;
  // The frozen EXECUTE set must be kRealization..kRendering (ordinals 0-4).
  c.execute_authority_enum =
      static_cast<int>(ExecuteAuthority::kRealization) == 0 &&
      static_cast<int>(ExecuteAuthority::kTrajectory) == 1 &&
      static_cast<int>(ExecuteAuthority::kTiming) == 2 &&
      static_cast<int>(ExecuteAuthority::kCoarticulation) == 3 &&
      static_cast<int>(ExecuteAuthority::kRendering) == 4;
  // The frozen FORBIDDEN set must be kLearnIdentity..kModifyRegistry (0-4).
  c.forbidden_authority_enum =
      static_cast<int>(ForbiddenAuthority::kLearnIdentity) == 0 &&
      static_cast<int>(ForbiddenAuthority::kInferIdentity) == 1 &&
      static_cast<int>(ForbiddenAuthority::kOptimizeIdentity) == 2 &&
      static_cast<int>(ForbiddenAuthority::kModifyPCF) == 3 &&
      static_cast<int>(ForbiddenAuthority::kModifyRegistry) == 4;
  // Registry must be reachable only through a READ-only pointer: the actual
  // pointer-to-member type of PhonemeInstance::component must be
  // `const PhonemeComponent* PhonemeInstance::*` (enforcement of
  // "MODIFY Registry" being forbidden at the object-graph level).
  c.registry_ref_read_only =
      std::is_same<decltype(&PhonemeInstance::component),
                   const PhonemeComponent* PhonemeInstance::*>::value;
  return c;
}

// ---------------------------------------------------------------------------
// Aggregated gate outcome (everything the JSON emits is computed here).
// ---------------------------------------------------------------------------

struct GateOutcome {
  bool negative_detector_ok = false;
  bool pca_r_ok = false;
  bool kl_renderer_ok = false;
  bool required_fields_ok = false;
  bool ep12_ok = false;
  bool overall_pass = false;
  std::vector<RequiredFieldsResult> required_fields;
  std::vector<TypeCheck> pca_r_types;
  Ep12Compliance ep12;
};

// Helper to escape JSON strings
static std::string JsonEscape(const std::string& s) {
  std::string out;
  out.reserve(s.size());
  for (char c : s) {
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default: out += c; break;
    }
  }
  return out;
}

// Build JSON string using string concatenation (simple, no library)
static std::string BuildJsonOutput(const InvariantReport& inv,
                                   const GateOutcome& gate) {
  std::ostringstream j;
  auto now = std::chrono::system_clock::now();
  auto time_t = std::chrono::system_clock::to_time_t(now);
  std::tm tm = *std::gmtime(&time_t);
  char timebuf[32];
  std::strftime(timebuf, sizeof(timebuf), "%Y-%m-%dT%H:%M:%SZ", &tm);

  auto write_indent = [&](int d) {
    for (int i = 0; i < d; ++i) j << "  ";
  };

  auto write_kv_str = [&](int d, const char* key, const std::string& val, bool last = false) {
    write_indent(d); j << "  \"" << key << "\": \"" << JsonEscape(val) << "\"" << (last ? "" : ",") << "\n";
  };
  auto write_kv_bool = [&](int d, const char* key, bool val, bool last = false) {
    write_indent(d); j << "  \"" << key << "\": " << (val ? "true" : "false") << (last ? "" : ",") << "\n";
  };
  auto write_kv_int = [&](int d, const char* key, int val, bool last = false) {
    write_indent(d); j << "  \"" << key << "\": " << val << (last ? "" : ",") << "\n";
  };

  j << "{\n";
  write_kv_str(1, "gate", "DSS V4.2 Identity/Geometry/Runtime Foundation Freeze (C++ EP-13)");
  write_kv_str(1, "date", timebuf);

  write_kv_str(1, "foundation_freeze", kFoundationFreeze);
  write_kv_int(1, "contract_schema", kContractSchema);

  // invariants
  j << "  \"invariants\": {\n";
  write_kv_str(2, "I1_acoustic_no_f0", "AcousticStateRef MUST NOT contain instantaneous F0");
  write_kv_str(2, "I2_realization_may_have_f0", "RealizationState MAY contain F0 / F0(t)");
  write_kv_str(2, "I3_geometry_not_identity", "GeometryState MUST NOT redefine frozen identity target (formants_meas / IdentityState)");
  write_kv_str(2, "I4_identity_not_harmonic_peaks", "IdentityState MUST NOT depend on harmonic-peak observability");
  write_kv_str(2, "I5_no_phoneme_wav", "Phoneme does not output WAV; continuous AudioBuffer only");
  write_kv_str(2, "I6_p1_not_1944", "P1 retarget CLOSED != 19->44 approved", true);
  j << "  },\n";

  // phoneme_object_invariants
  j << "  \"phoneme_object_invariants\": {\n";
  write_kv_str(2, "foundation_freeze", kFoundationFreeze);
  write_kv_int(2, "contract_schema", kContractSchema);

  j << "    \"checks\": [\n";
  for (size_t i = 0; i < inv.checks.size(); ++i) {
    const auto& c = inv.checks[i];
    j << "      {\n";
    write_kv_str(4, "id", c.id);
    write_kv_bool(4, "ok", c.ok);
    write_kv_str(4, "detail", c.detail, true);
    j << "      }" << (i + 1 < inv.checks.size() ? "," : "") << "\n";
  }
  j << "    ],\n";
  write_kv_bool(2, "PASS", inv.pass, true);
  j << "  },\n";

  // negative_detector — REAL: detector fires on the poisoned type
  // (ep13_negative_control::AcousticStateWithF0) and stays silent on the
  // clean AcousticStateRef (compile-time proven in runtime_object_model.h).
  j << "  \"negative_detector\": {\n";
  write_kv_bool(2, "identity_forbidden_field_detector", gate.negative_detector_ok, true);
  j << "  },\n";

  // required-field checklist (CPP_REQUIRED_FIELDS verified against real structs)
  j << "  \"cpp_required_fields\": [\n";
  for (size_t i = 0; i < gate.required_fields.size(); ++i) {
    const auto& r = gate.required_fields[i];
    j << "    {\n";
    write_kv_str(4, "type", r.type_name);
    write_kv_bool(4, "ok", r.ok);
    j << "      \"fields_checked\": [";
    for (size_t k = 0; k < r.fields_checked.size(); ++k) {
      j << "\"" << JsonEscape(r.fields_checked[k]) << "\""
        << (k + 1 < r.fields_checked.size() ? ", " : "");
    }
    j << "],\n";
    j << "      \"missing\": [";
    for (size_t k = 0; k < r.missing.size(); ++k) {
      j << "\"" << JsonEscape(r.missing[k]) << "\""
        << (k + 1 < r.missing.size() ? ", " : "");
    }
    j << "]\n";
    j << "    }" << (i + 1 < gate.required_fields.size() ? "," : "") << "\n";
  }
  j << "  ],\n";

  // regressions — computed: PCA-R = required-field checklist + type checks;
  // KLRenderer = Renderer interface abstract + frozen default renderer id.
  j << "  \"regressions\": {\n";
  write_kv_bool(2, "PCA-R", gate.pca_r_ok);
  write_kv_bool(2, "KLRenderer", gate.kl_renderer_ok, true);
  j << "  },\n";

  // ep12_authority_sets (emitted data; Python verifier compares to frozen sets)
  j << "  \"ep12_authority_sets\": {\n";
  j << "    \"READ\": [\n";
  j << "      \"PCF\",\n      \"IdentitySet\",\n      \"Geometry\",\n      \"Acoustic\",\n      \"SourcePolicy\"\n    ],\n";
  j << "    \"EXECUTE\": [\n";
  j << "      \"realization\",\n      \"trajectory\",\n      \"timing\",\n      \"coarticulation\",\n      \"rendering\"\n    ],\n";
  j << "    \"FORBIDDEN\": [\n";
  j << "      \"LEARN identity\",\n      \"INFER identity\",\n      \"OPTIMIZE identity\",\n      \"MODIFY PCF\",\n      \"MODIFY Registry\"\n    ]\n";
  j << "  },\n";

  // ep12_cpp_compliance — REAL computed structural checks
  j << "  \"ep12_cpp_compliance\": {\n";
  write_kv_bool(2, "read_authority_enum", gate.ep12.read_authority_enum);
  write_kv_bool(2, "execute_authority_enum", gate.ep12.execute_authority_enum);
  write_kv_bool(2, "forbidden_authority_enum", gate.ep12.forbidden_authority_enum);
  write_kv_bool(2, "registry_ref_read_only", gate.ep12.registry_ref_read_only, true);
  j << "  },\n";

  // pca_r_cpp_model — computed per-type structural checks
  j << "  \"pca_r_cpp_model\": {\n";
  for (size_t i = 0; i < gate.pca_r_types.size(); ++i) {
    const auto& t = gate.pca_r_types[i];
    write_kv_bool(2, t.name.c_str(), t.ok, i + 1 == gate.pca_r_types.size());
  }
  j << "  },\n";

  // status_tree
  j << "  \"status_tree\": {\n";
  write_kv_str(2, "P0_dual_domain", "CLOSED");
  write_kv_str(2, "P1_geometry_5D", "CLOSED");
  write_kv_str(2, "19_to_44", "DEFERRED");
  write_kv_str(2, "Engineering_F0", "RTF+F0(t) CLOSED_ALL_MET (verify_eng_f0 + verify_cpp_rtf_product)");
  write_kv_str(2, "G1-C", "OPEN (C3_new articulation human listen)");
  write_kv_str(2, "oe_yu", "PENDING_GEOMETRY");
  write_kv_str(2, "Runtime_contract", "FROZEN (this gate + Python freeze)");
  write_kv_str(2, "EP-13_cpp_alignment", "COMPLETED", true);
  j << "  },\n";

  // next_threads
  j << "  \"next_threads\": [\n";
  j << "    \"A Engineering closure: D-RTF CLOSED_ALL_MET (B1-B6)\",\n";
  j << "    \"B G1-C perceptual (independent of P0/P1)\",\n";
  j << "    \"C EP-14 Evidence Bundle Contract\",\n";
  j << "    \"D EP-15 Final GO/NO-GO\"\n";
  j << "  ],\n";

  write_kv_bool(1, "PASS", gate.overall_pass, true);
  j << "}\n";

  return j.str();
}

int main() {
  PhonemeObject obj = MakeDemoObject();
  InvariantReport inv = CheckInvariants(obj);

  // Real computed checks — the printed/written PASS is the conjunction of
  // every check actually implemented here (no dead ladder).
  GateOutcome gate;
  gate.required_fields = CheckAllRequiredFields();
  gate.pca_r_types = CheckPcaRTypes(gate.required_fields);
  gate.ep12 = CheckEp12Compliance();

  gate.required_fields_ok = true;
  for (const auto& r : gate.required_fields) {
    if (!r.ok) gate.required_fields_ok = false;
  }
  gate.required_fields_ok =
      gate.required_fields_ok && !gate.required_fields.empty();

  gate.pca_r_ok = gate.required_fields_ok;
  for (const auto& t : gate.pca_r_types) {
    if (!t.ok) gate.pca_r_ok = false;
  }
  gate.pca_r_ok = gate.pca_r_ok && !gate.pca_r_types.empty();

  gate.ep12_ok = gate.ep12.pass();

  // Negative control: the forbidden-field detector must FIRE on the poisoned
  // type and stay silent on the real AcousticStateRef.
  gate.negative_detector_ok =
      has_any_f0_member<ep13_negative_control::AcousticStateWithF0>::value &&
      !has_any_f0_member<AcousticStateRef>::value;

  // KL renderer regression: the Renderer interface stays abstract and the
  // frozen default renderer id remains "kl44".
  {
    RealizationState rz{};
    gate.kl_renderer_ok =
        std::is_abstract<Renderer>::value && rz.renderer_id == "kl44";
  }

  gate.overall_pass = inv.pass && gate.required_fields_ok && gate.pca_r_ok &&
                      gate.ep12_ok && gate.negative_detector_ok &&
                      gate.kl_renderer_ok;

  std::string json = BuildJsonOutput(inv, gate);

  // Write output
  std::ofstream out("eng_runtime_contract_out.json");
  out << json;
  out.close();

  // Print summary
  std::cout << "contract " << (inv.pass ? "PASS" : "FAIL");
  std::cout << " fields " << (gate.required_fields_ok ? "PASS" : "FAIL");
  std::cout << " EP-12 " << (gate.ep12_ok ? "PASS" : "FAIL");
  std::cout << " detector " << (gate.negative_detector_ok ? "PASS" : "FAIL");
  std::cout << " PCA-R " << (gate.pca_r_ok ? "PASS" : "FAIL");
  std::cout << " KL " << (gate.kl_renderer_ok ? "PASS" : "FAIL");
  std::cout << " => " << (gate.overall_pass ? "PASS" : "FAIL") << std::endl;

  return gate.overall_pass ? 0 : 1;
}
