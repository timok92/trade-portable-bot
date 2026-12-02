import json
import threading
import urllib.request

from app.ui import server as ui
from app.ui.server import (page, page_ai, page_backtest, page_bets, page_control,
                           page_dashboard, page_duel, page_journal, page_positions,
                           page_protections, page_risk, page_strategies, page_why,
                           page_dom, page_news, page_drift, journal_csv, serve, status)

PAGES = ("/", "/positions", "/journal", "/backtest", "/strategies",
         "/protections", "/control", "/risk", "/drift", "/dom", "/news", "/ai",
         "/duel", "/bets")


def test_status_and_pages():
    s = status()
    assert s["project"] == "trade-portable" and "data_rows" in s
    assert "Трейдинг" in page() and "oklch" in page()
    assert "Позиции" in page_dashboard()
    assert "Нет данных" in page_positions()
    assert "Нет данных" in page_journal()
    assert "не запускался" in page_backtest()
    assert "18+" in page_bets()
    assert "champion" in page_duel()
    for html in (page_strategies(), page_control(), page_ai(), page_protections(), page_duel()):
        assert "trade-portable" in html and "</html>" in html


def test_no_data_is_not_zero():
    """Правило v5.0: отсутствие журнала — «нет данных», а не 0 позиций."""
    old = ui.STATE
    ui.STATE = ui.ROOT / "data" / "нет-такого-state.json"
    try:
        s = status()
        assert s["positions"] is None and s["journal_available"] is False
        assert "нет данных" in page_dashboard()
    finally:
        ui.STATE = old


def test_strategies_reads_profiles():
    html = page_strategies()
    assert "calm" in html and "aggressive" in html and "rr_min" in html


def test_control_shows_killswitch_state():
    assert "Kill-switch" in page_control()


def test_ai_page_answers_with_brain(monkeypatch):
    import app.llm.client as brain
    monkeypatch.setattr(brain, "ask", lambda *a, **k: {"text": "ответ", "tokens": 3,
                                                        "seconds": 0.5, "tok_s": 6.0})
    html = page_ai("", "что по санкциям?")
    assert "ответ" in html and "ток/с" in html


def test_ai_page_reports_brain_offline(monkeypatch):
    import app.llm.client as brain

    def boom(*a, **k):
        raise brain.BrainError("мозг недоступен: OSError")

    monkeypatch.setattr(brain, "ask", boom)
    html = page_ai("", "вопрос")
    assert "Мозг не ответил" in html and "START_BRAIN" in html


def test_dom_page_renders_book(monkeypatch):
    from app.data import depth
    monkeypatch.setattr(depth, "fetch", lambda pair, count=8: depth.normalize(
        pair, [(100.0, 2.0)], [(101.0, 1.0)], "test"))
    html = page_dom()
    assert "Спред" in html and "100.0" in html and "test" in html


def test_dom_page_explains_unavailable(monkeypatch):
    from app.data import depth

    def boom(*a, **k):
        raise depth.DepthError("стакан MOEX закрыт")

    monkeypatch.setattr(depth, "fetch", boom)
    assert "стакан MOEX закрыт" in page_dom()


def test_dom_page_has_depth_chart(monkeypatch):
    from app.data import depth
    monkeypatch.setattr(depth, "fetch", lambda pair, count=8: depth.normalize(
        pair, [(100.0, 2.0), (99.0, 3.0)], [(101.0, 1.0), (102.0, 4.0)], "test"))
    html = page_dom()
    assert html.count("<polyline") >= 2 and "биды — зелёный" in html


def test_news_page_empty_and_digest(monkeypatch):
    from app.data import news as news_db
    monkeypatch.setattr(news_db, "latest", lambda *a, **k: [])
    monkeypatch.setattr(news_db, "count", lambda *a, **k: 0)
    assert "База пуста" in page_news()

    monkeypatch.setattr(news_db, "latest", lambda *a, **k: [
        {"ts": "2026-12-02T09:00:00", "source": "РБК", "title": "Тема дня", "body": "x"}])
    monkeypatch.setattr(news_db, "count", lambda *a, **k: 1)
    import app.llm.client as brain
    monkeypatch.setattr(brain, "ask", lambda *a, **k: {"text": "дайджест", "tokens": 3,
                                                       "seconds": 0.2, "tok_s": 15.0})
    html = page_news(True)
    assert "дайджест" in html and "Тема дня" in html


def test_journal_csv_shape():
    text = journal_csv()
    assert text.splitlines()[0] == "ts;ticker;p;outcome;note"


def test_drift_page_without_data_is_honest(tmp_path):
    # не читаем живой data/state.json: тест обязан быть независим от прогонов
    old = ui.STATE
    ui.STATE = tmp_path / "state.json"
    try:
        assert "Детекторы ещё не получали" in page_drift()
    finally:
        ui.STATE = old


def test_drift_page_shows_report(monkeypatch):
    old = ui.STATE
    import json as _json
    import tempfile
    from pathlib import Path as _P
    tmp = _P(tempfile.mkdtemp()) / "state.json"
    tmp.write_text(_json.dumps({"drift_report": {"seen": 12, "alarms": 1, "votes": 2,
                                                  "detected_at": "2026-12-02T10:00:00",
                                                  "detectors": {"adwin": {"срабатываний": 3}}}}),
                   encoding="utf-8")
    ui.STATE = tmp
    try:
        html = page_drift()
        assert "12" in html and "adwin" in html and "2026-12-02T10:00:00" in html
    finally:
        ui.STATE = old


def test_why_page_without_trade_is_honest():
    assert "объяснять нечего" in page_why("нет-такой", "SBER")


def test_risk_page_is_honest_about_small_n():
    html = page_risk()
    assert "Риск-профиль" in html
    assert "Мало данных" in html or "<svg" in html


def test_server_routes():
    srv = serve(0)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{port}"
        data = json.loads(urllib.request.urlopen(f"{base}/api/status", timeout=5).read())
        assert data["state"] == "paper"
        for path in PAGES:
            html = urllib.request.urlopen(f"{base}{path}", timeout=5).read().decode()
            assert "trade-portable" in html
        csv_resp = urllib.request.urlopen(f"{base}/journal.csv", timeout=5)
        assert csv_resp.headers.get("Content-Type", "").startswith("text/csv")
        assert "ts;ticker" in csv_resp.read().decode("utf-8-sig")
        try:
            urllib.request.urlopen(f"{base}/nope", timeout=5)
            raise AssertionError("404 не отдан")
        except urllib.error.HTTPError as exc:
            assert exc.code == 404
    finally:
        srv.shutdown()
        srv.server_close()
