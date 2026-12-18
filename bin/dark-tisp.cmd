@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\dark-tisp.ps1" %*
exit /b %ERRORLEVEL%
