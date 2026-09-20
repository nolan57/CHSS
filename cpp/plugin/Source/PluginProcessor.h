// DSS Voice VST3 — ENG-SYS-01 plugin wrapper (experiment level).
//
// AudioProcessor hosting the proven SynthesizerVoice (voice_engine.h):
//   * APVTS: 6 control parameters mapped onto the 6D domain
//     (f0 140-260 Hz; tension/airflow/larynx/omega/attack 0-1)
//   * engine timeline: fixed 1 s windows @16 kHz (fixed ONNX shapes,
//     IoBinding-preallocated), rendered on demand into a host-rate output
//     FIFO; parameter values are sampled ONCE per window (zero-order hold
//     over the next 1 s — experiment-level latency, documented)
//   * prepareToPlay primes two windows (prepare-class allocation; the
//     steady-state processBlock is the audited zero-alloc path)
//   * state = APVTS ValueTree (host save/load round trip)
#pragma once

#define NOMINMAX
#include <atomic>
#include <memory>
#include <vector>

#include <juce_audio_processors/juce_audio_processors.h>

#include "../voice_engine.h"

class DssAudioProcessor : public juce::AudioProcessor {
 public:
  DssAudioProcessor();
  ~DssAudioProcessor() override;

  void prepareToPlay(double sampleRate, int samplesPerBlock) override;
  void releaseResources() override;
  bool isBusesLayoutSupported(const BusesLayout&) const override;
  void processBlock(juce::AudioBuffer<float>&, juce::MidiBuffer&) override;

  juce::AudioProcessorEditor* createEditor() override;
  bool hasEditor() const override { return true; }
  const juce::String getName() const override { return "DSS Voice"; }
  bool acceptsMidi() const override { return false; }
  bool producesMidi() const override { return false; }
  bool isMidiEffect() const override { return false; }
  double getTailLengthSeconds() const override { return 0.0; }
  int getNumPrograms() override { return 1; }
  int getCurrentProgram() override { return 0; }
  void setCurrentProgram(int) override {}
  const juce::String getProgramName(int) override { return "Default"; }
  void changeProgramName(int, const juce::String&) override {}
  void getStateInformation(juce::MemoryBlock& dest) override;
  void setStateInformation(const void* data, int sizeInBytes) override;

  juce::AudioProcessorValueTreeState& apvts() { return apvts_; }

  static constexpr int kEngineBlock16 = 16000;   // 1 s @ 16 kHz

 private:
  static juce::AudioProcessorValueTreeState::ParameterLayout makeLayout_();
  bool ensure_voice_();          // one-time ORT + voice init (non-RT thread)
  void render_window_();         // 1 s engine window -> host FIFO

  juce::AudioProcessorValueTreeState apvts_;
  std::atomic<float>* p_[6] = {nullptr, nullptr, nullptr, nullptr, nullptr,
                               nullptr};
  std::unique_ptr<Ort::Env> env_;
  std::unique_ptr<dss_eng::SynthesizerVoice> voice_;
  bool voice_ready_ = false;
  double host_sr_ = 48000.0;
  long long window_host_ = 48000;      // host samples per engine window

  // preallocated engine->host pipeline (all allocated in prepareToPlay)
  std::vector<double> frames_;         // 100 x 6 frame trajectory (ZOH)
  std::vector<double> win16_;          // engine window output @16 kHz
  std::vector<double> win_host_;       // resampled window @host rate
  std::vector<double> fifo_;           // host-rate output ring
  long long fifo_head_ = 0, fifo_tail_ = 0;   // absolute indices
  bool primed_ = false;

  JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(DssAudioProcessor)
};
