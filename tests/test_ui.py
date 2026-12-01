import json
import threading
import urllib.request

from app.ui.server import page, serve, status


def test_status_and_page():
    s = status()
    assert s["project"] == "trade-portable" and "version" in s
    assert "data_rows" in s
    html = page()
    assert "Трейдинг" in html and "Позиции" in html and "oklch" in html


def test_server_smoke():
    srv = serve(0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        data = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=5).read())
        assert data["state"] == "paper"
        html = urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5).read().decode()
        assert "панель" in html.lower()
    finally:
        srv.shutdown()
        srv.server_close()
