@echo off
cd /d "%~dp0"
py papabinz_carburant.py --demo
if errorlevel 1 pause
