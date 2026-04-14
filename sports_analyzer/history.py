from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sports_analyzer.models import GameRecord, MatchRecord


def _iso_day(offset_days: int) -> str:
    return (datetime.now(UTC).date() + timedelta(days=offset_days)).isoformat()


def football_history(competition: str) -> list[MatchRecord]:
    base_map = {
        "premier_league": [("Liverpool", "Arsenal", 1, 2), ("Chelsea", "Manchester City", 1, 3), ("Newcastle United", "Tottenham Hotspur", 1, 1), ("Manchester United", "Chelsea", 2, 0), ("Arsenal", "Tottenham Hotspur", 2, 1), ("Manchester City", "Liverpool", 2, 2)],
        "la_liga": [("Real Madrid", "Barcelona", 2, 1), ("Atlético Madrid", "Sevilla", 1, 0), ("Barcelona", "Girona", 3, 1), ("Real Sociedad", "Athletic Club", 2, 1), ("Real Madrid", "Atlético Madrid", 2, 2), ("Barcelona", "Sevilla", 2, 0)],
        "bundesliga": [("Bayern Munich", "Borussia Dortmund", 3, 1), ("Bayer Leverkusen", "RB Leipzig", 2, 0), ("Eintracht Frankfurt", "VfB Stuttgart", 1, 1), ("Bayern Munich", "Eintracht Frankfurt", 2, 1), ("RB Leipzig", "Borussia Dortmund", 1, 2), ("Bayer Leverkusen", "Bayern Munich", 1, 1)],
        "serie_a": [("Inter Milan", "Juventus", 2, 1), ("AC Milan", "Napoli", 1, 2), ("AS Roma", "Atalanta", 2, 2), ("Napoli", "Inter Milan", 1, 1), ("Juventus", "AC Milan", 1, 0), ("Atalanta", "Lazio", 3, 1)],
        "ligue_1": [("Paris Saint-Germain", "Marseille", 3, 1), ("Monaco", "Lille", 2, 2), ("Lyon", "Nice", 1, 0), ("Paris Saint-Germain", "Monaco", 2, 2), ("Lille", "Marseille", 1, 1), ("Lyon", "Paris Saint-Germain", 1, 2)],
        "champions_league": [("Real Madrid", "Bayern Munich", 2, 1), ("Manchester City", "Paris Saint-Germain", 2, 2), ("Barcelona", "Inter Milan", 2, 1), ("Arsenal", "Atlético Madrid", 1, 0), ("Bayern Munich", "Manchester City", 1, 1), ("Paris Saint-Germain", "Inter Milan", 3, 1)],
    }
    rows = []
    fixtures = base_map[competition]
    for idx, (home, away, hs, aw) in enumerate(fixtures, start=1):
        rows.append(
            MatchRecord(
                competition=competition,
                season="2025-26",
                date=_iso_day(-idx * 3),
                home_team=home,
                away_team=away,
                home_score=hs,
                away_score=aw,
            )
        )
    return rows


def nba_history() -> list[GameRecord]:
    base = [
        ("Boston Celtics", "Milwaukee Bucks", 118, 110),
        ("Denver Nuggets", "Phoenix Suns", 121, 114),
        ("Los Angeles Lakers", "Golden State Warriors", 112, 116),
        ("New York Knicks", "Miami Heat", 108, 102),
        ("Oklahoma City Thunder", "Dallas Mavericks", 125, 119),
        ("Boston Celtics", "New York Knicks", 120, 109),
        ("Golden State Warriors", "Denver Nuggets", 107, 115),
        ("Miami Heat", "Oklahoma City Thunder", 104, 112),
    ]
    rows = []
    for idx, (home, away, hs, aw) in enumerate(base, start=1):
        rows.append(
            GameRecord(
                season="2025-26",
                date=_iso_day(-idx * 2),
                home_team=home,
                away_team=away,
                home_score=hs,
                away_score=aw,
            )
        )
    return rows
