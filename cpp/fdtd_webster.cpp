// ENG-L3-07: standalone FDTD-Webster reference solver (V4.0-C4 port).
//
// INDEPENDENCE DISCIPLINE (A16-A): this translation unit includes NOTHING
// from the waveguide/l3_engine/ctrl_engine headers — it is a self-contained
// implementation of the 1-D Webster horn equation in flux form on a
// staggered grid, exactly mirroring verify_v40_c4_fdtd_webster.py (which
// itself shares no code with tract/waveguide.py). The analytic transfer-chain
// reference (ABCD transmission-line matrices) is ALSO implemented here
// independently of the FDTD. The canonical vowel area tables are DATA
// (identical numbers on both sides, per the C4 positioning note).
//
// Self-test gates (same tolerances as the Python evidence):
//   T1 uniform tube: FDTD modes vs analytic quarter-wave c(2k-1)/4L +-5%
//   T2 /a,/u: band-normalised LSD(FDTD, chain) <= 5 dB over [150,3500] Hz
//   T3 discretization: /a/ peak drift N=44 vs N=88 < 5%
//   T4 determinism: bit-identical re-run; all finite
//
// Usage: fdtd_webster.exe selftest <out.json>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

namespace fdtd {

constexpr double C = 343.0;             // m/s (C4 convention)
constexpr double RHO = 1.21;
constexpr double L = 0.175;
constexpr double GAMMA = 2.0 * 3.14159265358979323846 * 9.0;
constexpr double R_LIP = 0.1;
constexpr double PI = 3.14159265358979323846;

// canonical vowel area control points (DATA, mirrors tract_geometry.py)
struct XY { double x, a; };
static const XY kVowelA[] = {{0.00, 0.75}, {0.10, 1.35}, {0.20, 1.85},
                             {0.38, 4.20}, {0.55, 4.60}, {0.72, 5.60},
                             {0.82, 7.00}, {0.92, 6.60}, {1.00, 5.50}};
static const XY kVowelU[] = {{0.00, 0.90}, {0.12, 5.00}, {0.26, 7.50},
                             {0.38, 2.60}, {0.50, 1.40}, {0.64, 2.60},
                             {0.76, 3.50}, {0.86, 1.30}, {0.93, 0.60},
                             {1.00, 0.30}};

static double interp1(double x, const double* xs, const double* ys, int n) {
  if (x <= xs[0]) return ys[0];
  if (x >= xs[n - 1]) return ys[n - 1];
  int lo = 0, hi = n - 1;
  while (hi - lo > 1) {
    const int mid = (lo + hi) / 2;
    if (xs[mid] <= x) lo = mid; else hi = mid;
  }
  const double t = (x - xs[lo]) / (xs[hi] - xs[lo]);
  return ys[lo] + t * (ys[hi] - ys[lo]);
}

static std::vector<double> vowel_areas(char v, int n = 44) {
  const XY* ctl = (v == 'a') ? kVowelA : kVowelU;
  const int nc = (v == 'a') ? 9 : 10;
  std::vector<double> xs(nc), as(nc);
  for (int i = 0; i < nc; ++i) { xs[i] = ctl[i].x; as[i] = ctl[i].a; }
  std::vector<double> out(n);
  for (int i = 0; i < n; ++i) {
    const double x = (double)i / (double)(n - 1);
    double a = interp1(x, xs.data(), as.data(), nc);
    if (a < 0.3) a = 0.3;
    if (a > 12.0) a = 12.0;
    out[i] = a * 1e-4;
  }
  return out;
}

// one leapfrog step; returns lip pressure
static double staggered_step(double* p, double* U, const double* areas,
                             int N, double dt, double dx, double gamma,
                             double drive_p) {
  U[0] = 0.0;
  for (int i = 0; i < N; ++i) {   // dUdx has N entries (U has N+1): p[0..N-1]
    const double dUdx = (U[i + 1] - U[i]) / dx;
    p[i] -= (RHO * C * C / areas[i]) * dt * dUdx;
  }
  p[0] += drive_p;
  for (int j = 0; j < N - 1; ++j) {
    const double A_j = 0.5 * (areas[j] + areas[j + 1]);
    const double dpdx = (p[j + 1] - p[j]) / dx;
    U[j + 1] -= (A_j / RHO) * dt * dpdx - gamma * dt * U[j + 1];
  }
  const double p_lip = R_LIP * RHO * C * U[N] / areas[N - 1];
  U[N] -= (areas[N - 1] / RHO) * dt * (p_lip - p[N - 1]) / dx -
          gamma * dt * U[N];
  return p_lip;
}

// analytic chain transfer |1/(M11 - Z_term M21)| at one frequency
static double chain_transfer(const std::vector<double>& areas, double f) {
  const int N = (int)areas.size();
  const double dx = L / N;
  const std::complex<double> kc(2.0 * PI * f / C, -GAMMA / (2.0 * C));
  const std::complex<double> cosk = std::cos(kc * dx);
  const std::complex<double> sink = std::sin(kc * dx);
  std::complex<double> M11 = 1.0, M12 = 0.0, M21 = 0.0, M22 = 1.0;
  for (int i = 0; i < N; ++i) {
    const std::complex<double> Z0 = RHO * C / areas[i];
    const std::complex<double> n11 = cosk * M11 - std::complex<double>(0, 1) * Z0 * sink * M21;
    const std::complex<double> n12 = cosk * M12 - std::complex<double>(0, 1) * Z0 * sink * M22;
    const std::complex<double> n21 = -std::complex<double>(0, 1) * sink / Z0 * M11 + cosk * M21;
    const std::complex<double> n22 = -std::complex<double>(0, 1) * sink / Z0 * M12 + cosk * M22;
    M11 = n11; M12 = n12; M21 = n21; M22 = n22;
  }
  const std::complex<double> Z_term = R_LIP * RHO * C / areas[N - 1];
  return std::abs(1.0 / (M11 - Z_term * M21));
}

struct SolveResult {
  std::vector<double> peaks_hz, peaks_db, env, freqs, H;
};

static std::vector<double> hanning(int m) {
  std::vector<double> w(m);
  for (int i = 0; i < m; ++i)
    w[i] = 0.5 - 0.5 * std::cos(2.0 * PI * i / (double)(m - 1));
  return w;
}

static std::vector<double> smooth_env(const std::vector<double>& db,
                                      double df, double sm_hz = 30.0) {
  const int half = std::max(1, (int)std::lround(sm_hz / df / 2.0));
  const int m = 2 * half + 1;
  std::vector<double> win = hanning(m);
  double s = 0.0;
  for (double v : win) s += v;
  for (double& v : win) v /= s;
  const int n = (int)db.size();
  double mean = 0.0;
  for (double v : db) mean += v;
  mean /= n;
  std::vector<double> out(n);
  for (int i = 0; i < n; ++i) {   // convolve 'same'
    double acc = 0.0;
    for (int k = 0; k < m; ++k) {
      const int j = i + k - half;
      if (j >= 0 && j < n) acc += (db[j] - mean) * win[k];
    }
    out[i] = acc;
  }
  return out;
}

// lowest n well-separated peaks above max-14 dB with parabolic refinement
static std::vector<std::pair<double, double>> pick_formants(
    const std::vector<double>& e, const std::vector<double>& f, int n,
    double f_lo = 200.0, double f_hi = 4000.0) {
  std::vector<int> idx;
  for (int i = 0; i < (int)f.size(); ++i)
    if (f[i] >= f_lo && f[i] <= f_hi) idx.push_back(i);
  double emax = -1e30;
  for (int i : idx) emax = std::max(emax, e[i]);
  const double thr = emax - 14.0;
  std::vector<std::pair<double, double>> peaks;
  int i = 1;
  const double df = f[1] - f[0];
  while (i < (int)idx.size() - 1 && (int)peaks.size() < n) {
    const int ii = idx[i];
    if (e[ii] >= e[idx[i - 1]] && e[ii] > e[idx[i + 1]] && e[ii] > thr) {
      const double a = e[idx[i - 1]], b = e[ii], c0 = e[idx[i + 1]];
      const double denom = a + c0 - 2.0 * b;
      const double shift = std::fabs(denom) > 1e-12
                               ? 0.5 * (a - c0) / denom : 0.0;
      const double hz = f[ii] + shift * df;
      if (peaks.empty() || hz - peaks.back().first > 60.0) {
        peaks.emplace_back(hz, b);
        i += 20;
      }
    }
    ++i;
  }
  return peaks;
}

static SolveResult solve_vowel(const std::vector<double>& areas_in,
                               int n_seg_override = 0) {
  std::vector<double> areas = areas_in;
  const int N0 = (int)areas.size();
  if (n_seg_override > 0 && n_seg_override != N0) {
    std::vector<double> u(N0);
    for (int i = 0; i < N0; ++i) u[i] = (double)i / (double)(N0 - 1);
    std::vector<double> xs(n_seg_override), src(N0);
    for (int i = 0; i < N0; ++i) src[i] = areas[i];
    areas.resize(n_seg_override);
    for (int i = 0; i < n_seg_override; ++i) {
      xs[i] = (double)i / (double)(n_seg_override - 1);
      areas[i] = interp1(xs[i], u.data(), src.data(), N0);
    }
  }
  const int N = (int)areas.size();
  const double dx = L / N;
  const double dt = 0.5 * dx / C;
  SolveResult r;
  for (double f = 200.0; f < 4025.0 - 1e-9; f += 25.0) r.freqs.push_back(f);
  const int F = (int)r.freqs.size();
  r.H.resize(F);
  for (int k = 0; k < F; ++k) {
    const double f = r.freqs[k];
    const int n_cyc = (f < 600.0) ? 6 : 3;
    const int n = (int)std::lround(n_cyc * (1.0 / f) / dt);
    std::vector<double> p(N, 0.0), U(N + 1, 0.0), resp(n);
    for (int s = 0; s < n; ++s) {
      const double t = (double)s * dt;
      resp[s] = staggered_step(p.data(), U.data(), areas.data(), N, dt, dx,
                               GAMMA, std::cos(2.0 * PI * f * t));
    }
    const int use = n - n / n_cyc;
    std::complex<double> acc(0.0, 0.0);
    for (int s = use; s < n; ++s) {
      const double t = (double)s * dt;
      const std::complex<double> e(std::cos(-2.0 * PI * f * t),
                                   std::sin(-2.0 * PI * f * t));
      acc += resp[s] * e;
    }
    r.H[k] = std::abs(acc / (double)(n - use)) * 2.0;
  }
  std::vector<double> db(F);
  for (int k = 0; k < F; ++k) db[k] = 20.0 * std::log10(r.H[k] + 1e-12);
  r.env = smooth_env(db, 25.0);
  for (auto& pr : pick_formants(r.env, r.freqs, 3)) {
    r.peaks_hz.push_back(pr.first);
    r.peaks_db.push_back(pr.second);
  }
  return r;
}

static double band_lsd(const std::vector<double>& ea,
                       const std::vector<double>& fa,
                       const std::vector<double>& eb,
                       const std::vector<double>& fb, double lo = 150.0,
                       double hi = 3500.0) {
  const int M = 1200;
  double acc = 0.0;
  std::vector<double> va(M), vb(M);
  for (int i = 0; i < M; ++i) {
    const double x = lo + (hi - lo) * (double)i / (double)(M - 1);
    va[i] = interp1(x, fa.data(), ea.data(), (int)fa.size());
    vb[i] = interp1(x, fb.data(), eb.data(), (int)fb.size());
  }
  double ma = 0.0, mb = 0.0;
  for (int i = 0; i < M; ++i) { ma += va[i]; mb += vb[i]; }
  ma /= M; mb /= M;
  for (int i = 0; i < M; ++i) {
    const double d = (va[i] - ma) - (vb[i] - mb);
    acc += d * d;
  }
  return std::sqrt(acc / M);
}

}  // namespace fdtd

using namespace fdtd;

int main(int argc, char** argv) {
  if (argc < 3 || std::strcmp(argv[1], "selftest") != 0) return 2;
  std::string out_json;
  try {
  std::string s = "{";
  auto gate = [&s](const char* k, bool ok, const char* detail) {
    char b[512];
    std::snprintf(b, sizeof b, "%s\"%s\":{\"pass\":%s,\"detail\":\"%s\"}",
                  s.size() > 1 ? "," : "", k, ok ? "true" : "false", detail);
    s += b;
  };
  char det[512];
  // T1: uniform tube quarter-wave modes
  {
    std::vector<double> A0(44, 3.0e-4);
    const auto r = solve_vowel(A0);
    if (r.peaks_hz.size() < 2) {
      gate("C4_T1_uniform_modes", false, "insufficient peaks found");
    } else {
      const double ana1 = C / (4 * L), ana2 = 3 * C / (4 * L);
      const double g1 = r.peaks_hz[0], g2 = r.peaks_hz[1];
      const double e1 = std::fabs(g1 - ana1) / ana1,
                   e2 = std::fabs(g2 - ana2) / ana2;
      std::snprintf(det, sizeof det,
                    "FDTD (F1=%.1f, F2=%.1f) vs analytic %.0f/%.0f Hz; err "
                    "%.1f%%/%.1f%%", g1, g2, ana1, ana2, e1 * 100, e2 * 100);
      gate("C4_T1_uniform_modes", e1 < 0.05 && e2 < 0.05, det);
    }
  }
  // T2: /a, /u/ envelope LSD vs the analytic chain
  for (char v : {'a', 'u'}) {
    const auto areas = vowel_areas(v);
    const auto r = solve_vowel(areas);
    std::vector<double> cf = r.freqs, cdb((int)cf.size());
    for (int k = 0; k < (int)cf.size(); ++k)
      cdb[k] = 20.0 * std::log10(chain_transfer(areas, cf[k]) + 1e-12);
    const auto cenv = smooth_env(cdb, 25.0);
    const double lsd = band_lsd(r.env, r.freqs, cenv, cf);
    std::snprintf(det, sizeof det, "%c: LSD=%.2f dB; FDTD(%.0f,%.0f) Hz", v,
                  lsd, r.peaks_hz.size() > 1 ? r.peaks_hz[0] : 0.0,
                  r.peaks_hz.size() > 1 ? r.peaks_hz[1] : 0.0);
    char k[32];
    std::snprintf(k, sizeof k, "C4_T2_%c_envelope_lsd", v);
    gate(k, lsd <= 5.0, det);
  }
  // T3: discretization drift N=44 vs N=88
  {
    const auto areas = vowel_areas('a');
    const auto p44 = solve_vowel(areas, 44);
    const auto p88 = solve_vowel(areas, 88);
    if (p44.peaks_hz.size() < 2 || p88.peaks_hz.size() < 2) {
      gate("C4_T3_discretization", false, "insufficient peaks");
    } else {
      double drift = 0.0;
      for (int i = 0; i < 2; ++i)
        drift = std::max(drift, std::fabs(p44.peaks_hz[i] - p88.peaks_hz[i]) /
                                    p44.peaks_hz[i]);
      std::snprintf(det, sizeof det, "/a/ 44-vs-88 drift %.2f%%",
                    drift * 100);
      gate("C4_T3_discretization", drift < 0.05, det);
    }
  }
  // T4: determinism + finite
  {
    const auto a2 = vowel_areas('a');
    const auto r1 = solve_vowel(a2);
    const auto r2 = solve_vowel(a2);
    bool ident = r1.H.size() == r2.H.size();
    for (size_t i = 0; ident && i < r1.H.size(); ++i)
      ident = r1.H[i] == r2.H[i];
    bool fin = true;
    for (double h : r1.H) fin = fin && std::isfinite(h);
    std::snprintf(det, sizeof det, "bit-identical=%s finite=%s",
                  ident ? "true" : "false", fin ? "true" : "false");
    gate("C4_T4_determinism_finite", ident && fin, det);
  }
  s += "}";
  out_json = std::move(s);
  } catch (const std::exception& e) {
    return 9;
  } catch (...) {
    return 9;
  }
  FILE* f = std::fopen(argv[2], "wb");
  std::fprintf(f, "%s\n", out_json.c_str());
  std::fclose(f);
  std::printf("%s\n", out_json.c_str());
  return 0;
}
