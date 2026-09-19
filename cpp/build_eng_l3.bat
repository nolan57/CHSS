@echo off
rem ENG-L3-01 dual build (C++ checklist D1/D3). MSVC via vcvars64.
rem   build_eng_l3.bat parity  -> /O2 /fp:precise (no FMA contraction; parity)
rem   build_eng_l3.bat fast    -> /O2 /fp:fast /arch:AVX2 (FMA allowed)
rem   build_eng_l3.bat both
setlocal
call "D:\Applications\VisualStudio\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
cd /d "%~dp0"
set SRC=eng_l3_main.cpp
if /i "%1"=="parity" goto :parity
if /i "%1"=="fast"   goto :fast
if /i "%1"=="both"   goto :parity
goto :usage

:parity
cl /nologo /O2 /std:c++17 /fp:precise /Fe:eng_l3_parity.exe %SRC%
if /i "%1"=="both" goto :fast
goto :end

:fast
cl /nologo /O2 /std:c++17 /fp:fast /arch:AVX2 /Fe:eng_l3_fast.exe %SRC%
goto :end

:usage
echo usage: build_eng_l3.bat [parity^|fast^|both]
:end
endlocal
