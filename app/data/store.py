# -*- coding: utf-8 -*-
"""Партиции по тикеру/году/месяцу + манифест sha256."""
from __future__ import annotations
import hashlib, json
from pathlib import Path

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
    HAS_PARQUET = True
except Exception:
    HAS_PARQUET = False

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "candles"


def partition(ticker: str, dt) -> Path:
    return DATA / f"ticker={ticker}" / f"year={dt.year}" / f"month={dt.month:02d}"


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write(rows: list[dict]) -> dict:
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        dt = row["date"]
        groups.setdefault((row["ticker"], dt.year, dt.month), []).append(row)
    written = []
    for (ticker, year, month), chunk in groups.items():
        folder = partition(ticker, chunk[0]["date"])
        folder.mkdir(parents=True, exist_ok=True)
        suffix = "parquet" if HAS_PARQUET else "jsonl"
        path = folder / f"candles.{suffix}"
        chunk = sorted(chunk, key=lambda r: r["date"])
        if HAS_PARQUET:
            pq.write_table(pa.table({k: [r[k] for r in chunk] for k in chunk[0]}), path, compression="zstd")
        else:
            with path.open("w", encoding="utf-8") as fh:
                for r in chunk:
                    fh.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
        written.append({"file": str(path.relative_to(ROOT)), "sha256": _sha(path), "rows": len(chunk)})
    manifest = ROOT / "data" / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {"files": []}
    known = {f["file"]: f for f in data["files"]}
    for item in written:
        known[item["file"]] = item
    data["files"] = sorted(known.values(), key=lambda f: f["file"])
    manifest.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"written": len(written), "rows": sum(w["rows"] for w in written), "parquet": HAS_PARQUET}


def read_all() -> list[dict]:
    rows = []
    for path in sorted(DATA.rglob("candles.*")):
        if path.suffix == ".jsonl":
            try:
                rows += [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
        elif path.suffix == ".parquet" and HAS_PARQUET:
            rows += pq.read_table(path).to_pylist()
    return rows


def verify() -> list[str]:
    manifest = ROOT / "data" / "manifest.json"
    if not manifest.exists():
        return ["манифеста нет"]
    bad = []
    for item in json.loads(manifest.read_text(encoding="utf-8"))["files"]:
        path = ROOT / item["file"]
        if not path.exists():
            bad.append(f"нет {item['file']}")
        elif _sha(path) != item["sha256"]:
            bad.append(f"хэш {item['file']}")
    return bad


def summary() -> dict:
    """Сводка склада: файлов, строк, последний бар."""
    manifest = ROOT / "data" / "manifest.json"
    if not manifest.exists():
        return {"files": 0, "rows": 0, "last": None}
    data = json.loads(manifest.read_text(encoding="utf-8"))
    rows = sum(f["rows"] for f in data["files"])
    last = None
    for path in DATA.rglob("candles.*"):
        if path.suffix == ".parquet":
            if not HAS_PARQUET:
                continue
            rows_here = pq.read_table(path).to_pylist()
        else:
            try:
                rows_here = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
        for r in rows_here:
            d = r["date"]
            d = d if isinstance(d, str) else d.isoformat()
            last = max(last or d, d)
    return {"files": len(data["files"]), "rows": rows, "last": last}
