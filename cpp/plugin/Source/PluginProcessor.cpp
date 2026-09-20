#include "PluginProcessor.h"

#include <cmath>
#include <cstdio>

DssAudioProcessor::DssAudioProcessor()
    : AudioProcessor(BusesProperties()
                         .withOutput("Output", juce::AudioChannelSet::stereo(),
                                     true)),
      apvts_(*this, nullptr, "PARAMS", makeLayout_()) {
  p_[0] = apvts_.getRawParameterValue("f0");
  p_[1] = apvts_.getRawParameterValue("tension");
  p_[2] = apvts_.getRawParameterValue("airflow");
  p_[3] = apvts_.getRawParameterValue("larynx");
  p_[4] = apvts_.getRawParameterValue("omega");
  p_[5] = apvts_.getRawParameterValue("attack");
}

DssAudioProcessor::~DssAudioProcessor() = default;

juce::AudioProcessorValueTreeState::ParameterLayout
DssAudioProcessor::makeLayout_() {
  juce::AudioProcessorValueTreeState::ParameterLayout l;
  juce::NormalisableRange<float> f0r(140.0f, 260.0f, 0.01f);
  l.add(std::make_unique<juce::AudioParameterFloat>(
      juce::ParameterID{"f0", 1}, "F0", f0r, 200.0f));
  const char* names[5] = {"tension", "airflow", "larynx", "omega", "attack"};
  for (int i = 0; i < 5; ++i)
    l.add(std::make_unique<juce::AudioParameterFloat>(
        juce::ParameterID{names[i], 1}, names[i],
        juce::NormalisableRange<float>(0.0f, 1.0f, 0.001f), 0.5f));
  return l;
}

bool DssAudioProcessor::ensure_voice_() {
  if (voice_ready_) return true;
  if (!env_) env_ = dss_eng::load_ort_env("dss_voice_plugin");
  if (!env_) return false;
  voice_ = std::make_unique<dss_eng::SynthesizerVoice>();
  // Asset paths are compile-time (experiment level): the plugin build sits
  // two levels under cpp/, assets one level under cpp/.
  const char* base = DSS_ENG_ASSET_DIR;
  static std::string p_assets = std::string(base) + "/ctrl_assets.bin";
  static std::string p_enc = std::string(base) + "/ai_enc.onnx";
  static std::string p_vel = std::string(base) + "/ai_vel.onnx";
  static std::string p_bio = std::string(base) + "/ai_bio_enc.onnx";
  static std::string p_ref = std::string(base) + "/ai_gate_ref.bin";
  static std::string p_vecs = std::string(base) + "/bio_vecs.bin";
  voice_ready_ = voice_->prepare(
      *env_, p_assets.c_str(), p_enc.c_str(), p_vel.c_str(), p_bio.c_str(),
      p_ref.c_str(), p_vecs.c_str(), kEngineBlock16, 1234,
      dss_eng::SynthesizerVoice::kDirectMap);
  return voice_ready_;
}

void DssAudioProcessor::prepareToPlay(double sampleRate,
                                      int samplesPerBlock) {
  juce::ignoreUnused(samplesPerBlock);
  host_sr_ = sampleRate > 8000.0 ? sampleRate : 48000.0;
  window_host_ = (long long)std::llround(
      (double)kEngineBlock16 * host_sr_ / 16000.0);
  if (!ensure_voice_()) return;
  voice_->reset_state();
  // (re)allocate the pipeline at the current host rate — prepare-class
  frames_.assign((size_t)(kEngineBlock16 / 160) * 6, 0.5);
  win16_.assign(kEngineBlock16, 0.0);
  win_host_.assign((size_t)window_host_, 0.0);
  const long long cap = 4 * window_host_;
  fifo_.assign((size_t)cap, 0.0);
  fifo_head_ = fifo_tail_ = 0;
  // prime two windows with the current (default) parameters
  for (int w = 0; w < 2; ++w) render_window_();
  primed_ = true;
}

void DssAudioProcessor::releaseResources() {}

bool DssAudioProcessor::isBusesLayoutSupported(
    const BusesLayout& layouts) const {
  return layouts.getMainOutputChannelSet() ==
             juce::AudioChannelSet::stereo() &&
         layouts.getMainInputChannelSet().isDisabled();
}

// one 1 s engine window: sample the 6 parameters once (ZOH over the window),
// build the 10 ms frame trajectory, render, resample 16k->host, FIFO push
void DssAudioProcessor::render_window_() {
  const int NF = kEngineBlock16 / 160;
  for (int f = 0; f < NF; ++f)
    for (int q = 0; q < 6; ++q)
      frames_[(size_t)f * 6 + q] = (double)p_[q]->load();
  voice_->processBlockFrames(frames_.data(), NF, win16_.data());
  dss_eng::resample_linear(win16_.data(), kEngineBlock16, win_host_.data(),
                           (int)window_host_);  // push into the ring (head = write, tail = read; capacity 4 windows)
  const long long cap = (long long)fifo_.size();
  for (long long i = 0; i < window_host_; ++i) {
    fifo_[(size_t)(fifo_head_ % cap)] = win_host_[(size_t)i];
    ++fifo_head_;
  }
}

void DssAudioProcessor::processBlock(juce::AudioBuffer<float>& buffer,
                                     juce::MidiBuffer& midi) {
  juce::ignoreUnused(midi);
  const int n = buffer.getNumSamples();
  float* L = buffer.getWritePointer(0);
  float* R = buffer.getNumChannels() > 1 ? buffer.getWritePointer(1) : L;
  if (!voice_ready_ || (int)fifo_.size() == 0) {
    buffer.clear();
    return;
  }
  const long long cap = (long long)fifo_.size();
  for (int i = 0; i < n; ++i) {
    if (fifo_head_ == fifo_tail_) {
      // FIFO underrun: render synchronously (experiment level; production
      // moves window renders to a worker + lock-free handoff)
      render_window_();
    }
    const double v = fifo_[(size_t)(fifo_tail_ % cap)];
    ++fifo_tail_;
    L[i] = (float)v;
    R[i] = (float)v;
  }
  // keep the FIFO above one window of headroom (demand-driven production)
  while (fifo_head_ - fifo_tail_ < window_host_)
    render_window_();
}

juce::AudioProcessorEditor* DssAudioProcessor::createEditor() {
  return new juce::GenericAudioProcessorEditor(*this);
}

void DssAudioProcessor::getStateInformation(juce::MemoryBlock& dest) {
  if (auto xml = apvts_.copyState().createXml())
    copyXmlToBinary(*xml, dest);
}

void DssAudioProcessor::setStateInformation(const void* data,
                                            int sizeInBytes) {
  if (auto xml = getXmlFromBinary(data, sizeInBytes))
    if (xml->hasTagName(apvts_.state.getType()))
      apvts_.replaceState(juce::ValueTree::fromXml(*xml));
}

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() {
  return new DssAudioProcessor();
}
