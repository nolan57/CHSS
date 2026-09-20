cmake_minimum_required(VERSION 3.22)
project(DssVoicePlugin VERSION 0.1.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# JUCE 8.0.8 (source, fetched via gh-proxy from juce-framework/JUCE@8.0.8)
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/../third_party/JUCE-8.0.8"
                 juce_build)

# engine assets root (ctrl_assets.bin / ai_*.onnx / onnxruntime.dll / ...)
set(DSS_ENG_ASSET_DIR "${CMAKE_CURRENT_SOURCE_DIR}/..")

juce_add_plugin(DssVoice
    PLUGIN_MANIFEST_URL 0
    COMPANY_NAME "DSS"
    IS_SYNTH TRUE
    NEEDS_MIDI_INPUT FALSE
    NEEDS_MIDI_OUTPUT FALSE
    IS_MIDI_EFFECT FALSE
    FORMATS VST3
    VST3_CATEGORIES Synth
    PRODUCT_NAME "DSS Voice"
    COPY_PLUGIN_AFTER_BUILD FALSE)

target_sources(DssVoice PRIVATE
    Source/PluginProcessor.cpp)

target_include_directories(DssVoice PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/Source"
    "${CMAKE_CURRENT_SOURCE_DIR}/.."          # voice_engine.h / ctrl_engine.h
    "${CMAKE_CURRENT_SOURCE_DIR}/../ort_inc") # onnxruntime C++ headers

target_compile_definitions(DssVoice PUBLIC
    JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0
    JUCE_VST3_CAN_REPLACE_VST2=0
    JUCE_DISPLAY_SPLASH_SCREEN=0
    _USE_MATH_DEFINES
    DSS_ENG_ASSET_DIR="${DSS_ENG_ASSET_DIR}")

# CP936 console: force UTF-8 source interpretation (JUCE + engine headers)
target_compile_options(DssVoice PRIVATE /utf-8)

target_link_libraries(DssVoice PRIVATE
    juce::juce_audio_utils
    juce::juce_audio_processors
    PUBLIC
    juce::juce_recommended_config_flags
    juce::juce_recommended_lto_flags)

# ── headless host-level gate (instantiates the processor without a DAW) ─────
juce_add_console_app(DssVoiceHostTest PRODUCT_NAME "DssVoiceHostTest")
target_sources(DssVoiceHostTest PRIVATE Tests/HostTest.cpp)
target_include_directories(DssVoiceHostTest PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/Source"
    "${CMAKE_CURRENT_SOURCE_DIR}/.."
    "${CMAKE_CURRENT_SOURCE_DIR}/../ort_inc")
target_compile_definitions(DssVoiceHostTest PRIVATE
    JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0
    _USE_MATH_DEFINES
    DSS_ENG_ASSET_DIR="${DSS_ENG_ASSET_DIR}")
target_compile_options(DssVoiceHostTest PRIVATE /utf-8)
target_link_libraries(DssVoiceHostTest PRIVATE
    DssVoice
    juce::juce_audio_utils
    juce::juce_audio_processors
    juce::juce_recommended_config_flags)

# onnxruntime.dll must be discoverable by the host-test exe
add_custom_command(TARGET DssVoiceHostTest POST_BUILD
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
        "${DSS_ENG_ASSET_DIR}/onnxruntime.dll"
        $<TARGET_FILE_DIR:DssVoiceHostTest>)
