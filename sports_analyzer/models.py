from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class MatchRecord:
    competition: str
    season: str
    date: str
    home_team: str
    away_team: str
    home_score: int
    away_score: int


@dataclass
class GameRecord:
    season: str
    date: str
    home_team: str
    away_team: str
    home_score: int
    away_score: int


@dataclass
class TeamMetrics:
    team: str
    games: int = 0
    wins: int = 0
    draws: int = 0
    losses: int = 0
    points_for: int = 0
    points_against: int = 0
    recent_results: List[float] = field(default_factory=list)
    elo: float = 1500.0

    @property
    def point_diff(self) -> int:
        return self.points_for - self.points_against

    @property
    def recent_form(self) -> float:
        if not self.recent_results:
            return 0.0
        return sum(self.recent_results[-5:]) / min(len(self.recent_results), 5)

    @property
    def offense(self) -> float:
        return self.points_for / self.games if self.games else 0.0

    @property
    def defense(self) -> float:
        return self.points_against / self.games if self.games else 0.0


@dataclass
class AnalysisRow:
    team: str
    rating: float
    form: float
    offense: float
    defense: float
    strength_index: float


@dataclass
class MatchProjection:
    home_team: str
    away_team: str
    home_win_prob: float
    draw_prob: float
    away_win_prob: float
    expected_home_score: float
    expected_away_score: float
    confidence: float


def normalize_probability_map(values: Dict[str, float]) -> Dict[str, float]:
    total = sum(max(v, 0.0) for v in values.values())
    if total <= 0:
        equal = 1.0 / len(values)
        return {k: equal for k in values}
    return {k: max(v, 0.0) / total for k, v in values.items()}
