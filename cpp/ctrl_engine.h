// ENG-CTRL-01..04 C++ engine: causal mapping heads (W_head*W_cause and the
// direct 6D single-owner map), the B-spline tract model (cp -> areas/damping),
// the INDEPENDENT frequency-domain state-space resolvent (measurement solver
// for the B-gates), and the D2 observables (fd F1/F2/centroid + rendered
// centroid via STFT).
//
// Weights are loaded from cpp/ctrl_assets.bin (frozen export of the verified
// Python references; see export_ctrl_assets.py). D1: the Python references
// run torch float32, this engine runs IEEE double — cross-engine agreement is
// gated behaviorally (cents / correlation / Spearman), never bit-exact.
// "Bit-identical" gates (forbidden columns) compare WITHIN this engine.
//
// D4: everything is allocated at init; the analysis entry points perform no
// heap allocation after prepare().
#ifndef DSS_ENG_CTRL_ENGINE_H_
#define DSS_ENG_CTRL_ENGINE_H_

#ifndef _USE_MATH_DEFINES
#define _USE_MATH_DEFINES
#endif
#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

#include "l3_engine.h"

namespace dss_eng {

constexpr int kNCauses = 6;
constexpr int kZResDim = 8;
constexpr int kNDof = 70;   // 30 oral + 10 sub + 30 damping
constexpr int kNOral = 30, kNSub = 10, kNDamp = 30;

// ── ENG-CTRL common: B-spline tract model (mirror of tract_geometry.py) ────
class TractModel {
 public:
  TractModel() {
    basis_oral_.resize(kWgNSeg * kNOral);
    basis_sub_.resize(kWgNSeg * kNSub);
    basis_damp_.resize(kWgNSeg * kNDamp);
    bspline_matrix(kNOral, kWgNSeg, 3, basis_oral_.data());
    bspline_matrix(kNSub, kWgNSeg, 3, basis_sub_.data());
    bspline_matrix(kNDamp, kWgNSeg, 3, basis_damp_.data());
    base_diameter_ = std::sqrt(4.0 * 5e-4 / M_PI);
  }
  // cp (70) -> areas (44), damping (44). Mirrors BSplineTractModel.forward:
  //   curve = cp_block @ basis.T ; D = softplus(oral+sub+base, beta=100)+1e-4
  //   A = pi/4 D^2 ; damping = softplus(damp_cp + 0.5)
  void forward(const double* cp, double* areas, double* damping) const {
    for (int s = 0; s < kWgNSeg; ++s) {
      double oc = 0.0, sc = 0.0, dc = 0.0;
      const double* bo = &basis_oral_[(size_t)s * kNOral];
      const double* bs = &basis_sub_[(size_t)s * kNSub];
      const double* bd = &basis_damp_[(size_t)s * kNDamp];
      for (int i = 0; i < kNOral; ++i) oc += cp[i] * bo[i];
      for (int i = 0; i < kNSub; ++i) sc += cp[kNOral + i] * bs[i];
      for (int i = 0; i < kNDamp; ++i) dc += cp[kNOral + kNSub + i] * bd[i];
      const double tot = oc + sc + base_diameter_;
      // F.softplus(x, beta=100) = (1/100) log(1+e^{100x})
      const double z = tot * 100.0;
      const double sp100 = (z > 30.0) ? z : std::log1p(std::exp(z));
      const double d = 0.01 * sp100 + 1e-4;
      areas[s] = (M_PI / 4.0) * d * d;
      damping[s] = softplus1(dc + 0.5);             // F.softplus(y) beta=1
    }
  }
  static double softplus1(double y) {               // log(1+e^y), stable
    return y > 30.0 ? y : std::log1p(std::exp(y));
  }

 private:
  std::vector<double> basis_oral_, basis_sub_, basis_damp_;
  double base_diameter_;
};

// ── Frozen weight bundle (ctrl_assets.bin) ─────────────────────────────────
struct CtrlAssets {
  double cp_base[kNDof];
  double w_cause[kZResDim][kNCauses];   // Wc[k, j]
  double w_head[kNDof][kZResDim];       // W[i, k]
  double w_direct[kNDof][kNCauses];     // W[i, j]

  int load(const char* path) {
    FILE* f = std::fopen(path, "rb");
    if (!f) return -1;
    int32_t hdr[4];
    if (std::fread(hdr, 4, 4, f) != 4 || hdr[0] != kNDof ||
        hdr[1] != kZResDim || hdr[2] != kNCauses || hdr[3] != kWgNSeg) {
      std::fclose(f);
      return -2;
    }
    bool ok = std::fread(cp_base, 8, kNDof, f) == (size_t)kNDof &&
              std::fread(w_cause, 8, kZResDim * kNCauses, f) ==
                  (size_t)(kZResDim * kNCauses) &&
              std::fread(w_head, 8, kNDof * kZResDim, f) ==
                  (size_t)(kNDof * kZResDim) &&
              std::fread(w_direct, 8, kNDof * kNCauses, f) ==
                  (size_t)(kNDof * kNCauses);
    std::fclose(f);
    return ok ? 0 : -3;
  }
};

// ── ENG-CTRL-01: masked linear causal head (mirror resonance_control.py) ───
class ResonanceHead {
 public:
  void init(const CtrlAssets* a) { a_ = a; }
  // z = c @ W_cause^T  (forbidden causes have zero columns -> z stays 0)
  void populate(const double* c, double* z) const {
    for (int k = 0; k < kZResDim; ++k) {
      double s = 0.0;
      for (int j = 0; j < kNCauses; ++j) s += c[j] * a_->w_cause[k][j];
      z[k] = s;
    }
  }
  // dcp = z @ W_head^T
  void forward(const double* z, double* dcp) const {
    for (int i = 0; i < kNDof; ++i) {
      double s = 0.0;
      for (int k = 0; k < kZResDim; ++k) s += z[k] * a_->w_head[i][k];
      dcp[i] = s;
    }
  }
  void control_points(const double* c, double* cp) const {
    double z[kZResDim], dcp[kNDof];
    populate(c, z);
    forward(z, dcp);
    for (int i = 0; i < kNDof; ++i) cp[i] = a_->cp_base[i] + dcp[i];
  }
  // analytic masked-Jacobian leak: L = mean over ALL entries of
  // (1-A_bio)[j] * J[j,i]^2 with J = (W_head @ W_cause)^T  (6x70)
  double jacobian_leak() const {
    const int allowed[2] = {1, 3};   // tension, larynx
    double acc = 0.0;
    for (int j = 0; j < kNCauses; ++j) {
      const bool is_allowed = (j == allowed[0] || j == allowed[1]);
      if (is_allowed) continue;
      for (int i = 0; i < kNDof; ++i) {
        double Jji = 0.0;
        for (int k = 0; k < kZResDim; ++k)
          Jji += a_->w_head[i][k] * a_->w_cause[k][j];
        acc += Jji * Jji;
      }
    }
    return acc / (double)(kNCauses * kNDof);
  }
  const CtrlAssets* assets() const { return a_; }

 private:
  const CtrlAssets* a_ = nullptr;
};

// ── ENG-CTRL-02: direct 6D single-owner map (mirror direct_control.py) ─────
class DirectMap {
 public:
  void init(const CtrlAssets* a) { a_ = a; }
  void control_points(const double* c, double* cp) const {
    for (int i = 0; i < kNDof; ++i) {
      double d = 0.0;
      for (int j = 0; j < kNCauses; ++j) d += c[j] * a_->w_direct[i][j];
      cp[i] = a_->cp_base[i] + d;
    }
  }
  // sum |W[:, forbidden]| (airflow=2, attack=5) — must be exactly 0.0
  double forbidden_col_abs_sum() const {
    double s = 0.0;
    for (int i = 0; i < kNDof; ++i)
      s += std::fabs(a_->w_direct[i][2]) + std::fabs(a_->w_direct[i][5]);
    return s;
  }
  const CtrlAssets* assets() const { return a_; }

 private:
  const CtrlAssets* a_ = nullptr;
};

// ── Independent fd solver (mirror ref_fd_solver.py, state-space resolvent) ──
// Assembled by hand from the scattering equations; shares no numerical
// machinery with the time-domain lattice recursion. Complex LU with partial
// pivoting (LAPACK zgesv-equivalent up to rounding).
class FdSolver {
 public:
  // A (2n x 2n, row-major), B (2n), c_out (2n) for a concrete area profile.
  void assemble(const double* areas, int n) {
    n_ = n;
    const double dx = kWgTractLen / n;
    const double loss = std::exp(-kWgLossAlpha * dx);
    A_.assign((size_t)2 * n * 2 * n, 0.0);
    Bv_.assign(2 * n, 0.0);
    Cv_.assign(2 * n, 0.0);
    const double zc0 = kWgRho * kWgC / areas[0];
    const double zg = kWgRho * kWgC / kWgAGlottis;
    const double rg = (zg - zc0) / (zg + zc0);
    const double kk = kWgRho * kWgC / (areas[0] + kWgAGlottis);
    const int N = n;
    A(0, N) = rg * loss;
    Bv_[0] = kk * loss;
    for (int j = 1; j < N; ++j) {
      const double rj = (areas[j - 1] - areas[j]) /
                        (areas[j - 1] + areas[j]);
      A(j, j - 1) = (1.0 + rj) * loss;
      A(j, N + j) = -rj * loss;
      A(N + j - 1, j - 1) = rj * loss;
      A(N + j - 1, N + j) = (1.0 - rj) * loss;
    }
    A(2 * N - 1, N - 1) = kWgRLip * loss;
    Cv_[N - 1] = 1.0 + kWgRLip;
    M_.assign((size_t)2 * n * 2 * n, {});
    b_.assign(2 * n, {});
    x_.assign(2 * n, {});
  }
  // H(f) = C (e^{jw} I - A)^{-1} B, w = 2 pi f / SR_LATTICE.
  // LU with partial pivoting on the column-major M = e^{jw}I - A
  // (LAPACK zgesv-equivalent up to rounding).
  std::complex<double> transfer(double f_hz) {
    const int n = 2 * n_;
    const double sr = (double)kWgNSeg * kWgC / kWgTractLen;
    const double w = 2.0 * M_PI * f_hz / sr;
    const std::complex<double> ejw(std::cos(w), std::sin(w));
    for (int i = 0; i < n; ++i)
      for (int j = 0; j < n; ++j)
        M_[(size_t)j * n + i] = std::complex<double>(-A(i, j), 0.0);
    for (int i = 0; i < n; ++i) M_[(size_t)i * n + i] += ejw;
    for (int i = 0; i < n; ++i) b_[i] = Bv_[i];
    for (int k = 0; k < n; ++k) {
      int p = k;
      double best = std::abs(M_[(size_t)k * n + k]);
      for (int i = k + 1; i < n; ++i) {
        const double v = std::abs(M_[(size_t)k * n + i]);
        if (v > best) { best = v; p = i; }
      }
      if (p != k) {
        for (int j = 0; j < n; ++j)
          std::swap(M_[(size_t)j * n + k], M_[(size_t)j * n + p]);
        std::swap(b_[k], b_[p]);
      }
      const std::complex<double> piv = M_[(size_t)k * n + k];
      // L column (contiguous), then rank-1 update of the trailing block
      for (int i = k + 1; i < n; ++i) {
        const std::complex<double> m = M_[(size_t)k * n + i] / piv;
        M_[(size_t)k * n + i] = m;
        b_[i] -= m * b_[k];
      }
      for (int j = k + 1; j < n; ++j) {
        const std::complex<double> ukj = M_[(size_t)j * n + k];
        if (ukj == std::complex<double>(0.0, 0.0)) continue;
        const std::complex<double>* ck = &M_[(size_t)k * n];
        std::complex<double>* cj = &M_[(size_t)j * n];
        for (int i = k + 1; i < n; ++i) cj[i] -= ck[i] * ukj;
      }
    }
    for (int i = n - 1; i >= 0; --i) {
      std::complex<double> s = b_[i];
      for (int j = i + 1; j < n; ++j) s -= M_[(size_t)j * n + i] * x_[j];
      x_[i] = s / M_[(size_t)i * n + i];
    }
    std::complex<double> h(0.0, 0.0);
    for (int i = 0; i < n; ++i) h += Cv_[i] * x_[i];
    return h;
  }

 private:
  double A(int i, int j) const { return A_[(size_t)i * 2 * n_ + j]; }
  double& A(int i, int j) { return A_[(size_t)i * 2 * n_ + j]; }
  int n_ = 0;
  std::vector<double> A_, Bv_, Cv_;
  std::vector<std::complex<double>> M_, b_, x_;
};

// |H| dB spectrum on the B-gate grid (60..6000 Hz @ 2 Hz, mirror
// resonance_control._tract_spectrum). out arrays sized 2971.
struct SpectrumGrid {
  static constexpr int kNF = 2971;
  std::vector<double> f, db;
  SpectrumGrid() : f(kNF), db(kNF) {
    for (int i = 0; i < kNF; ++i) f[i] = 60.0 + 2.0 * i;
  }
  void compute(FdSolver& sv) {
    for (int i = 0; i < kNF; ++i) {
      const auto h = sv.transfer(f[i]);
      db[i] = 20.0 * std::log10(std::abs(h) + 1e-12);
    }
  }
};

// mirror ref_fd_solver.formant_peaks + resonance_control.tract_formants:
// strict local maxima of the RAW dB spectrum, top-n by magnitude, sorted by f.
// Parabolic refinement is NOT used by the reference — neither here.
inline std::vector<std::pair<double, double>> formant_peaks(
    const SpectrumGrid& g, int n_peaks, double f_lo = 100.0,
    double f_hi = 5000.0) {
  std::vector<std::pair<double, double>> cands;
  for (size_t i = 1; i + 1 < g.f.size(); ++i) {
    if (g.f[i] < f_lo || g.f[i] > f_hi) continue;
    if (g.db[i] > g.db[i - 1] && g.db[i] >= g.db[i + 1])
      cands.emplace_back(g.f[i], g.db[i]);
  }
  std::stable_sort(cands.begin(), cands.end(),
                   [](const auto& a, const auto& b) { return a.second > b.second; });
  if ((int)cands.size() > n_peaks) cands.resize(n_peaks);
  std::sort(cands.begin(), cands.end());
  return cands;
}

// mirror resonance_control.spectral_centroid: 200..3800 Hz, |H|^2 first moment
inline double spectral_centroid_fd(const SpectrumGrid& g) {
  double num = 0.0, den = 0.0;
  for (size_t i = 0; i < g.f.size(); ++i) {
    if (g.f[i] < 200.0 || g.f[i] > 3800.0) continue;
    const double mag = std::pow(10.0, g.db[i] / 20.0);
    const double w = mag * mag;
    num += g.f[i] * w;
    den += w;
  }
  return num / den;
}

// ── D2 rendered-centroid observable (mirror direct_control.rendered_centroid)
// p_lattice -> linear resample to 12800 (=1600*8, the reference's analysis
// length for the 0.8 s window) -> STFT(2048/256, periodic hann, centered,
// reflect pad) -> time-mean |X| -> centroid over labeled freqs in (200,3800).
// NOTE the reference passes rate=1600 (not 16000) to rfftfreq, so the labeled
// bin frequencies are k*1600/2048 and the effective in-mask band is bins
// 257..1024; we replicate the reference EXACTLY (rank-monotone observable,
// D2 pin: "rendered time-domain centroid, 0.8 s window").
inline double rendered_centroid(const double* p_lat, int n_lat,
                                double* work_12800) {
  resample_linear(p_lat, n_lat, work_12800, 12800);
  // STFT
  constexpr int kNfft = 2048, kHop = 256, kHalf = kNfft / 2;
  const int n_frames = 1 + (12800 + 2 * kHalf - kNfft) / kHop;   // 51
  static double window[kNfft];
  static bool win_init = false;
  if (!win_init) {
    for (int n = 0; n < kNfft; ++n)
      window[n] = 0.5 - 0.5 * std::cos(2.0 * M_PI * n / kNfft);  // periodic
    win_init = true;
  }
  std::vector<double> mag(kHalf + 1, 0.0);
  std::vector<std::complex<double>> frame(kNfft);
  std::vector<std::complex<double>> tw(kHalf + 1);
  for (int fr = 0; fr < n_frames; ++fr) {
    const int off = fr * kHop - kHalf;   // index into reflect-padded signal
    for (int n = 0; n < kNfft; ++n) {
      const int idx = off + n;
      double v;
      if (idx < 0) v = work_12800[-idx];
      else if (idx >= 12800) v = work_12800[2 * 12800 - 2 - idx];
      else v = work_12800[idx];
      frame[n] = std::complex<double>(v * window[n], 0.0);
    }
    // radix-2 FFT
    for (int i = 1, j = 0; i < kNfft; ++i) {
      int bit = kNfft >> 1;
      for (; j & bit; bit >>= 1) j ^= bit;
      j ^= bit;
      if (i < j) std::swap(frame[i], frame[j]);
    }
    for (int len = 2; len <= kNfft; len <<= 1) {
      const double ang = -2.0 * M_PI / len;
      for (int i = 0; i < len / 2; ++i)
        tw[i] = std::complex<double>(std::cos(ang * i), std::sin(ang * i));
      for (int i = 0; i < kNfft; i += len)
        for (int k = 0; k < len / 2; ++k) {
          const auto u = frame[i + k];
          const auto v = frame[i + k + len / 2] * tw[k];
          frame[i + k] = u + v;
          frame[i + k + len / 2] = u - v;
        }
    }
    for (int k = 0; k <= kHalf; ++k) mag[k] += std::abs(frame[k]);
  }
  for (int k = 0; k <= kHalf; ++k) mag[k] /= (double)n_frames;
  double num = 0.0, den = 0.0;
  for (int k = 0; k <= kHalf; ++k) {
    const double fk = (double)k * 1600.0 / 2048.0;   // reference labeling
    if (fk <= 200.0 || fk >= 3800.0) continue;
    const double w = mag[k] * mag[k];
    num += fk * w;
    den += w;
  }
  return num / den;
}

// ── stats helpers (mirror the verify scripts' Pearson/Spearman/flip) ───────
inline double pearson(const std::vector<double>& x,
                      const std::vector<double>& y) {
  const size_t n = x.size();
  double sx = 0, sy = 0;
  for (size_t i = 0; i < n; ++i) { sx += x[i]; sy += y[i]; }
  const double mx = sx / n, my = sy / n;
  double num = 0, dx = 0, dy = 0;
  for (size_t i = 0; i < n; ++i) {
    num += (x[i] - mx) * (y[i] - my);
    dx += (x[i] - mx) * (x[i] - mx);
    dy += (y[i] - my) * (y[i] - my);
  }
  const double den = std::sqrt(dx * dy);
  return den > 0.0 ? num / den : 0.0;
}

inline std::vector<double> rankdata(const std::vector<double>& v) {
  const size_t n = v.size();
  std::vector<size_t> order(n);
  for (size_t i = 0; i < n; ++i) order[i] = i;
  std::stable_sort(order.begin(), order.end(),
                   [&](size_t a, size_t b) { return v[a] < v[b]; });
  std::vector<double> r(n);
  size_t i = 0;
  while (i < n) {   // average-method ties
    size_t j = i + 1;
    while (j < n && v[order[j]] == v[order[i]]) ++j;
    double m = 0.0;
    for (size_t k = i; k < j; ++k) m += (double)(k + 1);
    m /= (double)(j - i);
    for (size_t k = i; k < j; ++k) r[order[k]] = m;
    i = j;
  }
  return r;
}

inline double spearman(const std::vector<double>& x,
                       const std::vector<double>& y) {
  return pearson(rankdata(x), rankdata(y));
}

// mirror b3 local_nonmonotonic: fraction of diffs opposing the net trend
inline double local_nonmono(const std::vector<double>& y) {
  const size_t n = y.size();
  if (n < 2) return 0.0;
  double s = 0.0;
  for (size_t i = 1; i < n; ++i) s += (y[i] - y[i - 1]);
  if (s == 0.0) return 0.0;
  const double trend = (s > 0.0) ? 1.0 : -1.0;
  int flips = 0;
  for (size_t i = 1; i < n; ++i)
    if ((y[i] - y[i - 1]) * trend < 0.0) ++flips;
  return (double)flips / (double)(n - 1);
}

inline double cents(double f, double f_ref) {
  return 1200.0 * std::log2(f / f_ref);
}

}  // namespace dss_eng

#endif  // DSS_ENG_CTRL_ENGINE_H_
