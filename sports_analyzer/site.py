from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from sports_analyzer.live import build_live_football_payload, build_live_nba_payload

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "site"
OUTPUT_JSON = OUTPUT_DIR / "data.json"
OUTPUT_HTML = OUTPUT_DIR / "index.html"

FOOTBALL_COMPETITIONS = [
    "premier_league",
    "la_liga",
    "bundesliga",
    "serie_a",
    "ligue_1",
    "champions_league",
]


def build_dashboard_payload(days_ahead: int = 7, top: int = 8) -> dict:
    football = {
        competition: build_live_football_payload(competition, days_ahead, top)
        for competition in FOOTBALL_COMPETITIONS
    }
    nba = build_live_nba_payload(days_ahead, top)
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "days_ahead": days_ahead,
        "top": top,
        "football": football,
        "nba": nba,
    }


def render_dashboard_html(payload: dict) -> str:
    blob = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang=\"es\">
<head>
  <meta charset=\"utf-8\">
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">
  <title>Sports Analyzer</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 0; background: #0f172a; color: #e2e8f0; }}
    header {{ padding: 24px; background: #111827; position: sticky; top: 0; }}
    main {{ padding: 24px; max-width: 1200px; margin: 0 auto; }}
    .grid {{ display: grid; gap: 20px; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); }}
    .card {{ background: #1e293b; border-radius: 14px; padding: 18px; box-shadow: 0 10px 30px rgba(0,0,0,.25); }}
    h1,h2,h3 {{ margin-top: 0; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
    th, td {{ padding: 8px; border-bottom: 1px solid #334155; text-align: left; }}
    th {{ color: #93c5fd; }}
    .muted {{ color: #94a3b8; font-size: 13px; }}
    .pill {{ display:inline-block; padding:4px 10px; border-radius:999px; background:#2563eb; margin-right:8px; font-size:12px; }}
  </style>
</head>
<body>
<header>
  <h1>Sports Analyzer Intranet</h1>
  <div class=\"muted\">Última actualización: <span id=\"generated\"></span></div>
</header>
<main>
  <section class=\"card\">
    <span class=\"pill\">Big 5</span>
    <span class=\"pill\">Champions</span>
    <span class=\"pill\">NBA</span>
    <p class=\"muted\">Predicciones para próximos partidos y juegos usando calendario público de ESPN y modelo local de forma/rating.</p>
  </section>
  <div id=\"content\" class=\"grid\"></div>
</main>
<script>
const data = {blob};
document.getElementById('generated').textContent = new Date(data.generated_at).toLocaleString();
const content = document.getElementById('content');

function table(headers, rows) {{
  const thead = `<thead><tr>${{headers.map(h => `<th>${{h}}</th>`).join('')}}</tr></thead>`;
  const tbody = `<tbody>${{rows.map(r => `<tr>${{r.map(c => `<td>${{c}}</td>`).join('')}}</tr>`).join('')}}</tbody>`;
  return `<table>${{thead}}${{tbody}}</table>`;
}}

function renderCompetition(name, payload, includeDraw=true) {{
  const powerRows = payload.power_table.map((row, idx) => [idx + 1, row.team, row.rating.toFixed(1), row.form.toFixed(3), row.strength_index.toFixed(3)]);
  const projRows = payload.projections.map(row => includeDraw
    ? [row.home_team + ' vs ' + row.away_team, (row.home_win_prob*100).toFixed(1)+'%', (row.draw_prob*100).toFixed(1)+'%', (row.away_win_prob*100).toFixed(1)+'%', row.expected_home_score + ' - ' + row.expected_away_score, (row.confidence*100).toFixed(1)+'%']
    : [row.home_team + ' vs ' + row.away_team, (row.home_win_prob*100).toFixed(1)+'%', (row.away_win_prob*100).toFixed(1)+'%', row.expected_home_score + ' - ' + row.expected_away_score, (row.confidence*100).toFixed(1)+'%']);
  const projectionHeaders = includeDraw
    ? ['Partido', 'Local', 'Empate', 'Visitante', 'Marcador', 'Confianza']
    : ['Partido', 'Local', 'Visitante', 'Marcador', 'Confianza'];
  return `
    <section class=\"card\">
      <h2>${{name}}</h2>
      <div class=\"muted\">Fuente: ${{payload.source}}</div>
      <h3>Power ranking</h3>
      ${{table(['#', 'Equipo', 'Rating', 'Forma', 'Strength'], powerRows)}}
      <h3>Próximos</h3>
      ${{table(projectionHeaders, projRows)}}
    </section>
  `;
}}

Object.entries(data.football).forEach(([name, payload]) => {{
  content.insertAdjacentHTML('beforeend', renderCompetition(name, payload, true));
}});
content.insertAdjacentHTML('beforeend', renderCompetition('NBA', data.nba, false));
</script>
</body>
</html>
"""


def generate_site(days_ahead: int = 7, top: int = 8) -> tuple[Path, Path]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = build_dashboard_payload(days_ahead=days_ahead, top=top)
    OUTPUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    OUTPUT_HTML.write_text(render_dashboard_html(payload), encoding="utf-8")
    return OUTPUT_HTML, OUTPUT_JSON
