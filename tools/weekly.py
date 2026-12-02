# -*- coding: utf-8 -*-
"""Недельный прогон: paper (защиты) + A/B, затем короткий отчёт в бот.

Отчёт собирается из файлов, а не из памяти: `data/protections.json`, `data/duel.json`,
`data/state.json`. Если файла нет — так и пишем, а не показываем ноль.
"""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _load(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def run(script: str, *args: str) -> int:
    cmd = [sys.executable, str(ROOT / "tools" / script), *args]
    res = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=900)
    tail = (res.stdout or res.stderr or "").strip().splitlines()[-1:]
    print(f"{script}: код {res.returncode} · {tail[0] if tail else 'без вывода'}")
    return res.returncode


def summary_text(base: Path = ROOT) -> str:
    data_dir = Path(base) / "data"
    prot = _load(data_dir / "protections.json")
    duel = _load(data_dir / "duel.json")
    state = _load(data_dir / "state.json")
    lines = ["Недельный отчёт trade-portable"]
    if prot.get("runs"):
        lines.append(f"защиты ({prot.get('ts', '')[:16]}):")
        for setup, run_data in prot["runs"].items():
            hits = (run_data.get("protections") or {}).get("hits") or {}
            lines.append(f"  {setup}: стоп-серия {hits.get('StoplossGuard', 0)}, "
                         f"кулдаун {hits.get('CooldownPeriod', 0)}, "
                         f"ожидание {run_data.get('expectancy_R')}R")
    else:
        lines.append("защиты: отчёта нет")
    runs = duel.get("runs") or {}
    if runs:
        lines.append("A/B (прогон):")
        for setup, verdict in runs.items():
            lines.append(f"  {setup}: {verdict.get('verdict')} (diff {verdict.get('diff')}R)")
    else:
        lines.append("A/B: отчёта нет")
    if state:
        lines.append(f"цикл: equity {state.get('equity')}, "
                     f"позиций {len(state.get('positions') or [])}, "
                     f"просадка {state.get('drawdown_pct')}%")
        rep = state.get("drift_report") or {}
        lines.append(f"дрейф: наблюдений {rep.get('seen', 0)}, тревог {rep.get('alarms', 0)}")
    else:
        lines.append("цикл: состояния нет")
    return "\n".join(lines)


def send(text: str) -> bool:
    from app.bot import env
    from app.bot.client import TelegramAPI
    token, ids = env.token(), sorted(env.allowed_ids())
    if not token or not ids:
        print("бот не настроен: отчёт только в лог")
        return False
    try:
        TelegramAPI(token).send(ids[0], text)
        print("отчёт отправлен в бот")
        return True
    except Exception as exc:
        print(f"не отправлено: {type(exc).__name__}")
        return False


def main() -> int:
    bad = run("paper_run.py", "--store")
    bad += run("duel_run.py", "--store")
    text = summary_text()
    (ROOT / "logs" / "weekly-report.txt").write_text(text + "\n", encoding="utf-8")
    send(text)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
