import json
import threading
import urllib.request

from app.ui import server as ui
from app.ui.server import (page, page_ai, page_backtest, page_bets, page_control,
                           page_dashboard, page_duel, page_journal, page_positions,
                           page_protections, page_risk, page_strategies, page_why,
                           page_dom, page_news, page_drift, page_bet, journal_csv, serve, status)

PAGES = ("/", "/positions", "/journal", "/backtest", "/strategies",
         "/protections", "/control", "/risk", "/drift", "/dom", "/news", "/ai",
         "/duel", "/bets", "/chart")


def test_status_and_pages():
    s = status()
    assert s["project"] == "trade-portable" and "data_rows" in s
    assert "Трейдинг" in page() and ("oklch" in page() or "--bg" in page())
    assert "Позиции" in page_dashboard()
    assert "Нет данных" in page_positions()
    assert ("Сделок нет" in page_journal()) or ("журнал пуст" in page_journal())
    bt = page_backtest()
    assert "walk-forward" in bt or "Калибровки нет" in bt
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

def _server():
    srv = serve(0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def _opener():
    import http.cookiejar
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def test_first_run_requires_password_then_works(tmp_path):
    from app.core.guard import Guard
    old = ui.GUARD
    ui.GUARD = Guard(tmp_path)           # чистый экземпляр: пароля ещё нет
    srv, base = _server()
    try:
        # без пароля всё ведёт на /setup
        page_html = urllib.request.urlopen(f"{base}/", timeout=5).read().decode()
        assert "Первый запуск" in page_html and "Создать администратора" in page_html
        assert urllib.request.urlopen(f"{base}/api/ping", timeout=5).status == 200

        op = _opener()
        short = op.open(f"{base}/setup", data=b"password=short&repeat=short", timeout=5).read().decode()
        assert "короче 8" in short

        op.open(f"{base}/setup",
                data=b"password=testpass123&repeat=testpass123", timeout=5).read()
        data = json.loads(op.open(f"{base}/api/status", timeout=5).read())
        assert data["state"] == "paper"
        for path in PAGES:
            html = op.open(f"{base}{path}", timeout=5).read().decode()
            assert "trade-portable" in html
        asset = op.open(f"{base}/static/lightweight-charts.js", timeout=10)
        assert asset.status == 200 and "javascript" in asset.headers.get("Content-Type", "")
        assert len(asset.read()) > 100_000          # офлайн-бандл, без CDN
        ohlc = json.loads(op.open(f"{base}/api/ohlc", timeout=20).read())
        assert isinstance(ohlc, list)

        csv_resp = op.open(f"{base}/journal.csv", timeout=5)
        assert csv_resp.headers.get("Content-Type", "").startswith("text/csv")
        try:
            op.open(f"{base}/nope", timeout=5)      # с cookie: иначе 303 на /login
            raise AssertionError("404 не отдан")
        except urllib.error.HTTPError as exc:
            assert exc.code == 404
    finally:
        srv.shutdown()
        srv.server_close()
        ui.GUARD = old


def test_login_attempts_alert_and_block(tmp_path):
    from app.core.guard import Guard
    old = ui.GUARD
    guard = Guard(tmp_path)
    guard.set_password("testpass123")
    ui.GUARD = guard
    srv, base = _server()
    try:
        op = _opener()
        texts = []
        for _ in range(7):
            html = op.open(f"{base}/login", data=b"password=wrong", timeout=5).read().decode()
            texts.append(html)
        assert "Попыток: 1" in texts[0]
        assert "тревога" in texts[4]                  # 5-я попытка: алерт
        assert "заблокирован" in texts[6].lower()      # 7-я: блокировка оригинала
        # после блокировки даже верный пароль не пускает
        html = op.open(f"{base}/login", data=b"password=testpass123", timeout=5).read().decode()
        assert "заблокирован" in html.lower()
        # и страницы не открываются
        html = urllib.request.urlopen(f"{base}/", timeout=5).read().decode()
        assert "Вход" in html
    finally:
        srv.shutdown()
        srv.server_close()
        ui.GUARD = old


def test_forms_work_after_login(tmp_path):
    """Кнопки обязаны иметь эффект: ответ обучения, ставка, выход."""
    from app.core.guard import Guard
    old = ui.GUARD
    ui.GUARD = Guard(tmp_path)
    srv, base = _server()
    try:
        import http.cookiejar
        jar = http.cookiejar.CookieJar()
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        op.open(f"{base}/setup", data=b"password=testpass123&repeat=testpass123", timeout=5)

        html = op.open(f"{base}/learn/answer", data=b"item=q1&rating=3", timeout=10).read().decode()
        assert "Обучение" in html

        html = op.open(f"{base}/bet", data=b"event=&odds=0&fair=0", timeout=60).read().decode()
        assert "проверьте" in html

        html = op.open(f"{base}/bet", data=b"event=Test&odds=2.5&fair=0.45",
                       timeout=60).read().decode()
        assert "записано" in html

        html = op.open(f"{base}/logout", data=b"", timeout=5).read().decode()
        assert "Вход" in html or "Первый запуск" in html
    finally:
        srv.shutdown()
        srv.server_close()
        ui.GUARD = old


def test_dashboard_has_status_strip():
    html = page_dashboard()
    assert "сводка:" in html and ("дрейф:" in html) and "мозг:" in html
    assert "data-tip" in html and 'id="clock"' in html   # подсказки и живые часы из образца


def test_dom_stock_view_uses_tape(monkeypatch):
    from app.data import tape
    monkeypatch.setattr(tape, "candles", lambda *a, **k: [
        {"time": 1796000000, "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5},
        {"time": 1796000060, "open": 1.5, "high": 2.5, "low": 1.0, "close": 2.0}])
    monkeypatch.setattr(tape, "trades", lambda *a, **k: [
        {"time": "10:00", "price": 1.5, "qty": 10, "side": "B"}])
    html = page_dom("SBER")
    assert "Минутные свечи" in html and "Лента сделок" in html
    assert "ALGOPACK" in html


def test_bet_page_mentions_live_source_or_honest_absence():
    html = page_bet()
    assert ("Pinnacle" in html) or ("Живые кэфы недоступны" in html)


def test_order_ticket_goes_through_gate(tmp_path):
    """Тикет ордера обязан возвращать вердикт risk.evaluate, а не «принято»."""
    from app.core.guard import Guard
    old = ui.GUARD
    ui.GUARD = Guard(tmp_path)
    srv, base = _server()
    try:
        import http.cookiejar
        jar = http.cookiejar.CookieJar()
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        op.open(f"{base}/setup", data=b"password=testpass123&repeat=testpass123", timeout=5)
        import json as _json
        req = urllib.request.Request(
            f"{base}/api/trade",
            data=_json.dumps({"symbol": "SBER", "price": 100, "stop": 99,
                              "target": 100.4, "qty": 1}).encode(),
            headers={"Content-Type": "application/json"})
        verdict = _json.loads(op.open(req, timeout=10).read())
        assert verdict["verdict"] == "FAIL" and verdict["rr"] < 1.5
    finally:
        srv.shutdown()
        srv.server_close()
        ui.GUARD = old


def test_password_change_flow(tmp_path):
    from app.core.guard import Guard
    old = ui.GUARD
    ui.GUARD = Guard(tmp_path)
    srv, base = _server()
    try:
        import http.cookiejar
        jar = http.cookiejar.CookieJar()
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        op.open(f"{base}/setup", data=b"password=testpass123&repeat=testpass123", timeout=5)
        html = op.open(f"{base}/password",
                       data=b"current=wrong&password=newpass123&repeat=newpass123",
                       timeout=5).read().decode()
        assert "неверный" in html
        html = op.open(f"{base}/password",
                       data=b"current=testpass123&password=newpass123&repeat=newpass123",
                       timeout=5).read().decode()
        assert "торги" in html.lower() or "Капитал" in html
        # новый пароль работает, старый — нет
        jar2 = http.cookiejar.CookieJar()
        op2 = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar2))
        html = op2.open(f"{base}/login", data=b"password=newpass123", timeout=5).read().decode()
        assert "Капитал" in html or "торги" in html.lower()
    finally:
        srv.shutdown()
        srv.server_close()
        ui.GUARD = old


def test_reset_registration_from_local_host(tmp_path):
    from app.core.guard import Guard
    old = ui.GUARD
    ui.GUARD = Guard(tmp_path)
    srv, base = _server()
    try:
        import http.cookiejar
        jar = http.cookiejar.CookieJar()
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        op.open(f"{base}/setup", data=b"password=testpass123&repeat=testpass123", timeout=5)
        # после сброса снова экран регистрации
        html = op.open(f"{base}/reset", data=b"", timeout=5).read().decode()
        assert "Создать администратора" in html
        assert ui.GUARD.has_password() is False
    finally:
        srv.shutdown()
        srv.server_close()
        ui.GUARD = old
