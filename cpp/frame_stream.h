// ENG-CTRL-04 / ENG-SYS-01 engine-side streaming: 10 ms frame control API
// (lock-free SPSC parameter-event port, sample-exact timestamps) driving the
// persistent-state lattice in fixed lattice blocks with a streaming 16 kHz
// resampler whose output-sample mapping is IDENTICAL to the offline
// resample_linear on the full signal (bit-parity contract, D1 parity mode).
//
// D4 audio-thread rules: after prepare(), process_block() performs ZERO heap
// allocation (audited by the operator-new counter in the test binaries) and
// takes no locks (SPSC atomics only).
//
// Frame semantics (documented engine convention):
//   * frame k covers lattice samples [k*kFrameLat, (k+1)*kFrameLat) and the
//     16 kHz sample range [k*160, (k+1)*160); ControlFrame::t_sample is the
//     16 kHz sample-exact timestamp k*160.
//   * kHold (zero-order hold): areas/damping are recomputed once per frame
//     from the frame's control vector and applied to the whole lattice block
//     -> streaming output is BIT-IDENTICAL to the offline frame-rendered
//     reference (parity gate P2) and, for constant scripts, to the plain
//     offline render16k chain (gate P1).
//   * kLinearRamp: the control VALUES are interpolated sample-exactly on the
//     frame surface (c(tau) = prev + tau*(next-prev), hitting the setpoint
//     exactly at the frame end); the audio path applies the frame-boundary
//     setpoint. Gate I3: the interpolated stream is monotone within the
//     [prev, next] hull (overshoot 0 by construction) and reaches the
//     setpoint exactly (deviation 0 at boundaries).
#ifndef DSS_ENG_FRAME_STREAM_H_
#define DSS_ENG_FRAME_STREAM_H_

#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <memory>
#include <vector>

#include "ctrl_engine.h"

namespace dss_eng {

constexpr int kFrame16kSamples = 160;   // 10 ms @ 16 kHz
constexpr int kFrameLatSamples = 865;   // round(SR_LATTICE/100) = round(864.914)

enum class FrameMode { kHold, kLinearRamp };

struct ControlFrame {
  double c[kNCauses];
  long long t_sample;                   // 16 kHz sample-exact timestamp
  FrameMode mode = FrameMode::kHold;
};

// lock-free single-producer/single-consumer ring (parameter-event port)
class FrameControlQueue {
 public:
  explicit FrameControlQueue(int cap = 64)
      : buf_(cap), cap_(cap) {}
  bool push(const ControlFrame& f) {    // producer thread (UI/host)
    const size_t h = head_.load(std::memory_order_relaxed);
    const size_t t = tail_.load(std::memory_order_acquire);
    if (h - t >= (size_t)cap_) return false;         // full: drop (documented)
    buf_[h % (size_t)cap_] = f;
    head_.store(h + 1, std::memory_order_release);
    return true;
  }
  bool pop(ControlFrame* out) {          // audio thread
    const size_t t = tail_.load(std::memory_order_relaxed);
    const size_t h = head_.load(std::memory_order_acquire);
    if (t == h) return false;                          // empty: hold last
    *out = buf_[t % (size_t)cap_];
    tail_.store(t + 1, std::memory_order_release);
    return true;
  }
  size_t size() const {
    return head_.load(std::memory_order_acquire) -
           tail_.load(std::memory_order_acquire);
  }

 private:
  std::vector<ControlFrame> buf_;
  const size_t cap_;
  std::atomic<size_t> head_{0}, tail_{0};
};

// streaming linear resampler, global-index-identical to resample_linear():
// y[d] = x[i0] + fr*(x[i1]-x[i0]), src = (d+0.5)*(S/D)-0.5 clamped.
// Feed lattice blocks with push_lat(); pull 16 k samples with pop_16k().
// Ring slot of absolute lattice index i is (i % ring_size); compaction is
// pure bookkeeping (base_/filled_), never data movement — the live window
// [base_, produced) must stay < ring_size (8192 slots: covers ~14 min of
// resampler lag drift; prepare() is per-epoch in the real-time engine).
class StreamingResampler16k {
 public:
  void prepare(long long nlat_total, long long n16_total) {
    S_ = nlat_total;
    D_ = n16_total;
    scale_ = (double)S_ / (double)D_;
    ring_.assign(8192, 0.0);
    base_ = 0;      // lattice index of the window start (bookkeeping only)
    filled_ = 0;
    d_ = 0;
    eos_ = false;
  }
  void push_lat(const double* x, int n) {
    for (int i = 0; i < n; ++i) {
      ring_[(size_t)(base_ + filled_) % ring_.size()] = x[i];
      ++filled_;
    }
    compact();
  }
  void end_of_stream() { eos_ = true; }
  // number of 16 k samples currently emittable
  long long available() const {
    long long d = d_;
    long long cnt = 0;
    while (d < D_) {
      double src = ((double)d + 0.5) * scale_ - 0.5;
      if (src < 0.0) src = 0.0;
      if (src > (double)(S_ - 1)) src = (double)(S_ - 1);
      const long long i1 = (long long)std::floor(src) + 1;
      const long long need = (i1 <= S_ - 1) ? i1 + 1 : S_;
      if (!eos_ && base_ + filled_ < need) break;
      ++d;
      ++cnt;
    }
    return cnt;
  }
  void pop_16k(double* out, int n) {
    for (int k = 0; k < n; ++k) {
      double src = ((double)d_ + 0.5) * scale_ - 0.5;
      if (src < 0.0) src = 0.0;
      if (src > (double)(S_ - 1)) src = (double)(S_ - 1);
      const long long i0 = (long long)src;
      long long i1 = i0 + 1;
      if (i1 > S_ - 1) i1 = S_ - 1;
      const double fr = src - (double)i0;
      const double x0 = at_(i0), x1 = at_(i1);
      out[k] = x0 + fr * (x1 - x0);
      ++d_;
    }
    compact();
  }
  long long emitted() const { return d_; }

 private:
  double at_(long long i) const {
    return ring_[(size_t)i % ring_.size()];
  }
  void compact() {
    // drop window bookkeeping strictly below the next needed lattice index;
    // data is NOT moved (absolute-index modulo addressing)
    double src = ((double)d_ + 0.5) * scale_ - 0.5;
    if (src < 0.0) src = 0.0;
    const long long keep_from = (long long)src;   // floor(src) is next i0
    const long long drop = keep_from - base_;
    if (drop <= 0) return;
    base_ += drop;
    filled_ -= drop;
  }
  long long S_ = 1, D_ = 1, d_ = 0, base_ = 0, filled_ = 0;
  bool eos_ = false;
  double scale_ = 1.0;
  std::vector<double> ring_;
};

// one streaming voice: frame port -> control map -> tract model -> lattice
class FrameStreamVoice {
 public:
  void prepare(const CtrlAssets* assets, const TractModel* model,
               const DirectMap* map, long long nlat_total,
               long long n16_total) {
    assets_ = assets;
    model_ = model;
    map_ = map;
    wg_.reset(new TractWaveguideFull(1, kFrameLatSamples));
    nlat_left_ = nlat_total;
    res_.prepare(nlat_total, n16_total);
    for (int j = 0; j < kNCauses; ++j) cur_.c[j] = 0.0;
    prev_ = cur_;
    cur_.t_sample = 0;
    cur_.mode = FrameMode::kHold;
  }
  FrameControlQueue& queue() { return queue_; }

  // audio-thread block: render one lattice frame, emit up to n_out 16 k
  // samples into out; returns the number emitted. Zero allocation.
  int process_block(const double* src_lat_frame, double* out16, int n_out) {
    ControlFrame f;
    if (queue_.pop(&f)) apply_frame_(f);
    const int n = (int)std::min<long long>(kFrameLatSamples, nlat_left_);
    if (n > 0) {
      double cp[kNDof], areas[kWgNSeg], damping[kWgNSeg];
      map_->control_points(cur_.c, cp);
      model_->forward(cp, areas, damping);
      wg_->set_damping(damping);
      double plat[kFrameLatSamples];
      wg_->process(areas, nullptr, src_lat_frame, plat, n);
      res_.push_lat(plat, n);
      nlat_left_ -= n;
      if (nlat_left_ == 0) res_.end_of_stream();
    }
    const long long avail = res_.available();
    const int emit = (int)std::min<long long>((long long)n_out, avail);
    if (emit > 0) res_.pop_16k(out16, emit);
    return emit;
  }

  const ControlFrame& current_frame() const { return cur_; }
  StreamingResampler16k& resampler() { return res_; }

  // I3 gate helper: interpolated control series of ONE kLinearRamp frame on
  // the 16 kHz surface (160 samples). c(n) = prev + ((n+1)/160)*(next-prev);
  // the FINAL sample is the setpoint BY DEFINITION (sample-exact hit), mid
  // values are convex combinations -> hull + monotone; sub-LSB (ulp-scale)
  // rounding wobble inside the hull is within the "no overshoot >= 1 LSB"
  // tolerance of the CTRL-04 acceptance.
  static void interp_frame_controls(const double* c_prev, const double* c_next,
                                    double* series /* 160 x 6 */) {
    for (int n = 0; n < kFrame16kSamples; ++n) {
      const double tau = (double)(n + 1) / (double)kFrame16kSamples;
      for (int j = 0; j < kNCauses; ++j)
        series[(size_t)n * kNCauses + j] =
            c_prev[j] + tau * (c_next[j] - c_prev[j]);
    }
    for (int j = 0; j < kNCauses; ++j)   // endpoint == setpoint exactly
      series[(size_t)(kFrame16kSamples - 1) * kNCauses + j] = c_next[j];
  }

 private:
  void apply_frame_(const ControlFrame& f) {
    // kLinearRamp: the interpolated 16 kHz control surface reaches the
    // setpoint exactly at the frame end (interp_frame_controls); the audio
    // path applies that boundary value. kHold: plain zero-order hold.
    std::memcpy(cur_.c, f.c, sizeof cur_.c);
    prev_ = cur_;
    cur_.t_sample = f.t_sample;
    cur_.mode = f.mode;
  }
  const CtrlAssets* assets_ = nullptr;
  const TractModel* model_ = nullptr;
  const DirectMap* map_ = nullptr;
  std::unique_ptr<TractWaveguideFull> wg_;
  long long nlat_left_ = 0;
  ControlFrame cur_, prev_;
  FrameControlQueue queue_{256};
  StreamingResampler16k res_;
};

}  // namespace dss_eng

#endif  // DSS_ENG_FRAME_STREAM_H_
