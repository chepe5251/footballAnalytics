from __future__ import annotations

from collections import defaultdict
from math import exp, sqrt

from sports_analyzer.models import AnalysisRow, GameRecord, MatchProjection, TeamMetrics
from sports_analyzer.providers.espn import UpcomingEvent

K_FACTOR = 24.0
HOME_ADVANTAGE_ELO = 65.0
DEFAULT_PARAMS = {
    "min_partidos_estables": 20,
    "n_max_forma": 5,
    "elo_escala": 150.0,
    "net_rating_escala": 10.0,
    "peso_elo": 0.45,
    "peso_net": 0.40,
    "peso_forma": 0.15,
    "home_advantage": 0.18,
    "delta_clip": 3.5,
    "logit_k": 2.0,
}


def _expected_result(home_elo: float, away_elo: float) -> float:
    return 1 / (1 + 10 ** ((away_elo - home_elo) / 400))


def _forma_score(forma: float, n_max: int) -> float:
    if n_max <= 0:
        return 0.0
    return (forma / n_max) - 0.5


def _shrink_value(valor: float, partidos: int, min_partidos_estables: int, baseline: float) -> float:
    peso = min(1.0, partidos / float(min_partidos_estables)) if min_partidos_estables > 0 else 1.0
    return peso * valor + (1.0 - peso) * baseline


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _std(values: list[float], mean_value: float) -> float:
    if len(values) < 2:
        return 1.0
    variance = sum((value - mean_value) ** 2 for value in values) / len(values)
    return sqrt(variance) if variance > 0 else 1.0


def _z_score(value: float, mu: float, sigma: float) -> float:
    if sigma == 0:
        return 0.0
    return (value - mu) / sigma


class NBAAnalyzer:
    def __init__(self, params: dict | None = None):
        self.params = {**DEFAULT_PARAMS, **(params or {})}
        weight_sum = self.params["peso_elo"] + self.params["peso_net"] + self.params["peso_forma"]
        if abs(weight_sum - 1.0) > 0.05:
            total = weight_sum or 1.0
            self.params["peso_elo"] /= total
            self.params["peso_net"] /= total
            self.params["peso_forma"] /= total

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

            expected_home = _expected_result(home.elo + HOME_ADVANTAGE_ELO, away.elo)
            expected_away = 1 - expected_home
            margin = abs(game.home_score - game.away_score)
            multiplier = 1 + (margin / 25)
            home.elo += K_FACTOR * multiplier * (home_result - expected_home)
            away.elo += K_FACTOR * multiplier * (away_result - expected_away)

        return dict(metrics)

    def _league_baselines(self, metrics: dict[str, TeamMetrics]) -> tuple[float, float]:
        teams = [team for team in metrics.values() if team.games]
        if not teams:
            return 110.0, 1500.0
        promedio_puntos_equipo = sum(team.offense for team in teams) / len(teams)
        elo_promedio_liga = sum(team.elo for team in teams) / len(teams)
        return promedio_puntos_equipo, elo_promedio_liga

    def _strength_index(self, team: TeamMetrics, promedio_puntos_equipo: float, elo_promedio_liga: float) -> float:
        off = _shrink_value(team.offense if team.games else promedio_puntos_equipo, team.games, self.params["min_partidos_estables"], promedio_puntos_equipo)
        defense = _shrink_value(team.defense if team.games else promedio_puntos_equipo, team.games, self.params["min_partidos_estables"], promedio_puntos_equipo)
        net = _shrink_value(off - defense, team.games, self.params["min_partidos_estables"], 0.0)
        elo_component = (team.elo - elo_promedio_liga) / self.params["elo_escala"]
        net_component = net / self.params["net_rating_escala"]
        forma_component = _forma_score(team.recent_form, self.params["n_max_forma"])
        return (
            self.params["peso_elo"] * elo_component
            + self.params["peso_net"] * net_component
            + self.params["peso_forma"] * forma_component
        )

    def power_table(self, games: list[GameRecord]) -> list[AnalysisRow]:
        metrics = self.build_team_metrics(games)
        teams = list(metrics.values())
        promedio_puntos_equipo, elo_promedio_liga = self._league_baselines(metrics)

        elo_values = [team.elo for team in teams]
        form_values = [team.recent_form for team in teams]
        net_values = [team.offense - team.defense for team in teams]

        mu_elo = _mean(elo_values)
        mu_form = _mean(form_values)
        mu_net = _mean(net_values)
        sigma_elo = _std(elo_values, mu_elo)
        sigma_form = _std(form_values, mu_form)
        sigma_net = _std(net_values, mu_net)

        rows: list[AnalysisRow] = []
        for team, item in metrics.items():
            net = item.offense - item.defense
            z_elo = _z_score(item.elo, mu_elo, sigma_elo)
            z_form = _z_score(item.recent_form, mu_form, sigma_form)
            z_net = _z_score(net, mu_net, sigma_net)
            strength = self.params["peso_elo"] * z_elo + self.params["peso_net"] * z_net + self.params["peso_forma"] * z_form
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

    def _project(self, home: TeamMetrics, away: TeamMetrics, home_team: str, away_team: str, promedio_puntos_equipo: float, elo_promedio_liga: float) -> MatchProjection:
        off_home = _shrink_value(home.offense if home.games else promedio_puntos_equipo, home.games, self.params["min_partidos_estables"], promedio_puntos_equipo)
        def_home = _shrink_value(home.defense if home.games else promedio_puntos_equipo, home.games, self.params["min_partidos_estables"], promedio_puntos_equipo)
        net_home = _shrink_value(off_home - def_home, home.games, self.params["min_partidos_estables"], 0.0)

        off_away = _shrink_value(away.offense if away.games else promedio_puntos_equipo, away.games, self.params["min_partidos_estables"], promedio_puntos_equipo)
        def_away = _shrink_value(away.defense if away.games else promedio_puntos_equipo, away.games, self.params["min_partidos_estables"], promedio_puntos_equipo)
        net_away = _shrink_value(off_away - def_away, away.games, self.params["min_partidos_estables"], 0.0)

        si_home = self._strength_index(home, promedio_puntos_equipo, elo_promedio_liga)
        si_away = self._strength_index(away, promedio_puntos_equipo, elo_promedio_liga)
        delta = (si_home - si_away) + self.params["home_advantage"]
        delta = max(-self.params["delta_clip"], min(self.params["delta_clip"], delta))
        p_local = 1.0 / (1.0 + exp(-self.params["logit_k"] * delta))
        p_visit = 1.0 - p_local

        expected_home = max(85.0, (off_home + def_away) / 2 + 2.5)
        expected_away = max(85.0, (off_away + def_home) / 2)
        confidence = min(0.98, 0.5 + abs(p_local - p_visit))
        return MatchProjection(
            home_team=home_team,
            away_team=away_team,
            home_win_prob=round(p_local, 3),
            draw_prob=0.0,
            away_win_prob=round(p_visit, 3),
            expected_home_score=round(expected_home, 1),
            expected_away_score=round(expected_away, 1),
            confidence=round(confidence, 3),
        )

    def project_games(self, games: list[GameRecord], top: int = 5) -> list[MatchProjection]:
        metrics = self.build_team_metrics(games)
        promedio_puntos_equipo, elo_promedio_liga = self._league_baselines(metrics)
        projections: list[MatchProjection] = []
        for game in games[-top:]:
            projections.append(self._project(metrics[game.home_team], metrics[game.away_team], game.home_team, game.away_team, promedio_puntos_equipo, elo_promedio_liga))
        return projections

    def project_upcoming_games(self, history: list[GameRecord], upcoming: list[UpcomingEvent]) -> list[MatchProjection]:
        metrics = self.build_team_metrics(history)
        promedio_puntos_equipo, elo_promedio_liga = self._league_baselines(metrics)
        projections: list[MatchProjection] = []
        for event in upcoming:
            home = metrics.get(event.home_team, TeamMetrics(team=event.home_team))
            away = metrics.get(event.away_team, TeamMetrics(team=event.away_team))
            projections.append(self._project(home, away, event.home_team, event.away_team, promedio_puntos_equipo, elo_promedio_liga))
        return projections
