from __future__ import annotations

from sports_analyzer.analyzers.football import FootballAnalyzer
from sports_analyzer.analyzers.nba import NBAAnalyzer
from sports_analyzer.history import football_history, nba_history
from sports_analyzer.providers.espn import ESPNProvider
from sports_analyzer.reporting import rows_to_payload


def build_live_football_payload(competition: str, days_ahead: int, top: int) -> dict:
    provider = ESPNProvider()
    analyzer = FootballAnalyzer()
    history = football_history(competition)
    upcoming = provider.load_upcoming_football(competition, days_ahead=days_ahead)
    projections = analyzer.project_upcoming_events(history, upcoming[:top])
    power = analyzer.power_table(history)[:top]
    payload = rows_to_payload(power, projections)
    payload["source"] = "espn_upcoming + local_form_model"
    payload["competition"] = competition
    payload["upcoming_matches"] = len(upcoming)
    return payload


def build_live_nba_payload(days_ahead: int, top: int) -> dict:
    provider = ESPNProvider()
    analyzer = NBAAnalyzer()
    try:
        history = provider.load_recent_nba_games(days_back=30)
    except Exception:
        history = nba_history()
    if not history:
        history = nba_history()
    upcoming = provider.load_upcoming_nba(days_ahead=days_ahead)
    projections = analyzer.project_upcoming_games(history, upcoming[:top])
    power = analyzer.power_table(history)[:top]
    payload = rows_to_payload(power, projections)
    payload["source"] = "espn_upcoming + espn_recent_or_local_fallback"
    payload["competition"] = "nba"
    payload["upcoming_games"] = len(upcoming)
    return payload
