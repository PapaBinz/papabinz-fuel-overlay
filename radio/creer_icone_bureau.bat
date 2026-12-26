@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PB_PY=py"
where py >nul 2>nul || set "PB_PY=python"
%PB_PY% raccourci.py
pause
