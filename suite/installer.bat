@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "programme\cadre.py" (
  echo Decompressez d'abord tout le zip, puis recommencez depuis le dossier PapaBinZ-Suite.
  echo Please unzip everything first, then try again from the PapaBinZ-Suite folder.
  pause
  exit /b 1
)
set "PYTHONUTF8=1"
set "PB_PY=py"
where py >nul 2>nul || set "PB_PY=python"
%PB_PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 (
  echo Python est introuvable. Installez-le depuis python.org et cochez "Add python.exe to PATH".
  echo Python was not found. Install it from python.org and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
%PB_PY% programme\installer.py
pause
