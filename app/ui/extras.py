# -*- coding: utf-8 -*-
"""Закладки, центр уведомлений, ИИ-портфели и копирование paper-сделок.

Всё локально и честно:
* закладки — просто свои ссылки с заметкой (данные в data/bookmarks.json);
* уведомления — агрегатор того, что уже произошло (алерты графика, сделки, ошибки бота);
* портфели — эвристика по свечам и дивидендам, с пометкой «не рекомендация»;
* копирование — зеркало НАШИХ paper-сделок с множителем, без чужих счетов и лицензий.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOOKMARKS = ROOT / "data" / "bookmarks.json"
COPY = ROOT / "data" / "copy.json"


# ---------------------------------------------------------------- закладки
def _load(path: Path, default: dict) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else default
    except (OSError, json.JSONDecodeError):
        return default


def _save(path: Path, data: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def bookmarks(path: Path = BOOKMARKS) -> list[dict]:
    return list(_load(Path(path), {"items": []}).get("items") or [])


def add_bookmark(title: str, url: str, note: str = "", path: Path = BOOKMARKS) -> dict:
    data = _load(Path(path), {"items": []})
    row = {"title": (title or url)[:120], "url": url, "note": note[:300], "ts": int(time.time())}
    data["items"] = [b for b in data.get("items", []) if b.get("url") != url] + [row]
    _save(Path(path), data)
    return row


def remove_bookmark(url: str, path: Path = BOOKMARKS) -> bool:
    data = _load(Path(path), {"items": []})
    before = len(data.get("items") or [])
    data["items"] = [b for b in data.get("items") or [] if b.get("url") != url]
    _save(Path(path), data)
    return len(data["items"]) < before


# ---------------------------------------------------------------- уведомления
def notifications(limit: int = 30) -> list[dict]:
    """Собирает то, что реально произошло: алерты, сделки, журнал, ошибки."""
    items: list[dict] = []

    alerts_file = ROOT / "data" / "bot_alerts.json"
    for row in (_load(alerts_file, {}).get("fired") or [])[-10:]:
        items.append({"ts": row.get("ts") or int(time.time()), "kind": "алерт",
                      "text": row.get("text") or f'{row.get("symbol")} {row.get("level")}'})

    state = _load(ROOT / "data" / "state.json", {})
    for rec in (state.get("journal") or [])[-10:]:
        items.append({"ts": int(time.time()), "kind": "сделка",
                      "text": f'{rec.get("ticker")} {rec.get("horizon")}: '
                              f'{rec.get("entry")} → {rec.get("exit")}'})

    binary = _load(ROOT / "data" / "binary_paper.json", {})
    for rec in (binary.get("trades") or [])[-6:]:
        if rec.get("status") == "closed":
            items.append({"ts": int(rec.get("closed") or 0), "kind": "быстрая сделка",
                          "text": f'{rec.get("symbol")} {rec.get("side")} → '
                                  f'{"+" if rec.get("win") else ""}{rec.get("pnl")} ₽'})

    wd = ROOT / "logs" / "watchdog.log"
    if wd.exists():
        try:
            last = wd.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1]
            items.append({"ts": int(wd.stat().st_mtime), "kind": "сторож", "text": last[:160]})
        except (OSError, IndexError):
            pass
    items.sort(key=lambda x: x.get("ts") or 0, reverse=True)
    return items[:limit]


# ---------------------------------------------------------------- ИИ-портфели
_PICKS: dict[str, tuple[float, list]] = {}


def picks(limit: int = 5) -> list[dict]:
    """Три корзины по эвристике: рост, спокойствие, ликвидность. Не рекомендация."""
    hit = _PICKS.get(str(limit))
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    from app.data import moex_catalog
    from app.ui import chartview
    quotes = moex_catalog.quotes()
    items = {i["symbol"]: i for i in moex_catalog.all_items()}
    base = [s for s in ("SBER", "GAZP", "LKOH", "MTSS", "MGNT", "TATN", "ROSN",
                        "NVTK", "GMKN", "ALRS", "VTBR", "MOEX") if s in quotes]
    rows = []
    for sym in base:
        try:
            bars = chartview.bars(sym, "1D", 70)
        except Exception:               # noqa: BLE001
            continue
        closes = [b["close"] for b in bars]
        if len(closes) < 30:
            continue
        mom = (closes[-1] / closes[-22] - 1) * 100 if len(closes) > 22 else 0.0
        rets = [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes)) if closes[i - 1]]
        mean = sum(rets) / len(rets) if rets else 0.0
        vol = (sum((r - mean) ** 2 for r in rets) / len(rets)) ** 0.5 * 100 if rets else 0.0
        vols = [b.get("volume") or 0 for b in bars[-20:]]
        rows.append({"symbol": sym, "name": items.get(sym, {}).get("name", sym),
                     "price": quotes[sym].get("price"), "momentum": round(mom, 2),
                     "vol": round(vol, 2),
                     "liquidity": round(sum(vols) / len(vols)) if vols else 0})
    growth = sorted(rows, key=lambda r: -r["momentum"])[:limit]
    used = {r["symbol"] for r in growth}
    calm_pool = [r for r in sorted(rows, key=lambda r: r["vol"]) if r["symbol"] not in used]
    calm = calm_pool[:limit] or sorted(rows, key=lambda r: r["vol"])[:limit]
    used |= {r["symbol"] for r in calm}
    liquid_pool = [r for r in sorted(rows, key=lambda r: -r.get("liquidity", 0))
                   if r["symbol"] not in used]
    liquid = liquid_pool[:limit] or sorted(rows, key=lambda r: -r.get("liquidity", 0))[:limit]
    packs = [{"key": "growth", "title": "Агрессивный рост", "rows": growth,
              "why": "максимальный импульс за месяц"},
             {"key": "calm", "title": "Спокойный", "rows": calm,
              "why": "наименьшая волатильность"},
             {"key": "liquid", "title": "Ликвидный", "rows": liquid,
              "why": "средний объём за 20 сессий: легче войти и выйти"}]
    _PICKS[str(limit)] = (time.time(), packs)
    return packs


def _dividend_yields(rows: list[dict], limit: int) -> list[dict]:   # pragma: no cover
    """ISS не отдаёт дивиденды по публичному эндпоинту (проверено 04.12.2026)."""
    out = []
    for row in rows:
        try:
            from app.ui import tools_pages
            divs = tools_pages.dividends(limit=60)
            last = next((d for d in divs if d["symbol"] == row["symbol"]), None)
            if not last or not row.get("price"):
                continue
            yield_pct = float(last["value"]) / float(row["price"]) * 100
            out.append({**row, "yield": round(yield_pct, 2), "date": last["date"]})
        except Exception:               # noqa: BLE001
            continue
    out.sort(key=lambda r: -r.get("yield", 0))
    return out[:limit]


# ---------------------------------------------------------------- копирование
def copy_state(path: Path = COPY) -> dict:
    return _load(Path(path), {"multiplier": 1.0, "on": False, "copied": [], "seq": 0})


def copy_sync(path: Path = COPY, multiplier: float | None = None) -> dict:
    """Зеркалит закрытые paper-сделки с множителем. Повторы не дублируются."""
    data = copy_state(path)
    if multiplier is not None:
        data["multiplier"] = round(max(0.1, min(5.0, float(multiplier))), 2)
    journal = (_load(ROOT / "data" / "state.json", {}).get("journal") or [])
    seen = {c.get("src_id") for c in data.get("copied") or []}
    for rec in journal:
        src_id = f'{rec.get("id")}-{rec.get("ticker")}'
        if src_id in seen:
            continue
        pnl = float(rec.get("pnl_pct") or 0.0) * float(data["multiplier"])
        data.setdefault("copied", []).append({"src_id": src_id, "ticker": rec.get("ticker"),
                                              "pnl_pct": round(pnl, 3),
                                              "ts": int(time.time())})
        seen.add(src_id)
    _save(Path(path), data)
    return data


def copy_stats(path: Path = COPY) -> dict:
    data = copy_state(path)
    rows = data.get("copied") or []
    total = round(sum(float(r.get("pnl_pct") or 0) for r in rows), 2)
    return {"n": len(rows), "pnl_pct": total, "multiplier": data.get("multiplier", 1.0)}


def copy_toggle(on: bool | None = None, path: Path = COPY) -> dict:
    data = copy_state(path)
    if on is not None:
        data["on"] = bool(on)
        _save(Path(path), data)
    return data
