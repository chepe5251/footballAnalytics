from __future__ import annotations

from sports_analyzer.analyzers.football import FootballAnalyzer
from sports_analyzer.analyzers.nba import NBAAnalyzer
from sports_analyzer.history import football_history, nba_history
from sports_analyzer.providers.espn import ESPNProvider
from sports_analyzer.reporting import rows_to_payload


def _rows_index(rows: list) -> dict:
    return {row.team: row for row in rows}


def build_live_football_payload(competition: str, days_ahead: int, top: int) -> dict:
    provider = ESPNProvider()
    analyzer = FootballAnalyzer()
    history = football_history(competition)
    upcoming = provider.load_upcoming_football(competition, days_ahead=days_ahead)
    all_power = analyzer.power_table(history)
    projections = analyzer.project_upcoming_events(history, upcoming[:top])
    power = all_power[:top]
    power_index = _rows_index(all_power)
    payload = rows_to_payload(power, projections)
    payload["upcoming_detail"] = []
    for event, projection in zip(upcoming[:top], projections):
        home_metrics = power_index.get(event.home_team)
        away_metrics = power_index.get(event.away_team)
        payload["upcoming_detail"].append(
            {
                "date": event.date,
                "home_team": event.home_team,
                "away_team": event.away_team,
                "home_abbr": event.home_abbr,
                "away_abbr": event.away_abbr,
                "metrics": {
                    "home": {
                        "rating": getattr(home_metrics, "rating", 1500.0),
                        "form": getattr(home_metrics, "form", 0.0),
                        "offense": getattr(home_metrics, "offense", 0.0),
                        "defense": getattr(home_metrics, "defense", 0.0),
                        "strength_index": getattr(home_metrics, "strength_index", 0.0),
                    },
                    "away": {
                        "rating": getattr(away_metrics, "rating", 1500.0),
                        "form": getattr(away_metrics, "form", 0.0),
                        "offense": getattr(away_metrics, "offense", 0.0),
                        "defense": getattr(away_metrics, "defense", 0.0),
                        "strength_index": getattr(away_metrics, "strength_index", 0.0),
                    },
                },
                "projection": {
                    "home_win_prob": projection.home_win_prob,
                    "draw_prob": projection.draw_prob,
                    "away_win_prob": projection.away_win_prob,
                    "expected_home_score": projection.expected_home_score,
                    "expected_away_score": projection.expected_away_score,
                    "confidence": projection.confidence,
                },
            }
        )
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
    all_power = analyzer.power_table(history)
    projections = analyzer.project_upcoming_games(history, upcoming[:top])
    power = all_power[:top]
    power_index = _rows_index(all_power)
    payload = rows_to_payload(power, projections)
    payload["upcoming_detail"] = []
    for event, projection in zip(upcoming[:top], projections):
        home_metrics = power_index.get(event.home_team)
        away_metrics = power_index.get(event.away_team)
        payload["upcoming_detail"].append(
            {
                "date": event.date,
                "home_team": event.home_team,
                "away_team": event.away_team,
                "home_abbr": event.home_abbr,
                "away_abbr": event.away_abbr,
                "metrics": {
                    "home": {
                        "rating": getattr(home_metrics, "rating", 1500.0),
                        "form": getattr(home_metrics, "form", 0.0),
                        "offense": getattr(home_metrics, "offense", 0.0),
                        "defense": getattr(home_metrics, "defense", 0.0),
                        "strength_index": getattr(home_metrics, "strength_index", 0.0),
                        "net": round(getattr(home_metrics, "offense", 0.0) - getattr(home_metrics, "defense", 0.0), 3),
                    },
                    "away": {
                        "rating": getattr(away_metrics, "rating", 1500.0),
                        "form": getattr(away_metrics, "form", 0.0),
                        "offense": getattr(away_metrics, "offense", 0.0),
                        "defense": getattr(away_metrics, "defense", 0.0),
                        "strength_index": getattr(away_metrics, "strength_index", 0.0),
                        "net": round(getattr(away_metrics, "offense", 0.0) - getattr(away_metrics, "defense", 0.0), 3),
                    },
                },
                "projection": {
                    "home_win_prob": projection.home_win_prob,
                    "away_win_prob": projection.away_win_prob,
                    "expected_home_score": projection.expected_home_score,
                    "expected_away_score": projection.expected_away_score,
                    "confidence": projection.confidence,
                },
            }
        )
    payload["source"] = "espn_upcoming + espn_recent_or_local_fallback"
    payload["competition"] = "nba"
    payload["upcoming_games"] = len(upcoming)
    return payload
