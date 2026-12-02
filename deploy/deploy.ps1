# Одна команда: разложить бота на бесплатный хостинг, если установлен CLI.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (Get-Command flyctl -ErrorAction SilentlyContinue) {
    flyctl deploy --config deploy/fly.toml --dockerfile deploy/Dockerfile
    Write-Host "Дальше: flyctl secrets set TELEGRAM_BOT_TOKEN=... TELEGRAM_ALLOWED_IDS=..."
    exit 0
}
if (Get-Command render -ErrorAction SilentlyContinue) {
    render deploy --file deploy/render.yaml
    exit 0
}
Write-Host "CLI не найден. Варианты без сервера:"
Write-Host " 1) GitHub Actions: скопируйте deploy/.github в репозиторий и задайте секреты"
Write-Host " 2) Render/Fly: загрузите репозиторий в веб-интерфейсе (free tier)"
Write-Host " 3) Другой всегда включённый ПК: START_BOT.bat из портативного комплекта"
