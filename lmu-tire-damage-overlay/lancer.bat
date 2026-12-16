@echo off
cd /d "%~dp0"
py papabinz_pneus_lmu.py
if errorlevel 1 pause
