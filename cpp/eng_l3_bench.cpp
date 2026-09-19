// ENG-L3-01 streaming benchmark (pre-ENG-SYS-01 evidence): in-process,
// block-partitioned rendering with persistent lattice state — removes the
// subprocess-spawn overhead from the CLI benchmark and reports per-block
// timing (max block = xrun proxy), RTF, and multi-voice throughput.
// Usage: eng_l3_bench.exe  -> prints one JSON line to stdout.
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include <vector>

#include "waveguide_core.h"

using clk = std::chrono::steady_clock;

static double now_s() {
  return std::chrono::duration<double>(clk::now().time_since_epoch()).count();
}

int main() {
  const double sr = dss_eng::kWgNSeg * dss_eng::kWgC / dss_eng::kWgTractLen;
  const int S = 30 * 86500;                 // ~30 s of lattice-rate audio
  const int blocks[] = {64, 865, 4096};     // 0.74 ms / 10 ms / 47 ms
  const int voices[] = {1, 16};
  std::printf("{\"sr\":%.1f,\"total_samples\":%d,\"blocks\":[", sr, S);
  bool firstb = true;
  for (int blk : blocks) {
    for (int B : voices) {
      std::vector<double> areas(B * 44, 3.0e-4), src(B * blk, 0.0),
          out(B * blk, 0.0);
      for (int i = 0; i < B; ++i) src[i * blk] = 1.0;   // impulse/block
      dss_eng::TractWaveguideCore wg(B, blk);
      wg.process(areas.data(), src.data(), out.data()); // warmup block
      wg.reset();
      const int nblk = S / blk;
      std::vector<double> bt(nblk);
      const double t0 = now_s();
      for (int k = 0; k < nblk; ++k) {
        for (int i = 0; i < B; ++i) src[i * blk] = (k == 0) ? 1.0 : 0.0;
        const double tb0 = now_s();
        wg.process(areas.data(), src.data(), out.data());
        bt[k] = now_s() - tb0;
      }
      const double wall = now_s() - t0;
      std::sort(bt.begin(), bt.end());
      const double audio = S / sr;
      if (!firstb) std::printf(",");
      firstb = false;
      std::printf("{\"block\":%d,\"voices\":%d,\"wall_s\":%.4f,"
                  "\"rtf\":%.6f,\"per_voice_rtf\":%.6f,"
                  "\"block_ms_p50\":%.4f,\"block_ms_p95\":%.4f,"
                  "\"block_ms_max\":%.4f}",
                  blk, B, wall, wall / audio, wall / audio / B,
                  bt[nblk / 2] * 1e3, bt[(int)(nblk * 0.95)] * 1e3,
                  bt[nblk - 1] * 1e3);
    }
  }
  std::printf("]}\n");
  return 0;
}
