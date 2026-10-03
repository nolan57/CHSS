@echo off
rem Syllable Memory Body v0 experimental gates (NOT ABI freeze)
setlocal
call "D:\Applications\VisualStudio\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
cd /d "%~dp0"
set COMMON=/nologo /O2 /std:c++17 /W3 /utf-8 /D_CRT_SECURE_NO_WARNINGS
cl %COMMON% /fp:precise /EHsc /Fe:eng_syllable_body.exe eng_syllable_body_main.cpp
if errorlevel 1 exit /b 1
eng_syllable_body.exe
exit /b %ERRORLEVEL%
