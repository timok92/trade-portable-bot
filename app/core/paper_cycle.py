# -*- coding: utf-8 -*-
"""Один цикл paper: свечи → сигнал → гейт риска → сделка → журнал → состояние.

Функция чистая относительно диска: принимает бары и состояние, возвращает новое состояние.
Поэтому её можно гонять и на истории, и в live, и тестировать без сети. Ключевое:
позиция открывается только через `risk.evaluate`, защиты — через общий `Protections`.
"""
from __future__ import annotations

from datetime import date

from app.core import killswitch
from app.core.champion import Duel
from app.core.paper import PaperBroker
from app.features.drift import DriftEnsemble
from app.core.protections import Protections
from app.core.risk import evaluate
from app.features.indicators import atr, donchian, rsi


def _empty_state(deposit: float) -> dict:
    return {"broker": PaperBroker().to_dict(), "guard": Protections().to_dict(),
            "equity": deposit, "trades_today": 0, "day": "", "journal": [],
            "last_cycle": "", "last_bar": "", "drift": DriftEnsemble().to_dict()}


def _challenger_r(pos: dict, bars: list[dict], last_index: int, alt: dict) -> float:
    """R альтернативного выхода на ТОЙ ЖЕ сделке — контрольная группа для A/B."""
    a = float(pos.get("atr") or 0.0) or 1e-9
    entry = float(pos["entry"])
    stop_m = float(alt.get("stop_atr", 1.0))
    stop, target = entry - stop_m * a, entry + float(alt.get("rr_min", 1.5)) * stop_m * a
    start = int(pos.get("bar", 0))
    end = min(last_index, start + int(pos.get("horizon_bars", 10)))
    for j in range(start + 1, end + 1):
        if bars[j]["low"] <= stop:
            return -1.0
        if bars[j]["high"] >= target:
            return round(float(alt.get("rr_min", 1.5)), 4)
    return round((bars[end]["close"] - entry) / (stop_m * a), 4)


def _close_reason(pos: dict, bars: list[dict], last_index: int) -> tuple[bool, float, str]:
    """Закрылась ли позиция и по какой цене. Идемпотентно: скан от бара открытия."""
    start = int(pos.get("bar", 0))
    stop, target, horizon = pos["stop"], pos["target"], int(pos.get("horizon_bars", 10))
    for j in range(start + 1, min(last_index, start + horizon) + 1):
        if bars[j]["low"] <= stop:
            return True, stop, "стоп"
        if bars[j]["high"] >= target:
            return True, target, "цель"
    if last_index >= start + horizon:
        return True, bars[min(last_index, start + horizon)]["close"], "горизонт"
    return False, 0.0, ""


def run_cycle(bars_by_ticker: dict, state: dict | None, profile: dict, deposit: float,
              now_iso: str) -> dict:
    st = dict(state or _empty_state(deposit))
    broker = PaperBroker.from_dict(st.get("broker"))
    guard = Protections.from_dict(st.get("guard"))
    duel = Duel.from_dict(st.get("duel"))
    drift = DriftEnsemble.from_dict(st.get("drift"))
    alt = dict(profile.get("challenger") or {"stop_atr": 1.0, "rr_min": 1.5})
    guard.p.update({k: v for k, v in profile.items() if k in guard.p})
    equity = float(st.get("equity") or deposit)
    today = date.fromisoformat(now_iso[:10])
    if st.get("day") != today.isoformat():
        st["trades_today"], st["day"] = 0, today.isoformat()
    risk_pct = float(profile.get("max_risk_per_trade_pct", 1.0))
    stop_mult = float(profile.get("stop_atr", 1.5))
    rr_min = float(profile.get("rr_min", 1.5))
    horizon = int(profile.get("horizon_bars", 10))
    p_default = float(profile.get("p_default", 0.6))
    opened, closed, skipped = 0, 0, []

    for ticker in sorted(bars_by_ticker):
        bars = bars_by_ticker[ticker]
        if len(bars) < 61:
            continue
        last = len(bars) - 1

        for pos in broker.positions:
            if pos["status"] != "open" or pos["ticker"] != ticker:
                continue
            done, price, reason = _close_reason(pos, bars, last)
            if not done:
                continue
            risk = abs(float(pos["entry"]) - float(pos["stop"])) or 1e-9
            r_mult = (price - float(pos["entry"])) / risk
            pnl_pct = round(risk_pct * r_mult, 4)
            pos.update({"status": "closed", "exit": price, "outcome": 1 if r_mult > 0 else 0,
                        "closed": now_iso, "reason": reason})
            broker.journal.append({"id": pos["id"], "ticker": ticker, "horizon": reason,
                                   "p": pos.get("p"), "outcome": pos["outcome"],
                                   "entry": pos["entry"], "exit": price, "pnl_pct": pnl_pct})
            equity = round(equity * (1 + pnl_pct / 100.0), 2)
            # защита считает шагом бар ЗАКРЫТИЯ, иначе кулдаун не успевает включиться
            guard.on_fill(ticker, pos["outcome"], last, pnl_pct, equity)
            duel.observe(round(r_mult, 4), _challenger_r(pos, bars, last, alt))
            # дрейф считаем по исходу: 1 = убыток. Детекторы копятся между циклами.
            alarm = drift.update(1 if pos["outcome"] == 0 else 0, now_iso)
            if alarm["drift"]:
                st["drift_event"] = {"ts": now_iso, "votes": alarm["votes"],
                                      "seen": drift.seen}
            closed += 1

        if killswitch.stopped():
            skipped.append(f"{ticker}: kill-switch")
            continue
        closes = [b["close"] for b in bars]
        band = donchian(bars, last, 20)
        a = atr(bars, last, 14)
        if not band or a <= 0 or bars[last]["close"] <= band[0]:
            continue
        ok, why = guard.allow(ticker, last)
        if not ok:
            skipped.append(f"{ticker}: {why}")
            continue
        entry = float(bars[last]["close"])
        order = {"ticker": ticker, "entry": entry, "stop": entry - stop_mult * a,
                 "target": entry + rr_min * stop_mult * a, "p": p_default,
                 "odd": rr_min, "duplicate": any(
                     x["status"] == "open" and x["ticker"] == ticker for x in broker.positions)}
        gate_state = {"rr_min": rr_min, "trades_today": st["trades_today"],
                      "session_used": 0.0, **guard.snapshot(last, ticker)}
        verdict = evaluate(order, gate_state)
        if verdict["verdict"] != "PASS":
            skipped.append(f"{ticker}: {verdict['reasons'][0]}")
            continue
        pos = broker.open(ticker, round(entry, 2), round(order["stop"], 2),
                          round(order["target"], 2), horizon, p_default)
        pos.update({"bar": last, "horizon_bars": horizon, "opened_price": entry, "atr": a})
        st["trades_today"] += 1
        opened += 1

    st.update({"broker": broker.to_dict(), "guard": guard.to_dict(), "equity": equity,
               "trading_state": "HALTED" if killswitch.stopped() else "ACTIVE",
               "positions": [{"ticker": x["ticker"], "entry": x["entry"], "stop": x["stop"],
                              "target": x["target"], "status": x["status"]}
                             for x in broker.positions if x["status"] == "open"],
               "journal": [{"ts": j.get("closed") or now_iso, "ticker": j["ticker"],
                            "p": j.get("p"), "outcome": j["outcome"],
                            "pnl": j.get("pnl_pct"), "note": j.get("horizon", "")}
                           for j in broker.journal][-200:],
               "drawdown_pct": round(guard.drawdown_pct(), 3),
               "protections": guard.report(), "duel": duel.to_dict(),
               "equity_curve": (list(st.get("equity_curve") or []) + [
                   {"ts": now_iso, "equity": equity}])[-500:],
               "duel_verdict": duel.verdict(), "drift": drift.to_dict(),
               "drift_report": drift.report(), "last_cycle": now_iso,
               "last_bar": max((str(bars_by_ticker[t][-1]["date"]) for t in bars_by_ticker
                                if bars_by_ticker[t]), default=""),
               "cycle": {"opened": opened, "closed": closed, "skipped": skipped}})
    return st
