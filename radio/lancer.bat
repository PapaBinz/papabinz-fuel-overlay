@echo off
chcp 65001 >nul
rem PapaBinZ Radio - lancement SANS fenêtre noire. En cas de problème : erreurs.txt dans ce dossier.
cd /d "%~dp0"
set "PB_PY=py"
where py >nul 2>nul || set "PB_PY=python"
where %PB_PY% >nul 2>nul || goto pas_python
%PB_PY% -c "import irsdk, yaml" >nul 2>nul || goto pas_module
where pyw >nul 2>nul && (start "" pyw "%~dp0papabinz_radio.py" & exit /b 0)
where pythonw >nul 2>nul && (start "" pythonw "%~dp0papabinz_radio.py" & exit /b 0)
%PB_PY% "%~dp0papabinz_radio.py"
if errorlevel 1 pause
exit /b 0

:pas_python
echo.
echo ERREUR : Python est introuvable. Installez-le depuis python.org et cochez "Add python.exe to PATH".
pause
exit /b 1

:pas_module
echo.
echo Il manque un module : double-cliquez sur installer.bat, puis relancez lancer.bat.
pause
exit /b 1
