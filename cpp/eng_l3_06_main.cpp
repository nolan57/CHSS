// ENG-L3-06 CLI. Modes:
//   unit <out.json>                    A6 G1-G3 guard unit checks
//   sweep <probes.bin> <out.json>      A6 G4 60 s invasive sweep (C++ engine)
// The probe battery is the exact construction of verify_v40_a6_stability.py,
// exported by export_ctrl_assets.py (deterministic sources).
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>
#include <vector>

#include "stability_engine.h"

using namespace dss_eng;

static void json_out(const char* path, const std::string& s) {
  FILE* f = std::fopen(path, "wb");
  std::fprintf(f, "%s\n", s.c_str());
  std::fclose(f);
  std::printf("%s\n", s.c_str());
}

int main(int argc, char** argv) {
  if (argc < 3) return 2;
  const std::string mode = argv[1];

  if (mode == "unit" && argc == 3) {
    // G1: squash bounds on +/-1e6 raw inputs
    bool g1 = true;
    double lo_out = 1e30, hi_out = -1e30;
    for (double x : {-1e6, -1e2, 0.0, 1e2, 1e6}) {
      const double a = bounded_squash(x, kAreaLo, kAreaHi);
      g1 = g1 && a >= kAreaLo && a <= kAreaHi;
      lo_out = std::min(lo_out, a);
      hi_out = std::max(hi_out, a);
    }
    // G2: NaN guard
    const double qnan = std::numeric_limits<double>::quiet_NaN();
    const double pinf = std::numeric_limits<double>::infinity();
    double yg[4] = {1.0, qnan, pinf, -2.0};
    int n_bad = 0;
    guard_nan(yg, 4, &n_bad);
    const bool g2 = (n_bad == 2) && std::isfinite(yg[0]) &&
                    std::isfinite(yg[2]) && yg[2] == 0.0;
    // G3: limiter bound on adversarial gain
    double loud[4] = {1e9, -5e8, 1.0, 500.0};
    anti_clip_limiter(loud, 4, 1e3);
    bool g3 = true;
    for (double v : loud) g3 = g3 && std::fabs(v) <= 1e3 * (1.0 + 1e-6);
    char b[1024];
    std::snprintf(b, sizeof b,
                  "{\"gates\":{"
                  "\"squash_bounded\":%s,\"nan_guard\":%s,\"limiter\":%s},"
                  "\"squash_min\":%.6e,\"squash_max\":%.6e,"
                  "\"nan_count\":%d,\"lim_out\":[%.6f,%.6f,%.6f,%.6f]}",
                  g1 ? "true" : "false", g2 ? "true" : "false",
                  g3 ? "true" : "false", lo_out, hi_out, n_bad, loud[0],
                  loud[1], loud[2], loud[3]);
    json_out(argv[2], b);
    return 0;
  }

  if (mode == "sweep" && argc == 4) {
    FILE* fi = std::fopen(argv[2], "rb");
    if (!fi) { std::perror(argv[2]); return 2; }
    int32_t n_probes;
    std::fread(&n_probes, 4, 1, fi);
    std::string s = "{\"probes\":[";
    double total_s = 0.0;
    const double sr = (double)kWgNSeg * kWgC / kWgTractLen;
    for (int p = 0; p < n_probes; ++p) {
      int32_t flags, n_src;
      std::fread(&flags, 4, 1, fi);
      std::fread(&n_src, 4, 1, fi);
      std::vector<double> areas(kWgNSeg), damping, nasal, src((size_t)n_src);
      std::fread(areas.data(), 8, kWgNSeg, fi);
      if (flags & 1) {
        damping.resize(kWgNSeg);
        std::fread(damping.data(), 8, kWgNSeg, fi);
      }
      if (flags & 2) {
        nasal.resize(kNasalSeg);
        std::fread(nasal.data(), 8, kNasalSeg, fi);
      }
      std::fread(src.data(), 8, (size_t)n_src, fi);
      const auto r = run_probe("probe", areas.data(),
                               damping.empty() ? nullptr : damping.data(),
                               nasal.empty() ? nullptr : nasal.data(),
                               src.data(), n_src, 1e3, sr);
      total_s += r.duration_s;
      char b[512];
      std::snprintf(b, sizeof b,
                    "%s{\"duration_s\":%.6f,\"finite\":%s,"
                    "\"nan_count\":%lld,\"max_abs\":%.6e,\"e_head\":%.6e,"
                    "\"e_tail\":%.6e,\"tail_growth\":%.6f}",
                    p ? "," : "", r.duration_s, r.finite ? "true" : "false",
                    r.nan_count, r.max_abs, r.e_head, r.e_tail,
                    r.tail_growth);
      s += b;
    }
    std::fclose(fi);
    s += "],\"total_s\":";
    char t[64];
    std::snprintf(t, sizeof t, "%.6f}", total_s);
    s += t;
    json_out(argv[3], s);
    return 0;
  }
  return 2;
}
