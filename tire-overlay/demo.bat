@echo off
cd /d "%~dp0"
py papabinz_pneus.py --demo
if errorlevel 1 pause
