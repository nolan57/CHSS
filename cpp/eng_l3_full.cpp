// ENG-L3-02/03/04/05 CLI. Modes:
//   basis <n_ctrl> <n_eval> <out.bin>
//   render <in.bin> <out.bin>      (int32 B,S,flags; areas; damping?; nasal?; src)
//   render16k <in.bin> <out.bin>   (int32 B,n16,nlat,flags; areas; damping?; nasal?; u_g)
//   bench_mt <B> <S> <threads> <out.bin>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#include "l3_engine.h"

static double now_s() {
  return std::chrono::duration<double>(
      std::chrono::steady_clock::now().time_since_epoch()).count();
}

int main(int argc, char** argv) {
  if (argc < 2) return 2;
  const std::string mode = argv[1];

  if (mode == "basis") {
    const int nc = std::atoi(argv[2]), ne = std::atoi(argv[3]);
    std::vector<double> m((size_t)ne * nc);
    dss_eng::bspline_matrix(nc, ne, 3, m.data());
    FILE* f = std::fopen(argv[4], "wb");
    std::fwrite(m.data(), 8, m.size(), f);
    std::fclose(f);
    return 0;
  }

  if (mode == "bench_mt") {
    const int B = std::atoi(argv[2]), S = std::atoi(argv[3]),
              NT = std::atoi(argv[4]);
    std::vector<double> a((size_t)B * 44, 3.0e-4), src((size_t)B * S, 0.0),
        out((size_t)B * S);
    dss_eng::TractWaveguideFull wg(B, S);
    const double t0 = now_s();
    wg.process_mt(a.data(), nullptr, src.data(), out.data(), NT);
    const double t1 = now_s();
    std::printf("{\"B\":%d,\"S\":%d,\"threads\":%d,\"wall_s\":%.4f}\n",
                B, S, NT, t1 - t0);
    FILE* fo = std::fopen(argv[5], "wb");
    std::fwrite(out.data(), 8, out.size(), fo);
    std::fclose(fo);
    return 0;
  }

  FILE* fi = std::fopen(argv[2], "rb");
  if (!fi) { std::perror("in"); return 2; }

  if (mode == "render") {
    int32_t B, S, fl;
    std::fread(&B, 4, 1, fi); std::fread(&S, 4, 1, fi);
    std::fread(&fl, 4, 1, fi);
    const bool has_d = fl & 1, has_n = fl & 2;
    const size_t nA = (size_t)B * 44, nS = (size_t)B * S;
    std::vector<double> a(nA), d(has_d ? nA : 0),
        na(has_n ? (size_t)B * 28 : 0), src(nS), out(nS);
    std::fread(a.data(), 8, nA, fi);
    if (has_d) std::fread(d.data(), 8, nA, fi);
    if (has_n) std::fread(na.data(), 8, (size_t)B * 28, fi);
    std::fread(src.data(), 8, nS, fi);
    std::fclose(fi);
    dss_eng::TractWaveguideFull wg(B, S);
    if (has_d) wg.set_damping(d.data());
    wg.process(a.data(), has_n ? na.data() : nullptr, src.data(),
               out.data());
    FILE* fo = std::fopen(argv[3], "wb");
    std::fwrite(out.data(), 8, nS, fo);
    std::fclose(fo);
    return 0;
  }

  if (mode == "render16k") {
    int32_t B, n16, nlat, fl;
    std::fread(&B, 4, 1, fi); std::fread(&n16, 4, 1, fi);
    std::fread(&nlat, 4, 1, fi); std::fread(&fl, 4, 1, fi);
    const bool has_d = fl & 1, has_n = fl & 2;
    std::vector<double> a((size_t)B * 44),
        d(has_d ? (size_t)B * 44 : 0),
        na(has_n ? (size_t)B * 28 : 0), ug((size_t)B * n16);
    std::fread(a.data(), 8, (size_t)B * 44, fi);
    if (has_d) std::fread(d.data(), 8, (size_t)B * 44, fi);
    if (has_n) std::fread(na.data(), 8, (size_t)B * 28, fi);
    std::fread(ug.data(), 8, (size_t)B * n16, fi);
    std::fclose(fi);
    std::vector<double> ulat((size_t)B * nlat), plat((size_t)B * nlat),
        out((size_t)B * n16);
    dss_eng::lf_to_lattice(ug.data(), B, n16, nlat, 5e-4, ulat.data());
    dss_eng::TractWaveguideFull wg(B, nlat);
    if (has_d) wg.set_damping(d.data());
    wg.process(a.data(), has_n ? na.data() : nullptr, ulat.data(),
               plat.data());
    for (int i = 0; i < B; ++i)
      dss_eng::resample_linear(plat.data() + (size_t)i * nlat, nlat,
                               out.data() + (size_t)i * n16, n16);
    FILE* fo = std::fopen(argv[3], "wb");
    std::fwrite(out.data(), 8, out.size(), fo);
    std::fclose(fo);
    return 0;
  }
  return 2;
}
