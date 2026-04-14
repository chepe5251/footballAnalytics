from __future__ import annotations

from pathlib import Path

from sports_analyzer.models import GameRecord, MatchRecord
from sports_analyzer.providers.base import JsonFileProvider

BASE_PATH = Path(__file__).resolve().parent.parent / "data"

FOOTBALL_COMPETITIONS = {
    "premier_league": "football/premier_league.json",
    "la_liga": "football/la_liga.json",
    "bundesliga": "football/bundesliga.json",
    "serie_a": "football/serie_a.json",
    "ligue_1": "football/ligue_1.json",
    "champions_league": "football/champions_league.json",
}

NBA_DATASET = "nba/nba.json"


class SampleDataProvider:
    def __init__(self) -> None:
        self.provider = JsonFileProvider(BASE_PATH)

    def football_competitions(self) -> list[str]:
        return sorted(FOOTBALL_COMPETITIONS)

    def load_football_matches(self, competition: str) -> list[MatchRecord]:
        if competition not in FOOTBALL_COMPETITIONS:
            raise ValueError(f"Competición desconocida: {competition}")
        raw = self.provider.load(FOOTBALL_COMPETITIONS[competition])
        return [MatchRecord(**item) for item in raw]

    def load_nba_games(self) -> list[GameRecord]:
        raw = self.provider.load(NBA_DATASET)
        return [GameRecord(**item) for item in raw]
