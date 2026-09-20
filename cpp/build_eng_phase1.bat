@echo off
rem Phase-1 C++ batch build (checklist D1/D3 dual build). MSVC via vcvars64.
rem   build_eng_phase1.bat parity|fast|both
setlocal
call "D:\Applications\VisualStudio\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
cd /d "%~dp0"
set COMMON=/nologo /O2 /std:c++17 /W3 /utf-8 /D_CRT_SECURE_NO_WARNINGS
set SRC_CTRL=eng_ctrl_main.cpp
set SRC_L306=eng_l3_06_main.cpp
set SRC_FDTD=fdtd_webster.cpp
set SRC_BENCH=eng_sys03_bench.cpp
set SRC_AI03=eng_ai03_main.cpp
set SRC_VOICE=eng_voice_main.cpp
if /i "%1"=="parity" goto :parity
if /i "%1"=="fast"   goto :fast
if /i "%1"=="both"   goto :parity
goto :usage

:parity
cl %COMMON% /fp:precise /Fe:eng_ctrl_p.exe %SRC_CTRL%
if errorlevel 1 goto :err
cl %COMMON% /fp:precise /Fe:eng_l306_p.exe %SRC_L306%
if errorlevel 1 goto :err
cl %COMMON% /fp:precise /Fe:fdtd_webster_p.exe %SRC_FDTD%
if errorlevel 1 goto :err
cl %COMMON% /fp:precise /Fe:eng_sys03_p.exe %SRC_BENCH% psapi.lib
if errorlevel 1 goto :err
cl %COMMON% /fp:precise /Fe:eng_ai03_p.exe %SRC_AI03%
if errorlevel 1 goto :err
cl %COMMON% /fp:precise /EHsc /I ort_inc /Fe:eng_voice_p.exe %SRC_VOICE% psapi.lib
if errorlevel 1 goto :err
if /i "%1"=="both" goto :fast
goto :end

:fast
cl %COMMON% /fp:fast /arch:AVX2 /Fe:eng_ctrl_f.exe %SRC_CTRL%
if errorlevel 1 goto :err
cl %COMMON% /fp:fast /arch:AVX2 /Fe:eng_l306_f.exe %SRC_L306%
if errorlevel 1 goto :err
cl %COMMON% /fp:fast /arch:AVX2 /Fe:fdtd_webster_f.exe %SRC_FDTD%
if errorlevel 1 goto :err
cl %COMMON% /fp:fast /arch:AVX2 /Fe:eng_sys03_f.exe %SRC_BENCH% psapi.lib
if errorlevel 1 goto :err
cl %COMMON% /fp:fast /arch:AVX2 /Fe:eng_ai03_f.exe %SRC_AI03%
if errorlevel 1 goto :err
cl %COMMON% /fp:fast /arch:AVX2 /EHsc /I ort_inc /Fe:eng_voice_f.exe %SRC_VOICE% psapi.lib
if errorlevel 1 goto :err
goto :end

:usage
echo usage: build_eng_phase1.bat [parity^|fast^|both]
goto :end
:err
echo BUILD FAILED (%1)
exit /b 1
:end
endlocal
