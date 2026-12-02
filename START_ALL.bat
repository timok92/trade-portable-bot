@echo off
cd /d %~dp0
set PYTHON=%~dp0python\python.exe
if not exist "%PYTHON%" set PYTHON=python
echo [1/3] мозг...
powershell -NoProfile -Command "try{(New-Object Net.Sockets.TcpClient).Connect('127.0.0.1',8790)}catch{exit 1}" >nul 2>&1
if errorlevel 1 (
  start "" /min llama\llama-server.exe -m models/Huihui-Qwen3-8B-abliterated-v2.Q4_K_S.gguf --host 127.0.0.1 --port 8790 -c 8192 -ngl 99 --no-webui
) else (
  echo      уже запущен
)
echo [2/3] панель...
powershell -NoProfile -Command "try{(New-Object Net.Sockets.TcpClient).Connect('127.0.0.1',8791)}catch{exit 1}" >nul 2>&1
if errorlevel 1 (
  start "" "%PYTHON%" app\ui\server.py
) else (
  echo      уже запущена
)
echo [3/3] бот...
start "" "%PYTHON%" app\bot\run.py
echo Готово: http://127.0.0.1:8791/
ping -n 4 127.0.0.1 >nul
