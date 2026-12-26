@echo off
chcp 65001 >nul
rem PapaBinZ Radio - lancement SANS fenêtre noire. En cas de problème : erreurs.txt dans ce dossier.
cd /d "%~dp0"
set "PB_PY=py"
where py >nul 2>nul || set "PB_PY=python"
where %PB_PY% >nul 2>nul || goto pas_python
where pyw >nul 2>nul && (start "" pyw "%~dp0papabinz_radio.py" --coach & exit /b 0)
where pythonw >nul 2>nul && (start "" pythonw "%~dp0papabinz_radio.py" --coach & exit /b 0)
%PB_PY% "%~dp0papabinz_radio.py" --coach
if errorlevel 1 pause
exit /b 0

:pas_python
echo.
echo ERREUR : Python est introuvable. Installez-le depuis python.org et cochez "Add python.exe to PATH".
pause
exit /b 1
