@echo off
cd /d "%~dp0"
title NovaPulse Ultimate
"runtime\python.exe" dashboard.py
if errorlevel 1 pause
