@echo off
setlocal
cd /d "%~dp0"
title Instalar Elementais do Fortnite
where python >nul 2>&1
if errorlevel 1 (
  echo Python nao encontrado.
  echo Instala o Python 3 em python.org ^(marca "Add python.exe to PATH"^) e corre este ficheiro outra vez.
  start https://www.python.org/downloads/
  pause
  exit /b 1
)
if /I not "%~1"=="texto" if exist "%~dp0instalador.pyw" (
  python -c "import tkinter" >nul 2>&1
  if not errorlevel 1 (
    where pythonw >nul 2>&1
    if not errorlevel 1 (
      start "" pythonw "%~dp0instalador.pyw"
      exit /b 0
    )
  )
)
set "DEST=%LOCALAPPDATA%\Elementais"
echo.
echo === Instalar Elementais do Fortnite ===
echo Pasta de instalacao: %DEST%
echo.
if /I not "%~dp0"=="%DEST%\" (
  if not exist "%DEST%" mkdir "%DEST%"
  echo A copiar ficheiros...
  robocopy "%~dp0." "%DEST%" /E /XD pwa __pycache__ /XF config.json elementais.json perfis.json vigia.log elementais.log Instalar.bat /NFL /NDL /NJH /NJS /NP >nul
  if errorlevel 8 (
    echo Nao consegui copiar os ficheiros.
    pause
    exit /b 1
  )
)
cd /d "%DEST%"
echo A instalar o que falta ^(so demora na primeira vez^)...
python -m pip install --disable-pip-version-check -r requirements.txt
python -m pip install --disable-pip-version-check pywebview
echo A criar atalhos...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$w=New-Object -ComObject WScript.Shell; foreach($p in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))){ $s=$w.CreateShortcut($p+'\Elementais do Fortnite.lnk'); $s.TargetPath=$env:LOCALAPPDATA+'\Elementais\Elementais.bat'; $s.WindowStyle=7; $s.WorkingDirectory=$env:LOCALAPPDATA+'\Elementais'; $s.IconLocation=$env:LOCALAPPDATA+'\Elementais\icone.ico'; $s.Save() }"
echo.
echo INSTALADO.
echo - Atalho "Elementais do Fortnite" no ambiente de trabalho e no menu Iniciar.
echo - Para abrir sozinho com o Fortnite: abre o programa e usa "Abrir com o Fortnite.bat" na pasta instalada.
echo - Para desinstalar: "Desinstalar.bat" na pasta instalada.
echo.
choice /C SN /M "Abrir agora"
if errorlevel 2 exit /b 0
start "" "%DEST%\Elementais.bat"
exit /b 0
