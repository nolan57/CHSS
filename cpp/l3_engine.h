// ENG-L3-02/03/04/05 C++ engine: B-spline basis, KL lattice with piecewise
// damping + nasal branch, LF->lattice interface (resample + gain). Parity
// references are NumPy IEEE mirrors (D1 amendment: torch eager may differ
// by 1 ulp). The LF oscillator itself (DifferentiableGlottalModel, torch
// RNG noise) is NOT ported here — u_g is an INPUT, mirroring the engine's
// module structure; its C++ port is a separate follow-up.
#ifndef DSS_ENG_L3_ENGINE_H_
#define DSS_ENG_L3_ENGINE_H_

#include <cmath>
#include <cstdint>
#include <cstring>
#include <thread>

#include "waveguide_core.h"
#include <vector>

namespace dss_eng {

// ── ENG-L3-02: cubic B-spline basis (mirror of tract_geometry.py) ──────────
// knots = [0]*deg + linspace(0,1,n-deg+1) + [1]*deg ; t = linspace(0,1-1e-5,m)
inline void bspline_matrix(int n_control, int n_eval, int degree,
                           double* out /* n_eval x n_control, row-major */) {
  const int nk = n_control + degree + 1;
  std::vector<double> knots(nk);
  for (int i = 0; i < degree; ++i) knots[i] = 0.0;
  const int inner = n_control - degree + 1;
  const double kstep = 1.0 / (double)(inner - 1);
  for (int i = 0; i < inner; ++i)
    knots[degree + i] = (double)i * kstep;
  knots[degree + inner - 1] = 1.0;
  for (int i = 0; i < degree; ++i) knots[degree + inner + i] = 1.0;
  // Cox-de Boor recursion, degree-0 via interval test (t < knots[i+1])
  std::vector<double> b0(nk > 0 ? nk : 1);
  for (int m = 0; m < n_eval; ++m) {
    const double tstep = (1.0 - 1e-5) / (double)(n_eval - 1);
    const double t = (m == n_eval - 1) ? (1.0 - 1e-5)
                                       : (double)m * tstep;
    for (int i = 0; i < n_control; ++i) {
      // recursive basis(i, degree)
      // small local lambda-equivalent via explicit stack arrays (degree<=3)
      double basis[4][97];  // basis[d][i], padded to n_control+1
      for (int k = 0; k <= degree; ++k)
        for (int j = 0; j <= n_control; ++j) {
          if (k == 0) {
            basis[0][j] =
                (t >= knots[j] && t < knots[j + 1]) ? 1.0 : 0.0;
          } else {
            double term1 = 0.0;
            const double d1 = knots[j + k] - knots[j];
            if (d1 > 0) term1 = ((t - knots[j]) / d1) * basis[k - 1][j];
            double term2 = 0.0;
            const double d2 = knots[j + k + 1] - knots[j + 1];
            if (d2 > 0)
              term2 = ((knots[j + k + 1] - t) / d2) * basis[k - 1][j + 1];
            basis[k][j] = term1 + term2;
          }
        }
      out[m * n_control + i] = basis[degree][i];
    }
  }
}

// ── ENG-L3-05 interface: linear resample (F.interpolate linear, aC=False) ──
// src = (dst + 0.5) * (S/D) - 0.5, clamped to [0, S-1]; lerp floor/ceil.
inline void resample_linear(const double* x, int S, double* y, int D) {
  const double scale = (double)S / (double)D;
  for (int d = 0; d < D; ++d) {
    double src = ((double)d + 0.5) * scale - 0.5;
    if (src < 0.0) src = 0.0;
    if (src > (double)(S - 1)) src = (double)(S - 1);
    const int i0 = (int)src;
    const int i1 = i0 + 1 < S ? i0 + 1 : S - 1;
    const double fr = src - (double)i0;
    y[d] = x[i0] + fr * (x[i1] - x[i0]);
  }
}

// ── ENG-L3-01/03/04: full lattice (damping + nasal), mirror waveguide.py ───
constexpr int kNasalSeg = 28;
constexpr double kNostril = -0.95;
constexpr double kVelumThresh = 1e-9;

class TractWaveguideFull {
 public:
  TractWaveguideFull(int batch, int n_samples, int velum_idx = 22)
      : B_(batch), S_(n_samples), V_(velum_idx),
        dx_(kWgTractLen / kWgNSeg),
        f_(batch * kWgNSeg), b_(batch * kWgNSeg),
        fn_(batch * kNasalSeg), bn_(batch * kNasalSeg),
        r_(batch * 43), tf_(batch * 43), tb_(batch * 43),
        rn_(batch * (kNasalSeg - 1)), tfn_(batch * (kNasalSeg - 1)),
        tbn_(batch * (kNasalSeg - 1)),
        rg_(batch), gk_(batch), loss_(batch * kWgNSeg),
        lossn_(batch * kNasalSeg) {
    reset();
    const double dl = default_loss();
    for (int i = 0; i < B_ * kWgNSeg; ++i) loss_[i] = dl;
    for (int i = 0; i < B_ * kNasalSeg; ++i) lossn_[i] = dl;
  }
  void reset() {
    std::fill(f_.begin(), f_.end(), 0.0);
    std::fill(b_.begin(), b_.end(), 0.0);
    std::fill(fn_.begin(), fn_.end(), 0.0);
    std::fill(bn_.begin(), bn_.end(), 0.0);
  }
  static double default_loss() {
    return std::exp(-kWgLossAlpha * (kWgTractLen / kWgNSeg));
  }
  void set_damping(const double* damping) {  // B x 44 (per-segment, 1/m)
    for (int i = 0; i < B_ * kWgNSeg; ++i)
      loss_[i] = std::exp(-damping[i] * dx_);
    // nasal branch keeps uniform default loss (Python behavior when a
    // separate nasal damping is not supplied)
  }
  void set_nasal(int on) { nasal_on_ = on; }

  // areas B x 44, nasal B x 28 (m^2), source B x S (m^3/s at lattice rate)
  // s_count: process only the first s_count samples (<= n_samples); state
  // persists — added for the ENG-CTRL-04 streaming engine, behavior-identical
  // to the full call when defaulted.
  void process(const double* areas, const double* nasal, const double* src,
               double* out, int s_count = -1) {
    const int N = kWgNSeg, J = N - 1, NN = kNasalSeg, JN = NN - 1;
    const int S = s_count < 0 ? S_ : s_count;
    for (int i = 0; i < B_; ++i) {
      const double* a = areas + i * N;
      for (int j = 0; j < J; ++j) {
        const double rj = (a[j] - a[j + 1]) / (a[j] + a[j + 1] + kWgEps);
        r_[i * J + j] = rj; tf_[i * J + j] = 1.0 + rj;
        tb_[i * J + j] = 1.0 - rj;
      }
      const double zc0 = kWgRho * kWgC / a[0];
      const double zg = kWgRho * kWgC / kWgAGlottis;
      rg_[i] = (zg - zc0) / (zg + zc0 + kWgEps);
      gk_[i] = kWgRho * kWgC / (a[0] + kWgAGlottis);
      if (nasal) {
        const double* na = nasal + i * NN;
        for (int j = 0; j < JN; ++j) {
          const double rj = (na[j] - na[j + 1]) / (na[j] + na[j + 1] + kWgEps);
          rn_[i * JN + j] = rj; tfn_[i * JN + j] = 1.0 + rj;
          tbn_[i * JN + j] = 1.0 - rj;
        }
      }
    }
    for (int t = 0; t < S; ++t) {
      for (int i = 0; i < B_; ++i) {
        double* f = &f_[i * N]; double* b = &b_[i * N];
        const double* r = &r_[i * J]; const double* tf = &tf_[i * J];
        const double* tb = &tb_[i * J];
        const double* loss = &loss_[i * N];
        double f_new[64], b_new[64];
        for (int j = 0; j < J; ++j) {
          const double fj = f[j]; const double bj = b[j + 1];
          f_new[j + 1] = tf[j] * fj - r[j] * bj;
          b_new[j] = r[j] * fj + tb[j] * bj;
        }
        if (nasal && nasal_on_) {
          double* fn = &fn_[i * NN]; double* bn = &bn_[i * NN];
          const double* rn = &rn_[i * JN]; const double* tfn = &tfn_[i * JN];
          const double* tbn = &tbn_[i * JN];
          // nasal junction recurrence (before 3-way override reuses them)
          double fn_right[32], bn_left[32];
          for (int j = 0; j < JN; ++j) {
            const double fj = fn[j]; const double bj = bn[j + 1];
            fn_right[j + 1] = tfn[j] * fj - rn[j] * bj;
            bn_left[j] = rn[j] * fj + tbn[j] * bj;
          }
          // 3-way junction at velum V (=22): P-node pressure (mirror py)
          const double A_in = areas[i * N + V_ - 1];
          const double A_out = areas[i * N + V_];
          const double A_nas = nasal[i * NN + 0];
          const double A_tot = A_in + A_out + A_nas + kWgEps;
          const double p_in = f[V_ - 1]; const double p_out = b[V_];
          const double p_nas = bn[0];
          const double P = (2.0 / A_tot) *
              (A_in * p_in + A_out * p_out + A_nas * p_nas);
          f_new[V_] = P - p_out;   // f_right[V-1] feeds new f[V]
          b_new[V_ - 1] = P - p_in;
          const double open = A_nas > kVelumThresh ? 1.0 : 0.0;
          const double f_nas_0 = (P - p_nas) * open;
          const double bn_last = kNostril * fn[NN - 1];
          for (int j = 1; j < NN; ++j) fn[j] = fn_right[j] * lossn_[i * NN + j];
          fn[0] = f_nas_0 * lossn_[i * NN];
          for (int j = 0; j < JN; ++j) bn[j] = bn_left[j] * lossn_[i * NN + j];
          bn[NN - 1] = bn_last * lossn_[i * NN + NN - 1];
        }
        f_new[0] = rg_[i] * b[0] + gk_[i] * src[i * S + t];
        b_new[N - 1] = kWgRLip * f[N - 1];
        for (int j = 0; j < N; ++j) { f[j] = f_new[j] * loss[j];
                                      b[j] = b_new[j] * loss[j]; }
        double rad = (1.0 + kWgRLip) * f[N - 1];
        if (nasal && nasal_on_)
          rad += (1.0 + kNostril) * fn_[i * NN + NN - 1];
        out[i * S + t] = rad;
      }
    }
  }

  // multithread batch render: voices split across T threads (independent
  // lattices; thread-local everything, state persists per voice)
  void process_mt(const double* areas, const double* nasal, const double* src,
                  double* out, int n_threads) {
    if (n_threads <= 1 || B_ == 1) {
      process(areas, nasal, src, out);
      return;
    }
    std::vector<std::thread> th;
    const int per = (B_ + n_threads - 1) / n_threads;
    std::vector<TractWaveguideFull> shards;  // note: state lives per shard
    // simpler: temporary shard objects owning the split state
    for (int k = 0; k < n_threads; ++k) {
      const int i0 = k * per;
      const int i1 = std::min(B_, i0 + per);
      if (i0 >= i1) break;
      shards.emplace_back(i1 - i0, S_, V_);
      shards.back().set_nasal(nasal ? 1 : 0);
      // copy damping config
      std::memcpy(&shards.back().loss_[0], &loss_[i0 * kWgNSeg],
                  (i1 - i0) * kWgNSeg * sizeof(double));
      th.emplace_back([&shards, k, i0, i1, areas, nasal, src, out, S = S_]() {
        shards[k].process(areas + (size_t)i0 * kWgNSeg,
                          nasal ? nasal + (size_t)i0 * kNasalSeg : nullptr,
                          src + (size_t)i0 * S, out + (size_t)i0 * S);
      });
    }
    for (auto& t : th) t.join();
  }

 private:
  int B_, S_, V_;
  double dx_;
  std::vector<double> f_, b_, fn_, bn_;
  std::vector<double> r_, tf_, tb_, rn_, tfn_, tbn_;
  std::vector<double> rg_, gk_, loss_, lossn_;
  bool nasal_on_ = true;
};

// ENG-L3-05 chain: u_g (B, n16) -> lattice-rate flow -> render -> 16k out
inline void lf_to_lattice(const double* u_g, int B, int n16,
                          int n_lat, double gain, double* u_lat) {
  std::vector<double> tmp(std::max(n16, n_lat));
  for (int i = 0; i < B; ++i) {
    resample_linear(u_g + (size_t)i * n16, n16, tmp.data(), n_lat);
    for (int j = 0; j < n_lat; ++j) u_lat[(size_t)i * n_lat + j] = tmp[j] * gain;
  }
}

}  // namespace dss_eng

#endif  // DSS_ENG_L3_ENGINE_H_
