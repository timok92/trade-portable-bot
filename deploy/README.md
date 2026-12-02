# Бот 24/7 (без ПК)

Два режима:
- `app/bot/run.py` — long polling на ПК (нужен включённый компьютер);
- `tools/bot_webhook.py` — webhook на бесплатном хостинге: Telegram сам присылает апдейты, ПК не нужен.

## Render (бесплатный план)
1. Залейте репозиторий на GitHub.
2. Render → New → Blueprint → выберите `deploy/render.yaml`.
3. В Environment задайте `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_IDS` (ваш chat id).
4. После деплоя откройте Shell и выполните:
   `python tools/bot_webhook.py --set-webhook https://<ваш-сервис>.onrender.com/tg/<BOT_WEBHOOK_SECRET>`
5. Проверка: `GET https://<сервис>.onrender.com/health` → `{"ok": true, "mode": "webhook"}`.

## Fly.io
`fly launch --dockerfile deploy/Dockerfile`, затем `fly secrets set TELEGRAM_BOT_TOKEN=... TELEGRAM_ALLOWED_IDS=... BOT_WEBHOOK_SECRET=...`,
и `--set-webhook https://<app>.fly.dev/tg/<secret>`.

## Что бот умеет без ПК
`/status`, `/help`, `/id`, `/learn`, `/calib`, `/news`, `/ai` — отвечают из своей базы.
Торговые команды (`/cycle`, `/protections`, `/why`) требуют локальный ПК: если данные устарели,
бот пишет «сервер офлайн» — без подмены старыми цифрами.
