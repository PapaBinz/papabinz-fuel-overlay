@echo off
rem PapaBinZ Wind and Draft - lancement SANS fenetre noire (pythonw).
rem Cette petite fenetre se ferme toute seule en une seconde.
rem Si l'overlay a un probleme, le detail est ecrit dans erreurs.txt (dans ce dossier).
cd /d "%~dp0"

set "PB_PY=py"
where py >nul 2>nul || set "PB_PY=python"
where %PB_PY% >nul 2>nul || goto pas_python

rem Verifie les modules avant de cacher la console : sinon une erreur serait invisible.
%PB_PY% -c "import irsdk, yaml" >nul 2>nul || goto pas_module

rem Pillow sert au dessin lisse (v0.3). S'il manque, on l'installe une seule fois ;
rem sans Pillow, l'overlay marche quand meme avec le dessin de base.
%PB_PY% -c "import PIL" >nul 2>nul || (
  echo Installation unique de Pillow pour le dessin lisse... / One-time install of Pillow...
  %PB_PY% -m pip install --quiet pillow
)

where pyw >nul 2>nul && (start "" pyw "%~dp0papabinz_vent.py" & exit /b 0)
where pythonw >nul 2>nul && (start "" pythonw "%~dp0papabinz_vent.py" & exit /b 0)

rem Dernier recours : lancement normal, avec la fenetre noire.
%PB_PY% "%~dp0papabinz_vent.py"
if errorlevel 1 pause
exit /b 0

:pas_python
echo.
echo ERREUR : Python est introuvable.
echo Installez Python 3 depuis python.org et cochez "Add python.exe to PATH".
echo ERROR: Python was not found. Install it from python.org, tick "Add python.exe to PATH".
echo.
pause
exit /b 1

:pas_module
echo.
echo Il manque un module : double-cliquez d'abord sur installer.bat, puis relancez lancer.bat.
echo A module is missing: double-click installer.bat first, then run lancer.bat again.
echo.
pause
exit /b 1
