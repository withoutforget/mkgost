@echo off
setlocal
set "MKGOST_SETUP=%~dp0install.ps1"
set "MKGOST_YES="
set "MKGOST_PATH="
set "MKGOST_NO_PATH="
set "MKGOST_NO_EXAMPLE="
set "MKGOST_EXAMPLE="
:options
if "%~1"=="" goto setup
if /I "%~1"=="-Yes" (
  set "MKGOST_YES=1"
  shift
  goto options
)
if /I "%~1"=="-AddPath" (
  set "MKGOST_PATH=1"
  shift
  goto options
)
if /I "%~1"=="-NoPath" (
  set "MKGOST_NO_PATH=1"
  shift
  goto options
)
if /I "%~1"=="-NoExample" (
  set "MKGOST_NO_EXAMPLE=1"
  shift
  goto options
)
if /I "%~1"=="-Example" (
  if "%~2"=="" exit /b 2
  set "MKGOST_EXAMPLE=%~2"
  shift
  shift
  goto options
)
echo Unknown option: %~1
exit /b 2
:setup
powershell.exe -NoProfile -Command ^
 "$s=[IO.File]::ReadAllText($env:MKGOST_SETUP);" ^
 "& ([scriptblock]::Create($s))" ^
 "-Yes:([bool]$env:MKGOST_YES)" ^
 "-AddPath:([bool]$env:MKGOST_PATH)" ^
 "-NoPath:([bool]$env:MKGOST_NO_PATH)" ^
 "-NoExample:([bool]$env:MKGOST_NO_EXAMPLE)" ^
 "-Example $env:MKGOST_EXAMPLE"
exit /b %errorlevel%
