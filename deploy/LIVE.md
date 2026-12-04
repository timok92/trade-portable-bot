# Бот 24/7 — где живёт и как проверять (проверено 05.12.2026)

## Факты
- Адрес: `https://trade-portable-bot.onrender.com` — `/health` → `{"ok": true, "mode": "webhook"}` (200).
- Хостинг: Render, **бесплатный** план, Docker (`deploy/Dockerfile`), регион oregon.
- Репозиторий: `https://github.com/timok92/trade-portable-bot` (публичный), ветка `master`.
- Блюпринт: `render.yaml` в корне репозитория → сервис `trade-portable-bot`, ID `srv-dc88n5lg1s2s7393krj0`.
- Telegram webhook: `https://trade-portable-bot.onrender.com/tg/hook`, авторизация заголовком
  `X-Telegram-Bot-Api-Secret-Token` = `sha256("tg-hook:" + TELEGRAM_BOT_TOKEN)[:32]`.
  Секрет не хранится ни в репозитории, ни в панели: он выводится из токена бота.
- Держим «не спящим»: GitHub Actions `.github/workflows/keepalive.yml` пингует `/health` каждые 10 минут
  (Render free засыпает через 15 минут без трафика).
- Проверка живости: `curl -s https://trade-portable-bot.onrender.com/health` → `{"ok":true,...,"alerts_fired":N}`.
- Алерты проверяются на каждом входящем сообщении и на пинге `/health` (GitHub Actions, ~10 минут):
  сработавший уровень снимается и уходит сообщением в Telegram.
- Меню команд в клиенте: `python tools/bot_webhook.py --set-commands` (11 команд).

## Почему не FadeHost
На аккаунте FadeHost бесплатный слот занят ботом заявок (`orders-bot`); второй слот — $30/год.
Render бесплатен и уже отдаёт 200, поэтому бот заявок остаётся на FadeHost, а трейд-бот живёт здесь.

## Как обновить код
`git push origin master` → Render пересобирает автоматически (Blueprint sync).
Переменные окружения: панель Render → сервис → Environment (значения скрыты, менять можно только перезаписью).

## Как переставить webhook
`python tools/bot_webhook.py --set-webhook https://trade-portable-bot.onrender.com/tg/hook`
(ставит и `secret_token`).


## Переезд 05.12.2026: Vercel (основной) + Render (резерв)
- Основной адрес: `https://trade-portable-bot-s4n9.vercel.app/api/index`
  (Python-функция `serverless/api/index.py`, тот же код бота, без второй копии логики).
- Почему Vercel: Render free засыпает, а Vercel Hobby не спит; деплой из GitHub, без карты.
- Особенность: `/var/task` только для чтения — функция при старте копирует себя в `/tmp`
  и работает оттуда (иначе падало на `keys/`, `data/`).
- Секрет webhook — заголовок `X-Telegram-Bot-Api-Secret-Token` (sha256 от токена бота).
- Render остаётся резервом: `https://trade-portable-bot.onrender.com/health`.
