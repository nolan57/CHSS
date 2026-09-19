// ENG-L3-01 CLI: reads a raw binary input file, renders the KL oral lattice,
// writes raw f64 output. Binary layout (little-endian f64):
//   int32 B, int32 S, then B*44 areas, then B*S source samples.
// Output: B*S f64 radiated pressure samples.
// Usage: eng_l3_cpp.exe <input.bin> <output.bin>
#include <cstdint>
#include <cstdio>
#include <cstdlib>

#include "waveguide_core.h"

int main(int argc, char** argv) {
  if (argc != 3) {
    std::fprintf(stderr, "usage: %s <input.bin> <output.bin>\n", argv[0]);
    return 2;
  }
  FILE* fi = std::fopen(argv[1], "rb");
  if (!fi) { std::perror("input"); return 2; }
  int32_t B = 0, S = 0;
  if (std::fread(&B, 4, 1, fi) != 1 || std::fread(&S, 4, 1, fi) != 1 ||
      B <= 0 || S <= 0) { std::fprintf(stderr, "bad header\n"); return 2; }
  const size_t nA = static_cast<size_t>(B) * dss_eng::kWgNSeg;
  const size_t nS = static_cast<size_t>(B) * S;
  double* areas = static_cast<double*>(std::malloc(nA * 8));
  double* src = static_cast<double*>(std::malloc(nS * 8));
  double* out = static_cast<double*>(std::malloc(nS * 8));
  if (!areas || !src || !out) { std::fprintf(stderr, "oom\n"); return 2; }
  if (std::fread(areas, 8, nA, fi) != nA ||
      std::fread(src, 8, nS, fi) != nS) {
    std::fprintf(stderr, "short read\n"); return 2;
  }
  std::fclose(fi);

  dss_eng::TractWaveguideCore wg(B, S);
  wg.process(areas, src, out);

  FILE* fo = std::fopen(argv[2], "wb");
  if (!fo) { std::perror("output"); return 2; }
  std::fwrite(out, 8, nS, fo);
  std::fclose(fo);
  std::free(areas); std::free(src); std::free(out);
  return 0;
}
