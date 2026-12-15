@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0..\..\SPOT\.py313\python.exe"
if not exist "%PY%" (
  echo [SPOT] Python not found: ..\..\SPOT\.py313\python.exe
  pause
  exit /b 1
)
"%PY%" spot_looplog.py --engine edge --boost 2.5 %*
pause
