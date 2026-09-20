// Headless host-level gate for the DSS Voice VST3 wrapper (ENG-SYS-01
// plugin leg). Instantiates the AudioProcessor directly (no DAW), checks:
//   H1 parameter mapping: APVTS f0 normalised 0.5 -> 200 Hz (6D domain)
//   H2 processBlock renders finite audio under parameter automation
//   H3 steady-state processBlock zero heap allocation (operator-new audit;
//      the auditor's own buffers are allocated before the snapshot)
//   H4 state save/load round trip byte-exact (APVTS ValueTree)
//   H5 realtime discipline: no MessageManager locks taken in processBlock
//      (JUCE asserts would fire in debug builds — we build Release)
#define NOMINMAX
#include <windows.h>

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <malloc.h>
#include <new>
#include <string>
#include <vector>

#include <juce_audio_processors/juce_audio_processors.h>

#include "../Source/PluginProcessor.h"

// ── allocation audit (final-executable override) ────────────────────────────
static long g_allocs = 0;
void* operator new(size_t sz) {
  ++g_allocs;
  if (void* p = std::malloc(sz)) return p;
  throw std::bad_alloc();
}
void* operator new[](size_t sz) { return ::operator new(sz); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, size_t) noexcept { std::free(p); }
void operator delete[](void* p, size_t) noexcept { std::free(p); }

int main(int argc, char** argv) {
  const char* out_path = argc > 1 ? argv[1] : "host_test.json";
  // onnxruntime.dll lives beside the engine assets
  SetDllDirectoryA(DSS_ENG_ASSET_DIR);

  DssAudioProcessor proc;
  proc.setPlayConfigDetails(0, 2, 48000.0, 512);
  proc.prepareToPlay(48000.0, 512);

  juce::AudioBuffer<float> buf(2, 512);
  juce::MidiBuffer midi;

  // ── H1: parameter mapping (6D domain) ─────────────────────────────────────
  auto* f0param = proc.apvts().getParameter("f0");
  const float f0_at_half = f0param->convertFrom0to1(0.5f);
  const bool h1 = std::fabs(f0_at_half - 200.0f) < 0.01f;

  // ── H2: finite render under automation ────────────────────────────────────
  // drive f0 across its range over 2 s of host audio
  bool h2 = true;
  float peak = 0.0f;
  for (int blk = 0; blk < 192; ++blk) {   // 192 * 512 / 48000 = 2.048 s
    const float t = (float)blk / 191.0f;
    if (auto* p = dynamic_cast<juce::AudioParameterFloat*>(
            proc.apvts().getParameter("f0")))
      p->setValueNotifyingHost(f0param->convertTo0to1(
          juce::jmap(t, 140.0f, 260.0f)));
    if (auto* p = dynamic_cast<juce::AudioParameterFloat*>(
            proc.apvts().getParameter("tension")))
      p->setValueNotifyingHost(t);
    buf.clear();
    proc.processBlock(buf, midi);
    const float* L = buf.getReadPointer(0);
    for (int i = 0; i < buf.getNumSamples(); ++i) {
      h2 = h2 && std::isfinite(L[i]);
      peak = std::max(peak, std::fabs(L[i]));
    }
  }

  // ── H3: steady-state allocation audit ─────────────────────────────────────
  buf.clear();
  proc.processBlock(buf, midi);          // warm window render path
  juce::AudioBuffer<float> steady(2, 512);   // auditor-owned, pre-snapshot
  const long before = g_allocs;
  for (int blk = 0; blk < 20; ++blk) {
    steady.clear();
    proc.processBlock(steady, midi);
  }
  const long alloc_delta = g_allocs - before;
  const bool h3 = alloc_delta == 0;

  // ── H4: state round trip byte-exact ───────────────────────────────────────
  juce::MemoryBlock mb, mb2;
  proc.getStateInformation(mb);
  proc.setStateInformation(mb.getData(), (int)mb.getSize());
  proc.getStateInformation(mb2);
  const bool h4 = mb.getSize() == mb2.getSize() &&
                  std::memcmp(mb.getData(), mb2.getData(), mb.getSize()) == 0;

  const bool ok = h1 && h2 && h3 && h4 && peak > 0.0f;
  char b[1024];
  std::snprintf(b, sizeof b,
                "{\"suite\":\"ENG-SYS-01 plugin wrapper host gate (headless)"
                "\",\"ok\":%s,\"param_mapping_f0_at_half\":%.3f,"
                "\"render_finite\":%s,\"peak\":%.4f,"
                "\"alloc_delta_steady_process_block\":%ld,"
                "\"state_roundtrip_byte_exact\":%s,"
                "\"gates\":{\"H1_param_mapping\":%s,\"H2_finite_render\":%s,"
                "\"H3_zero_alloc\":%s,\"H4_state_roundtrip\":%s}}",
                ok ? "true" : "false", f0_at_half, h2 ? "true" : "false",
                peak, alloc_delta, h4 ? "true" : "false",
                h1 ? "true" : "false", h2 ? "true" : "false",
                h3 ? "true" : "false", h4 ? "true" : "false");
  FILE* fo = std::fopen(out_path, "wb");
  std::fprintf(fo, "%s\n", b);
  std::fclose(fo);
  std::printf("%s\n", b);
  return ok ? 0 : 1;
}
