@echo off
cd /d "%~dp0"
py papabinz_carburant.py
if errorlevel 1 pause
