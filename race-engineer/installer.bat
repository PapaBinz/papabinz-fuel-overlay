@echo off
chcp 65001 >nul
echo Installation des modules pour PapaBinZ Race Engineer...
py -m pip install --upgrade pyirsdk pyyaml
if errorlevel 1 (
  echo.
  echo ERREUR : Python est introuvable. Installez-le depuis python.org en cochant "Add python.exe to PATH".
  pause
  exit /b 1
)
echo.
echo Installation terminee. Lancez demo.bat pour essayer, ou lancer.bat avec iRacing.
pause
