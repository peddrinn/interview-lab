@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
set "code=%errorlevel%"
if not "%code%"=="0" echo Installation failed. See README.md.
pause
exit /b %code%
