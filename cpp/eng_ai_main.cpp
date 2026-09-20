// ENG-AI-02 CLI: C++ flow inference pipeline — load the exported ONNX graphs,
// 8-step Euler solve, deterministic (A17 within-engine), cross-checked
// against the torch reference (rel tol 1e-3, D1 behavioral).
//
// Modes:
//   sample <enc> <vel> <in> <ref> <out> [threads]
//     threads: optional intra-op thread count (-1 = ORT default). The A17
//     5x same-input SHA-256 gate and the torch rel-err gate run on the
//     chosen configuration; RTF recorded.
//   bench <enc> <vel> <in> <ref> <out>
//     ENG-AI-01 CPU RTF optimization experiment: sweeps intra-op threads
//     {1, 2, 4, default}, best-of-3 wall time each (warm-up first), emits
//     the comparison JSON. Read-only w.r.t. evidence.
//
// The onnxruntime.dll is DYNAMICALLY loaded (LoadLibrary; no import lib —
// the nuget/CDN native package is unreachable from this environment). The
// x0 draw stays OUTSIDE the graph (ONNX has no seeded RNG); for this gate
// x0 is the exported torch seed-1234 draw.
#define ORT_API_MANUAL_INIT
#define NOMINMAX
#include <windows.h>

#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "ort_inc/onnxruntime_cxx_api.h"

// ── compact SHA-256 (for the A17 hash gate) ─────────────────────────────────
namespace sha {
struct Ctx { uint32_t h[8]; uint64_t len; uint8_t buf[64]; size_t blen; };
static const uint32_t K[64] = {
  0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,
  0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,
  0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,
  0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
  0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,
  0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,
  0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,
  0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
  0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,
  0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,
  0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
static inline uint32_t rotr(uint32_t x, int n) { return (x >> n) | (x << (32 - n)); }
static void block(Ctx* c, const uint8_t* p) {
  uint32_t w[64];
  for (int i = 0; i < 16; ++i)
    w[i] = (p[i*4]<<24)|(p[i*4+1]<<16)|(p[i*4+2]<<8)|p[i*4+3];
  for (int i = 16; i < 64; ++i) {
    const uint32_t s0 = rotr(w[i-15],7) ^ rotr(w[i-15],18) ^ (w[i-15]>>3);
    const uint32_t s1 = rotr(w[i-2],17) ^ rotr(w[i-2],19) ^ (w[i-2]>>10);
    w[i] = w[i-16] + s0 + w[i-7] + s1;
  }
  uint32_t a=c->h[0],b=c->h[1],cc=c->h[2],d=c->h[3];
  uint32_t e=c->h[4],f=c->h[5],g=c->h[6],hh=c->h[7];
  for (int i = 0; i < 64; ++i) {
    const uint32_t S1 = rotr(e,6)^rotr(e,11)^rotr(e,25);
    const uint32_t ch = (e&f)^((~e)&g);
    const uint32_t t1 = hh + S1 + ch + K[i] + w[i];
    const uint32_t S0 = rotr(a,2)^rotr(a,13)^rotr(a,22);
    const uint32_t mj = (a&b)^(a&cc)^(b&cc);
    const uint32_t t2 = S0 + mj;
    hh=g; g=f; f=e; e=d+t1; d=cc; cc=b; b=a; a=t1+t2;
  }
  c->h[0]+=a; c->h[1]+=b; c->h[2]+=cc; c->h[3]+=d;
  c->h[4]+=e; c->h[5]+=f; c->h[6]+=g; c->h[7]+=hh;
}
static void init(Ctx* c) {
  c->h[0]=0x6a09e667;c->h[1]=0xbb67ae85;c->h[2]=0x3c6ef372;c->h[3]=0xa54ff53a;
  c->h[4]=0x510e527f;c->h[5]=0x9b05688c;c->h[6]=0x1f83d9ab;c->h[7]=0x5be0cd19;
  c->len=0; c->blen=0;
}
static void upd(Ctx* c, const void* data, size_t n) {
  const uint8_t* p = (const uint8_t*)data;
  c->len += n;
  while (n) {
    const size_t take = std::min(n, (size_t)64 - c->blen);
    std::memcpy(c->buf + c->blen, p, take);
    c->blen += take; p += take; n -= take;
    if (c->blen == 64) { block(c, c->buf); c->blen = 0; }
  }
}
static std::string fin(Ctx* c) {
  const uint64_t bits = c->len * 8;
  uint8_t pad = 0x80;
  upd(c, &pad, 1);
  const uint8_t z = 0;
  while (c->blen != 56) upd(c, &z, 1);
  uint8_t lb[8];
  for (int i = 0; i < 8; ++i) lb[i] = (uint8_t)(bits >> (56 - 8 * i));
  upd(c, lb, 8);
  char out[65];
  for (int i = 0; i < 8; ++i) std::snprintf(out + i * 8, 9, "%08x", c->h[i]);
  return std::string(out, 64);
}
static std::string hex(const void* data, size_t n) {
  Ctx c; init(&c); upd(&c, data, n); return fin(&c);
}
}  // namespace sha

static double now_s() {
  return std::chrono::duration<double>(
      std::chrono::steady_clock::now().time_since_epoch()).count();
}

struct GateData {
  int N = 0;
  std::vector<double> yd, zb, ct, x0, dy_ref, yf_ref;
  double alpha = 0.0;
};

static bool load_gate(const char* in_path, const char* ref_path,
                      GateData* g) {
  FILE* f = std::fopen(in_path, "rb");
  if (!f) return false;
  int32_t n;
  if (std::fread(&n, 4, 1, f) != 1) return false;
  const int N = n, ZD = 32, CD = 6;
  g->N = N;
  g->yd.resize(N); g->zb.resize((size_t)N * ZD);
  g->ct.resize((size_t)N * CD); g->x0.resize(N);
  if (std::fread(g->yd.data(), 8, N, f) != (size_t)N) return false;
  if (std::fread(g->zb.data(), 8, (size_t)N * ZD, f) != (size_t)N * ZD)
    return false;
  if (std::fread(g->ct.data(), 8, (size_t)N * CD, f) != (size_t)N * CD)
    return false;
  if (std::fread(g->x0.data(), 8, N, f) != (size_t)N) return false;
  std::fclose(f);
  f = std::fopen(ref_path, "rb");
  if (!f) return false;
  g->dy_ref.resize(N); g->yf_ref.resize(N);
  if (std::fread(&g->alpha, 8, 1, f) != 1) return false;
  if (std::fread(g->dy_ref.data(), 8, N, f) != (size_t)N) return false;
  if (std::fread(g->yf_ref.data(), 8, N, f) != (size_t)N) return false;
  std::fclose(f);
  return true;
}

struct RunResult {
  double best_wall = 0.0;
  bool a17 = false;
  std::string sha;
  std::vector<float> dy;
};

// one configuration: fresh sessions with the given intra-op thread count;
// warm-up run, best-of-`timed` timed runs, optional A17 `a17_runs` re-runs
static bool run_config(Ort::Env& env, const GateData& g,
                       const std::wstring& enc_w, const std::wstring& vel_w,
                       int threads, int timed, int a17_runs, RunResult* rr) {
  Ort::SessionOptions opt;
  opt.SetGraphOptimizationLevel(GraphOptimizationLevel::ORT_ENABLE_ALL);
  if (threads > 0) {
    opt.SetIntraOpNumThreads(threads);
    opt.SetInterOpNumThreads(1);
  }
  Ort::Session enc(env, enc_w.c_str(), opt);
  Ort::Session vel(env, vel_w.c_str(), opt);
  Ort::MemoryInfo mi = Ort::MemoryInfo::CreateCpu(
      OrtAllocatorType::OrtArenaAllocator, OrtMemType::OrtMemTypeDefault);

  const int N = g.N, ZD = 32, CD = 6;
  constexpr int kVelCh = 51;   // [x(1) | y_dsp(1) | h_T(48) | band_in(1)]
  std::vector<float> y32(g.yd.begin(), g.yd.end());
  std::vector<float> z32(g.zb.begin(), g.zb.end());
  std::vector<float> c32(g.ct.begin(), g.ct.end());
  std::vector<float> x(N), h_T((size_t)48 * N), band_in(N),
      cond((size_t)N * 38), inp((size_t)kVelCh * N), tvec(1);

  const char* enc_in[] = {"y_dsp", "zbio", "controls"};
  const char* enc_out[] = {"h_T", "band_in", "cond"};
  const char* vel_in[] = {"inp", "t", "cond"};
  const char* vel_out[] = {"v"};
  const int64_t sh_y[3] = {1, 1, N}, sh_z[3] = {1, N, ZD},
                sh_c[3] = {1, N, CD};
  const int64_t sh_h[3] = {1, 48, N}, sh_b[3] = {1, 1, N},
                sh_cd[3] = {1, N, 38};
  const int64_t sh_inp[3] = {1, kVelCh, N}, sh_t[1] = {1};

  auto sample = [&]() {
    Ort::Value vy = Ort::Value::CreateTensor<float>(
        mi, y32.data(), N, sh_y, 3);
    Ort::Value vz = Ort::Value::CreateTensor<float>(
        mi, z32.data(), (size_t)N * ZD, sh_z, 3);
    Ort::Value vc = Ort::Value::CreateTensor<float>(
        mi, c32.data(), (size_t)N * CD, sh_c, 3);
    Ort::Value enc_ins[3] = {std::move(vy), std::move(vz), std::move(vc)};
    auto outs = enc.Run(Ort::RunOptions{nullptr}, enc_in, enc_ins, 3,
                        enc_out, 3);
    std::memcpy(h_T.data(), outs[0].GetTensorMutableData<float>(),
                sizeof(float) * h_T.size());
    std::memcpy(band_in.data(), outs[1].GetTensorMutableData<float>(),
                sizeof(float) * N);
    std::memcpy(cond.data(), outs[2].GetTensorMutableData<float>(),
                sizeof(float) * cond.size());
    for (int i = 0; i < N; ++i) x[i] = (float)g.x0[i];
    const float dt = 1.0f / 8.0f;
    for (int i = 0; i < 8; ++i) {
      tvec[0] = (float)i / 8.0f;
      std::memcpy(inp.data(), x.data(), sizeof(float) * N);
      std::memcpy(inp.data() + N, y32.data(), sizeof(float) * N);
      std::memcpy(inp.data() + 2 * N, h_T.data(), sizeof(float) * 48 * N);
      std::memcpy(inp.data() + 50 * N, band_in.data(), sizeof(float) * N);
      Ort::Value vi = Ort::Value::CreateTensor<float>(
          mi, inp.data(), inp.size(), sh_inp, 3);
      Ort::Value vt = Ort::Value::CreateTensor<float>(
          mi, tvec.data(), 1, sh_t, 1);
      Ort::Value vcd = Ort::Value::CreateTensor<float>(
          mi, cond.data(), cond.size(), sh_cd, 3);
      Ort::Value vel_ins[3] = {std::move(vi), std::move(vt), std::move(vcd)};
      auto vo = vel.Run(Ort::RunOptions{nullptr}, vel_in, vel_ins, 3,
                        vel_out, 1);
      const float* vp = vo[0].GetTensorMutableData<float>();
      for (int q = 0; q < N; ++q) x[q] += dt * vp[q];
    }
  };

  sample();                                   // warm-up
  rr->best_wall = 1e30;
  for (int r = 0; r < timed; ++r) {
    const double t0 = now_s();
    sample();
    rr->best_wall = std::min(rr->best_wall, now_s() - t0);
  }
  rr->dy = x;
  rr->sha = sha::hex(x.data(), sizeof(float) * N);
  if (a17_runs > 0) {
    rr->a17 = true;
    for (int r = 0; r < a17_runs; ++r) {
      sample();
      const std::string h = sha::hex(x.data(), sizeof(float) * N);
      rr->a17 = rr->a17 && h == rr->sha;
    }
  }
  return true;
}

int main(int argc, char** argv) {
  if (argc < 7) return 2;
  const std::string mode = argv[1];
  const char* enc_path = argv[2];
  const char* vel_path = argv[3];
  const char* in_path = argv[4];
  const char* ref_path = argv[5];
  const char* out_path = argv[6];

  HMODULE dll = LoadLibraryA("onnxruntime.dll");
  if (!dll) { std::fprintf(stderr, "LoadLibrary failed\n"); return 3; }
  using OrtGetApiBaseFn = const OrtApiBase* (*)(void);
  auto fn = (OrtGetApiBaseFn)GetProcAddress(dll, "OrtGetApiBase");
  if (!fn) { std::fprintf(stderr, "GetProcAddress failed\n"); return 3; }
  const OrtApiBase* base = fn();
  const OrtApi* api = base ? base->GetApi(ORT_API_VERSION) : nullptr;
  if (!api) return 4;
  Ort::InitApi(api);
  OrtEnv* env_c = nullptr;
  if (OrtStatus* st = api->CreateEnv(ORT_LOGGING_LEVEL_WARNING, "eng_ai",
                                     &env_c)) {
    std::fprintf(stderr, "CreateEnv err: %s\n", api->GetErrorMessage(st));
    return 5;
  }
  Ort::Env env(env_c);

  auto widen = [](const char* s) {
    std::wstring w;
    for (; *s; ++s) w += (wchar_t)(unsigned char)*s;
    return w;
  };
  const std::wstring enc_w = widen(enc_path), vel_w = widen(vel_path);

  GateData g;
  if (!load_gate(in_path, ref_path, &g)) return 2;
  const double dur = (double)g.N / 16000.0;

  if (mode == "bench" && argc == 7) {
    const int cands[4] = {1, 2, 4, -1};
    std::string s = "{\"configs\":[";
    double best_rtf = 1e30;
    int best_th = -1;
    for (int i = 0; i < 4; ++i) {
      RunResult rr;
      run_config(env, g, enc_w, vel_w, cands[i], 3, 0, &rr);
      const double rtf = rr.best_wall / dur;
      if (rtf < best_rtf) { best_rtf = rtf; best_th = cands[i]; }
      char b[256];
      std::snprintf(b, sizeof b,
                    "%s{\"intra_op_threads\":%d,\"wall_best_s\":%.4f,"
                    "\"rtf\":%.4f}",
                    i ? "," : "", cands[i], rr.best_wall, rtf);
      s += b;
      std::fprintf(stderr, "threads=%d rtf=%.4f\n", cands[i], rtf);
    }
    char t[128];
    std::snprintf(t, sizeof t, "],\"best_threads\":%d,\"best_rtf\":%.4f}",
                  best_th, best_rtf);
    s += t;
    FILE* fo = std::fopen(out_path, "wb");
    std::fprintf(fo, "%s\n", s.c_str());
    std::fclose(fo);
    std::printf("%s\n", s.c_str());
    return 0;
  }

  if (mode == "sample" && (argc == 7 || argc == 8)) {
    const int threads = (argc == 8) ? std::atoi(argv[7]) : -1;
    RunResult rr;
    try {
      run_config(env, g, enc_w, vel_w, threads, 3, 5, &rr);
    } catch (const Ort::Exception& e) {
      std::fprintf(stderr, "ORT EXCEPTION: %s\n", e.what());
      return 6;
    }
    double ndy = 0.0, ndiff = 0.0, nyf = 0.0, nyfd = 0.0;
    for (int i = 0; i < g.N; ++i) {
      const double d = (double)rr.dy[i];
      ndy += g.dy_ref[i] * g.dy_ref[i];
      ndiff += (d - g.dy_ref[i]) * (d - g.dy_ref[i]);
      const double yf = g.yd[i] + g.alpha * d;
      nyf += g.yf_ref[i] * g.yf_ref[i];
      nyfd += (yf - g.yf_ref[i]) * (yf - g.yf_ref[i]);
    }
    const double rel_dy = std::sqrt(ndiff / ndy);
    const double rel_yf = std::sqrt(nyfd / nyf);
    const double rtf = rr.best_wall / dur;
    const bool ok = rel_dy <= 1e-3 && rel_yf <= 1e-3 && rr.a17;

    char b[1024];
    std::snprintf(b, sizeof b,
                  "{\"suite\":\"ENG-AI-02 C++ ONNX flow inference (8-step "
                  "Euler)\",\"ok\":%s,\"intra_op_threads\":%d,"
                  "\"rel_err_dy\":%.3e,\"rel_err_y_final\":%.3e,"
                  "\"a17_sha256_identical_5x\":%s,\"sha256\":\"%.16s\","
                  "\"rtf_cpu_cxx\":%.4f,\"quantization_required\":%s}",
                  ok ? "true" : "false", threads, rel_dy, rel_yf,
                  rr.a17 ? "true" : "false", rr.sha.c_str(), rtf,
                  rtf > 0.05 ? "true" : "false");
    FILE* fo = std::fopen(out_path, "wb");
    std::fprintf(fo, "%s\n", b);
    std::fclose(fo);
    std::printf("%s\n", b);
    return ok ? 0 : 1;
  }
  return 2;
}
