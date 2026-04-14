from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from math import exp, factorial, sqrt

from sports_analyzer.models import AnalysisRow, MatchProjection, MatchRecord, TeamMetrics
from sports_analyzer.providers.espn import UpcomingEvent

K_FACTOR = 28.0
HOME_ADVANTAGE_ELO = 55.0
DEFAULT_PARAMS = {
    "home_advantage": 1.15,
    "elo_k": 0.10,
    "elo_escala": 400.0,
    "forma_k": 0.10,
    "n_max_forma": 5,
    "max_goles": 6,
}


@dataclass
class LeagueContext:
    media_goles_equipo: float
    ataque_medio: float
    defensa_media: float


def _expected_result(home_elo: float, away_elo: float) -> float:
    return 1 / (1 + 10 ** ((away_elo - home_elo) / 400))


def _result_value(goals_for: int, goals_against: int) -> float:
    if goals_for > goals_against:
        return 1.0
    if goals_for == goals_against:
        return 0.5
    return 0.0


def _poisson_prob(lam: float, k: int) -> float:
    return exp(-lam) * (lam**k) / factorial(k)


def _forma_factor(forma: float, n_max: int, forma_k: float) -> float:
    if n_max <= 0:
        return 1.0
    forma_norm = (forma / n_max) - 0.5
    return 1.0 + forma_k * forma_norm * 2.0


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


class FootballAnalyzer:
    def __init__(self, params: dict | None = None):
        self.params = {**DEFAULT_PARAMS, **(params or {})}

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

            expected_home = _expected_result(home.elo + HOME_ADVANTAGE_ELO, away.elo)
            expected_away = 1 - expected_home
            margin = abs(match.home_score - match.away_score)
            multiplier = 1 + (margin * 0.15)
            home.elo += K_FACTOR * multiplier * (home_result - expected_home)
            away.elo += K_FACTOR * multiplier * (away_result - expected_away)

        return dict(metrics)

    def _league_context(self, metrics: dict[str, TeamMetrics]) -> LeagueContext:
        teams = list(metrics.values())
        if not teams:
            return LeagueContext(media_goles_equipo=1.35, ataque_medio=1.35, defensa_media=1.35)
        total_gf = sum(team.points_for for team in teams)
        total_games = sum(team.games for team in teams)
        per_team_attacks = [team.offense for team in teams if team.games]
        per_team_defenses = [team.defense for team in teams if team.games]
        fallback = 1.35
        return LeagueContext(
            media_goles_equipo=(total_gf / total_games) if total_games else fallback,
            ataque_medio=(sum(per_team_attacks) / len(per_team_attacks)) if per_team_attacks else fallback,
            defensa_media=(sum(per_team_defenses) / len(per_team_defenses)) if per_team_defenses else fallback,
        )

    def _compute_lambdas(self, home: TeamMetrics, away: TeamMetrics, league: LeagueContext) -> tuple[float, float]:
        atk_local = home.offense if home.games else league.ataque_medio
        def_local = home.defense if home.games else league.defensa_media
        atk_visit = away.offense if away.games else league.ataque_medio
        def_visit = away.defense if away.games else league.defensa_media

        lam_local = league.media_goles_equipo * (atk_local / league.ataque_medio) * (def_visit / league.defensa_media)
        lam_visit = league.media_goles_equipo * (atk_visit / league.ataque_medio) * (def_local / league.defensa_media)

        lam_local *= self.params["home_advantage"]

        diff_elo = (home.elo - away.elo) / self.params["elo_escala"]
        factor_elo_local = max(0.5, min(1.5, 1.0 + self.params["elo_k"] * diff_elo))
        factor_elo_visit = max(0.5, min(1.5, 1.0 - self.params["elo_k"] * diff_elo))

        lam_local *= factor_elo_local
        lam_visit *= factor_elo_visit

        lam_local *= _forma_factor(home.recent_form, self.params["n_max_forma"], self.params["forma_k"])
        lam_visit *= _forma_factor(away.recent_form, self.params["n_max_forma"], self.params["forma_k"])

        lam_local = max(0.3, min(4.5, lam_local))
        lam_visit = max(0.3, min(4.5, lam_visit))
        return lam_local, lam_visit

    def _poisson_projection(self, home: TeamMetrics, away: TeamMetrics, league: LeagueContext, home_team: str, away_team: str) -> MatchProjection:
        lam_local, lam_visit = self._compute_lambdas(home, away, league)
        max_goles = self.params["max_goles"]

        p_local = 0.0
        p_empate = 0.0
        p_visit = 0.0
        for i in range(max_goles + 1):
            for j in range(max_goles + 1):
                p = _poisson_prob(lam_local, i) * _poisson_prob(lam_visit, j)
                if i > j:
                    p_local += p
                elif i == j:
                    p_empate += p
                else:
                    p_visit += p
        total = p_local + p_empate + p_visit
        if total > 0:
            p_local /= total
            p_empate /= total
            p_visit /= total
        confidence = min(0.97, 0.45 + max(p_local, p_empate, p_visit))
        return MatchProjection(
            home_team=home_team,
            away_team=away_team,
            home_win_prob=round(p_local, 3),
            draw_prob=round(p_empate, 3),
            away_win_prob=round(p_visit, 3),
            expected_home_score=round(lam_local, 2),
            expected_away_score=round(lam_visit, 2),
            confidence=round(confidence, 3),
        )

    def power_table(self, matches: list[MatchRecord]) -> list[AnalysisRow]:
        metrics = self.build_team_metrics(matches)
        teams = list(metrics.values())
        elo_values = [team.elo for team in teams]
        form_values = [team.recent_form for team in teams]
        atk_values = [team.offense for team in teams]
        def_values = [team.defense for team in teams]

        mu_elo = _mean(elo_values)
        mu_form = _mean(form_values)
        mu_atk = _mean(atk_values)
        mu_def = _mean(def_values)
        sigma_elo = _std(elo_values, mu_elo)
        sigma_form = _std(form_values, mu_form)
        sigma_atk = _std(atk_values, mu_atk)
        sigma_def = _std(def_values, mu_def)

        rows: list[AnalysisRow] = []
        for team, item in metrics.items():
            z_elo = _z_score(item.elo, mu_elo, sigma_elo)
            z_form = _z_score(item.recent_form, mu_form, sigma_form)
            z_atk = _z_score(item.offense, mu_atk, sigma_atk)
            z_def = _z_score(item.defense, mu_def, sigma_def)
            strength = 0.55 * z_elo + 0.20 * z_form + 0.20 * z_atk - 0.05 * z_def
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
        league = self._league_context(metrics)
        projections: list[MatchProjection] = []
        for match in matches[-top:]:
            home = metrics[match.home_team]
            away = metrics[match.away_team]
            projections.append(self._poisson_projection(home, away, league, match.home_team, match.away_team))
        return projections

    def project_upcoming_events(self, history: list[MatchRecord], upcoming: list[UpcomingEvent]) -> list[MatchProjection]:
        metrics = self.build_team_metrics(history)
        league = self._league_context(metrics)
        projections: list[MatchProjection] = []
        for event in upcoming:
            home = metrics.get(event.home_team, TeamMetrics(team=event.home_team))
            away = metrics.get(event.away_team, TeamMetrics(team=event.away_team))
            projections.append(self._poisson_projection(home, away, league, event.home_team, event.away_team))
        return projections
