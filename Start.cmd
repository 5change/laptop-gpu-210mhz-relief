@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where python.exe >nul 2>&1
if errorlevel 1 goto launcher
python -B -m watch210
if errorlevel 1 goto failed
exit /b 0
:launcher
py -3 -B -m watch210
if not errorlevel 1 exit /b 0
:failed
echo Please install Python 3.10+ with Tk and check README.md
pause
exit /b 1
