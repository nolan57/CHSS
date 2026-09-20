// minimal parity isolation: (a) block-split lattice vs full render,
// (b) StreamingResampler16k vs resample_linear
#include <cstdio>
#include <cstring>
#include <vector>

#include "frame_stream.h"

using namespace dss_eng;

int main() {
  const int n8 = 69193, n16 = 12800;
  std::vector<double> areas(kWgNSeg), damping(kWgNSeg), src((size_t)n8);
  for (int i = 0; i < kWgNSeg; ++i) {
    areas[i] = 3e-4 + 1e-5 * i;
    damping[i] = 0.3 + 0.01 * i;
  }
  for (int t = 0; t < n8; ++t) src[t] = 1e-3 * std::sin(0.01 * t);

  // (a) full vs block-split
  std::vector<double> full((size_t)n8);
  {
    TractWaveguideFull wg(1, n8);
    wg.set_damping(damping.data());
    wg.process(areas.data(), nullptr, src.data(), full.data());
  }
  std::vector<double> split((size_t)n8);
  {
    TractWaveguideFull wg(1, 865);
    wg.set_damping(damping.data());
    int off = 0;
    while (off < n8) {
      const int n = std::min(865, n8 - off);
      wg.process(areas.data(), nullptr, src.data() + off,
                 split.data() + off, n);
      off += n;
    }
  }
  int first_lat = -1;
  for (int i = 0; i < n8; ++i)
    if (std::memcmp(&full[i], &split[i], 8) != 0) { first_lat = i; break; }
  std::printf("block-split lattice: %s (first diff idx %d)\n",
              first_lat < 0 ? "BIT-IDENTICAL" : "DIFFERS", first_lat);

  // (b) resampler
  std::vector<double> off16((size_t)n16);
  resample_linear(full.data(), n8, off16.data(), n16);
  StreamingResampler16k rs;
  rs.prepare(n8, n16);
  std::vector<double> st16((size_t)n16, -999.0);
  long long got = 0;
  int off = 0;
  while (off < n8) {
    const int n = std::min(865, n8 - off);
    rs.push_lat(full.data() + off, n);
    off += n;
    if (off >= n8) rs.end_of_stream();
    while (got < n16 && rs.available() > 0) {
      const long long take = std::min<long long>(rs.available(), 160);
      rs.pop_16k(st16.data() + got, (int)take);
      got += take;
    }
  }
  int first16 = -1;
  for (int i = 0; i < n16 && got == n16; ++i)
    if (std::memcmp(&off16[i], &st16[i], 8) != 0) { first16 = i; break; }
  std::printf("streaming resampler: got=%lld %s (first diff idx %d)\n", got,
              (first16 < 0 && got == n16) ? "BIT-IDENTICAL" : "DIFFERS",
              first16);
  if (first16 >= 0 && first16 < 20)
    for (int i = 0; i < 4; ++i)
      std::printf("  d=%d off=%.17g stream=%.17g\n", first16 + i,
                  off16[first16 + i], st16[first16 + i]);
  return 0;
}
