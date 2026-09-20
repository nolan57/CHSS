// ENG-L3-06: real-time stability guards (mirror tract/stability.py):
//   bounded_squash  tanh-squash raw params into the physical range
//   guard_nan       zero NaN/Inf samples, count the event
//   anti_clip_limiter  soft peak limiter y -> limit*tanh(y/limit)
//   stability_sweep_60s invasive probe battery through the full C++ lattice
// Gates (V4.0-A6): G1 squash bounds, G2 NaN guard, G3 limiter bound,
// G4 60 s sweep -> zero NaN / clipping / divergence (tail/head energy < 4).
// D4: the guards are branch-only, zero-allocation, single-pass — safe for the
// audio thread; the sweep driver runs offline.
#ifndef DSS_ENG_STABILITY_ENGINE_H_
#define DSS_ENG_STABILITY_ENGINE_H_

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <vector>

#include "l3_engine.h"

namespace dss_eng {

constexpr double kAreaLo = 1e-6;    // m^2  (0.01 cm^2)
constexpr double kAreaHi = 25e-4;   // m^2  (25 cm^2)
constexpr double kDampLo = 0.0;     // m^-1
constexpr double kDampHi = 2.0;     // m^-1 (A6 ceiling DAMP_HI)

inline double bounded_squash(double x, double lo, double hi) {
  const double mid = 0.5 * (lo + hi);
  const double half = 0.5 * (hi - lo);
  return mid + half * std::tanh((x - mid) / half);
}

inline void guard_nan(double* y, int n, int* n_bad) {
  int c = 0;
  for (int i = 0; i < n; ++i)
    if (!std::isfinite(y[i])) { y[i] = 0.0; ++c; }
  *n_bad = c;
}

inline void anti_clip_limiter(double* y, int n, double limit) {
  for (int i = 0; i < n; ++i) y[i] = limit * std::tanh(y[i] / limit);
}

struct SweepProbeResult {
  char label[40];
  double duration_s, max_abs, e_head, e_tail, tail_growth;
  long long nan_count;
  bool finite;
};

// one probe: squashed params -> full-lattice render -> guard -> limiter
inline SweepProbeResult run_probe(const char* label, const double* areas_raw,
                                  const double* damping_raw,
                                  const double* nasal, const double* src,
                                  long long n_src, double limiter_limit,
                                  double sr_lattice) {
  double areas[kWgNSeg];
  for (int i = 0; i < kWgNSeg; ++i)
    areas[i] = bounded_squash(areas_raw[i], kAreaLo, kAreaHi);
  TractWaveguideFull wg(1, (int)n_src);
  if (damping_raw) {
    double d[kWgNSeg];
    for (int i = 0; i < kWgNSeg; ++i)
      d[i] = bounded_squash(damping_raw[i], kDampLo, kDampHi);
    wg.set_damping(d);
  }
  std::vector<double> out((size_t)n_src);
  wg.process(areas, nasal, src, out.data());
  int n_bad = 0;
  guard_nan(out.data(), (int)n_src, &n_bad);
  anti_clip_limiter(out.data(), (int)n_src, limiter_limit);
  SweepProbeResult r{};
  std::snprintf(r.label, sizeof r.label, "%s", label);
  r.duration_s = (double)n_src / sr_lattice;
  r.nan_count = n_bad;
  r.finite = true;
  r.max_abs = 0.0;
  for (double v : out) {
    r.finite = r.finite && std::isfinite(v);
    r.max_abs = std::max(r.max_abs, std::fabs(v));
  }
  const long long n4 = n_src / 4;
  double eh = 0.0, et = 0.0;
  for (long long i = 0; i < n4; ++i) eh += out[i] * out[i];
  for (long long i = n_src - n4; i < n_src; ++i) et += out[i] * out[i];
  r.e_head = eh / (double)n4;
  r.e_tail = et / (double)n4;
  r.tail_growth = r.e_tail / (r.e_head + 1e-30);
  return r;
}

}  // namespace dss_eng

#endif  // DSS_ENG_STABILITY_ENGINE_H_
