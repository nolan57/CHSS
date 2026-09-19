// ENG-L3-01: Kelly-Lochbaum oral-lattice core (C++ port of
// tract/waveguide.py, scope = 44-seg oral lattice, integer junction delays,
// uniform wall loss; nasal/damping/LF-source are separate ENG tasks).
//
// Dual-build discipline (C++ checklist D1/D3):
//   PARITY build: /O2 /fp:precise (no FMA contraction, serial op order) —
//     must be SAMPLE-EXACT vs the Python torch float64 reference. Any
//     non-zero diff is a bug, not a tolerance matter.
//   FAST build:   /O2 /fp:fast /arch:AVX2 — envelope-equivalent only.
//
// FD seam: junction delays are integer by design; if the Fractional-Delay
// Adoption Decision Gate (V4.1-B1 acceptance -> V4.0-D1) adopts lagrange3,
// it slots into process()'s per-junction write step — nothing else changes.
//
// D4: all state is allocated in the constructor; process() performs zero
// heap allocation (flat arrays, no containers in the audio path).
#ifndef DSS_ENG_L3_WAVEGUIDE_CORE_H_
#define DSS_ENG_L3_WAVEGUIDE_CORE_H_

#include <cmath>
#include <cstdint>
#include <vector>

namespace dss_eng {

constexpr int    kWgNSeg      = 44;
constexpr double kWgC         = 344.0;     // m/s
constexpr double kWgRho       = 1.21;      // kg/m^3
constexpr double kWgTractLen  = 0.175;     // m
constexpr double kWgAGlottis  = 5e-6;      // m^2
constexpr double kWgLossAlpha = 0.5;       // 1/m
constexpr double kWgRLip      = -0.95;
constexpr double kWgEps       = 1e-9;

class TractWaveguideCore {
 public:
  explicit TractWaveguideCore(int batch, int n_samples)
      : B_(batch), S_(n_samples), N_(kWgNSeg),
        dx_(kWgTractLen / kWgNSeg),
        loss_(std::exp(-kWgLossAlpha * (kWgTractLen / kWgNSeg))),
        f_(batch * kWgNSeg, 0.0), b_(batch * kWgNSeg, 0.0),
        r_(batch * (kWgNSeg - 1)), tf_(batch * (kWgNSeg - 1)),
        tb_(batch * (kWgNSeg - 1)), rg_(batch), gk_(batch) {}

  void reset() {
    std::fill(f_.begin(), f_.end(), 0.0);
    std::fill(b_.begin(), b_.end(), 0.0);
  }

  // areas: B x 44 (m^2, index 0 = glottis end); source: B x S volume
  // velocity at the lattice rate; out: B x S radiated lip pressure.
  // Op order mirrors tract/waveguide.py exactly (parity-critical):
  //   r = (a[j]-a[j+1])/(a[j]+a[j+1]+eps); tf = 1+r; tb = 1-r
  //   f_right = tf*f[j] - r*b[j+1]; b_left = r*f[j] + tb*b[j+1]
  //   f_in0 = rg*b[0] + k*src[t]; b_last = r_lip*f[N-1]
  //   all f/b entries multiplied by loss AFTER assembly
  //   out[t] = (1+r_lip)*f[N-1]
  void process(const double* areas, const double* source, double* out) {
    const int N = N_, J = N - 1;
    for (int i = 0; i < B_; ++i) {
      const double* a = areas + i * N;
      for (int j = 0; j < J; ++j) {
        const double rj = (a[j] - a[j + 1]) / (a[j] + a[j + 1] + kWgEps);
        r_[i * J + j] = rj;
        tf_[i * J + j] = 1.0 + rj;
        tb_[i * J + j] = 1.0 - rj;
      }
      const double zc0 = kWgRho * kWgC / a[0];
      const double zg = kWgRho * kWgC / kWgAGlottis;
      rg_[i] = (zg - zc0) / (zg + zc0 + kWgEps);
      gk_[i] = kWgRho * kWgC / (a[0] + kWgAGlottis);
    }
    const double loss = loss_;
    for (int t = 0; t < S_; ++t) {
      for (int i = 0; i < B_; ++i) {
        double* f = &f_[i * N];
        double* b = &b_[i * N];
        const double* r = &r_[i * J];
        const double* tf = &tf_[i * J];
        const double* tb = &tb_[i * J];
        double f_new[kWgNSeg];
        double b_new[kWgNSeg];
        for (int j = 0; j < J; ++j) {
          const double fj = f[j];
          const double bj = b[j + 1];
          f_new[j + 1] = tf[j] * fj - r[j] * bj;
          b_new[j] = r[j] * fj + tb[j] * bj;
        }
        f_new[0] = rg_[i] * b[0] + gk_[i] * source[i * S_ + t];
        b_new[N - 1] = kWgRLip * f[N - 1];
        for (int j = 0; j < N; ++j) {
          f[j] = f_new[j] * loss;
          b[j] = b_new[j] * loss;
        }
        out[i * S_ + t] = (1.0 + kWgRLip) * f[N - 1];
      }
    }
  }

 private:
  int B_, S_, N_;
  double dx_;
  double loss_;
  std::vector<double> f_, b_;        // lattice state
  std::vector<double> r_, tf_, tb_;  // per-junction coefficients
  std::vector<double> rg_, gk_;      // glottal boundary
};

}  // namespace dss_eng

#endif  // DSS_ENG_L3_WAVEGUIDE_CORE_H_
