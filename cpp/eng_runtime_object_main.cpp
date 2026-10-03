// eng_runtime_object_main.cpp — Foundation freeze smoke (C++ object model).
// Prints invariant report JSON-ish lines; exit 0 if all PASS.
#include "runtime_object_model.h"

#include <cstdio>
#include <cstring>

using namespace dss::runtime;

int main(int argc, char** argv) {
  (void)argc;
  (void)argv;
  PhonemeObject obj = MakeDemoObject();
  InvariantReport rep = CheckInvariants(obj);
  std::printf("{\n");
  std::printf("  \"gate\": \"C++ Runtime object model freeze smoke\",\n");
  std::printf("  \"foundation_freeze\": \"%s\",\n", rep.foundation_freeze.c_str());
  std::printf("  \"contract_schema\": %d,\n", rep.contract_schema);
  std::printf("  \"checks\": [\n");
  for (size_t i = 0; i < rep.checks.size(); ++i) {
    const auto& c = rep.checks[i];
    std::printf("    {\"id\": \"%s\", \"ok\": %s, \"detail\": \"%s\"}%s\n",
                c.id.c_str(), c.ok ? "true" : "false", c.detail.c_str(),
                (i + 1 < rep.checks.size()) ? "," : "");
  }
  std::printf("  ],\n");
  std::printf("  \"PASS\": %s\n", rep.pass ? "true" : "false");
  std::printf("}\n");
  return rep.pass ? 0 : 1;
}
