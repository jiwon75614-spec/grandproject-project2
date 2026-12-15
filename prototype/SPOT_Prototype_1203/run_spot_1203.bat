@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0..\SPOT\.py313\python.exe"
if not exist "%PY%" (
  echo [SPOT] Python not found: ..\SPOT\.py313\python.exe
  pause
  exit /b 1
)
"%PY%" -c "import edge_tts, serial, miniaudio" >nul 2>&1
if errorlevel 1 (
  echo [SPOT] Installing voice tools ^(edge-tts, pyserial, miniaudio^)...
  "%PY%" -m pip install -r hardware\requirements.txt
)
set "EXTRA="
if "%~1"=="" (
  if exist "%~dp0..\SPOT_Windows_Demo\AUTO_PLAY.cmd" (
    echo [SPOT] Opening website and porcupine video sync window...
    start "" "https://wander-to-wonder-seoul.gladswift1024.chatgpt.site/"
    start "SPOT porcupine video sync" cmd /c ""%~dp0..\SPOT_Windows_Demo\AUTO_PLAY.cmd""
    set "EXTRA=--interval 1"
  )
)
"%PY%" hardware\spot_bridge_1203.py --engine edge --boost 2.5 %EXTRA% %*
pause
