from app.bot import registry
from app.bot.handlers import handle
from app.bot.run import BotRunner


class FakeAPI:
    def __init__(self, updates):
        self.updates = updates
        self.sent = []

    def get_updates(self, offset=None, timeout=0):
        return [u for u in self.updates if offset is None or u["update_id"] >= offset]

    def send(self, chat_id, text):
        self.sent.append((chat_id, text))
        return {"ok": True}


def upd(i, text, chat=1):
    return {"update_id": i, "message": {"chat": {"id": chat}, "text": text}}


def test_handlers():
    assert "trade-portable" in handle(upd(1, "/status"))
    assert "Экземпляр" in handle(upd(2, "/instances"))
    assert "Команды" in handle(upd(3, "/start"))
    assert handle(upd(4, "привет")) is None


def test_registry_dedup(tmp_path):
    path = tmp_path / "instances.json"
    registry.register("i1", "1.0", "local", path=path)
    registry.register("i1", "1.1", "local", path=path)
    items = registry.load(path)
    assert len(items) == 1 and items[0]["version"] == "1.1"


def test_runner_filters_and_replies(tmp_path):
    api = FakeAPI([upd(10, "/status", chat=1), upd(11, "/status", chat=999)])
    runner = BotRunner(api, allowed_ids=[1], root=tmp_path)
    assert runner.poll_once() == 2
    assert len(api.sent) == 1 and api.sent[0][0] == 1
    assert runner.offset == 12
