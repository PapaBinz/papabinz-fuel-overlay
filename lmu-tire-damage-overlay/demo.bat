@echo off
cd /d "%~dp0"
py papabinz_pneus_lmu.py --demo
if errorlevel 1 pause
