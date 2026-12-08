@echo off
setlocal
title Desinstalar Elementais do Fortnite
set "DEST=%LOCALAPPDATA%\Elementais"
echo Isto remove os atalhos, o arranque com o Fortnite e a pasta "%DEST%"
echo ^(o progresso guardado na pagina do navegador nao e apagado^).
choice /C SN /M "Continuar"
if errorlevel 2 exit /b 0
powershell -NoProfile -ExecutionPolicy Bypass -Command "foreach($p in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))){ Remove-Item -ErrorAction SilentlyContinue ($p+'\Elementais do Fortnite.lnk') }"
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Elementais Vigia.vbs" >nul 2>&1
taskkill /F /IM pythonw.exe >nul 2>&1
start "" /min cmd /c "timeout /t 3 /nobreak >nul & rmdir /s /q "%DEST%""
echo Removido.
timeout /t 2 /nobreak >nul
exit /b 0
