@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
if exist "runtime\python.exe" (
  start "" /b "runtime\python.exe" app\bot\run.py > logs\bot.out 2>&1
) else (
  start "" /b py -3.12 app\bot\run.py > logs\bot.out 2>&1
)
echo bot started, log: logs\bot.out
