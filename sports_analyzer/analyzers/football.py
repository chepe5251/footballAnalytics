from __future__ import annotations

from collections import defaultdict
from math import exp

from sports_analyzer.models import AnalysisRow, MatchProjection, MatchRecord, TeamMetrics, normalize_probability_map
from sports_analyzer.providers.espn import UpcomingEvent

K_FACTOR = 28.0
HOME_ADVANTAGE = 55.0


def _expected_result(home_elo: float, away_elo: float) -> float:
    return 1 / (1 + 10 ** ((away_elo - home_elo) / 400))


def _result_value(goals_for: int, goals_against: int) -> float:
    if goals_for > goals_against:
        return 1.0
    if goals_for == goals_against:
        return 0.5
    return 0.0


class FootballAnalyzer:
    def build_team_metrics(self, matches: list[MatchRecord]) -> dict[str, TeamMetrics]:
        metrics: dict[str, TeamMetrics] = defaultdict(lambda: TeamMetrics(team=""))
        for match in matches:
            for team in (match.home_team, match.away_team):
                if not metrics[team].team:
                    metrics[team] = TeamMetrics(team=team)

            home = metrics[match.home_team]
            away = metrics[match.away_team]

            home.games += 1
            away.games += 1
            home.points_for += match.home_score
            home.points_against += match.away_score
            away.points_for += match.away_score
            away.points_against += match.home_score

            home_result = _result_value(match.home_score, match.away_score)
            away_result = _result_value(match.away_score, match.home_score)
            home.recent_results.append(home_result)
            away.recent_results.append(away_result)

            if home_result == 1.0:
                home.wins += 1
                away.losses += 1
            elif home_result == 0.5:
                home.draws += 1
                away.draws += 1
            else:
                away.wins += 1
                home.losses += 1

            expected_home = _expected_result(home.elo + HOME_ADVANTAGE, away.elo)
            expected_away = 1 - expected_home
            margin = abs(match.home_score - match.away_score)
            multiplier = 1 + (margin * 0.15)
            home.elo += K_FACTOR * multiplier * (home_result - expected_home)
            away.elo += K_FACTOR * multiplier * (away_result - expected_away)

        return dict(metrics)

    def power_table(self, matches: list[MatchRecord]) -> list[AnalysisRow]:
        metrics = self.build_team_metrics(matches)
        rows: list[AnalysisRow] = []
        for team, item in metrics.items():
            strength = (
                (item.elo - 1400) / 100
                + item.recent_form * 2.4
                + item.offense * 1.1
                - item.defense * 0.9
            )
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

    def project_next_matches(self, matches: list[MatchRecord], top: int = 5) -> list[MatchProjection]:
        metrics = self.build_team_metrics(matches)
        projections: list[MatchProjection] = []
        for match in matches[-top:]:
            home = metrics[match.home_team]
            away = metrics[match.away_team]
            elo_delta = (home.elo + HOME_ADVANTAGE) - away.elo
            form_delta = (home.recent_form - away.recent_form) * 100
            attack_edge = (home.offense - away.defense) - (away.offense - home.defense)

            raw_home = 1 / (1 + exp(-(elo_delta + form_delta + attack_edge * 25) / 120))
            raw_away = 1 - raw_home
            draw = max(0.12, 0.28 - abs(raw_home - raw_away) * 0.2)
            probs = normalize_probability_map(
                {"home": raw_home * 0.88, "draw": draw, "away": raw_away * 0.88}
            )

            expected_home = max(0.2, (home.offense + away.defense) / 2 + (home.recent_form * 0.35))
            expected_away = max(0.2, (away.offense + home.defense) / 2 + (away.recent_form * 0.25))
            confidence = min(0.95, 0.5 + abs(probs["home"] - probs["away"]))
            projections.append(
                MatchProjection(
                    home_team=match.home_team,
                    away_team=match.away_team,
                    home_win_prob=round(probs["home"], 3),
                    draw_prob=round(probs["draw"], 3),
                    away_win_prob=round(probs["away"], 3),
                    expected_home_score=round(expected_home, 2),
                    expected_away_score=round(expected_away, 2),
                    confidence=round(confidence, 3),
                )
            )
        return projections

    def project_upcoming_events(self, history: list[MatchRecord], upcoming: list[UpcomingEvent]) -> list[MatchProjection]:
        metrics = self.build_team_metrics(history)
        projections: list[MatchProjection] = []
        for event in upcoming:
            home = metrics.get(event.home_team, TeamMetrics(team=event.home_team))
            away = metrics.get(event.away_team, TeamMetrics(team=event.away_team))
            elo_delta = (home.elo + HOME_ADVANTAGE) - away.elo
            form_delta = (home.recent_form - away.recent_form) * 100
            attack_edge = (home.offense - away.defense) - (away.offense - home.defense)

            raw_home = 1 / (1 + exp(-(elo_delta + form_delta + attack_edge * 25) / 120))
            raw_away = 1 - raw_home
            draw = max(0.12, 0.28 - abs(raw_home - raw_away) * 0.2)
            probs = normalize_probability_map({"home": raw_home * 0.88, "draw": draw, "away": raw_away * 0.88})

            expected_home = max(0.4, (home.offense + away.defense) / 2 + (home.recent_form * 0.35))
            expected_away = max(0.3, (away.offense + home.defense) / 2 + (away.recent_form * 0.25))
            confidence = min(0.95, 0.5 + abs(probs["home"] - probs["away"]))
            projections.append(
                MatchProjection(
                    home_team=event.home_team,
                    away_team=event.away_team,
                    home_win_prob=round(probs["home"], 3),
                    draw_prob=round(probs["draw"], 3),
                    away_win_prob=round(probs["away"], 3),
                    expected_home_score=round(expected_home, 2),
                    expected_away_score=round(expected_away, 2),
                    confidence=round(confidence, 3),
                )
            )
        return projections
