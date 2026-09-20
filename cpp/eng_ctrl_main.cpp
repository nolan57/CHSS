// ENG-CTRL-01..04 CLI (+ ENG-TEST-02 determinism render). Modes:
//   b1           <assets> <src1s> <out.json>
//   b2           <assets> <src08> <src1s> <out.json>
//   b3           <assets> <src08> <out.json>
//   frameparity  <assets> <src08> <out.json>      (CTRL-04, parity gate)
//   detrender    <assets> <src1s> <out.bin>       (TEST-02 fixed render)
//
// Gate batteries mirror verify_v40_b1_mapping.py / verify_v40_b2_direct.py /
// verify_v40_b3_monotonicity.py exactly (sweep ranges, step counts, observable
// definitions, thresholds). Cross-engine agreement with the Python evidence
// is enforced by verify_eng_ctrl0X.py + ENG-TEST-03 (behavioral tolerances).
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <new>
#include <string>
#include <vector>

#include "ctrl_engine.h"
#include "frame_stream.h"

using namespace dss_eng;

// ── allocation audit (D4): counts every global new during the audited span ──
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
  void raw(double v) {
    if (!first) s += ",";
    first = false;
    char b[64];
    std::snprintf(b, sizeof b, "%.17g", v);
    s += b;
  }
  void end_arr() { s += "]"; }
  void close() { s += "}"; }
};

static std::vector<double> load_src(const char* path, int* n_out) {
  FILE* f = std::fopen(path, "rb");
  if (!f) { std::perror(path); std::exit(2); }
  int32_t n;
  std::fread(&n, 4, 1, f);
  std::vector<double> v((size_t)n);
  if (std::fread(v.data(), 8, (size_t)n, f) != (size_t)n) std::exit(2);
  std::fclose(f);
  *n_out = n;
  return v;
}

struct Ctx {
  CtrlAssets assets;
  TractModel model;
  ResonanceHead head;
  DirectMap dmap;
  FdSolver fd;
  SpectrumGrid grid;
  void init(const char* path) {
    if (assets.load(path) != 0) {
      std::fprintf(stderr, "asset load failed: %s\n", path);
      std::exit(2);
    }
    head.init(&assets);
    dmap.init(&assets);
  }
  // fd formants (F1, F2) of a control-point vector
  std::pair<double, double> formants2(const double* cp) {
    double areas[kWgNSeg], damping[kWgNSeg];
    model.forward(cp, areas, damping);
    fd.assemble(areas, kWgNSeg);
    grid.compute(fd);
    auto pk = formant_peaks(grid, 2);
    return {pk.empty() ? std::numeric_limits<double>::quiet_NaN()
                     : pk[0].first,
            pk.size() > 1 ? pk[1].first
                          : std::numeric_limits<double>::quiet_NaN()};
  }
  double centroid_fd(const double* cp) {
    double areas[kWgNSeg], damping[kWgNSeg];
    model.forward(cp, areas, damping);
    fd.assemble(areas, kWgNSeg);
    grid.compute(fd);
    return spectral_centroid_fd(grid);
  }
  // time-domain render at the lattice rate WITH damping (mirror wg(...) call)
  void render_lat(const double* cp, const double* src, int n, double* out) {
    double areas[kWgNSeg], damping[kWgNSeg];
    model.forward(cp, areas, damping);
    TractWaveguideFull wg(1, n);
    wg.set_damping(damping);
    wg.process(areas, nullptr, src, out);
  }
};

static std::vector<double> linspace(double lo, double hi, int n) {
  std::vector<double> v(n);
  for (int i = 0; i < n; ++i) v[i] = lo + (hi - lo) * (double)i / (double)(n - 1);
  v[n - 1] = hi;   // match np.linspace exact endpoint
  return v;
}

// ═════════════════════════════════ B1 ═══════════════════════════════════════
static int run_b1(Ctx& cx, const char* src1s, const char* outj) {
  Json J;
  J.open();
  double c0[6] = {0, 0, 0, 0, 0, 0};
  double cp0[kNDof];
  cx.head.control_points(c0, cp0);
  const auto f0b = cx.formants2(cp0);
  const double cb0 = cx.centroid_fd(cp0);
  J.num("base_F1", f0b.first);
  J.num("base_F2", f0b.second);
  J.num("base_centroid", cb0);

  // G1(a) forbidden sweeps -> |F2 shift| in cents
  const int forb[4] = {0, 2, 4, 5};
  double worst = 0.0;
  J.begin_arr("forbidden_sweeps");
  for (int jj = 0; jj < 4; ++jj) {
    const int j = forb[jj];
    const auto sw = (j == 0) ? linspace(140.0, 260.0, 7)
                             : linspace(0.1, 0.9, 5);
    double mx = 0.0;
    for (double v : sw) {
      double c[6] = {0, 0, 0, 0, 0, 0};
      c[j] = v;
      double cp[kNDof];
      cx.head.control_points(c, cp);
      const auto f2 = cx.formants2(cp).second;
      if (!std::isfinite(f2)) { mx = 1e30; break; }
      mx = std::max(mx, std::fabs(cents(f2, f0b.second)));
    }
    worst = std::max(worst, mx);
    J.raw(mx);
  }
  J.end_arr();
  J.num("G1_forbidden_leak_cents", worst);

  // G1(b) bit-identical geometry across an omega sweep
  bool eq = true;
  for (double v : linspace(0.1, 0.9, 5)) {
    double c[6] = {0, 0, 0, 0, 0, 0};
    c[4] = v;
    double cp[kNDof];
    cx.head.control_points(c, cp);
    eq = eq && std::memcmp(cp, cp0, sizeof cp) == 0;
  }
  J.boolean("G1_geometry_bit_identical", eq);

  // G1(c) adversarial direct-Z injection on masked dims (fixed values; any
  // non-zero probe suffices — the mask is structural)
  double z_adv[kZResDim] = {0, 0, 0.3, -1.7, 2.2, -0.4, 1.1, -2.5};
  double dcp[kNDof];
  cx.head.forward(z_adv, dcp);
  bool zero_delta = true;
  for (int i = 0; i < kNDof; ++i)
    zero_delta = zero_delta && (cx.assets.cp_base[i] + dcp[i] == cp0[i]);
  J.boolean("G1_masked_z_frozen", zero_delta);

  // G1(d) analytic masked-Jacobian leak
  const double leak = cx.head.jacobian_leak();
  J.num("G1_jacobian_leak", leak);

  // G2(a) tension -> F2
  const auto ten = linspace(0.1, 0.9, 9);
  std::vector<double> f2s, cens;
  for (double t : ten) {
    double c[6] = {0, 0, 0, 0, 0, 0};
    c[1] = t;
    double cp[kNDof];
    cx.head.control_points(c, cp);
    f2s.push_back(cx.formants2(cp).second);
  }
  const double p_f2 = pearson(ten, f2s), s_f2 = spearman(ten, f2s);
  J.num("G2_tension_f2_corr", p_f2);
  J.num("G2_tension_f2_spearman", s_f2);

  // G2(b) larynx -> fd spectral centroid
  const auto lar = linspace(0.1, 0.9, 9);
  for (double l : lar) {
    double c[6] = {0, 0, 0, 0, 0, 0};
    c[3] = l;
    double cp[kNDof];
    cx.head.control_points(c, cp);
    cens.push_back(cx.centroid_fd(cp));
  }
  const double p_ce = pearson(lar, cens), s_ce = spearman(lar, cens);
  J.num("G2_larynx_centroid_corr", p_ce);
  J.num("G2_larynx_centroid_spearman", s_ce);

  // G2(c) end-to-end 1 s voiced render finite (tension 0.7)
  int n1;
  const auto src1 = load_src(src1s, &n1);
  double c7[6] = {0, 0.7, 0, 0, 0, 0};
  double cp7[kNDof];
  cx.head.control_points(c7, cp7);
  std::vector<double> p1((size_t)n1);
  cx.render_lat(cp7, src1.data(), n1, p1.data());
  double peak = 0.0;
  bool finite = true;
  for (double v : p1) {
    finite = finite && std::isfinite(v);
    peak = std::max(peak, std::fabs(v));
  }
  J.num("e2e_render_peak", peak);
  J.boolean("e2e_render_finite", finite);

  // gate verdicts (same thresholds as the Python verifier)
  J.begin_obj("gates_all");
  J.boolean("G1_forbidden_lt5c", worst < 5.0);
  J.boolean("G1_geometry_identical", eq);
  J.boolean("G1_masked_z_zero_delta", zero_delta);
  J.boolean("G1_jacobian_leak_le1e30", leak <= 1e-30);
  J.boolean("G2_tension_f2_monotone",
            std::fabs(p_f2) >= 0.7 && std::fabs(s_f2) >= 0.95);
  J.boolean("G2_larynx_centroid_monotone",
            std::fabs(p_ce) >= 0.7 && std::fabs(s_ce) >= 0.95);
  J.boolean("G2_e2e_finite", finite && std::isfinite(peak));
  J.end_obj();
  J.close();

  FILE* f = std::fopen(outj, "wb");
  std::fprintf(f, "%s\n", J.s.c_str());
  std::fclose(f);
  std::printf("%s\n", J.s.c_str());
  return 0;
}

// ═════════════════════════════════ B2 ═══════════════════════════════════════
static int run_b2(Ctx& cx, const char* src08, const char* src1s,
                  const char* outj) {
  Json J;
  J.open();
  double c0[6] = {0, 0, 0, 0, 0, 0};
  double cp0[kNDof];
  cx.dmap.control_points(c0, cp0);
  const auto f0b = cx.formants2(cp0);
  J.num("base_F1", f0b.first);
  J.num("base_F2", f0b.second);

  // G1 forbidden columns exactly zero + bit-identical geometry
  const double fsum = cx.dmap.forbidden_col_abs_sum();
  bool eq = true;
  for (int j : {2, 5}) {
    double c[6] = {0, 0, 0, 0, 0, 0};
    c[j] = 0.7;
    double cp[kNDof];
    cx.dmap.control_points(c, cp);
    eq = eq && std::memcmp(cp, cp0, sizeof cp) == 0;
  }
  J.num("G1_forbidden_zero", fsum);
  J.boolean("G1_geometry_bit_identical", eq);

  const double MID[6] = {0.5, 0.5, 0.5, 0.5, 0.5, 0.5};
  auto sweep = [&](int j, double lo, double hi, auto&& obs) {
    const auto x = linspace(lo, hi, 9);
    std::vector<double> y;
    for (double v : x) {
      double c[6];
      std::memcpy(c, MID, sizeof c);
      c[j] = v;
      double cp[kNDof];
      cx.dmap.control_points(c, cp);
      y.push_back(obs(cp));
    }
    return std::make_pair(x, y);
  };

  const auto [x1, y1] = sweep(0, 140.0, 260.0,
                              [&](const double* cp) { return cx.formants2(cp).first; });
  const auto [x2, y2] = sweep(1, 0.1, 0.9,
                              [&](const double* cp) { return cx.formants2(cp).second; });
  const auto [x3, y3] = sweep(3, 0.1, 0.9,
                              [&](const double* cp) { return cx.centroid_fd(cp); });
  int n8;
  const auto src8 = load_src(src08, &n8);
  std::vector<double> plat((size_t)n8), w12800(12800);
  const auto [x4, y4] = sweep(4, 0.1, 0.9, [&](const double* cp) {
    cx.render_lat(cp, src8.data(), n8, plat.data());
    return rendered_centroid(plat.data(), n8, w12800.data());
  });
  const double c_f0 = pearson(x1, y1), c_tn = pearson(x2, y2),
               c_lr = pearson(x3, y3), c_om = pearson(x4, y4);
  J.num("G2a_f0_F1_pearson", c_f0);
  J.num("G2b_tension_F2_pearson", c_tn);
  J.num("G2c_larynx_centroid_pearson", c_lr);
  J.num("G2d_omega_rendered_centroid_pearson", c_om);
  J.num("G2d_omega_spearman", spearman(x4, y4));

  // G3 end-to-end 1 s voiced render finite (all axes mid)
  int n1;
  const auto src1 = load_src(src1s, &n1);
  double cpM[kNDof];
  cx.dmap.control_points(MID, cpM);
  std::vector<double> p1((size_t)n1);
  cx.render_lat(cpM, src1.data(), n1, p1.data());
  double peak = 0.0;
  bool finite = true;
  for (double v : p1) {
    finite = finite && std::isfinite(v);
    peak = std::max(peak, std::fabs(v));
  }
  J.num("e2e_render_peak", peak);
  J.boolean("e2e_render_finite", finite);

  // W column norms (info)
  J.begin_obj("W_col_norms");
  const char* names[6] = {"f0",  "tension", "airflow",
                          "larynx", "omega", "attack"};
  for (int jj = 0; jj < 6; ++jj) {
    double s = 0.0;
    for (int i = 0; i < kNDof; ++i)
      s += cx.assets.w_direct[i][jj] * cx.assets.w_direct[i][jj];
    J.num(names[jj], std::sqrt(s));
  }
  J.end_obj();

  J.begin_obj("gates_all");
  J.boolean("G1_forbidden_zero", fsum == 0.0);
  J.boolean("G1_geometry_identical", eq);
  J.boolean("G2a_f0_F1", std::fabs(c_f0) >= 0.7);
  J.boolean("G2b_tension_F2", std::fabs(c_tn) >= 0.7);
  J.boolean("G2c_larynx_centroid", std::fabs(c_lr) >= 0.7);
  J.boolean("G2d_omega_rendered", std::fabs(c_om) >= 0.7);
  J.boolean("G3_e2e_finite", finite && std::isfinite(peak));
  J.end_obj();
  J.close();

  FILE* f = std::fopen(outj, "wb");
  std::fprintf(f, "%s\n", J.s.c_str());
  std::fclose(f);
  std::printf("%s\n", J.s.c_str());
  return 0;
}

// ═════════════════════════════════ B3 ═══════════════════════════════════════
static int run_b3(Ctx& cx, const char* src08, const char* outj) {
  Json j;
  j.open();
  const double MID[6] = {0.5, 0.5, 0.5, 0.5, 0.5, 0.5};
  const int active[4] = {0, 1, 3, 4};
  const char* axis_obs[4] = {"fd_F1", "fd_F2", "fd_centroid",
                             "rendered_centroid"};
  int n8;
  const auto src8 = load_src(src08, &n8);
  std::vector<double> plat((size_t)n8), w12800(12800);
  bool axis_pass[6] = {false, false, false, false, false, false};

  j.begin_obj("axes");
  for (int a = 0; a < 4; ++a) {
    const int jj = active[a];
    const auto x = (jj == 0) ? linspace(140.0, 260.0, 20)
                             : linspace(0.0, 1.0, 20);
    std::vector<double> o1, o2, o3, o4;
    for (double v : x) {
      double c[6];
      std::memcpy(c, MID, sizeof c);
      c[jj] = v;
      double cp[kNDof];
      cx.dmap.control_points(c, cp);
      const auto pr = cx.formants2(cp);
      o1.push_back(pr.first);
      o2.push_back(pr.second);
      o3.push_back(cx.centroid_fd(cp));
      cx.render_lat(cp, src8.data(), n8, plat.data());
      o4.push_back(rendered_centroid(plat.data(), n8, w12800.data()));
    }
    const std::vector<double>* own[4] = {&o1, &o2, &o3, &o4};
    const std::vector<double>& y = *own[a];
    const double rho = spearman(x, y);
    const double flips = local_nonmono(y);
    const bool pass = std::fabs(rho) >= 0.95 && flips <= 0.05;
    axis_pass[jj] = pass;
    char key[16];
    std::snprintf(key, sizeof key, "%d", jj);
    j.begin_obj(key);
    j.num("rho", rho);
    j.num("local_nonmonotonic_frac", flips);
    j.boolean("pass", pass);
    j.num("y_first", y.front());
    j.num("y_last", y.back());
    j.begin_arr("y");
    for (double v : y) j.raw(v);
    j.end_arr();
    j.begin_obj("cross");
    for (int q = 0; q < 4; ++q)
      j.num(axis_obs[q], spearman(x, *own[q]));
    j.end_obj();
    j.end_obj();
  }
  // forbidden axes: bit-identical over 0->1 sweep (others at ZERO, mirror py)
  for (int jj : {2, 5}) {
    bool identical = true;
    double c0[6] = {0, 0, 0, 0, 0, 0};
    double cp0[kNDof];
    cx.dmap.control_points(c0, cp0);
    for (double v : linspace(0.0, 1.0, 20)) {
      double c[6] = {0, 0, 0, 0, 0, 0};
      c[jj] = v;
      double cp[kNDof];
      cx.dmap.control_points(c, cp);
      identical = identical && std::memcmp(cp, cp0, sizeof cp) == 0;
    }
    axis_pass[jj] = identical;
    char key[16];
    std::snprintf(key, sizeof key, "%d", jj);
    j.begin_obj(key);
    j.boolean("flat", true);
    j.boolean("bit_identical", identical);
    j.num("rho", 0.0);
    j.num("local_nonmonotonic_frac", 0.0);
    j.boolean("pass", identical);
    j.end_obj();
  }
  j.end_obj();

  j.begin_obj("gates");
  for (int q = 0; q < 6; ++q) {
    char key[24];
    std::snprintf(key, sizeof key, "B3_axis%d", q);
    j.boolean(key, axis_pass[q]);
  }
  j.end_obj();
  j.close();

  FILE* f = std::fopen(outj, "wb");
  std::fprintf(f, "%s\n", j.s.c_str());
  std::fclose(f);
  std::printf("%s\n", j.s.c_str());
  return 0;
}

// ═════════════ CTRL-04: frame control-parameter streaming parity gate ═══════
static int run_frameparity(Ctx& cx, const char* src08, const char* outj) {
  Json j;
  j.open();
  int n8;
  const auto src8 = load_src(src08, &n8);
  const int n16 = 12800;                      // 0.8 s engine timeline
  const int n_frames = (n8 + kFrameLatSamples - 1) / kFrameLatSamples;

  // ── P1: constant control script — streaming vs plain offline chain ────────
  double cP1[6] = {0.5, 0.3, 0.5, 0.5, 0.5, 0.5};
  double cpP1[kNDof], areasP1[kWgNSeg], dampingP1[kWgNSeg];
  cx.dmap.control_points(cP1, cpP1);
  cx.model.forward(cpP1, areasP1, dampingP1);
  std::vector<double> off_lat((size_t)n8), off16((size_t)n16);
  {
    TractWaveguideFull wg(1, n8);
    wg.set_damping(dampingP1);
    wg.process(areasP1, nullptr, src8.data(), off_lat.data());
    resample_linear(off_lat.data(), n8, off16.data(), n16);
  }
  FrameStreamVoice voice;
  voice.prepare(&cx.assets, &cx.model, &cx.dmap, n8, n16);
  {
    ControlFrame f;
    std::memcpy(f.c, cP1, sizeof f.c);
    f.t_sample = 0;
    f.mode = FrameMode::kHold;
    voice.queue().push(f);
  }
  std::vector<double> stream16((size_t)n16,
                                std::numeric_limits<double>::quiet_NaN());
  long long got = 0;
  long long block_us_max = 0;
  for (int k = 0; k < n_frames; ++k) {
    const auto t0 = std::chrono::steady_clock::now();
    const int emit = voice.process_block(src8.data() +
                                         (size_t)k * kFrameLatSamples,
                                         stream16.data() + got,
                                         kFrame16kSamples);
    const auto t1 = std::chrono::steady_clock::now();
    block_us_max = std::max<long long>(
        block_us_max,
        std::chrono::duration_cast<std::chrono::microseconds>(t1 - t0).count());
    got += emit;
  }
  while (got < n16) {   // drain the resampler tail (end-of-stream clamping)
    const int emit = voice.process_block(src8.data(),
                                         stream16.data() + got,
                                         kFrame16kSamples);
    if (emit == 0) break;
    got += emit;
  }
  bool p1_identical = got == n16;
  long long first_diff = -1;
  for (int i = 0; i < n16 && p1_identical; ++i)
    if (std::memcmp(&stream16[i], &off16[i], sizeof(double)) != 0) {
      p1_identical = false;
      first_diff = i;
    }
  j.boolean("P1_constant_script_bit_identical", p1_identical);
  j.num("P1_first_diff_index", (double)first_diff);
  j.num("P1_block_us_max", (double)block_us_max);

  // ── P2: framed script (tension 0.1->0.9 across frames) — streaming vs
  //        offline frame-rendered reference (identical ZOH schedule) ─────────
  std::vector<double> off_lat2((size_t)n8);
  {
    TractWaveguideFull wg(1, kFrameLatSamples);
    for (int k = 0; k < n_frames; ++k) {
      const int n = std::min(kFrameLatSamples, n8 - k * kFrameLatSamples);
      const double tau = (double)k / (double)(n_frames - 1);
      double c[6] = {0.5, 0.1 + 0.8 * tau, 0.5, 0.5, 0.5, 0.5};
      double cp[kNDof], ar[kWgNSeg], dm[kWgNSeg];
      cx.dmap.control_points(c, cp);
      cx.model.forward(cp, ar, dm);
      wg.set_damping(dm);
      double blk[kFrameLatSamples];
      wg.process(ar, nullptr, src8.data() + (size_t)k * kFrameLatSamples, blk,
                 n);
      std::memcpy(off_lat2.data() + (size_t)k * kFrameLatSamples, blk,
                  sizeof(double) * n);
    }
  }
  std::vector<double> off16b((size_t)n16);
  resample_linear(off_lat2.data(), n8, off16b.data(), n16);
  FrameStreamVoice voice2;
  voice2.prepare(&cx.assets, &cx.model, &cx.dmap, n8, n16);
  for (int k = 0; k < n_frames; ++k) {
    const double tau = (double)k / (double)(n_frames - 1);
    ControlFrame f;
    for (int q = 0; q < 6; ++q) f.c[q] = 0.5;
    f.c[1] = 0.1 + 0.8 * tau;
    f.t_sample = (long long)k * kFrame16kSamples;
    f.mode = FrameMode::kHold;
    voice2.queue().push(f);
  }
  std::vector<double> stream16b((size_t)n16);
  long long got2 = 0;
  for (int k = 0; k < n_frames; ++k)
    got2 += voice2.process_block(src8.data() + (size_t)k * kFrameLatSamples,
                                 stream16b.data() + got2, kFrame16kSamples);
  while (got2 < n16) {
    const int emit = voice2.process_block(src8.data(),
                                          stream16b.data() + got2,
                                          kFrame16kSamples);
    if (emit == 0) break;
    got2 += emit;
  }
  bool p2_identical = got2 == n16 &&
      std::memcmp(stream16b.data(), off16b.data(),
                  sizeof(double) * n16) == 0;
  j.boolean("P2_framed_script_bit_identical", p2_identical);

  // ── I3: kLinearRamp interpolation — hull / endpoint-exactness ────────────
  double prev6[6] = {0.5, 0.1, 0.5, 0.5, 0.5, 0.5};
  double next6[6] = {0.5, 0.9, 0.5, 0.5, 0.5, 0.5};
  std::vector<double> series((size_t)kFrame16kSamples * 6);
  FrameStreamVoice::interp_frame_controls(prev6, next6, series.data());
  double overshoot = 0.0, end_dev = 0.0;
  for (int n = 0; n < kFrame16kSamples; ++n)
    for (int q = 0; q < 6; ++q) {
      const double v = series[(size_t)n * 6 + q];
      const double hi = std::max(prev6[q], next6[q]);
      const double lo = std::min(prev6[q], next6[q]);
      overshoot = std::max(overshoot, std::max(v - hi, lo - v));
    }
  for (int q = 0; q < 6; ++q)
    end_dev = std::max(
        end_dev, std::fabs(series[(size_t)(kFrame16kSamples - 1) * 6 + q] -
                           next6[q]));
  j.num("I3_interp_overshoot_max", overshoot);
  j.num("I3_setpoint_endpoint_dev", end_dev);

  // ── A4: zero-allocation audit across a full real-DSP streaming render ────
  FrameStreamVoice voice3;
  voice3.prepare(&cx.assets, &cx.model, &cx.dmap, n8, n16);
  {
    ControlFrame f;
    for (int q = 0; q < 6; ++q) f.c[q] = 0.5;
    f.t_sample = 0;
    f.mode = FrameMode::kHold;
    voice3.queue().push(f);
  }
  long long got3 = 0;
  const long alloc_before = g_allocs;
  for (int k = 0; k < n_frames; ++k)
    got3 += voice3.process_block(src8.data() + (size_t)k * kFrameLatSamples,
                                 stream16b.data(), kFrame16kSamples);
  while (got3 < n16) {
    const int emit = voice3.process_block(src8.data(), stream16b.data(),
                                          kFrame16kSamples);
    if (emit == 0) break;
    got3 += emit;
  }
  for (int k = 0; k < 100; ++k)   // steady-state (source-exhausted) blocks
    voice3.process_block(src8.data(), stream16b.data(), kFrame16kSamples);
  const long alloc_delta = g_allocs - alloc_before;
  j.num("A4_process_block_alloc_delta", (double)alloc_delta);

  j.begin_obj("gates_all");
  j.boolean("P1_bit_identical", p1_identical);
  j.boolean("P2_bit_identical", p2_identical);
  // 1 LSB (ulp of 1.0) tolerance per the CTRL-04 acceptance wording
  j.boolean("I3_no_overshoot",
            overshoot <= 2.220446049250313e-16 && end_dev == 0.0);
  j.boolean("A4_zero_alloc", alloc_delta == 0);
  j.end_obj();
  j.close();

  FILE* f = std::fopen(outj, "wb");
  std::fprintf(f, "%s\n", j.s.c_str());
  std::fclose(f);
  std::printf("%s\n", j.s.c_str());
  return 0;
}

int main(int argc, char** argv) {
  if (argc < 3) return 2;
  const std::string mode = argv[1];
  Ctx cx;
  cx.init(argv[2]);
  if (mode == "b1" && argc == 5) return run_b1(cx, argv[3], argv[4]);
  if (mode == "b2" && argc == 6) return run_b2(cx, argv[3], argv[4], argv[5]);
  if (mode == "b3" && argc == 5) return run_b3(cx, argv[3], argv[4]);
  if (mode == "frameparity" && argc == 5)
    return run_frameparity(cx, argv[3], argv[4]);
  if (mode == "detrender" && argc == 5) {
    int n1;
    const auto src1 = load_src(argv[3], &n1);
    double c7[6] = {0, 0.7, 0, 0, 0, 0};
    double cp7[kNDof];
    cx.head.control_points(c7, cp7);
    std::vector<double> p1((size_t)n1);
    cx.render_lat(cp7, src1.data(), n1, p1.data());
    FILE* f = std::fopen(argv[4], "wb");
    std::fwrite(p1.data(), 8, p1.size(), f);
    std::fclose(f);
    return 0;
  }
  return 2;
}
