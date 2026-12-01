@echo off
rem trade-portable launcher. ASCII only, no logic beyond choosing python.
cd /d "%~dp0"
set "PYTHONUTF8=1"
if exist "runtime\python.exe" (
  "runtime\python.exe" tools\probe_env.py --brief
  goto :eof
)
where py >nul 2>nul
if %errorlevel%==0 (
  py -3.12 tools\probe_env.py --brief
  goto :eof
)
python tools\probe_env.py --brief
