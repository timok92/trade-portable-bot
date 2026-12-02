from app.bot import registry
from app.bot.handlers import handle
from app.bot.run import BotRunner


class FakeAPI:
    def __init__(self, updates):
        self.updates = updates
        self.sent = []

    def get_updates(self, offset=None, timeout=0):
        return [u for u in self.updates if offset is None or u["update_id"] >= offset]

    def send(self, chat_id, text, reply_markup=None):
        self.sent.append((chat_id, text, reply_markup))
        return {"ok": True}

    def answer_callback(self, callback_id, text=""):
        return {"ok": True}


def upd(i, text, chat=1):
    return {"update_id": i, "message": {"chat": {"id": chat}, "text": text}}


def text_of(reply):
    """Новый интерфейс отвечает {"text", "markup"}; старые команды — строкой."""
    return reply["text"] if isinstance(reply, dict) else (reply or "")


def test_handlers():
    assert "trade-portable" in text_of(handle(upd(1, "/status")))
    assert "Экземпляр" in text_of(handle(upd(2, "/instances")))
    start = handle(upd(3, "/start"))
    assert "Trade Portable" in text_of(start) and isinstance(start, dict)
    assert handle(upd(4, "привет")) is None
    assert "/cycle" in text_of(handle(upd(5, "/help")))


def test_cycle_command_is_wired(monkeypatch, tmp_path):
    """Команда не должна молча глотать сбой: ответ есть всегда."""
    import app.bot.handlers as h

    class Res:
        stdout = "цикл: открыто 0 · закрыто 0"
        stderr = ""

    monkeypatch.setattr("subprocess.run", lambda *a, **k: Res())
    assert "цикл" in h.handle(upd(6, "/cycle"), root=tmp_path)


def test_ai_command_returns_answer_or_offline_text(monkeypatch, tmp_path):
    import app.llm.client as brain
    monkeypatch.setattr(brain, "ask", lambda *a, **k: {"text": "короткий ответ",
                                                        "tokens": 2, "seconds": 0.1, "tok_s": 20.0})
    assert "короткий ответ" in handle(upd(7, "/ai что нового?"), root=tmp_path)

    def boom(*a, **k):
        raise brain.BrainError("мозг недоступен: OSError")

    monkeypatch.setattr(brain, "ask", boom)
    assert "START_BRAIN" in handle(upd(8, "/ai что нового?"), root=tmp_path)


def test_protections_and_lines_commands():
    assert "отчёт" in handle(upd(9, "/protections"))
    text = handle(upd(10, "/lines"))
    assert "в базе" in text and "маржа" in text
    assert "объяснять нечего" in handle(upd(11, "/why")) or "исход" in handle(upd(12, "/why"))


def test_registry_dedup(tmp_path):
    path = tmp_path / "instances.json"
    registry.register("i1", "1.0", "local", path=path)
    registry.register("i1", "1.1", "local", path=path)
    items = registry.load(path)
    assert len(items) == 1 and items[0]["version"] == "1.1"


def test_start_sends_inline_menu(tmp_path):
    api = FakeAPI([upd(20, "/start", chat=1)])
    BotRunner(api, allowed_ids=[1], root=tmp_path).poll_once()
    chat, text, markup = api.sent[0]
    assert chat == 1 and "Trade Portable" in text
    assert markup and markup["inline_keyboard"][0][0]["callback_data"].startswith("cmd:/")


def test_menu_button_press_runs_command(tmp_path):
    call = {"update_id": 30, "callback_query": {"id": "c1", "data": "cmd:/status",
                                                "message": {"chat": {"id": 1}}}}
    api = FakeAPI([call])
    BotRunner(api, allowed_ids=[1], root=tmp_path).poll_once()
    assert api.sent and "trade-portable" in api.sent[0][1]
    assert api.sent[0][2] and "keyboard" in api.sent[0][2]   # постоянное меню снизу


def test_runner_filters_and_replies(tmp_path):
    api = FakeAPI([upd(10, "/status", chat=1), upd(11, "/status", chat=999)])
    runner = BotRunner(api, allowed_ids=[1], root=tmp_path)
    assert runner.poll_once() == 2
    assert len(api.sent) == 1 and api.sent[0][0] == 1
    assert runner.offset == 12
