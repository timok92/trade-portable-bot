# -*- coding: utf-8 -*-
"""Фиды ставок без сети: маппинг TheSportsDB и порядок исходов Pinnacle."""
from app.bet import feed, liveodds


def test_events_mapping(monkeypatch):
    payload = {"events": [{
        "idEvent": "1", "strTimestamp": "2026-12-03T20:00:00", "strLeague": "Serie A",
        "strHomeTeam": "Parma", "strAwayTeam": "Fiorentina", "strVenue": "Tardini",
        "strTVStation": "Матч ТВ", "strStatus": "NS"}]}
    monkeypatch.setattr(feed, "_get", lambda *a, **k: payload)
    rows = feed.events("2026-12-03")
    assert rows and rows[0]["home"] == "Parma" and rows[0]["away"] == "Fiorentina"
    assert rows[0]["start"] == "2026-12-03 20:00" and rows[0]["tv"] == "Матч ТВ"


def test_livescore_mapping(monkeypatch):
    payload = {"livescore": [{"idLiveScore": "9", "strLeague": "Liga", "strHomeTeam": "A",
                              "strAwayTeam": "B", "intHomeScore": "1", "intAwayScore": "0",
                              "strStatus": "1H"}]}
    monkeypatch.setattr(feed, "_get", lambda *a, **k: payload)
    rows = feed.livescore()
    assert rows[0]["score"] == "1:0" and rows[0]["status"] == "1H"


def test_pinnacle_odds_follow_designation(monkeypatch):
    """1 = home, X = draw, 2 = away — независимо от порядка в ответе API."""
    matchups = [{"id": 7, "type": "matchup", "startTime": "2026-12-05T16:30:00Z",
                 "participants": [{"alignment": "home", "name": "Parma"},
                                  {"alignment": "away", "name": "Fiorentina"}],
                 "league": {"name": "Serie A"}}]
    markets = [{"matchupId": 7, "period": 0, "key": "s;0;m",
                "prices": [{"designation": "away", "price": -147},
                           {"designation": "draw", "price": 309},
                           {"designation": "home", "price": 373}]}]
    payloads = {"/sports/29/matchups": matchups, "/sports/29/markets/straight": markets}
    monkeypatch.setattr(liveodds, "_get", lambda path, timeout=15.0: payloads[path])
    row = liveodds.live_moneyline(1)[0]
    assert row["home"] == "Parma" and row["away"] == "Fiorentina"
    assert row["odds"][0] > row["odds"][2], "домашний кэф должен быть выше гостевого"
    assert abs(row["odds"][1] - (1 + 309 / 100)) < 0.01, "ничья — из designation=draw"
