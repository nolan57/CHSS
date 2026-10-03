@echo off
rem SENT-C1..C8 minimal sentence body experiment (NOT full singing)
setlocal
call "D:\Applications\VisualStudio\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
cd /d "%~dp0"
set COMMON=/nologo /O2 /std:c++17 /W3 /utf-8 /D_CRT_SECURE_NO_WARNINGS
cl %COMMON% /fp:precise /EHsc /Fe:eng_sentence_boundary.exe eng_sentence_boundary_main.cpp
if errorlevel 1 exit /b 1
eng_sentence_boundary.exe
exit /b %ERRORLEVEL%
