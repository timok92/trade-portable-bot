@echo off
cd /d %~dp0
start "" /min llama\llama-server.exe -m models/Huihui-Qwen3-8B-abliterated-v2.Q4_K_S.gguf --host 127.0.0.1 --port 8790 -c 8192 -ngl 99 --no-webui
