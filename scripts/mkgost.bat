@echo off
setlocal
set "MKGOST_PYTHON=%~dp0..\.venv\Scripts\python.exe"
if not exist "%MKGOST_PYTHON%" (
  echo Run scripts\install.bat first.
  exit /b 2
)
"%MKGOST_PYTHON%" -X utf8 "%~dp0..\src\main.py" %*
exit /b %errorlevel%
