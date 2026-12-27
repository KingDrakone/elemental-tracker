@echo off
cd /d "%~dp0"
call "%~dp0python_auto.bat"
if errorlevel 1 (
  pause
  exit /b 1
)
python -c "import cv2, mss, numpy" >nul 2>&1
if errorlevel 1 (
  echo A instalar o que falta, so da primeira vez...
  python -m pip install -r requirements.txt
)
python iniciar.py %*
if errorlevel 1 pause
