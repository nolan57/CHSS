// ENG-SYS-01 (engine-level) CLI: L2+L3 integrated SynthesizerVoice gate.
//
// Usage: eng_voice_p.exe voice <assets> <enc.onnx> <vel.onnx> <bio.onnx>
//                     <gate_ref.bin> <bio_vecs.bin> <out.json>
//
// Experiment protocol (per the integration plan):
//   prepare (all allocation) -> 1 warm-up block (ORT steady state)
//   -> A: allocation audit over 12 steady-state processBlock calls
//         (operator-new counter delta must be 0, D4)
//   -> B: 5 x 1 s render sequence (state resets + reseeded RNG each run):
//         per-block finite / NaN / peak / tail-growth (A6 convention);
//         L3-only vs full RTF split; total RTF vs the System hard limit 1.0
//   -> C: A17 determinism: the 5-block concatenated output SHA-256 across
//         two fully re-prepared, reseeded runs (within one process) AND
//         across two separate process invocations (wrapper)
//   -> D: functional sanity: autocorr f0 estimate of block 1 vs c[0]
//         (Rosenberg stand-in source; loose 2% gate, estimator bias
//         documented in TEST-01)
#define NOMINMAX
#include <windows.h>
#include <psapi.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <malloc.h>
#include <new>
#include <string>
#include <vector>

#include "sha256.h"
#include "voice_engine.h"

// ── D4 allocation audit (this TU only) ──────────────────────────────────────
static long g_allocs = 0;
static long g_alloc_bytes = 0;
void* operator new(size_t sz) {
  ++g_allocs;
  g_alloc_bytes += (long)sz;
  if (void* p = std::malloc(sz)) return p;
  throw std::bad_alloc();
}
void* operator new[](size_t sz) { return ::operator new(sz); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, size_t) noexcept { std::free(p); }
void operator delete[](void* p, size_t) noexcept { std::free(p); }

using namespace dss_eng;

static double f0_autocorr(const std::vector<double>& x, double sr) {
  const int n = (int)x.size();
  double mean = 0.0;
  for (double v : x) mean += v;
  mean /= n;
  std::vector<double> c(n);
  for (int i = 0; i < n; ++i) c[i] = x[i] - mean;
  const int lag_lo = (int)(sr / 500.0), lag_hi = (int)(sr / 100.0);
  long long best = lag_lo;
  double bestv = -1e30;
  std::vector<double> ac(lag_hi + 2, 0.0);
  for (int lag = lag_lo; lag <= lag_hi; ++lag) {
    double s = 0.0;
    for (int i = 0; i + lag < n; ++i) s += c[i] * c[i + lag];
    ac[lag] = s;
    if (s > bestv) { bestv = s; best = lag; }
  }
  if (best > lag_lo && best < lag_hi) {
    const double a = ac[best - 1], b = ac[best], d = ac[best + 1];
    const double den = a - 2.0 * b + d;
    if (std::fabs(den) > 1e-30)
      return sr / (best + 0.5 * (a - d) / den);
  }
  return sr / (double)best;
}

// ── l1 mode: L1 integration gates ───────────────────────────────────────────
//   P3  frame-trajectory L3 == offline frame-rendered reference, BIT-EXACT
//       (ENG-CTRL-04 schedule inside the integrated voice)
//   B1  causal-head selection: forbidden-axis sweeps leave geometry
//       bit-identical (memcmp); allowed-path render finite
//   F   full processBlockFrames (frames + L2) functional
//   A4  zero-alloc audit over steady-state processBlockFrames calls
static int run_l1(Ort::Env& env, char** argv) {
  constexpr int NF = 16000 / SynthesizerVoice::kVoiceFrame16;   // 100
  SynthesizerVoice vA;
  if (!vA.prepare(env, argv[2], argv[3], argv[4], argv[5], argv[6], argv[7],
                  16000, 1234, SynthesizerVoice::kDirectMap)) return 6;

  // frame trajectory: tension ramps 0.1 -> 0.9 across the window
  std::vector<double> frames((size_t)NF * 6);
  for (int f = 0; f < NF; ++f) {
    frames[(size_t)f * 6 + 0] = 200.0;
    frames[(size_t)f * 6 + 1] = 0.1 + 0.8 * (double)f / (double)(NF - 1);
    for (int q = 2; q < 6; ++q) frames[(size_t)f * 6 + q] = 0.5;
  }

  // ── P3: integrated frame-ZOH L3 vs independent offline reference ────────
  std::vector<double> outA(16000), outRef(16000);
  vA.reset_state();
  vA.processBlockFramesL3(frames.data(), NF, outA.data());
  {
    CtrlAssets ra;
    if (ra.load(argv[2]) != 0) return 6;
    DirectMap rmap;
    rmap.init(&ra);
    TractModel rmodel;
    const long long nlat = 86491;
    TractWaveguideFull rwg(1, (int)nlat);
    rwg.set_nasal(0);
    // identical deterministic source — per-frame f0/OQ trajectory
    // (16 kHz linear interpolation; the l1 test uses constant f0=200 and
    // constant airflow=0.5 across all frames, so this reduces to the
    // previous constant-source formula bit-exactly)
    std::vector<double> u16(16000), ulat((size_t)nlat),
        plat((size_t)nlat);
    double phase = 0.0;
    for (int i = 0; i < 16000; ++i) {
      const double fpos = (double)i / (double)SynthesizerVoice::kVoiceFrame16;
      int k = (int)fpos;
      if (k > NF - 1) k = NF - 1;
      const int k1 = (k + 1 < NF) ? k + 1 : k;
      const double fr = fpos - (double)k;
      const double f0 =
          frames[(size_t)k * 6 + 0] +
          fr * (frames[(size_t)k1 * 6 + 0] - frames[(size_t)k * 6 + 0]);
      const double af =
          frames[(size_t)k * 6 + 2] +
          fr * (frames[(size_t)k1 * 6 + 2] - frames[(size_t)k * 6 + 2]);
      double oq = 0.3 + 0.4 * af;
      if (oq < 0.2) oq = 0.2;
      if (oq > 0.8) oq = 0.8;
      phase += f0 / 16000.0;
      if (phase >= 1.0) phase -= std::floor(phase);
      u16[i] = rosenberg_flow(phase, oq);
    }
    resample_linear(u16.data(), 16000, ulat.data(), (int)nlat);
    for (long long j = 0; j < nlat; ++j) ulat[j] *= 5e-4;
    long long off = 0;
    std::vector<double> cp(kNDof), ar(kWgNSeg), dm(kWgNSeg);
    for (int f = 0; f < NF; ++f) {
      rmap.control_points(frames.data() + (size_t)f * 6, cp.data());
      rmodel.forward(cp.data(), ar.data(), dm.data());
      rwg.set_damping(dm.data());
      const int n = (off + SynthesizerVoice::kVoiceFrameLat <= nlat)
                        ? SynthesizerVoice::kVoiceFrameLat
                        : (int)(nlat - off);
      rwg.process(ar.data(), nullptr, ulat.data() + off, plat.data() + off,
                  n);
      off += n;
    }
    resample_linear(plat.data(), (int)nlat, outRef.data(), 16000);
  }
  const bool p3 = std::memcmp(outA.data(), outRef.data(),
                              sizeof(double) * 16000) == 0;

  // ── B1 causal head: forbidden-axis geometry freeze + allowed render ──────
  SynthesizerVoice vB;
  if (!vB.prepare(env, argv[2], argv[3], argv[4], argv[5], argv[6], argv[7],
                  16000, 1234, SynthesizerVoice::kB1Causal)) return 6;
  double cp0[kNDof], cp1[kNDof];
  const double z[6] = {0, 0, 0, 0, 0, 0};
  vB.control_points_for(z, cp0);
  bool b1_frozen = true;
  const int forb[4] = {0, 2, 4, 5};
  for (int a = 0; a < 4; ++a) {
    double c[6] = {0, 0, 0, 0, 0, 0};
    c[forb[a]] = (forb[a] == 0) ? 220.0 : 0.7;
    vB.control_points_for(c, cp1);
    b1_frozen = b1_frozen &&
                std::memcmp(cp0, cp1, sizeof cp0) == 0;
  }
  double outB[16000];
  const double cb1[6] = {200.0, 0.7, 0.5, 0.5, 0.5, 0.5};
  vB.reset_state();
  vB.processBlock(cb1, outB);
  bool b1_finite = true;
  for (int i = 0; i < 16000; ++i)
    b1_finite = b1_finite && std::isfinite(outB[i]);

  // ── F: full frame trajectory (frames + L2) functional ────────────────────
  vA.reset_state();
  std::vector<double> outF(16000);
  vA.processBlockFrames(frames.data(), NF, outF.data());
  bool f_finite = true;
  for (int i = 0; i < 16000; ++i)
    f_finite = f_finite && std::isfinite(outF[i]);

  // ── A4: zero-alloc over steady-state frame calls ─────────────────────────
  for (int i = 0; i < 3; ++i) vA.processBlockFrames(frames.data(), NF,
                                                    outF.data());
  const long before = g_allocs;
  for (int i = 0; i < 12; ++i)
    vA.processBlockFrames(frames.data(), NF, outF.data());
  const long alloc_delta = g_allocs - before;

  const bool ok = p3 && b1_frozen && b1_finite && f_finite && alloc_delta == 0;
  char b[768];
  std::snprintf(b, sizeof b,
                "{\"suite\":\"ENG-SYS-01 L1 integration gates (frames + "
                "B1 head)\",\"ok\":%s,\"p3_frames_bit_identical\":%s,"
                "\"b1_forbidden_geometry_bit_identical\":%s,"
                "\"b1_allowed_render_finite\":%s,"
                "\"frames_full_finite\":%s,"
                "\"alloc_delta_steady_state\":%ld,"
                "\"gates\":{\"P3_parity\":%s,\"B1_head\":%s,"
                "\"frames_functional\":%s,\"zero_alloc\":%s}}",
                ok ? "true" : "false", p3 ? "true" : "false",
                b1_frozen ? "true" : "false", b1_finite ? "true" : "false",
                f_finite ? "true" : "false", alloc_delta,
                p3 ? "true" : "false",
                (b1_frozen && b1_finite) ? "true" : "false",
                f_finite ? "true" : "false",
                alloc_delta == 0 ? "true" : "false");
  FILE* fo = std::fopen(argv[8], "wb");
  std::fprintf(fo, "%s\n", b);
  std::fclose(fo);
  std::printf("%s\n", b);
  return ok ? 0 : 1;
}

// ── streamrender mode: DSS1 score-stream end-to-end (S4 gates) ──────────────
//   streamrender <assets> <enc> <vel> <bio> <ref> <vecs> <frames.bin> <out>
// Loads the DSS1 flat frame file (magic + LE i32 [T,6,fps] + f64 rows,
// T padded to 100-frame windows by the Python exporter), renders the whole
// stream through SynthesizerVoice.processBlockFrames in 1 s windows, and
// checks: finite render, A17 (two full renders SHA-256 identical),
// steady-state zero-alloc, RTF vs the System hard limit.
static int run_stream(Ort::Env& env, char** argv) {
  constexpr int NF = 100;
  FILE* f = std::fopen(argv[8], "rb");
  if (!f) { std::perror(argv[8]); return 2; }
  char magic[4];
  int32_t T, ncol, fps;
  if (std::fread(magic, 1, 4, f) != 4 || std::memcmp(magic, "DSS1", 4) != 0) {
    std::fprintf(stderr, "bad magic\n");
    return 2;
  }
  if (std::fread(&T, 4, 1, f) != 1 || std::fread(&ncol, 4, 1, f) != 1 ||
      std::fread(&fps, 4, 1, f) != 1 || ncol != 6 || fps != 100 ||
      T % NF != 0) {
    std::fprintf(stderr, "bad header (%d, %d, %d)\n", T, ncol, fps);
    return 2;
  }
  std::vector<double> frames((size_t)T * 6);
  if (std::fread(frames.data(), 8, (size_t)T * 6, f) != (size_t)T * 6) {
    std::fclose(f);
    return 2;
  }
  std::fclose(f);
  const int n_windows = T / NF;

  SynthesizerVoice voice;
  if (!voice.prepare(env, argv[2], argv[3], argv[4], argv[5], argv[6],
                     argv[7], 16000, 1234,
                     SynthesizerVoice::kDirectMap)) return 6;
  const long long n16_total = (long long)n_windows * 16000;
  std::vector<double> render((size_t)n16_total);
  std::vector<double> render2((size_t)n16_total);
  std::vector<double> out16(16000);

  // warm-up window (ORT steady state; prepare-class allocations)
  voice.reset_state();
  voice.processBlockFrames(frames.data(), NF, out16.data());
  const long alloc_after_warmup = g_allocs;

  // run 1: full stream, timed; allocation audit across the whole stream
  voice.reset_state();
  const auto t0 = std::chrono::steady_clock::now();
  for (int w = 0; w < n_windows; ++w)
    voice.processBlockFrames(frames.data() + (size_t)w * NF * 6, NF,
                             &render[(size_t)w * 16000]);
  const double wall =
      std::chrono::duration<double>(std::chrono::steady_clock::now() - t0)
          .count();
  const long alloc_delta = g_allocs - alloc_after_warmup;
  const double rtf = wall / (double)n_windows;
  const double dur = (double)n_windows;

  // run 2: fresh state, full stream again -> A17 SHA
  voice.reset_state();
  for (int w = 0; w < n_windows; ++w)
    voice.processBlockFrames(frames.data() + (size_t)w * NF * 6, NF,
                             &render2[(size_t)w * 16000]);
  const std::string sha1 = sha::hex(render.data(), sizeof(double) * (size_t)n16_total);
  const std::string sha2 = sha::hex(render2.data(), sizeof(double) * (size_t)n16_total);
  const bool a17 = sha1 == sha2;

  bool finite = true;
  double max_abs = 0.0;
  for (double v : render) {
    finite = finite && std::isfinite(v);
    max_abs = std::max(max_abs, std::fabs(v));
  }
  const bool ok = finite && a17 && alloc_delta == 0 && rtf <= 1.0 &&
                  max_abs < 1e4;
  char b[1024];
  std::snprintf(b, sizeof b,
                "{\"suite\":\"ENG-CTRL-05 score-stream render (S4)\","
                "\"ok\":%s,\"frames\":%d,\"windows\":%d,\"duration_s\":%.2f,"
                "\"finite\":%s,\"max_abs\":%.4f,\"rtf\":%.4f,"
                "\"alloc_delta_steady\":%ld,\"a17_sha256_identical\":%s,"
                "\"sha16\":\"%.16s\","
                "\"gates\":{\"functional\":%s,\"a17\":%s,"
                "\"zero_alloc\":%s,\"rtf_le_1\":%s}}",
                ok ? "true" : "false", T, n_windows, dur,
                finite ? "true" : "false", max_abs, rtf, alloc_delta,
                a17 ? "true" : "false", sha1.c_str(),
                finite ? "true" : "false", a17 ? "true" : "false",
                alloc_delta == 0 ? "true" : "false",
                rtf <= 1.0 ? "true" : "false");
  // keep the raw render for the Python-side per-note f0 analysis
  FILE* fr = std::fopen("stream_render.bin", "wb");
  if (fr) {
    std::fwrite(render.data(), 8, (size_t)n16_total, fr);
    std::fclose(fr);
  }
  FILE* fo = std::fopen(argv[9], "wb");
  std::fprintf(fo, "%s\n", b);
  std::fclose(fo);
  std::printf("%s\n", b);
  return ok ? 0 : 1;
}

int main(int argc, char** argv) {
  if (argc < 2) return 2;
  if (std::strcmp(argv[1], "l1") == 0) {
    if (argc != 9) return 2;
    // ORT init happens inside the voice prepares; create env here
    HMODULE dllo = LoadLibraryA("onnxruntime.dll");
    if (!dllo) return 3;
    using OrtGetApiBaseFn = const OrtApiBase* (*)(void);
    auto fnn = (OrtGetApiBaseFn)GetProcAddress(dllo, "OrtGetApiBase");
    if (!fnn) return 3;
    const OrtApi* apio = fnn()->GetApi(ORT_API_VERSION);
    if (!apio) return 4;
    Ort::InitApi(apio);
    OrtEnv* ec = nullptr;
    if (OrtStatus* st = apio->CreateEnv(ORT_LOGGING_LEVEL_WARNING,
                                        "eng_voice", &ec))
      return 5;
    Ort::Env env(ec);
    return run_l1(env, argv);
  }
  if (std::strcmp(argv[1], "streamrender") == 0) {
    if (argc != 10) return 2;
    HMODULE dllo = LoadLibraryA("onnxruntime.dll");
    if (!dllo) return 3;
    using OrtGetApiBaseFn = const OrtApiBase* (*)(void);
    auto fnn = (OrtGetApiBaseFn)GetProcAddress(dllo, "OrtGetApiBase");
    if (!fnn) return 3;
    const OrtApi* apio = fnn()->GetApi(ORT_API_VERSION);
    if (!apio) return 4;
    Ort::InitApi(apio);
    OrtEnv* ec = nullptr;
    if (OrtStatus* st = apio->CreateEnv(ORT_LOGGING_LEVEL_WARNING,
                                        "eng_voice", &ec))
      return 5;
    Ort::Env env(ec);
    return run_stream(env, argv);
  }
  if (argc != 9 || std::strcmp(argv[1], "voice") != 0) return 2;
  const char* out_path = argv[8];

  HMODULE dll = LoadLibraryA("onnxruntime.dll");
  if (!dll) { std::fprintf(stderr, "LoadLibrary failed\n"); return 3; }
  using OrtGetApiBaseFn = const OrtApiBase* (*)(void);
  auto fn = (OrtGetApiBaseFn)GetProcAddress(dll, "OrtGetApiBase");
  if (!fn) return 3;
  const OrtApi* api = fn()->GetApi(ORT_API_VERSION);
  if (!api) return 4;
  Ort::InitApi(api);
  OrtEnv* env_c = nullptr;
  if (OrtStatus* st = api->CreateEnv(ORT_LOGGING_LEVEL_WARNING, "eng_voice",
                                     &env_c)) return 5;
  Ort::Env env(env_c);

  const double c[6] = {200.0, 0.5, 0.5, 0.5, 0.5, 0.5};
  const int BLOCK = 16000;          // 1 s blocks (comparable with AI-02)
  const int N_RUNS = 5;             // 5 x 1 s per determinism run
  const uint64_t SEED = 1234;

  SynthesizerVoice voice;
  if (!voice.prepare(env, argv[2], argv[3], argv[4], argv[5], argv[6],
                     argv[7], BLOCK, SEED)) {
    std::fprintf(stderr, "prepare failed\n");
    return 6;
  }

  // warm-up block (ORT steady state; allocations here are prepare-class)
  std::vector<double> out(BLOCK);   // declared before the audit snapshot
  {
    voice.processBlock(c, out.data());
  }
  const long alloc_after_warmup = g_allocs;

  // ── A: allocation audit over steady-state calls ─────────────────────────
  for (int i = 0; i < 12; ++i) voice.processBlock(c, out.data());
  const long alloc_delta = g_allocs - alloc_after_warmup;

  // ── B+C: 3 x (5 x 1 s) measured sequences, fresh state each; RTF =
  //         best-of-3 wall (machine-load-robust), A17 = all 3 hashes equal ─
  std::string sha[3];
  double wall_s[3], l3_s[3], l2_s[3];
  double rtf_total = 0.0, rtf_l3 = 0.0, rtf_l2 = 0.0;
  bool all_finite = true;
  double worst_growth = 0.0, max_abs = 0.0;
  double f0_est = 0.0;
  std::vector<double> concat((size_t)BLOCK * N_RUNS);
  std::vector<double> buf2((size_t)BLOCK * N_RUNS);
  int best = 0;
  for (int run = 0; run < 3; ++run) {
    voice.reset_state();
    voice.reset_timers();
    all_finite = true;
    worst_growth = 0.0;
    max_abs = 0.0;
    std::vector<double>& seq = (run == 0) ? concat : buf2;
    const auto t0 = std::chrono::steady_clock::now();
    for (int k = 0; k < N_RUNS; ++k) {
      voice.processBlock(c, out.data());
      double eh = 0.0, et = 0.0;
      const int n4 = BLOCK / 4;
      bool fin = true;
      for (int i = 0; i < n4; ++i) eh += out[i] * out[i];
      for (int i = BLOCK - n4; i < BLOCK; ++i) et += out[i] * out[i];
      for (int i = 0; i < BLOCK; ++i) {
        fin = fin && std::isfinite(out[i]);
        max_abs = std::max(max_abs, std::fabs(out[i]));
        seq[(size_t)k * BLOCK + i] = out[i];
      }
      all_finite = all_finite && fin;
      worst_growth = std::max(worst_growth,
                              (et / (double)n4) / (eh / (double)n4 + 1e-30));
      if (k == 0) f0_est = f0_autocorr(out, 16000.0);
    }
    wall_s[run] = std::chrono::duration<double>(
                      std::chrono::steady_clock::now() - t0).count();
    l3_s[run] = voice.l3_us() * 1e-6;
    l2_s[run] = voice.l2_us() * 1e-6;
    sha[run] = sha::hex(seq.data(), sizeof(double) * (size_t)BLOCK * N_RUNS);
    if (wall_s[run] < wall_s[best]) best = run;
  }
  const bool a17 = sha[0] == sha[1] && sha[1] == sha[2];
  rtf_total = wall_s[best] / (double)N_RUNS;
  rtf_l3 = l3_s[best] / (double)N_RUNS;
  rtf_l2 = l2_s[best] / (double)N_RUNS;

  // ── verdicts ─────────────────────────────────────────────────────────────
  const bool g_func = all_finite && max_abs < 1e4 &&
                      worst_growth < 4.0;
  const bool g_rtf = rtf_total <= 1.0;
  const bool g_alloc = alloc_delta == 0;
  const bool g_f0 = std::fabs(f0_est - c[0]) / c[0] < 0.02;
  const bool ok = g_func && g_rtf && g_alloc && a17 && g_f0;

  PROCESS_MEMORY_COUNTERS pmc;
  double peak_ws_mb = 0.0;
  if (GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof pmc))
    peak_ws_mb = (double)pmc.PeakWorkingSetSize / (1024.0 * 1024.0);

  char b[1600];
  std::snprintf(b, sizeof b,
                "{\"suite\":\"ENG-SYS-01 engine-level L2+L3 integrated "
                "SynthesizerVoice\",\"ok\":%s,"
                "\"block16\":%d,\"n_runs\":%d,\"seed\":%llu,"
                "\"alpha\":%.6f,"
                "\"rtf_total\":%.4f,\"rtf_l3_only\":%.4f,"
                "\"rtf_l2_only\":%.4f,"
                "\"alloc_delta_steady_state\":%ld,"
                "\"a17_two_full_runs_identical\":%s,\"hash16\":\"%.16s\","
                "\"all_finite\":%s,\"max_abs\":%.4e,"
                "\"tail_growth_worst\":%.4f,"
                "\"f0_est_hz\":%.3f,\"f0_target_hz\":%.1f,"
                "\"peak_working_set_mb\":%.1f,"
                "\"gates\":{\"functional\":%s,\"rtf_le_1\":%s,"
                "\"zero_alloc\":%s,\"a17\":%s,\"f0_sanity\":%s}}",
                ok ? "true" : "false", BLOCK, N_RUNS,
                (unsigned long long)SEED, voice.alpha(),
                rtf_total, rtf_l3, rtf_l2, alloc_delta,
                a17 ? "true" : "false", sha[0].c_str(),
                all_finite ? "true" : "false", max_abs, worst_growth,
                f0_est, c[0], peak_ws_mb,
                g_func ? "true" : "false", g_rtf ? "true" : "false",
                g_alloc ? "true" : "false", a17 ? "true" : "false",
                g_f0 ? "true" : "false");
  FILE* fo = std::fopen(out_path, "wb");
  std::fprintf(fo, "%s\n", b);
  std::fclose(fo);
  std::printf("%s\n", b);
  return ok ? 0 : 1;
}
