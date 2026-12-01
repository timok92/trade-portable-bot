# -*- coding: utf-8 -*-
"""Long polling: offset, фильтр allowed_ids, регистрация экземпляра при старте."""
from __future__ import annotations
import json
from pathlib import Path

from app.bot import registry
from app.bot.handlers import handle
from app.core.identity import Identity

ROOT = Path(__file__).resolve().parents[2]
OFFSET = ROOT / "data" / "bot_offset.json"


class BotRunner:
    def __init__(self, api, allowed_ids=(), root: Path = ROOT) -> None:
        self.api = api
        self.allowed = set(allowed_ids)
        self.root = Path(root)
        self.offset = self._load_offset()

    def _load_offset(self) -> int | None:
        path = self.root / "data" / "bot_offset.json"
        if path.exists():
            return int(json.loads(path.read_text(encoding="utf-8")).get("offset", 0)) or None
        return None

    def _save_offset(self, offset: int) -> None:
        path = self.root / "data" / "bot_offset.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"offset": offset}), encoding="utf-8")

    def register_self(self, version: str = "0.0.0", source: str = "local") -> dict:
        ident = Identity(self.root).ensure()
        return registry.register(ident["instance_id"], version, source,
                                 path=self.root / "data" / "instances.json")

    def poll_once(self) -> int:
        updates = self.api.get_updates(self.offset, timeout=0)
        for upd in updates:
            self.offset = upd["update_id"] + 1
            chat_id = (upd.get("message") or {}).get("chat", {}).get("id")
            if chat_id is None:
                continue
            if self.allowed and chat_id not in self.allowed:
                continue
            reply = handle(upd)
            if reply:
                self.api.send(chat_id, reply)
        if updates:
            self._save_offset(self.offset)
        return len(updates)


def main() -> int:
    import os
    token = os.environ.get("TRADE_BOT_TOKEN", "")
    if not token:
        print("нет TRADE_BOT_TOKEN — бот не запущен")
        return 1
    from app.bot.client import TelegramAPI
    api = TelegramAPI(token)
    allowed = {int(x) for x in os.environ.get("TRADE_BOT_ALLOWED", "").split(",") if x.strip()}
    runner = BotRunner(api, allowed)
    runner.register_self()
    print("бот запущен")
    while True:
        runner.poll_once()


if __name__ == "__main__":
    raise SystemExit(main())
