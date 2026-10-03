@echo off
rem DSS V4.2 Runtime object model freeze smoke (C++ mirror of runtime_contract.py)
setlocal
call "D:\Applications\VisualStudio\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
cd /d "%~dp0"
set COMMON=/nologo /O2 /std:c++17 /W3 /utf-8 /D_CRT_SECURE_NO_WARNINGS
cl %COMMON% /fp:precise /EHsc /Fe:eng_runtime_object.exe eng_runtime_object_main.cpp
if errorlevel 1 exit /b 1
eng_runtime_object.exe
exit /b %ERRORLEVEL%
