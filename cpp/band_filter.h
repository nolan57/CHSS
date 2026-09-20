// ENG-AI-03: four-band linear-phase (zero-phase) analysis/synthesis filter,
// an EXACT port of scipy.signal.sosfiltfilt as used by m6_resnet.band_targets.
//
// Mirrored math (verified max|d| = 0 vs scipy on calibration signals):
//   per band: butter(4) SOS + scipy sosfiltfilt with
//     ntaps = 2*n_sec + 1 - min(count(b2==0), count(a2==0)); edge = 3*ntaps
//     ext   = odd_reflection(x, edge)
//     zi[s] = [d1+d2, d2], d = b - yinf*a, yinf = sum(b)/sum(a),
//             chained by scale *= yinf[s] (scipy sosfilt_zi)
//     forward sosfilt(zi = zi*ext[0]); backward sosfilt on reverse(y),
//     zi = zi*y[-1]; reverse; trim `edge` at both ends.
//   sosfilt = direct-form II transposed, scipy op order:
//     x_new = b0*x + z1;  z1 = b1*x + z2 - a1*x_new;  z2 = b2*x - a2*x_new
//
// D4: process() is allocation-free (states on stack / caller-owned buffers).
#ifndef DSS_ENG_BAND_FILTER_H_
#define DSS_ENG_BAND_FILTER_H_

#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace dss_eng {

struct BandFilter {
  int n_sec = 0;
  int edge = 0;
  double sos[8][6];   // up to 4 sections for order-4 bandpass (n_sec<=4)
  double zi0[8][2];
};

// in-place DF2T sosfilt with initial states zi (n_sec x 2), scipy op order
inline void sosfilt_df2t(const BandFilter& bf, const double* x, double* y,
                         int N, const double* zi /* n_sec*2 */) {
  double z[8][2];
  for (int s = 0; s < bf.n_sec; ++s) {
    z[s][0] = zi[2 * s];
    z[s][1] = zi[2 * s + 1];
  }
  for (int i = 0; i < N; ++i) {
    double xi = x[i];
    for (int s = 0; s < bf.n_sec; ++s) {
      const double* c = bf.sos[s];
      const double xn = c[0] * xi + z[s][0];
      z[s][0] = c[1] * xi + z[s][1] - c[4] * xn;
      z[s][1] = c[2] * xi - c[5] * xn;
      xi = xn;                       // section chaining
    }
    y[i] = xi;
  }
}

inline void reverse_copy(const double* x, double* y, int N) {
  for (int i = 0; i < N; ++i) y[i] = x[N - 1 - i];
}

// zero-phase filtfilt of one band over x[N] -> y[N];
// scratch must be 3*(N + 2*edge) doubles (three ext-length work buffers)
inline int band_filtfilt_ext_len(const BandFilter& bf, int N) {
  return N + 2 * bf.edge;
}

inline void band_filtfilt(const BandFilter& bf, const double* x, double* y,
                          int N, double* scratch) {
  const int e = bf.edge;
  const int N_ext = N + 2 * e;
  double* ext = scratch;
  double* tmp = scratch + N_ext;
  double* tmp2 = tmp + N_ext;
  // odd reflection padding (scipy odd_ext)
  for (int i = 0; i < e; ++i) ext[i] = 2.0 * x[0] - x[e - i];
  for (int i = 0; i < N; ++i) ext[e + i] = x[i];
  for (int i = 0; i < e; ++i)
    ext[e + N + i] = 2.0 * x[N - 1] - x[N - 2 - i];
  // forward pass, zi scaled by ext[0]
  double zi[8][2];
  for (int s = 0; s < bf.n_sec; ++s) {
    zi[s][0] = bf.zi0[s][0] * ext[0];
    zi[s][1] = bf.zi0[s][1] * ext[0];
  }
  sosfilt_df2t(bf, ext, tmp, N_ext, &zi[0][0]);
  // backward pass on the reversed forward output, zi scaled by y[-1]
  reverse_copy(tmp, tmp2, N_ext);
  const double y_last = tmp[N_ext - 1];
  for (int s = 0; s < bf.n_sec; ++s) {
    zi[s][0] = bf.zi0[s][0] * y_last;
    zi[s][1] = bf.zi0[s][1] * y_last;
  }
  sosfilt_df2t(bf, tmp2, tmp, N_ext, &zi[0][0]);
  // un-reverse and trim `edge` samples at both ends
  for (int i = 0; i < N; ++i) y[i] = tmp[N_ext - 1 - e - i];
}

}  // namespace dss_eng

#endif  // DSS_ENG_BAND_FILTER_H_
