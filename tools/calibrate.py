# -*- coding: utf-8 -*-
"""Калибровка p по горизонтам: walk-forward на складе, результат — data/calibration.json."""
from __future__ import annotations
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import paper_run as pr  # noqa: E402


def main() -> int:
    by = pr.load_from_store()
    if not by:
        print("склад пуст: сначала python -m app.data.loader")
        return 1
    runs = {}
    for setup in pr.SETUPS:
        evs = pr.simulate(by, setup=setup, protections=False)
        runs[setup] = pr.walk_forward_calibration(evs)
    out = ROOT / "data" / "calibration.json"
    out.write_text(json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                               "runs": runs}, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in runs.items():
        print(f"{k}: n_test={v.get('n_test')} ECE={v.get('ece')} Brier={v.get('brier')}")
    print("записано:", out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
