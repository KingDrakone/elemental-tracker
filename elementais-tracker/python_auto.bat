@echo off
rem Garante que o Python existe neste PC. Se faltar, instala-o sozinho (sem administrador, so da primeira vez).
rem Uso:  call "%~dp0python_auto.bat"   (devolve errorlevel 1 se nao conseguiu)
python -c "import sys" >nul 2>&1
if not errorlevel 1 exit /b 0
set "PYV=3.12.8"
set "PYD=%LOCALAPPDATA%\Programs\Python\Python312"
if exist "%PYD%\python.exe" goto :caminho
echo.
echo O Python ainda nao esta instalado neste PC.
echo A instalar o Python automaticamente (so da primeira vez; pode demorar 1 a 2 minutos)...
set "PYEXE=%TEMP%\python-%PYV%-amd64.exe"
del "%PYEXE%" >nul 2>&1
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; try { Invoke-WebRequest -UseBasicParsing 'https://www.python.org/ftp/python/%PYV%/python-%PYV%-amd64.exe' -OutFile '%PYEXE%' } catch { exit 1 }" >nul 2>&1
if exist "%PYEXE%" (
  "%PYEXE%" /passive InstallAllUsers=0 PrependPath=1 Include_test=0 Include_launcher=0 Include_tcltk=1 Include_pip=1 Shortcuts=0
  del "%PYEXE%" >nul 2>&1
) else (
  where winget >nul 2>&1
  if not errorlevel 1 winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
)
:caminho
set "PATH=%PYD%;%PYD%\Scripts;%PATH%"
python -c "import sys" >nul 2>&1
if errorlevel 1 (
  echo.
  echo Nao consegui instalar o Python sozinho. Verifica a ligacao a internet e corre este ficheiro outra vez,
  echo ou instala o Python 3 em python.org ^(marca "Add python.exe to PATH"^).
  exit /b 1
)
echo Python instalado.
exit /b 0
