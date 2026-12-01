import json
import threading
import urllib.request

from app.ui.server import page, page_backtest, page_bets, page_dashboard, page_journal, page_positions, serve, status


def test_status_and_pages():
    s = status()
    assert s["project"] == "trade-portable" and "data_rows" in s
    assert "Трейдинг" in page() and "oklch" in page()
    assert "Позиции" in page_dashboard()
    assert "Нет данных" in page_positions()
    assert "Нет данных" in page_journal()
    assert "не запускался" in page_backtest()
    assert "18+" in page_bets()


def test_server_routes():
    srv = serve(0)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{port}"
        data = json.loads(urllib.request.urlopen(f"{base}/api/status", timeout=5).read())
        assert data["state"] == "paper"
        for path in ("/", "/positions", "/journal", "/backtest", "/bets"):
            html = urllib.request.urlopen(f"{base}{path}", timeout=5).read().decode()
            assert "trade-portable" in html
    finally:
        srv.shutdown()
        srv.server_close()
