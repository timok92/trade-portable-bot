import json
import shutil
from pathlib import Path

from app.bot.handlers import handle

SRC = Path(__file__).resolve().parents[1] / "content" / "items.json"


def upd(text, chat=1):
    return {"update_id": 1, "message": {"chat": {"id": chat}, "text": text}}


def test_learn_flow(tmp_path):
    (tmp_path / "content").mkdir()
    shutil.copy(SRC, tmp_path / "content" / "items.json")
    (tmp_path / "data").mkdir()
    q1 = handle(upd("/learn"), tmp_path)
    assert "ответ: /answer" in q1
    cur = json.loads((tmp_path / "data" / "learn_current.json").read_text(encoding="utf-8"))
    item = next(i for i in json.loads(SRC.read_text(encoding="utf-8")) if i["id"] == cur["item"])
    good = handle(upd(f"/answer {item['correct'] + 1}"), tmp_path)
    assert good.startswith("Верно") and "почему" not in good
    assert "Ответов" in handle(upd("/progress"), tmp_path)


def test_answer_without_question(tmp_path):
    (tmp_path / "content").mkdir()
    shutil.copy(SRC, tmp_path / "content" / "items.json")
    (tmp_path / "data").mkdir()
    assert "Нет активного" in handle(upd("/answer 1"), tmp_path)
