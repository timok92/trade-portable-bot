# trade-portable

Переносимое трейдинг-приложение. Одна папка, запуск без установки, офлайн.
Правила: числа считает код, LLM только объясняет; исход без цены не выдумывается.

## Состояние

| Этап | Статус |
|---|---|
| 0. Среда и переносимость | выполнен |
| 1. Каркас приложения | не начат |
| 2. Данные | не начат |
| 3–11 | не начаты |

## Запуск (этап 0)

```
START.bat
```
Печатает версии, RAM/VRAM, профиль железа, свободный диск. Пишет `logs/env.json`.

Проверка целостности каркаса:

```
py -3.12 tools\verify_skeleton.py
py -3.12 tools\registry.py --check
```

## Структура

```
app/        код: data, features, core, validate, llm, memory, ui
config/     app.yaml (лимиты ТЗ v4.0), profiles.yaml (calm/aggressive/paranoid)
models/     *.gguf
data/       parquet/ sqlite (в git не входит)
runtime/    embeddable Python 3.12 + site-packages
keys/       только секреты (в git не входит)
logs/       env.json и журналы
docs/skills/  карточки правил: источник, commit, лицензия, тест
tools/      probe_env.py, verify_skeleton.py, registry.py
```

## Правила

- Сторонний код не исполняется: скиллы читаем и переписываем, см. `docs/skills/registry.yaml`.
- Ключи только в `keys/` и переменных окружения.
- Лимиты риска — из ТЗ v4.0, менять только через профили.
- «Готово» = команда + число.
