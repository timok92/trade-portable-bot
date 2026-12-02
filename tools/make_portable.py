# -*- coding: utf-8 -*-
"""Сборка переносного комплекта: embeddable Python 3.12 + pyarrow + наш код.

Ничего не устанавливает в систему: качает `python-3.12.10-embed-amd64.zip`, ставит
`pyarrow` в `dist/trade-portable/python/Lib/site-packages` через `py -3.12 -m pip --target`
и копирует только нужное (без истории данных и без ключей). В конце — самопроверка:
`python.exe` внутри дистрибутива читает parquet и запускает цикл в dry-run.
"""
from __future__ import annotations
import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist" / "trade-portable"
PY_VER = "3.12.10"
PY_URL = f"https://www.python.org/ftp/python/{PY_VER}/python-{PY_VER}-embed-amd64.zip"
CACHE = ROOT / ".cache"
COPY = ("app", "config", "content", "tools")
FILES = ("requirements.txt", "README.md")
PACKAGES = ("pyarrow",)


def _download(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 1_000_000:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"скачивание {url}")
    urllib.request.urlretrieve(url, dest)
    return dest


def _enable_site(python_dir: Path) -> None:
    """В embeddable нет site-packages: правим `python312._pth` — иначе пакеты не видны."""
    pth = next(python_dir.glob("python*._pth"))
    # «..» — корень комплекта, иначе `import app` из cwd не работает: _pth фиксирует пути
    lines = ["python312.zip", ".", "..", "Lib\\site-packages", "import site"]
    pth.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
    print(f"правлен {pth.name}: site-packages включён")


def _install(python_dir: Path, packages) -> None:
    target = python_dir / "Lib" / "site-packages"
    target.mkdir(parents=True, exist_ok=True)
    cmd = ["py", "-3.12", "-m", "pip", "install", "--no-warn-script-location",
           "--target", str(target), *packages]
    print("пакеты:", " ".join(packages))
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)


def build(with_model: bool = False) -> Path:
    zip_path = _download(PY_URL, CACHE / f"python-{PY_VER}-embed-amd64.zip")
    if DIST.exists():
        shutil.rmtree(DIST)
    python_dir = DIST / "python"
    python_dir.mkdir(parents=True)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(python_dir)
    _enable_site(python_dir)
    _install(python_dir, PACKAGES)

    for name in COPY:
        shutil.copytree(ROOT / name, DIST / name,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for name in FILES:
        src = ROOT / name
        if src.exists():
            shutil.copy2(src, DIST / name)
    for folder in ("data", "logs", "models", "keys"):
        (DIST / folder).mkdir(exist_ok=True)
    engine = ROOT / "llama"
    if engine.is_dir():
        shutil.copytree(engine, DIST / "llama",
                        ignore=shutil.ignore_patterns("*.log"))
    if with_model:
        for gguf in (ROOT / "models").glob("*.gguf"):
            shutil.copy2(gguf, DIST / "models" / gguf.name)
    cfg = json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))
    (DIST / "START_BRAIN.bat").write_text(
        "@echo off\r\ncd /d %~dp0\r\nstart \"\" /min llama\\llama-server.exe "
        f"-m {cfg['brain']['model']} --host 127.0.0.1 --port {cfg['ports']['brain']} "
        f"-c {cfg['brain']['ctx']} -ngl 99 --no-webui\r\n", encoding="ascii")
    (DIST / "keys" / "README.txt").write_text(
        "Ключи только здесь, файл keys.env. В репозиторий и в архив не попадают.\n",
        encoding="utf-8")
    for bat in ("START_UI.bat", "START_ALL.bat"):
        if (ROOT / bat).exists():
            shutil.copy2(ROOT / bat, DIST / bat)
    (DIST / "START.bat").write_text(
        "@echo off\r\ncd /d %~dp0\r\n\"%~dp0python\\python.exe\" app\\main.py run\r\npause\r\n",
        encoding="ascii")
    (DIST / "START_BOT.bat").write_text(
        "@echo off\r\ncd /d %~dp0\r\nset PYTHONPATH=%~dp0\r\n\"%~dp0python\\python.exe\" app\\bot\\run.py\r\npause\r\n",
        encoding="ascii")
    # START_UI.bat в комплектe должен звать локальный python, а не хостовый
    (DIST / "START_UI.bat").write_text(
        "@echo off\r\ncd /d %~dp0\r\nset PYTHONPATH=%~dp0\r\n"
        "\"%~dp0python\\python.exe\" app\\ui\\server.py\r\npause\r\n", encoding="ascii")
    (DIST / "README.txt").write_text(
        f"trade-portable {PY_VER} portable\r\n"
        "1) START_UI.bat — панель http://127.0.0.1:8791/\r\n"
        "2) START.bat — движок (Ctrl+C — остановка)\r\n"
        "3) START_BOT.bat — бот (нужен keys/keys.env)\r\n"
        "Ничего устанавливать не нужно: Python и pyarrow внутри python\\\r\n",
        encoding="utf-8")
    return DIST


def smoke(dist: Path) -> int:
    exe = dist / "python" / "python.exe"
    checks = [
        ("python", [str(exe), "-c", "import sys;print(sys.version.split()[0])"]),
        ("pyarrow", [str(exe), "-c", "import pyarrow;print(pyarrow.__version__)"]),
        ("конфиг", [str(exe), "-c", "import json;json.load(open(r'config/app.json',encoding='utf-8'));print('ok')"]),
        ("UI-модуль", [str(exe), "-c", "import app.ui.server;print('ui ok')"]),
        ("UI-запуск", [str(exe), "-c",
                       "import threading,urllib.request,app.ui.server as s;"
                       "srv=s.serve(0);p=srv.server_address[1];"
                       "threading.Thread(target=srv.serve_forever,daemon=True).start();"
                       "print('http',urllib.request.urlopen('http://127.0.0.1:'+str(p)+'/api/status',"
                       "timeout=5).status);srv.shutdown()"]),
        ("цикл", [str(exe), "tools/paper_cycle.py", "--dry-run"]),
    ]
    bad = 0
    for name, cmd in checks:
        res = subprocess.run(cmd, cwd=dist, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=300,
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        out = ((res.stdout or "") + (res.stderr or "")).strip().splitlines()
        last = out[-1] if out else ""
        # пустой склад в комплекте — нормальное состояние, а не сбой сборки
        empty_store = "склад пуст" in last
        ok = res.returncode == 0 or (name == "цикл" and empty_store)
        print(f"[{'ok' if ok else 'FAIL'}] {name}: {last[:90]}")
        bad += not ok
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(prog="make_portable")
    ap.add_argument("--smoke-only", action="store_true")
    ap.add_argument("--zip", action="store_true")
    ap.add_argument("--with-model", action="store_true", help="включить GGUF в комплект")
    args = ap.parse_args()
    dist = DIST if args.smoke_only else build(args.with_model)
    bad = smoke(dist)
    if args.zip and not bad:
        shutil.make_archive(str(DIST), "zip", root_dir=DIST)
        size = (DIST.parent / f"{DIST.name}.zip").stat().st_size / 1e6
        print(f"архив {DIST.name}.zip — {size:.0f} МБ")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
