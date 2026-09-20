// ENG-SYS-03 performance benchmark harness (engine-level, pre-plugin):
// RTF, per-frame latency (RTFAI timers), and peak working set for the full
// control->map->model->lattice->16k streaming path (FrameStreamVoice).
//
// Usage: eng_sys03_bench.exe <assets> <src08> <voices> <out.json>
//   voices = 1 or 16 (16 voices rendered sequentially per frame, one thread)
// Gate (System hard limit): single-voice RTF <= 1.0; p95/max frame latency
// recorded against the 10 ms frame budget; memory bounded and reported.
#define NOMINMAX
#include <windows.h>
#include <psapi.h>

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "frame_stream.h"

using namespace dss_eng;

static double now_us() {
  return std::chrono::duration<double, std::micro>(
             std::chrono::steady_clock::now().time_since_epoch())
      .count();
}

int main(int argc, char** argv) {
  if (argc != 5) return 2;
  const int voices = std::atoi(argv[3]);
  CtrlAssets assets;
  if (assets.load(argv[1]) != 0) return 2;
  TractModel model;
  DirectMap map;
  map.init(&assets);

  FILE* f = std::fopen(argv[2], "rb");
  if (!f) return 2;
  int32_t n8;
  std::fread(&n8, 4, 1, f);
  std::vector<double> src8((size_t)n8);
  std::fread(src8.data(), 8, (size_t)n8, f);
  std::fclose(f);

  // 60 s timeline
  const double dur = 60.0;
  const double sr_lat = (double)kWgNSeg * kWgC / kWgTractLen;
  const long long nlat = (long long)std::llround(dur * sr_lat);
  const long long n16 = (long long)(dur * 16000.0);
  const int n_frames = (int)((nlat + kFrameLatSamples - 1) / kFrameLatSamples);

  std::vector<FrameStreamVoice> vs(voices);
  for (auto& v : vs) {
    v.prepare(&assets, &model, &map, nlat, n16);
    ControlFrame fr;
    for (int q = 0; q < 6; ++q) fr.c[q] = 0.5;
    fr.c[1] = 0.3;
    fr.t_sample = 0;
    fr.mode = FrameMode::kHold;
    v.queue().push(fr);
  }
  std::vector<double> out16(kFrame16kSamples);
  std::vector<double> frame_us;
  frame_us.reserve(n_frames);
  // one repeating source frame (deterministic pattern from the LF drive)
  std::vector<double> sframe((size_t)kFrameLatSamples);
  for (int i = 0; i < kFrameLatSamples; ++i)
    sframe[i] = src8[(size_t)(i * 7919) % (size_t)n8];

  const double t0 = now_us();
  for (int k = 0; k < n_frames; ++k)
    for (auto& v : vs) {
      const double b0 = now_us();
      v.process_block(sframe.data(), out16.data(), kFrame16kSamples);
      frame_us.push_back(now_us() - b0);
    }
  const double wall_us = now_us() - t0;

  std::sort(frame_us.begin(), frame_us.end());
  const double p50 = frame_us[frame_us.size() / 2];
  const double p95 = frame_us[(size_t)(frame_us.size() * 0.95)];
  const double mx = frame_us.back();
  const double rtf = (wall_us / 1e6) / dur;

  PROCESS_MEMORY_COUNTERS pmc;
  double peak_ws_mb = 0.0;
  if (GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof pmc))
    peak_ws_mb = (double)pmc.PeakWorkingSetSize / (1024.0 * 1024.0);

  char b[1024];
  std::snprintf(b, sizeof b,
                "{\"voices\":%d,\"duration_s\":%.1f,\"n_frames\":%d,"
                "\"wall_s\":%.4f,\"rtf\":%.6f,\"frame_us_p50\":%.1f,"
                "\"frame_us_p95\":%.1f,\"frame_us_max\":%.1f,"
                "\"frame_budget_us\":10000.0,\"peak_working_set_mb\":%.1f,"
                "\"rtf_le_1\":%s}",
                voices, dur, n_frames, wall_us / 1e6, rtf, p50, p95, mx,
                peak_ws_mb, rtf <= 1.0 ? "true" : "false");
  FILE* fo = std::fopen(argv[4], "wb");
  std::fprintf(fo, "%s\n", b);
  std::fclose(fo);
  std::printf("%s\n", b);
  return 0;
}
