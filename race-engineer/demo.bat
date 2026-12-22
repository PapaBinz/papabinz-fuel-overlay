@echo off
cd /d "%~dp0"
py papabinz_ingenieur.py --demo
if errorlevel 1 pause
