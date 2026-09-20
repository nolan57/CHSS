// ENG-SYS-01 (engine-level L2+L3 integration): SynthesizerVoice — the
// unified "chip" that hosts the L2 AI inference (KAN-lineage bio-inversion
// -> Zbio; flow-M6 encoder + 8-step Euler velocity field) and the L3 physics
// engine (direct 6D map -> B-spline tract -> Kelly-Lochbaum lattice with
// damping) over ONE preallocated memory structure, per D4:
//   * every buffer is allocated in prepare(); processBlock() performs ZERO
//     heap allocation (audited by the operator-new counter in the CLI);
//   * L2 output buffers are REUSED as L2-L3/L2-L2 inputs directly
//     (bio mu -> flow zbio; enc cond -> vel cond) — no intermediate copies;
//   * lock-free: processBlock touches only voice-owned state.
//
// Dataflow (v4.1 primary chain, per call):
//   c[6] ──DirectMap──> cp(70) ──TractModel──> areas/damping(44)
//        ──Rosenberg source (deterministic stand-in for the unported torch
//          LF oscillator; f0 <- c[0], open quotient <- c[2])──> u_g(16k)
//        ──resample+gain──> lattice render (86.5 kHz, persistent state)
//        ──resample──> y_dsp(16k)
//   c[6] ──bio-inversion ONNX (fixed style/speaker row 0)──> Zbio(32/frame)
//   (y_dsp, Zbio, c) ──flow encoder ONNX──> (h_T, band_in, cond)
//   x0 ~ seeded engine PRNG (splitmix64 + Box-Muller; A17 within-engine)
//   8-step Euler ──> dy;  y_final = y_dsp + alpha*dy   (A12: alpha in graph
//   lineage [0, 0.3]; value loaded from the export reference header)
//
// Determinism: fixed block size (fixed graph shapes), fixed thread config,
// seeded PRNG, double lattice — same call sequence => bit-identical output.
#ifndef DSS_ENG_VOICE_ENGINE_H_
#define DSS_ENG_VOICE_ENGINE_H_

#define NOMINMAX
#define ORT_API_MANUAL_INIT
#include <windows.h>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <string>
#include <vector>

#include "ort_inc/onnxruntime_cxx_api.h"

#include "ctrl_engine.h"     // TractModel, DirectMap, CtrlAssets
#include "l3_engine.h"       // TractWaveguideFull, resample_linear

namespace dss_eng {

constexpr int kStyleDim = 16;

// deterministic x0 PRNG (splitmix64 + Box-Muller) — A17 within-engine
inline uint64_t splitmix64(uint64_t* s) {
  *s += 0x9E3779B97F4A7C15ull;
  uint64_t z = *s;
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
  z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
  return z ^ (z >> 31);
}
inline double rng_uniform(uint64_t* s) {
  return (double)(splitmix64(s) >> 11) * (1.0 / 9007199254740992.0);
}

// dynamic onnxruntime.dll bootstrap shared by the gate CLIs and the plugin
// (DLL must be beside the exe or discoverable via SetDllDirectory)
inline std::unique_ptr<Ort::Env> load_ort_env(const char* tag) {
  HMODULE dll = LoadLibraryA("onnxruntime.dll");
  if (!dll) return nullptr;
  using OrtGetApiBaseFn = const OrtApiBase* (*)(void);
  auto fn = (OrtGetApiBaseFn)GetProcAddress(dll, "OrtGetApiBase");
  if (!fn) return nullptr;
  const OrtApi* api = fn()->GetApi(ORT_API_VERSION);
  if (!api) return nullptr;
  Ort::InitApi(api);
  OrtEnv* ec = nullptr;
  if (api->CreateEnv(ORT_LOGGING_LEVEL_WARNING, tag, &ec)) return nullptr;
  return std::make_unique<Ort::Env>(ec);
}

// Rosenberg glottal flow pulse (deterministic; f0-driven phase accumulator
// lives in the voice so the source is continuous across blocks)
inline double rosenberg_flow(double phi, double oq) {
  if (phi < oq) return 0.5 * (1.0 - std::cos(M_PI * phi / oq));
  return std::cos(M_PI * (phi - oq) / (2.0 * (1.0 - oq)));
}

class SynthesizerVoice {
 public:
  // Control-head selection (L1): 0 = direct 6D single-owner map (B2/B3
  // evidence, production default), 1 = B1 masked causal head
  // (W_head*W_cause, V4.0-01/02 evidence path). Both frozen linear maps.
  enum HeadMode { kDirectMap = 0, kB1Causal = 1 };

  // prepare(): all allocation happens here. block16 = 16 kHz samples per
  // processBlock call (fixed => fixed ONNX shapes). Returns false on any
  // load failure (a message is printed to stderr).
  bool prepare(Ort::Env& env, const char* ctrl_assets_path,
               const char* enc_path, const char* vel_path,
               const char* bio_path, const char* gate_ref_path,
               const char* bio_vecs_path, int block16, uint64_t seed,
               int head_mode = kDirectMap) {
    N_ = block16;
    sr_out_ = 16000.0;
    sr_lat_ = (double)kWgNSeg * kWgC / kWgTractLen;
    nlat_ = (long long)std::llround((double)N_ * sr_lat_ / sr_out_);
    seed_ = seed;
    rng_state_ = seed;
    phase_ = 0.0;
    head_mode_ = head_mode;

    if (assets_.load(ctrl_assets_path) != 0) {
      std::fprintf(stderr, "[voice] ctrl assets load failed\n");
      return false;
    }
    map_.init(&assets_);
    head_.init(&assets_);

    // alpha from the export reference header (first f64)
    FILE* f = std::fopen(gate_ref_path, "rb");
    if (!f || std::fread(&alpha_, 8, 1, f) != 1) {
      if (f) std::fclose(f);
      std::fprintf(stderr, "[voice] alpha load failed\n");
      return false;
    }
    std::fclose(f);
    // style/speaker embedding rows (bank row 0)
    float sv[kStyleDim], pv[kStyleDim];
    f = std::fopen(bio_vecs_path, "rb");
    if (!f) return false;
    {
      std::vector<double> tmp(2 * kStyleDim);
      if (std::fread(tmp.data(), 8, tmp.size(), f) != tmp.size()) {
        std::fclose(f);
        return false;
      }
      for (int i = 0; i < kStyleDim; ++i) {
        sv[i] = (float)tmp[i];
        pv[i] = (float)tmp[kStyleDim + i];
      }
    }
    std::fclose(f);

    Ort::SessionOptions opt;
    opt.SetGraphOptimizationLevel(
        GraphOptimizationLevel::ORT_ENABLE_ALL);   // bench: default threads
    auto widen = [](const char* s) {
      std::wstring w;
      for (; *s; ++s) w += (wchar_t)(unsigned char)*s;
      return w;
    };
    enc_ = std::make_unique<Ort::Session>(env, widen(enc_path).c_str(), opt);
    vel_ = std::make_unique<Ort::Session>(env, widen(vel_path).c_str(), opt);
    bio_ = std::make_unique<Ort::Session>(env, widen(bio_path).c_str(), opt);
    mi_ = Ort::MemoryInfo::CreateCpu(OrtArenaAllocator, OrtMemTypeDefault);

    // ── all buffers, one prepare-time region ──
    in_y_.assign((size_t)N_, 0.0f);          // flow y_dsp  [1,1,N]
    zmu_.assign((size_t)N_ * 32, 0.0f);      // bio mu -> flow zbio [1,N,32]
    in_c_.assign((size_t)N_ * 6, 0.0f);      // controls    [1,N,6]
    h_T_.assign((size_t)48 * N_, 0.0f);      // flow enc    [1,48,N]
    band_in_.assign((size_t)N_, 0.0f);       // flow enc    [1,1,N]
    cond_.assign((size_t)N_ * 38, 0.0f);     // flow enc -> vel [1,N,38]
    inp_.assign((size_t)51 * N_, 0.0f);      // vel input   [1,51,N]
    vout_.assign((size_t)N_, 0.0f);          // vel output  v [1,1,N]
    x0_.assign((size_t)N_, 0.0f);            // euler state [1,1,N]
    tvec_.assign(1, 0.0f);
    in_style_.assign(sv, sv + kStyleDim);
    in_spk_.assign(pv, pv + kStyleDim);
    // L3 scratch
    cp_.assign(kNDof, 0.0);
    areas_.assign(kWgNSeg, 0.0);
    damping_.assign(kWgNSeg, 0.0);
    u16_.assign((size_t)N_, 0.0);
    u_lat_.assign((size_t)nlat_, 0.0);
    plat_.assign((size_t)nlat_, 0.0);
    p16_.assign((size_t)N_, 0.0);
    wg_ = std::make_unique<TractWaveguideFull>(1, (int)nlat_);
    wg_->reset();
    wg_->set_nasal(0);

    // ── preallocated, non-owning ONNX tensors (created once) ──
    const int64_t sh_y[3] = {1, 1, N_}, sh_z[3] = {1, N_, 32},
                  sh_c[3] = {1, N_, 6}, sh_h[3] = {1, 48, N_},
                  sh_b[3] = {1, 1, N_}, sh_cd[3] = {1, N_, 38},
                  sh_i[3] = {1, 51, N_}, sh_v[3] = {1, 1, N_},
                  sh_t[1] = {1}, sh_s[2] = {1, kStyleDim},
                  sh_m[3] = {1, N_, 32};
    t_y_ = Ort::Value::CreateTensor<float>(mi_, in_y_.data(), (size_t)N_,
                                           sh_y, 3);
    t_z_ = Ort::Value::CreateTensor<float>(mi_, zmu_.data(),
                                           (size_t)N_ * 32, sh_z, 3);
    t_c_ = Ort::Value::CreateTensor<float>(mi_, in_c_.data(),
                                           (size_t)N_ * 6, sh_c, 3);
    t_h_ = Ort::Value::CreateTensor<float>(mi_, h_T_.data(),
                                           (size_t)48 * N_, sh_h, 3);
    t_b_ = Ort::Value::CreateTensor<float>(mi_, band_in_.data(),
                                           (size_t)N_, sh_b, 3);
    t_cd_ = Ort::Value::CreateTensor<float>(mi_, cond_.data(),
                                            (size_t)N_ * 38, sh_cd, 3);
    t_i_ = Ort::Value::CreateTensor<float>(mi_, inp_.data(),
                                           (size_t)51 * N_, sh_i, 3);
    t_v_ = Ort::Value::CreateTensor<float>(mi_, vout_.data(),
                                           (size_t)N_, sh_v, 3);
    t_x_ = Ort::Value::CreateTensor<float>(mi_, x0_.data(),
                                           (size_t)N_, sh_v, 3);
    t_t_ = Ort::Value::CreateTensor<float>(mi_, tvec_.data(), 1, sh_t, 1);
    t_s_ = Ort::Value::CreateTensor<float>(mi_, in_style_.data(),
                                           kStyleDim, sh_s, 2);
    t_p_ = Ort::Value::CreateTensor<float>(mi_, in_spk_.data(),
                                           kStyleDim, sh_s, 2);
    t_m_ = Ort::Value::CreateTensor<float>(mi_, zmu_.data(),
                                           (size_t)N_ * 32, sh_m, 3);

    // io bindings: outputs land in the preallocated buffers; zmu_ and cond_
    // are shared buffers between the producer and consumer sessions
    bio_bind_ = std::make_unique<Ort::IoBinding>(*bio_);
    bio_bind_->BindInput("controls", t_c_);
    bio_bind_->BindInput("style_vec", t_s_);
    bio_bind_->BindInput("speaker_vec", t_p_);
    bio_bind_->BindOutput("mu", t_m_);
    enc_bind_ = std::make_unique<Ort::IoBinding>(*enc_);
    enc_bind_->BindInput("y_dsp", t_y_);
    enc_bind_->BindInput("zbio", t_z_);
    enc_bind_->BindInput("controls", t_c_);
    enc_bind_->BindOutput("h_T", t_h_);
    enc_bind_->BindOutput("band_in", t_b_);
    enc_bind_->BindOutput("cond", t_cd_);
    vel_bind_ = std::make_unique<Ort::IoBinding>(*vel_);
    vel_bind_->BindInput("inp", t_i_);
    vel_bind_->BindInput("t", t_t_);
    vel_bind_->BindInput("cond", t_cd_);
    vel_bind_->BindOutput("v", t_v_);

    l3_us_ = 0.0;
    l2_us_ = 0.0;
    return true;
  }

  // control-point routing through the selected L1 head
  void control_points_for(const double* c, double* cp) {
    if (head_mode_ == kB1Causal) head_.control_points(c, cp);
    else map_.control_points(c, cp);
  }
  int head_mode() const { return head_mode_; }

  // reset the RNG to the A17 seed and clear the lattice/source state
  void reset_state() {
    rng_state_ = seed_;
    phase_ = 0.0;
    wg_->reset();
  }

  // ONE audio callback over the fixed block. Zero heap allocation after
  // prepare() + one warm-up call (ORT steady state). Timers accumulate.
  void processBlock(const double c[6], double* out16) {
    const auto t_start = std::chrono::steady_clock::now();

    // ── L3: control map -> geometry -> deterministic source -> lattice ──
    control_points_for(c, cp_.data());
    model_.forward(cp_.data(), areas_.data(), damping_.data());
    wg_->set_damping(damping_.data());
    // Rosenberg source (16 kHz), f0 <- c[0] Hz, OQ <- c[2]
    const double f0 = c[0];
    double oq = 0.3 + 0.4 * c[2];
    if (oq < 0.2) oq = 0.2;
    if (oq > 0.8) oq = 0.8;
    for (int i = 0; i < N_; ++i) {
      phase_ += f0 / sr_out_;
      if (phase_ >= 1.0) phase_ -= std::floor(phase_);
      u16_[i] = rosenberg_flow(phase_, oq);
    }
    // 16k -> lattice resample + gain (mirror lf_to_lattice, gain 5e-4)
    {
      double* tmp = u_lat_.data();
      resample_linear(u16_.data(), N_, tmp, (int)nlat_);
      for (long long j = 0; j < nlat_; ++j) tmp[j] *= 5e-4;
    }
    wg_->process(areas_.data(), nullptr, u_lat_.data(), plat_.data(),
                 (int)nlat_);
    resample_linear(plat_.data(), (int)nlat_, p16_.data(), N_);
    for (int i = 0; i < N_; ++i) in_y_[i] = (float)p16_[i];
    const auto t_l3 = std::chrono::steady_clock::now();
    l3_us_ += std::chrono::duration<double, std::micro>(t_l3 - t_start)
                  .count();

    // ── L2: bio-inversion -> Zbio; flow encoder; 8-step Euler; A12 mix ──
    apply_l2_(c, out16);
    const auto t_end = std::chrono::steady_clock::now();
    l2_us_ += std::chrono::duration<double, std::micro>(t_end - t_l3)
                  .count();
  }

  // L2 tail shared by the constant-c and frame-trajectory entry points:
  // bio-inversion -> Zbio; flow encoder; 8-step Euler; A12 mix. Uses c0
  // (frame-0 controls in the frames path) for the per-frame conditioning.
  void apply_l2_(const double* c0, double* out16) {
    for (int i = 0; i < N_; ++i) {
      in_c_[(size_t)i * 6 + 0] = (float)c0[0];
      in_c_[(size_t)i * 6 + 1] = (float)c0[1];
      in_c_[(size_t)i * 6 + 2] = (float)c0[2];
      in_c_[(size_t)i * 6 + 3] = (float)c0[3];
      in_c_[(size_t)i * 6 + 4] = (float)c0[4];
      in_c_[(size_t)i * 6 + 5] = (float)c0[5];
    }
    bio_->Run(Ort::RunOptions{nullptr}, *bio_bind_);   // writes zmu_
    enc_->Run(Ort::RunOptions{nullptr}, *enc_bind_);   // h_T_/band_in_/cond_
    // x0 ~ seeded engine PRNG (A17 within-engine contract)
    uint64_t s = rng_state_;
    int i = 0;
    while (i < N_) {
      const double u1 = rng_uniform(&s);
      const double u2 = rng_uniform(&s);
      if (u1 <= 1e-300) continue;
      const double r = std::sqrt(-2.0 * std::log(u1));
      x0_[i] = (float)(r * std::cos(2.0 * M_PI * u2));
      if (i + 1 < N_)
        x0_[i + 1] = (float)(r * std::sin(2.0 * M_PI * u2));
      i += 2;
    }
    rng_state_ = s;
    const float dt = 1.0f / 8.0f;
    for (int step = 0; step < 8; ++step) {
      tvec_[0] = (float)step / 8.0f;
      std::memcpy(inp_.data(), x0_.data(), sizeof(float) * N_);
      std::memcpy(inp_.data() + N_, in_y_.data(), sizeof(float) * N_);
      std::memcpy(inp_.data() + 2 * N_, h_T_.data(),
                  sizeof(float) * 48 * N_);
      std::memcpy(inp_.data() + 50 * N_, band_in_.data(),
                  sizeof(float) * N_);
      vel_->Run(Ort::RunOptions{nullptr}, *vel_bind_);   // writes vout_
      for (int q = 0; q < N_; ++q)
        x0_[q] += dt * vout_[q];
    }
    // y_final = y_dsp + alpha * dy  (A12 bounded residual)
    for (int q = 0; q < N_; ++q)
      out16[q] = p16_[q] + alpha_ * (double)x0_[q];
  }

  // ── L1 frame-trajectory surface (ENG-CTRL-04 integration) ────────────────
  // 10 ms frames (160 x 16k samples; 865 lattice samples per frame, last
  // frame trimmed so the block hits nlat_ exactly). Geometry is recomputed
  // PER FRAME (zero-order hold) inside the persistent lattice — the same
  // schedule the CTRL-04 P2 bit-parity gate certified. Source: f0 and OQ
  // follow PER-FRAME TRAJECTORIES (16 kHz linear interpolation across the
  // frame columns c[0]/c[2]; constant frames == previous frame-0 behaviour
  // bit-exactly), enabling score-driven melody. Conditioning (L2) uses
  // frame-0 controls. Whole-window parity: processBlockFramesL3 == offline
  // frame-rendered reference bit-exactly (gated in eng_voice_main l1 mode).
  static constexpr int kVoiceFrame16 = 160;
  static constexpr int kVoiceFrameLat = 865;

  void processBlockFramesL3(const double* cframes, int n_frames,
                            double* out16) {
    // per-frame f0 / airflow trajectories on the 16 kHz surface: frame k's
    // value applies at sample k*160, linear interpolation between frames
    // (constant frames reduce EXACTLY to the previous frame-0 behaviour).
    // OQ = 0.3 + 0.4*airflow clamped [0.2, 0.8], interpolated identically.
    for (int i = 0; i < N_; ++i) {
      const double fpos = (double)i / (double)kVoiceFrame16;
      int k = (int)fpos;
      if (k > n_frames - 1) k = n_frames - 1;
      const int k1 = (k + 1 < n_frames) ? k + 1 : k;
      const double fr = fpos - (double)k;
      const double f0 =
          cframes[(size_t)k * 6 + 0] +
          fr * (cframes[(size_t)k1 * 6 + 0] - cframes[(size_t)k * 6 + 0]);
      const double af =
          cframes[(size_t)k * 6 + 2] +
          fr * (cframes[(size_t)k1 * 6 + 2] - cframes[(size_t)k * 6 + 2]);
      double oq = 0.3 + 0.4 * af;
      if (oq < 0.2) oq = 0.2;
      if (oq > 0.8) oq = 0.8;
      phase_ += f0 / sr_out_;
      if (phase_ >= 1.0) phase_ -= std::floor(phase_);
      u16_[i] = rosenberg_flow(phase_, oq);
    }
    {
      double* tmp = u_lat_.data();
      resample_linear(u16_.data(), N_, tmp, (int)nlat_);
      for (long long j = 0; j < nlat_; ++j) tmp[j] *= 5e-4;
    }
    long long off = 0;
    for (int f = 0; f < n_frames; ++f) {
      control_points_for(cframes + (size_t)f * 6, cp_.data());
      model_.forward(cp_.data(), areas_.data(), damping_.data());
      wg_->set_damping(damping_.data());
      int n = (off + kVoiceFrameLat <= nlat_)
                  ? kVoiceFrameLat
                  : (int)(nlat_ - off);
      wg_->process(areas_.data(), nullptr, u_lat_.data() + off,
                   plat_.data() + off, n);
      off += n;
    }
    resample_linear(plat_.data(), (int)nlat_, p16_.data(), N_);
    for (int i = 0; i < N_; ++i) out16[i] = p16_[i];
  }
  void processBlockFrames(const double* cframes, int n_frames,
                          double* out16) {
    const auto t_start = std::chrono::steady_clock::now();
    processBlockFramesL3(cframes, n_frames, out16);
    for (int i = 0; i < N_; ++i) in_y_[i] = (float)p16_[i];
    const auto t_l3 = std::chrono::steady_clock::now();
    l3_us_ += std::chrono::duration<double, std::micro>(t_l3 - t_start)
                  .count();
    apply_l2_(cframes, out16);
    const auto t_end = std::chrono::steady_clock::now();
    l2_us_ += std::chrono::duration<double, std::micro>(t_end - t_l3)
                  .count();
  }

  // L3-only dry run (bench split): source+map+render+resample, no L2
  void processBlockL3(const double c[6], double* out16) {
    control_points_for(c, cp_.data());
    model_.forward(cp_.data(), areas_.data(), damping_.data());
    wg_->set_damping(damping_.data());
    const double f0 = c[0];
    double oq = 0.3 + 0.4 * c[2];
    if (oq < 0.2) oq = 0.2;
    if (oq > 0.8) oq = 0.8;
    for (int i = 0; i < N_; ++i) {
      phase_ += f0 / sr_out_;
      if (phase_ >= 1.0) phase_ -= std::floor(phase_);
      u16_[i] = rosenberg_flow(phase_, oq);
    }
    {
      double* tmp = u_lat_.data();
      resample_linear(u16_.data(), N_, tmp, (int)nlat_);
      for (long long j = 0; j < nlat_; ++j) tmp[j] *= 5e-4;
    }
    wg_->process(areas_.data(), nullptr, u_lat_.data(), plat_.data(),
                 (int)nlat_);
    resample_linear(plat_.data(), (int)nlat_, p16_.data(), N_);
    for (int i = 0; i < N_; ++i) out16[i] = p16_[i];
  }

  double l3_us() const { return l3_us_; }
  double l2_us() const { return l2_us_; }
  void reset_timers() { l3_us_ = 0.0; l2_us_ = 0.0; }
  int block() const { return N_; }
  double alpha() const { return alpha_; }

 private:
  int N_ = 0;
  long long nlat_ = 0;
  double sr_out_ = 16000.0, sr_lat_ = 86491.42857142857;
  double alpha_ = 0.0, phase_ = 0.0;
  uint64_t seed_ = 0, rng_state_ = 0;
  double l3_us_ = 0.0, l2_us_ = 0.0;

  CtrlAssets assets_;
  DirectMap map_;
  ResonanceHead head_;
  int head_mode_ = 0;
  TractModel model_;
  std::unique_ptr<TractWaveguideFull> wg_;

  Ort::MemoryInfo mi_{nullptr};
  std::unique_ptr<Ort::Session> enc_, vel_, bio_;
  std::unique_ptr<Ort::IoBinding> enc_bind_, vel_bind_, bio_bind_;
  Ort::Value t_y_{nullptr}, t_z_{nullptr}, t_c_{nullptr}, t_h_{nullptr},
      t_b_{nullptr}, t_cd_{nullptr}, t_i_{nullptr}, t_v_{nullptr},
      t_x_{nullptr}, t_t_{nullptr}, t_s_{nullptr}, t_p_{nullptr},
      t_m_{nullptr};

  std::vector<float> in_y_, zmu_, in_c_, h_T_, band_in_, cond_, inp_,
      vout_, x0_, tvec_, in_style_, in_spk_;
  std::vector<double> cp_, areas_, damping_, u16_, u_lat_, plat_, p16_;
};

}  // namespace dss_eng

#endif  // DSS_ENG_VOICE_ENGINE_H_
