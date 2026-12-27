@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "moteur\pythonw.exe" goto manque
if not exist "programme\cadre.py" goto manque
"moteur\python.exe" -E -s -X utf8 programme\installer.py
pause
exit /b 0
:manque
echo Faites d'abord Extraire tout sur le zip, puis recommencez depuis le dossier PapaBinZ-Suite.
echo Please extract the whole zip first, then try again from the PapaBinZ-Suite folder.
pause
exit /b 1
