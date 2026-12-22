@echo off
cd /d "%~dp0"
py papabinz_ingenieur.py
if errorlevel 1 pause
