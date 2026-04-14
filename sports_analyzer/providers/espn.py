from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sports_analyzer.models import GameRecord, MatchRecord

BASE = "https://site.api.espn.com/apis/site/v2/sports"

FOOTBALL_LEAGUES = {
    "premier_league": "eng.1",
    "la_liga": "esp.1",
    "bundesliga": "ger.1",
    "serie_a": "ita.1",
    "ligue_1": "fra.1",
    "champions_league": "uefa.champions",
}


@dataclass
class UpcomingEvent:
    competition: str
    date: str
    home_team: str
    away_team: str
    home_abbr: str
    away_abbr: str
    status: str


class ESPNProvider:
    def __init__(self, timeout: int = 20):
        self.timeout = timeout

    def _fetch_json(self, url: str) -> dict[str, Any]:
        request = urllib.request.Request(url, headers={"User-Agent": "sports-analyzer/1.0"})
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return json.load(response)

    def _date_window(self, days_ahead: int) -> str:
        start = datetime.now(UTC).strftime("%Y%m%d")
        end = (datetime.now(UTC) + timedelta(days=days_ahead)).strftime("%Y%m%d")
        return f"{start}-{end}"

    def load_upcoming_football(self, competition: str, days_ahead: int = 7) -> list[UpcomingEvent]:
        slug = FOOTBALL_LEAGUES[competition]
        dates = self._date_window(days_ahead)
        url = f"{BASE}/soccer/{slug}/scoreboard?{urllib.parse.urlencode({'dates': dates})}"
        data = self._fetch_json(url)
        return self._parse_football_events(competition, data)

    def load_upcoming_nba(self, days_ahead: int = 7) -> list[UpcomingEvent]:
        events: list[UpcomingEvent] = []
        now = datetime.now(UTC).date()
        for offset in range(days_ahead + 1):
            target = (now + timedelta(days=offset)).strftime("%Y%m%d")
            url = f"{BASE}/basketball/nba/scoreboard?{urllib.parse.urlencode({'dates': target})}"
            data = self._fetch_json(url)
            events.extend(self._parse_nba_events(data))
        return events

    def load_recent_nba_games(self, days_back: int = 30) -> list[GameRecord]:
        games: list[GameRecord] = []
        now = datetime.now(UTC).date()
        for offset in range(days_back, -1, -1):
            target = (now - timedelta(days=offset)).strftime("%Y%m%d")
            url = f"{BASE}/basketball/nba/scoreboard?{urllib.parse.urlencode({'dates': target})}"
            data = self._fetch_json(url)
            for event in data.get("events", []):
                competition = event.get("competitions", [{}])[0]
                status = competition.get("status", {}).get("type", {}).get("state")
                if status != "post":
                    continue
                teams = competition.get("competitors", [])
                home = next((team for team in teams if team.get("homeAway") == "home"), None)
                away = next((team for team in teams if team.get("homeAway") == "away"), None)
                if not home or not away:
                    continue
                games.append(
                    GameRecord(
                        season=str(event.get("season", {}).get("year", "")),
                        date=event.get("date", ""),
                        home_team=home["team"]["displayName"],
                        away_team=away["team"]["displayName"],
                        home_score=int(home.get("score", 0) or 0),
                        away_score=int(away.get("score", 0) or 0),
                    )
                )
        return games

    def _parse_football_events(self, competition: str, data: dict[str, Any]) -> list[UpcomingEvent]:
        events: list[UpcomingEvent] = []
        for event in data.get("events", []):
            contest = event.get("competitions", [{}])[0]
            status = contest.get("status", {}).get("type", {}).get("state", "unknown")
            teams = contest.get("competitors", [])
            home = next((team for team in teams if team.get("homeAway") == "home"), None)
            away = next((team for team in teams if team.get("homeAway") == "away"), None)
            if not home or not away:
                continue
            if status != "pre":
                continue
            events.append(
                UpcomingEvent(
                    competition=competition,
                    date=event.get("date", ""),
                    home_team=home["team"]["displayName"],
                    away_team=away["team"]["displayName"],
                    home_abbr=home["team"].get("abbreviation", home["team"]["displayName"][:3]),
                    away_abbr=away["team"].get("abbreviation", away["team"]["displayName"][:3]),
                    status=status,
                )
            )
        return events

    def _parse_nba_events(self, data: dict[str, Any]) -> list[UpcomingEvent]:
        events: list[UpcomingEvent] = []
        for event in data.get("events", []):
            competition = event.get("competitions", [{}])[0]
            status = competition.get("status", {}).get("type", {}).get("state", "unknown")
            teams = competition.get("competitors", [])
            home = next((team for team in teams if team.get("homeAway") == "home"), None)
            away = next((team for team in teams if team.get("homeAway") == "away"), None)
            if not home or not away or status != "pre":
                continue
            events.append(
                UpcomingEvent(
                    competition="nba",
                    date=event.get("date", ""),
                    home_team=home["team"]["displayName"],
                    away_team=away["team"]["displayName"],
                    home_abbr=home["team"].get("abbreviation", home["team"]["displayName"][:3]),
                    away_abbr=away["team"].get("abbreviation", away["team"]["displayName"][:3]),
                    status=status,
                )
            )
        return events


def event_to_match_record(event: UpcomingEvent) -> MatchRecord:
    return MatchRecord(
        competition=event.competition,
        season="upcoming",
        date=event.date,
        home_team=event.home_team,
        away_team=event.away_team,
        home_score=0,
        away_score=0,
    )
