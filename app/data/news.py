# -*- coding: utf-8 -*-
"""Новости в SQLite: RSS/Atom → таблица `news`, дедуп по ссылке.

Без внешних библиотек и без сервисов: один файл `data/news.db`, который читается
офлайн. Это же хранилище потом использует RAG — один источник, а не две базы.
"""
from __future__ import annotations
import sqlite3
import ssl
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "news.db"
UA = {"User-Agent": "trade-portable/0.2 (+local)"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS news(
  id INTEGER PRIMARY KEY,
  url TEXT UNIQUE NOT NULL,
  ts TEXT NOT NULL,
  source TEXT,
  title TEXT NOT NULL,
  body TEXT
);
CREATE INDEX IF NOT EXISTS news_ts ON news(ts DESC);
"""


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = Path(path or DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    return conn


def _http(url: str, timeout: float = 15.0) -> bytes:
    """SSL-фолбэк: русские корневые ЦС в хранилище Windows отсутствуют (урок ISS)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            return r.read()
    except ssl.SSLError:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout,
                                    context=ctx) as r:
            return r.read()


def _text(node: ET.Element, *names: str) -> str:
    for name in names:
        for child in node.iter():
            if child.tag.split("}")[-1] == name and (child.text or "").strip():
                return child.text.strip()
    return ""


def parse(xml_bytes: bytes, source: str) -> list[dict]:
    """RSS 2.0 и Atom одним разбором: ищем локальные имена тегов, не полные пути."""
    root = ET.fromstring(xml_bytes)
    items = [n for n in root.iter() if n.tag.split("}")[-1] in ("item", "entry")]
    out = []
    for item in items:
        link = _text(item, "link")
        if not link:
            for child in item:
                if child.tag.split("}")[-1] == "link" and child.get("href"):
                    link = child.get("href")
                    break
        title = _text(item, "title")
        if not (link and title):
            continue
        body = _text(item, "description", "summary", "encoded")
        stamp = _text(item, "pubDate", "published", "updated", "date")
        out.append({"url": link, "title": title, "body": body[:8000],
                    "source": source, "ts": _normalize_ts(stamp)})
    return out


def _normalize_ts(raw: str) -> str:
    if not raw:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S %Z",
                "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S"):
        try:
            dt = datetime.strptime(raw.strip(), fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).isoformat(timespec="seconds")
        except ValueError:
            continue
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def store(items: list[dict], path: Path | None = None) -> dict:
    conn = connect(path)
    added = 0
    try:
        for it in items:
            cur = conn.execute(
                "INSERT OR IGNORE INTO news(url, ts, source, title, body) VALUES (?,?,?,?,?)",
                (it["url"], it["ts"], it.get("source"), it["title"], it.get("body", "")))
            added += cur.rowcount
        conn.commit()
    finally:
        conn.close()
    return {"added": added, "skipped": len(items) - added}


def fetch(feed: dict, timeout: float = 15.0) -> list[dict]:
    return parse(_http(feed["url"], timeout), feed.get("name") or feed["url"])


def count(path: Path | None = None) -> int:
    conn = connect(path)
    try:
        return int(conn.execute("SELECT COUNT(*) FROM news").fetchone()[0])
    finally:
        conn.close()


def latest(limit: int = 20, path: Path | None = None) -> list[dict]:
    conn = connect(path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT url, ts, source, title, body FROM news ORDER BY ts DESC LIMIT ?",
            (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def all_rows(path: Path | None = None) -> list[dict]:
    return latest(100000, path)
