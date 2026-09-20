@echo off
rem DSS Voice plugin build (MSVC + JUCE 8 CMake). Usage:
rem   build_plugin.bat configure
rem   build_plugin.bat build
rem   build_plugin.bat test
setlocal
call "D:\Applications\VisualStudio\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
set PATH=D:\Applications\miniconda3\Scripts;%PATH%
cd /d "%~dp0"
if /i "%1"=="configure" (
  cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
  goto :end
)
if /i "%1"=="build" (
  cmake --build build --config Release --target DssVoice DssVoiceHostTest
  goto :end
)
if /i "%1"=="test" (
  build\DssVoiceHostTest_artefacts\Release\DssVoiceHostTest.exe host_gate.json
  goto :end
)
echo usage: build_plugin.bat [configure^|build^|test]
:end
endlocal
