// B-b-03 gate: phoneme track into the 100-fps DSS1 stream + C++ consumer.
//
//   phnstream <frames.bin> <phn.bin> <assets> <out.json>
//
// Trained-free engineering causality chain (no torch/ORT/CGA anywhere in this
// binary): the Score IR -> 6D stream (.frames.bin, DSS1) is consumed frame by
// frame by the exact FrameStreamVoice consumer (frame_stream.h) that the
// production engine drives, and the phoneme track (.phn.bin, PHN1) is decoded
// on the same frame grid. Gates:
//   G1  PHN1 binary contract: magic, [T, fps], T codes, token table, all
//       codes in [0, n_tokens), decode reproducible (two parses -> same SHA).
//   G2  frame-aligned phoneme runs: per 100-frame window the runs tile the
//       window contiguously ([0,100)) and carry code+token.
//   G3  P2-style parity: FrameStreamVoice streaming render == offline
//       frame-ZOH reference, BIT-IDENTICAL over the whole DSS1 stream.
//   G4  backward compatibility: rendering WITH the phn track consumed is
//       bit-identical to rendering without it (6D channels untouched).
//   G5  A17 determinism: two full with-phn runs bit-identical (SHA-256).
//   G6  D4 zero heap allocation across steady-state frame loops.
// The glottal source is generated deterministically from the stream's own
// f0/airflow trajectory (identical to SynthesizerVoice.processBlockFramesL3),
// so the score pitch reaches the audio path through the causality chain.
#ifndef _USE_MATH_DEFINES
#define _USE_MATH_DEFINES
#endif
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <string>
#include <vector>

#include "ctrl_engine.h"
#include "frame_stream.h"
#include "sha256.h"

using namespace dss_eng;

// ── D4 allocation audit (this TU only) ──────────────────────────────────────
static long g_allocs = 0;
static long g_alloc_bytes = 0;
static size_t g_alloc_sizes[65536];                // fixed ring, no recursion
void* operator new(size_t sz) {
  ++g_allocs;
  g_alloc_bytes += (long)sz;
  if (g_allocs <= 65536) g_alloc_sizes[g_allocs - 1] = sz;
  if (void* p = std::malloc(sz)) return p;
  throw std::bad_alloc();
}
void* operator new[](size_t sz) { return ::operator new(sz); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, size_t) noexcept { std::free(p); }
void operator delete[](void* p, size_t) noexcept { std::free(p); }

// ── deterministic glottal pulse (mirror voice_engine.h) ─────────────────────
inline double rosenberg_flow(double phi, double oq) {
  if (phi < oq) return 0.5 * (1.0 - std::cos(M_PI * phi / oq));
  return std::cos(M_PI * (phi - oq) / (2.0 * (1.0 - oq)));
}

namespace {
constexpr int kFps = 100;
constexpr int kWinFrames = 100;
constexpr int kWin16 = 16000;              // 1 s window, 16 kHz
constexpr long long kLatPerWin = 86491;    // round(44*344/0.175/100)*100
constexpr int kFrame16 = 160;
constexpr int kFrameLat = 865;

struct PhnData {
  int T = 0;
  int fps = 0;
  std::vector<int32_t> ids;
  std::vector<std::string> tokens;
};

bool load_frames(const char* path, int* Tp, std::vector<double>* frames) {
  FILE* f = std::fopen(path, "rb");
  if (!f) return false;
  char magic[4];
  int32_t T, ncol, fps;
  if (std::fread(magic, 1, 4, f) != 4 || std::memcmp(magic, "DSS1", 4) != 0) {
    std::fclose(f);
    return false;
  }
  if (std::fread(&T, 4, 1, f) != 1 || std::fread(&ncol, 4, 1, f) != 1 ||
      std::fread(&fps, 4, 1, f) != 1 || ncol != 6 || fps != kFps ||
      T % kWinFrames != 0 || T < kWinFrames) {
    std::fclose(f);
    return false;
  }
  frames->resize((size_t)T * 6);
  bool ok = std::fread(frames->data(), 8, (size_t)T * 6, f) == (size_t)T * 6;
  std::fclose(f);
  *Tp = ok ? (int)T : 0;
  return ok;
}

bool parse_phn(const char* path, PhnData* d) {
  FILE* f = std::fopen(path, "rb");
  if (!f) return false;
  char magic[4];
  int32_t T, fps;
  if (std::fread(magic, 1, 4, f) != 4 || std::memcmp(magic, "PHN1", 4) != 0) {
    std::fclose(f);
    return false;
  }
  if (std::fread(&T, 4, 1, f) != 1 || std::fread(&fps, 4, 1, f) != 1 ||
      T < kWinFrames || fps != kFps) {
    std::fclose(f);
    return false;
  }
  std::vector<int32_t> ids((size_t)T);
  if (std::fread(ids.data(), 4, (size_t)T, f) != (size_t)T) {
    std::fclose(f);
    return false;
  }
  int32_t nt;
  if (std::fread(&nt, 4, 1, f) != 1 || nt < 1 || nt > 4096) {
    std::fclose(f);
    return false;
  }
  std::vector<std::string> tokens((size_t)nt);
  char buf[256];
  bool ok = true;
  for (int i = 0; i < nt && ok; ++i) {
    int32_t len;
    if (std::fread(&len, 4, 1, f) != 1 || len < 1 || len > 64) { ok = false; break; }
    if (std::fread(buf, 1, (size_t)len, f) != (size_t)len) { ok = false; break; }
    tokens[(size_t)i].assign(buf, (size_t)len);
  }
  std::fclose(f);
  if (!ok) return false;
  d->T = (int)T;
  d->fps = (int)fps;
  d->ids.swap(ids);
  d->tokens.swap(tokens);
  return true;
}

// cumulative SHA over ids + concatenated token bytes
std::string phn_sha(const PhnData& d) {
  std::vector<uint8_t> blob;
  blob.reserve((size_t)d.ids.size() * 4 + d.tokens.size() * 80);
  for (int32_t v : d.ids) {
    blob.push_back((uint8_t)v);
    blob.push_back((uint8_t)(v >> 8));
    blob.push_back((uint8_t)(v >> 16));
    blob.push_back((uint8_t)(v >> 24));
  }
  for (const auto& t : d.tokens) {
    blob.push_back((uint8_t)t.size());
    blob.insert(blob.end(), t.begin(), t.end());
  }
  return sha::hex(blob.data(), blob.size());
}

// deterministic 16 kHz source from the stream's f0/airflow trajectory, then
// resample to the lattice rate and apply the source gain (mirror
// SynthesizerVoice.processBlockFramesL3 exactly, continuous phase).
void build_source(const std::vector<double>& frames, int T,
                  std::vector<double>* u16, std::vector<double>* ulat) {
  const long long n16 = (long long)T * kFrame16;
  const long long nlat = (long long)(T / kWinFrames) * kLatPerWin;
  u16->resize((size_t)n16);
  ulat->resize((size_t)nlat);
  double phase = 0.0;
  for (long long i = 0; i < n16; ++i) {
    const double fpos = (double)i / (double)kFrame16;
    int k = (int)fpos;
    if (k > T - 1) k = T - 1;
    const int k1 = (k + 1 < T) ? k + 1 : k;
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
    (*u16)[(size_t)i] = rosenberg_flow(phase, oq);
  }
  resample_linear(u16->data(), (int)n16, ulat->data(), (int)nlat);
  for (long long j = 0; j < nlat; ++j) (*ulat)[(size_t)j] *= 5e-4;
}

// offline frame-ZOH reference over the whole stream (persistent lattice),
// segmented flat at kFrameLat with only the FINAL frame trimmed — identical
// to SynthesizerVoice.processBlockFramesL3 and to FrameStreamVoice
// (n = min(865, nlat_left) per block).
void render_offline(const DirectMap* dmap, const TractModel* model,
                    const std::vector<double>& frames, int T,
                    const std::vector<double>& ulat,
                    std::vector<double>* ref16) {
  const long long n16 = (long long)T * kFrame16;
  const long long nlat = (long long)(T / kWinFrames) * kLatPerWin;
  ref16->resize((size_t)n16);
  std::vector<double> plat((size_t)nlat);
  TractWaveguideFull rwg(1, kFrameLatSamples);
  long long off = 0;
  double cp[kNDof], areas[kWgNSeg], damping[kWgNSeg];
  for (int f = 0; f < T; ++f) {
    dmap->control_points(&frames[(size_t)f * 6], cp);
    model->forward(cp, areas, damping);
    rwg.set_damping(damping);
    int n = (off + kFrameLat <= nlat) ? kFrameLat : (int)(nlat - off);
    rwg.process(areas, nullptr, &ulat[(size_t)off], &plat[(size_t)off], n);
    off += n;
  }
  resample_linear(plat.data(), (int)nlat, ref16->data(), (int)n16);
}

// streaming consumer pass (FrameStreamVoice). If phn != nullptr the phoneme
// codes are iterated on the same frame grid while streaming (backward-compat
// check + timeline collection) — the 6D render must not depend on them.
void render_stream(FrameStreamVoice* voice, const std::vector<double>& frames,
                   int T, const std::vector<double>& ulat,
                   std::vector<double>* out16, const PhnData* phn,
                   std::string* timeline) {
  const long long n16 = (long long)T * kFrame16;
  const long long nlat = (long long)(T / kWinFrames) * kLatPerWin;
  out16->resize((size_t)n16, 0.0);
  long long got = 0, off = 0;
  for (int f = 0; f < T; ++f) {
    ControlFrame cf;
    std::memcpy(cf.c, &frames[(size_t)f * 6], 6 * sizeof(double));
    cf.t_sample = (long long)f * kFrame16;
    cf.mode = FrameMode::kHold;
    voice->queue().push(cf);
    got += voice->process_block(&ulat[(size_t)off], out16->data() + got,
                                kFrame16);
    off += (off + kFrameLat <= nlat) ? kFrameLat : (nlat - off);

    if (phn && timeline && f % kWinFrames == kWinFrames - 1) {
      // collapse the window's codes into contiguous runs (frame-aligned) into
      // a stack buffer, then one heap-free append into the pre-reserved string
      const int w = f / kWinFrames;
      char buf[4096];
      int n = std::snprintf(buf, sizeof buf, "W%d", w);
      int run_start = 0, run_code = phn->ids[(size_t)w * kWinFrames];
      for (int k = 1; k <= kWinFrames; ++k) {
        const int code = (k < kWinFrames)
                             ? phn->ids[(size_t)w * kWinFrames + k]
                             : -1;
        if (code != run_code) {
          n += std::snprintf(buf + n, sizeof buf - (size_t)n, " [%d,%s,%d,%d]",
                             run_code, phn->tokens[(size_t)run_code].c_str(),
                             run_start, k);
          run_start = k;
          run_code = code;
        }
      }
      n += std::snprintf(buf + n, sizeof buf - (size_t)n, "\n");
      timeline->append(buf, (size_t)n);
    }
  }
  // drain the resampler tail (eos clamping)
  while (got < n16) {
    const int emit = voice->process_block(&ulat[(size_t)(nlat - 1)],
                                          out16->data() + got, kFrame16);
    if (emit == 0) break;
    got += emit;
  }
}

}  // namespace

// ── tiny JSON emitter ───────────────────────────────────────────────────────
struct Json {
  std::string s;
  bool first = true;
  void open() { s += "{"; }
  void key(const char* k) {
    if (!first) s += ",";
    first = false;
    s += "\"";
    s += k;
    s += "\":";
  }
  void num(const char* k, double v) {
    key(k);
    char b[64];
    std::snprintf(b, sizeof b, "%.17g", v);
    s += b;
  }
  void boolean(const char* k, bool v) { key(k); s += v ? "true" : "false"; }
  void str(const char* k, const std::string& v) {
    key(k);
    s += "\"";
    s += v;
    s += "\"";
  }
  void begin_obj(const char* k) { key(k); s += "{"; first = true; }
  void end_obj() { s += "}"; }
  void begin_arr(const char* k) { key(k); s += "["; first = true; }
  void raw_i(int32_t v) {
    if (!first) s += ",";
    first = false;
    char b[32];
    std::snprintf(b, sizeof b, "%d", v);
    s += b;
  }
  void end_arr() { s += "]"; }
  void close() { s += "}"; }
};

int run_phnstream(char** argv) {
  int T = 0;
  std::vector<double> frames;
  if (!load_frames(argv[1], &T, &frames)) {
    std::fprintf(stderr, "bad DSS1 file\n");
    return 2;
  }
  PhnData phn;
  if (!parse_phn(argv[2], &phn)) {
    std::fprintf(stderr, "bad PHN1 file\n");
    return 2;
  }
  CtrlAssets assets;
  TractModel model;
  DirectMap dmap;
  if (assets.load(argv[3]) != 0) {
    std::fprintf(stderr, "asset load failed\n");
    return 2;
  }
  dmap.init(&assets);

  // ── G1: binary contract + parse determinism (two parses) ────────────────
  PhnData phn2;
  const bool parse2_ok = parse_phn(argv[2], &phn2);
  const std::string sha_p1 = phn_sha(phn);
  const std::string sha_p2 = phn_sha(phn2);
  const bool g1_contract = parse2_ok && phn.T == T && phn.T == phn2.T &&
                           phn.fps == kFps && sha_p1 == sha_p2;
  bool ids_in_range = true;
  for (int32_t v : phn.ids)
    if (v < 0 || v >= (int)phn.tokens.size()) ids_in_range = false;
  const long long n16 = (long long)T * kFrame16;
  const long long nlat = (long long)(T / kWinFrames) * kLatPerWin;

  // decode artifacts (the transport-level evidence the Python wrapper checks)
  {
    FILE* f = std::fopen("phn_decode.bin", "wb");
    if (f) {
      std::fwrite(phn.ids.data(), 4, (size_t)T, f);
      std::fclose(f);
    }
    f = std::fopen("phn_tokens.txt", "wb");
    if (f) {
      for (const auto& t : phn.tokens) {
        std::fprintf(f, "%s\n", t.c_str());
      }
      std::fclose(f);
    }
  }

  // ── G2: frame-aligned phoneme runs tile every 100-frame window ──────────
  bool runs_cover = true;
  {
    for (int w = 0; w < T / kWinFrames; ++w) {
      int c0 = phn.ids[(size_t)w * kWinFrames];
      if (c0 < 0) runs_cover = false;
      for (int k = 1; k < kWinFrames; ++k) {
        const int c = phn.ids[(size_t)w * kWinFrames + k];
        if (c < 0) runs_cover = false;
      }
    }
  }

  // sources + offline reference (before the allocation audit)
  std::vector<double> u16, ulat, ref16;
  build_source(frames, T, &u16, &ulat);
  render_offline(&dmap, &model, frames, T, ulat, &ref16);

  // four freshly-prepared consumers (all allocations pre-audit)
  FrameStreamVoice warm, v1, v2, v3;
  warm.prepare(&assets, &model, &dmap, kLatPerWin, kWin16);
  v1.prepare(&assets, &model, &dmap, nlat, n16);
  v2.prepare(&assets, &model, &dmap, nlat, n16);
  v3.prepare(&assets, &model, &dmap, nlat, n16);

  std::vector<double> out_warm((size_t)kWin16);
  {  // warm-up window (prepare-class allocations settle)
    for (int f = 0; f < kWinFrames; ++f) {
      ControlFrame cf;
      std::memcpy(cf.c, &frames[(size_t)f * 6], 6 * sizeof(double));
      cf.t_sample = (long long)f * kFrame16;
      cf.mode = FrameMode::kHold;
      warm.queue().push(cf);
      warm.process_block(&ulat[(size_t)f * kFrameLat],
                         out_warm.data() + (size_t)f * kFrame16, kFrame16);
    }
  }
  // ── G3/G4/G5 + G6: audited passes ────────────────────────────────────────
  // all buffers preallocated BEFORE the audit so steady-state is zero-heap
  std::vector<double> o1, o2, o3;
  o1.reserve((size_t)n16);
  o2.reserve((size_t)n16);
  o3.reserve((size_t)n16);
  std::string tl2;
  tl2.reserve((size_t)T / kWinFrames * 1024 + 64);   // whole timeline, one block
  const long alloc_after_warmup = g_allocs;
  render_stream(&v1, frames, T, ulat, &o1, nullptr, nullptr);    // no phn
  render_stream(&v2, frames, T, ulat, &o2, &phn, &tl2);          // phn run 1
  render_stream(&v3, frames, T, ulat, &o3, &phn, nullptr);       // phn run 2
  const long alloc_delta = g_allocs - alloc_after_warmup;

  FILE* ft = std::fopen("phn_timeline.txt", "wb");
  if (ft) { std::fprintf(ft, "%s", tl2.c_str()); std::fclose(ft); }
  FILE* fr1 = std::fopen("phn_render_reference.bin", "wb");
  if (fr1) { std::fwrite(ref16.data(), 8, (size_t)n16, fr1); std::fclose(fr1); }
  FILE* fr2 = std::fopen("phn_render_without.bin", "wb");
  if (fr2) { std::fwrite(o1.data(), 8, (size_t)n16, fr2); std::fclose(fr2); }
  FILE* fr3 = std::fopen("phn_render_with.bin", "wb");
  if (fr3) { std::fwrite(o2.data(), 8, (size_t)n16, fr3); std::fclose(fr3); }

  const bool g3_parity =
      std::memcmp(o1.data(), ref16.data(), sizeof(double) * (size_t)n16) == 0;
  const bool g4_backcompat =
      std::memcmp(o1.data(), o2.data(), sizeof(double) * (size_t)n16) == 0;
  const bool g5_determinism =
      std::memcmp(o2.data(), o3.data(), sizeof(double) * (size_t)n16) == 0;
  const bool g6_zero_alloc = alloc_delta == 0;

  const std::string sha1 = sha::hex(o1.data(), sizeof(double) * (size_t)n16);
  const std::string sha2 = sha::hex(o2.data(), sizeof(double) * (size_t)n16);
  bool finite = true;
  double max_abs = 0.0;
  for (double v : o1) {
    finite = finite && std::isfinite(v);
    max_abs = std::max(max_abs, std::fabs(v));
  }
  const bool g3z = finite && max_abs < 1e4;

  const bool ok = g1_contract && ids_in_range && runs_cover && g3_parity &&
                  g4_backcompat && g5_determinism && g6_zero_alloc && g3z;
  Json J;
  J.open();
  J.str("suite", "B-b-03 phoneme track DSS1/C++ causality chain");
  J.boolean("ok", ok);
  J.num("frames_T_padded", T);
  J.num("windows", T / 100);
  J.num("n16_total", (double)n16);
  J.num("nlat_total", (double)nlat);
  J.num("phn_tokens", (double)phn.tokens.size());
  J.str("phn_sha16", sha_p1.substr(0, 16));
  J.str("render_sha16_no_phn", sha1.substr(0, 16));
  J.str("render_sha16_with_phn", sha2.substr(0, 16));
  J.boolean("render_finite", finite);
  J.num("render_max_abs", max_abs);
  J.num("alloc_delta_steady_state", (double)alloc_delta);
  J.begin_obj("gates");
  J.boolean("G1_phn_contract_parse_deterministic", g1_contract);
  J.boolean("G1b_phn_codes_in_range", ids_in_range);
  J.boolean("G2_phn_runs_tile_windows", runs_cover);
  J.boolean("G3_stream_vs_offline_bit_identical", g3_parity);
  J.boolean("G3z_render_finite_bounded", g3z);
  J.boolean("G4_6d_backward_compat", g4_backcompat);
  J.boolean("G5_a17_determinism", g5_determinism);
  J.boolean("G6_zero_alloc", g6_zero_alloc);
  J.end_obj();
  J.str("gates_all_after", ok ? "PASS" : "FAIL");
  J.close();

  FILE* fo = std::fopen(argv[4], "wb");
  if (fo) { std::fprintf(fo, "%s\n", J.s.c_str()); std::fclose(fo); }
  std::printf("%s\n", J.s.c_str());
  return ok ? 0 : 1;
}

int main(int argc, char** argv) {
  if (argc == 6 && std::strcmp(argv[1], "phnstream") == 0)
    return run_phnstream(argv + 1);
  std::fprintf(stderr, "usage:\n  eng_b3_p.exe phnstream <frames.bin> "
                       "<phn.bin> <assets> <out.json>\n");
  return 2;
}