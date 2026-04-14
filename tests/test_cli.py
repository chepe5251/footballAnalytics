from sports_analyzer.analyzers.football import FootballAnalyzer
from sports_analyzer.analyzers.nba import NBAAnalyzer
from sports_analyzer.providers.sample_data import SampleDataProvider


def test_football_power_table_has_rows():
    provider = SampleDataProvider()
    analyzer = FootballAnalyzer()
    matches = provider.load_football_matches("premier_league")
    rows = analyzer.power_table(matches)
    assert rows
    assert rows[0].rating > 0


def test_nba_power_table_has_rows():
    provider = SampleDataProvider()
    analyzer = NBAAnalyzer()
    games = provider.load_nba_games()
    rows = analyzer.power_table(games)
    assert rows
    assert rows[0].rating > 0
