from __future__ import annotations

import json
from dataclasses import asdict
from typing import Iterable

from sports_analyzer.models import AnalysisRow, MatchProjection


def _widths(headers: list[str], rows: list[list[str]]) -> list[int]:
    widths = [len(h) for h in headers]
    for row in rows:
        for idx, cell in enumerate(row):
            widths[idx] = max(widths[idx], len(cell))
    return widths


def _print_table(title: str, headers: list[str], rows: list[list[str]]) -> None:
    widths = _widths(headers, rows)
    print(title)
    print(" | ".join(header.ljust(widths[idx]) for idx, header in enumerate(headers)))
    print("-+-".join("-" * width for width in widths))
    for row in rows:
        print(" | ".join(cell.ljust(widths[idx]) for idx, cell in enumerate(row)))


def render_power_table(rows: Iterable[AnalysisRow], title: str) -> None:
    materialized = list(rows)
    display_rows = [
        [
            str(idx),
            row.team,
            f"{row.rating:.2f}",
            f"{row.form:.3f}",
            f"{row.offense:.3f}",
            f"{row.defense:.3f}",
            f"{row.strength_index:.3f}",
        ]
        for idx, row in enumerate(materialized, start=1)
    ]
    _print_table(title, ["#", "Equipo", "Rating", "Forma", "Ataque", "Defensa", "Strength"], display_rows)


def render_projections(rows: Iterable[MatchProjection], title: str, include_draw: bool = True) -> None:
    materialized = list(rows)
    display_rows: list[list[str]] = []
    for row in materialized:
        cells = [f"{row.home_team} vs {row.away_team}", f"{row.home_win_prob:.1%}"]
        if include_draw:
            cells.append(f"{row.draw_prob:.1%}")
        cells.extend(
            [
                f"{row.away_win_prob:.1%}",
                f"{row.expected_home_score} - {row.expected_away_score}",
                f"{row.confidence:.1%}",
            ]
        )
        display_rows.append(cells)
    headers = ["Partido", "Local"]
    if include_draw:
        headers.append("Empate")
    headers.extend(["Visitante", "Marcador esperado", "Confianza"])
    _print_table(title, headers, display_rows)


def render_json(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def rows_to_payload(rows: Iterable[AnalysisRow], projections: Iterable[MatchProjection]) -> dict:
    return {
        "power_table": [asdict(row) for row in rows],
        "projections": [asdict(row) for row in projections],
    }
