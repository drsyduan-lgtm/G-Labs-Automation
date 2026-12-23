@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0lam-video.ps1" %*
pause
