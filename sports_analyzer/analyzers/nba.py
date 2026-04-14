from __future__ import annotations

from collections import defaultdict
from math import exp

from sports_analyzer.models import AnalysisRow, GameRecord, MatchProjection, TeamMetrics, normalize_probability_map
from sports_analyzer.providers.espn import UpcomingEvent

K_FACTOR = 24.0
HOME_ADVANTAGE = 65.0


def _expected_result(home_elo: float, away_elo: float) -> float:
    return 1 / (1 + 10 ** ((away_elo - home_elo) / 400))


class NBAAnalyzer:
    def build_team_metrics(self, games: list[GameRecord]) -> dict[str, TeamMetrics]:
        metrics: dict[str, TeamMetrics] = defaultdict(lambda: TeamMetrics(team=""))
        for game in games:
            for team in (game.home_team, game.away_team):
                if not metrics[team].team:
                    metrics[team] = TeamMetrics(team=team)

            home = metrics[game.home_team]
            away = metrics[game.away_team]

            home.games += 1
            away.games += 1
            home.points_for += game.home_score
            home.points_against += game.away_score
            away.points_for += game.away_score
            away.points_against += game.home_score

            if game.home_score > game.away_score:
                home.wins += 1
                away.losses += 1
                home_result, away_result = 1.0, 0.0
            else:
                away.wins += 1
                home.losses += 1
                home_result, away_result = 0.0, 1.0

            home.recent_results.append(home_result)
            away.recent_results.append(away_result)

            expected_home = _expected_result(home.elo + HOME_ADVANTAGE, away.elo)
            expected_away = 1 - expected_home
            margin = abs(game.home_score - game.away_score)
            multiplier = 1 + (margin / 25)
            home.elo += K_FACTOR * multiplier * (home_result - expected_home)
            away.elo += K_FACTOR * multiplier * (away_result - expected_away)

        return dict(metrics)

    def power_table(self, games: list[GameRecord]) -> list[AnalysisRow]:
        metrics = self.build_team_metrics(games)
        rows: list[AnalysisRow] = []
        for team, item in metrics.items():
            net_rating = item.offense - item.defense
            strength = (item.elo - 1400) / 100 + item.recent_form * 2 + net_rating / 8
            rows.append(
                AnalysisRow(
                    team=team,
                    rating=round(item.elo, 2),
                    form=round(item.recent_form, 3),
                    offense=round(item.offense, 3),
                    defense=round(item.defense, 3),
                    strength_index=round(strength, 3),
                )
            )
        return sorted(rows, key=lambda row: row.strength_index, reverse=True)

    def project_games(self, games: list[GameRecord], top: int = 5) -> list[MatchProjection]:
        metrics = self.build_team_metrics(games)
        projections: list[MatchProjection] = []
        for game in games[-top:]:
            home = metrics[game.home_team]
            away = metrics[game.away_team]
            elo_delta = (home.elo + HOME_ADVANTAGE) - away.elo
            form_delta = (home.recent_form - away.recent_form) * 100
            net_edge = ((home.offense - home.defense) - (away.offense - away.defense)) * 3
            raw_home = 1 / (1 + exp(-(elo_delta + form_delta + net_edge) / 90))
            probs = normalize_probability_map({"home": raw_home, "away": 1 - raw_home, "draw": 0.0})

            expected_home = (home.offense + away.defense) / 2 + 3
            expected_away = (away.offense + home.defense) / 2
            confidence = min(0.97, 0.52 + abs(probs["home"] - probs["away"]))
            projections.append(
                MatchProjection(
                    home_team=game.home_team,
                    away_team=game.away_team,
                    home_win_prob=round(probs["home"], 3),
                    draw_prob=0.0,
                    away_win_prob=round(probs["away"], 3),
                    expected_home_score=round(expected_home, 1),
                    expected_away_score=round(expected_away, 1),
                    confidence=round(confidence, 3),
                )
            )
        return projections

    def project_upcoming_games(self, history: list[GameRecord], upcoming: list[UpcomingEvent]) -> list[MatchProjection]:
        metrics = self.build_team_metrics(history)
        projections: list[MatchProjection] = []
        for event in upcoming:
            home = metrics.get(event.home_team, TeamMetrics(team=event.home_team))
            away = metrics.get(event.away_team, TeamMetrics(team=event.away_team))
            elo_delta = (home.elo + HOME_ADVANTAGE) - away.elo
            form_delta = (home.recent_form - away.recent_form) * 100
            net_edge = ((home.offense - home.defense) - (away.offense - away.defense)) * 3
            raw_home = 1 / (1 + exp(-(elo_delta + form_delta + net_edge) / 90))
            probs = normalize_probability_map({"home": raw_home, "away": 1 - raw_home, "draw": 0.0})

            expected_home = max(90.0, (home.offense + away.defense) / 2 + 3)
            expected_away = max(88.0, (away.offense + home.defense) / 2)
            confidence = min(0.97, 0.52 + abs(probs["home"] - probs["away"]))
            projections.append(
                MatchProjection(
                    home_team=event.home_team,
                    away_team=event.away_team,
                    home_win_prob=round(probs["home"], 3),
                    draw_prob=0.0,
                    away_win_prob=round(probs["away"], 3),
                    expected_home_score=round(expected_home, 1),
                    expected_away_score=round(expected_away, 1),
                    confidence=round(confidence, 3),
                )
            )
        return projections
