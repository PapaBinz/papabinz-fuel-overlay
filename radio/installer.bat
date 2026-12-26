@echo off
chcp 65001 >nul
echo Installation des modules de PapaBinZ Radio...
set "PB_PY=py"
where py >nul 2>nul || set "PB_PY=python"
%PB_PY% -m pip install --upgrade pyirsdk pyyaml
if errorlevel 1 (
  echo.
  echo ERREUR : l'installation n'a pas fonctionné. Python est-il installé, et Internet branché ?
  pause
  exit /b 1
)
echo.
echo Terminé. Double-cliquez sur demo.bat pour écouter, ou lancer.bat avec iRacing.
pause
