@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PB_PY=py"
where py >nul 2>nul || set "PB_PY=python"
where %PB_PY% >nul 2>nul || (echo Python est introuvable. Installez-le depuis python.org et cochez "Add python.exe to PATH". & pause & exit /b 1)
%PB_PY% creer_icones.py cadre
pause
