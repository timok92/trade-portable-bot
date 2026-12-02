# Где развернуть бота 24/7 (без вашего ПК)

## Вариант A. Render (free) — 4 клика
1. https://render.com → Sign up (email/GitHub).
2. New → **Blueprint** → выберите репозиторий с этим проектом (файл `deploy/render.yaml`).
3. В Environment задайте `TELEGRAM_BOT_TOKEN` и `TELEGRAM_ALLOWED_IDS` (ваш chat id).
4. После деплоя: Shell → `python tools/bot_webhook.py --set-webhook https://<имя>.onrender.com/tg/<BOT_WEBHOOK_SECRET>`
Проверка: `https://<имя>.onrender.com/health` → `{"ok": true, "mode": "webhook"}`.

## Вариант B. Koyeb (free)
1. https://app.koyeb.com → Sign up.
2. Create Service → Docker → репозиторий, Dockerfile: `deploy/Dockerfile`.
3. Env: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_IDS`, `BOT_WEBHOOK_SECRET`.
4. Тот же `--set-webhook` на ваш URL.

## Вариант C. GitHub Actions (без сервера, ответы раз в 5 минут)
1. Создайте репозиторий, залейте проект.
2. Скопируйте `deploy/.github/workflows/bot-cron.yml` в `.github/workflows/`.
3. Settings → Secrets → `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_IDS`.
4. Вкладка Actions → bot-cron → Enable workflow.

## Вариант D. Свой сервер по SSH
`scp -r trade-portable user@host:~/ && ssh user@host 'cd trade-portable && TELEGRAM_BOT_TOKEN=... python tools/bot_webhook.py --set-webhook https://ваш-домен/tg/secret'`

## Почему без аккаунта нельзя
Процесс должен исполняться на машине, которая включена. Пока ПК выключен — это чужая машина (хостинг). Любой хостинг требует аккаунт; без него физически негде запустить код.
