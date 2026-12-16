@echo off
chcp 65001 >nul
echo Installing the modules for PapaBinZ Tire/Damage Overlay...
py -m pip install --upgrade pyirsdk pyttsx3 pyyaml
if errorlevel 1 (
  echo.
  echo ERROR: Python was not found. Install it from python.org and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
echo.
echo Done. Run demo.bat to try it, or lancer.bat with iRacing.
pause
