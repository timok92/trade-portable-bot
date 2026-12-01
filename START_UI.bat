@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONPATH=%~dp0
if exist "runtime\python.exe" (
  start "" "runtime\python.exe" app\ui\server.py
) else (
  start "" py -3.12 app\ui\server.py
)
echo UI: http://127.0.0.1:8791/
