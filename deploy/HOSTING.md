# Бот 24/7 — прямые ссылки и точные шаги

## Render (проще всего, free)
Сайт: https://render.com → кнопка **Get Started** → регистрация по e-mail или GitHub.
1. https://dashboard.render.com/select-repo?type=blueprint — выбрать репозиторий проекта (там есть `deploy/render.yaml`).
2. Blueprint создаст сервис `trade-portable-bot`; откроется **Environment**: добавить
   `TELEGRAM_BOT_TOKEN` = токен бота, `TELEGRAM_ALLOWED_IDS` = ваш chat id (узнать: https://api.telegram.org/bot<TOKEN>/getUpdates).
3. Нажать **Deploy Blueprint**. Ждать статус **Live**.
4. Открыть https://dashboard.render.com → ваш сервис → **Shell** и выполнить:
   `python tools/bot_webhook.py --set-webhook https://<имя-сервиса>.onrender.com/tg/<BOT_WEBHOOK_SECRET>`
   (секрет сгенерирован в Environment).
5. Проверка: открыть `https://<имя-сервиса>.onrender.com/health` → `{"ok": true, "mode": "webhook"}`.

## Koyeb (free, без карты)
Сайт: https://app.koyeb.com → **Sign up**.
1. https://app.koyeb.com/services/new → **Docker** → GitHub → выбрать репозиторий.
2. Dockerfile path: `deploy/Dockerfile`. Port: **8080**. Instance: **Free**.
3. Environment: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_IDS`, `BOT_WEBHOOK_SECRET`.
4. Deploy. Затем тот же `--set-webhook` на выданный домен `https://<app>.koyeb.app/tg/<secret>`.

## Fly.io (free allowance)
Установка CLI: https://fly.io/docs/flyctl/install/
```
flyctl auth signup
flyctl apps create trade-portable-bot
flyctl deploy --config deploy/fly.toml --dockerfile deploy/Dockerfile
flyctl secrets set TELEGRAM_BOT_TOKEN=... TELEGRAM_ALLOWED_IDS=...
flyctl ssh console -C "python tools/bot_webhook.py --set-webhook https://trade-portable-bot.fly.dev/tg/<secret>"
```

## GitHub Actions (без сервера, ответ раз в 5 минут)
Документация: https://docs.github.com/actions/quickstart
1. Создать репозиторий, залить проект (или `gh repo create`).
2. Скопировать `deploy/.github/workflows/bot-cron.yml` в `.github/workflows/`.
3. https://github.com/<user>/<repo>/settings/secrets/actions → **New repository secret**:
   `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_IDS`.
4. https://github.com/<user>/<repo>/actions → выбрать **bot-cron** → **Enable workflow**.

## PythonAnywhere (free, веб-форма)
https://www.pythonanywhere.com → **Start running in our cloud** → Free.
1. **Files** → Upload files (или `git clone`), **Consoles** → Bash: `python3 tools/bot_webhook.py --port 8080`.
2. **Web** → Add a new web app → **Manual configuration** → Python 3.12 → WSGI не нужен: используйте Always-on task
   (Free-план: задача «каждые 24 ч») либо вебхук на Web app URL.

## Почему нужен аккаунт
Код должен исполняться на машине, которая включена. Когда ПК выключен, единственный вариант — чужая машина (хостинг), а любой хостинг выдаёт адрес только после регистрации.
