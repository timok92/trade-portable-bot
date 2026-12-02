@echo off
chcp 65001 >nul
cd /d %~dp0
set PYTHONIOENCODING=utf-8
set PYTHON=%~dp0python\python.exe
if not exist "%PYTHON%" set PYTHON=python
echo ==========================================
echo   trade-portable: brain + panel + bot
echo ==========================================
"%PYTHON%" tools\ensure_up.py
echo.
echo --- checking ---
"%PYTHON%" tools\watchdog.py --once
echo.
echo Panel opens in browser: http://127.0.0.1:8791/
start "" http://127.0.0.1:8791/
echo.
echo Services keep running after this window is closed.
pause
