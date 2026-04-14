from __future__ import annotations

import argparse

from sports_analyzer.analyzers.football import FootballAnalyzer
from sports_analyzer.analyzers.nba import NBAAnalyzer
from sports_analyzer.history import football_history, nba_history
from sports_analyzer.live import build_live_football_payload, build_live_nba_payload
from sports_analyzer.providers.sample_data import SampleDataProvider
from sports_analyzer.reporting import render_json, render_power_table, render_projections, rows_to_payload
from sports_analyzer.site import generate_site


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sports_analyzer", description="Analizador deportivo local")
    subparsers = parser.add_subparsers(dest="command", required=True)

    competitions = subparsers.add_parser("competitions", help="Lista competiciones soportadas")
    competitions.set_defaults(command="competitions")

    football = subparsers.add_parser("football", help="Análisis de fútbol")
    football.add_argument("--competition", required=True)
    football.add_argument("--top", type=int, default=5)
    football.add_argument("--days-ahead", type=int, default=7)
    football.add_argument("--live", action="store_true")
    football.add_argument("--format", choices=["table", "json"], default="table")

    nba = subparsers.add_parser("nba", help="Análisis NBA")
    nba.add_argument("--top", type=int, default=5)
    nba.add_argument("--days-ahead", type=int, default=7)
    nba.add_argument("--live", action="store_true")
    nba.add_argument("--format", choices=["table", "json"], default="table")

    site = subparsers.add_parser("site", help="Genera la web local")
    site.add_argument("--top", type=int, default=8)
    site.add_argument("--days-ahead", type=int, default=7)

    return parser


def run_competitions() -> None:
    provider = SampleDataProvider()
    for competition in provider.football_competitions():
        print(competition)
    print("nba")


def run_football(competition: str, top: int, days_ahead: int, live: bool, output_format: str) -> None:
    if live:
        payload = build_live_football_payload(competition, days_ahead, top)
        if output_format == "json":
            render_json(payload)
            return
        render_power_table([FootballAnalyzer().power_table(football_history(competition))[:top]][0], f"Power ranking {competition}")
        from sports_analyzer.models import MatchProjection
        projections = [MatchProjection(**row) for row in payload["projections"]]
        render_projections(projections, f"Próximos partidos {competition}", include_draw=True)
        return
    provider = SampleDataProvider()
    analyzer = FootballAnalyzer()
    matches = provider.load_football_matches(competition)
    rows = analyzer.power_table(matches)[:top]
    projections = analyzer.project_next_matches(matches, top=top)
    if output_format == "json":
        render_json(rows_to_payload(rows, projections))
        return
    render_power_table(rows, f"Power ranking {competition}")
    render_projections(projections, f"Proyecciones {competition}", include_draw=True)


def run_nba(top: int, days_ahead: int, live: bool, output_format: str) -> None:
    if live:
        payload = build_live_nba_payload(days_ahead, top)
        if output_format == "json":
            render_json(payload)
            return
        render_power_table([NBAAnalyzer().power_table(nba_history())[:top]][0], "Power ranking NBA")
        from sports_analyzer.models import MatchProjection
        projections = [MatchProjection(**row) for row in payload["projections"]]
        render_projections(projections, "Próximos juegos NBA", include_draw=False)
        return
    provider = SampleDataProvider()
    analyzer = NBAAnalyzer()
    games = provider.load_nba_games()
    rows = analyzer.power_table(games)[:top]
    projections = analyzer.project_games(games, top=top)
    if output_format == "json":
        render_json(rows_to_payload(rows, projections))
        return
    render_power_table(rows, "Power ranking NBA")
    render_projections(projections, "Proyecciones NBA", include_draw=False)


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "competitions":
        run_competitions()
    elif args.command == "football":
        run_football(args.competition, args.top, args.days_ahead, args.live, args.format)
    elif args.command == "nba":
        run_nba(args.top, args.days_ahead, args.live, args.format)
    elif args.command == "site":
        html_path, json_path = generate_site(days_ahead=args.days_ahead, top=args.top)
        print(html_path)
        print(json_path)


if __name__ == "__main__":
    main()
