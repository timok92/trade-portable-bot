# -*- coding: utf-8 -*-
"""JSON-логгер: одна строка — одно событие. Без зависимостей."""
from __future__ import annotations
import json, uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOGS = ROOT / "logs"
RUN_ID = uuid.uuid4().hex[:12]


def log(event: str, **fields) -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "run_id": RUN_ID, "event": event}
    rec.update(fields)
    with (LOGS / "app.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
