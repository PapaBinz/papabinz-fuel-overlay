@echo off
cd /d "%~dp0"
py papabinz_vent.py --demo
if errorlevel 1 pause
