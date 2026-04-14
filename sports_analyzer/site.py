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

COMPETITION_LABELS = {
    "premier_league": "Premier League",
    "la_liga": "La Liga",
    "bundesliga": "Bundesliga",
    "serie_a": "Serie A",
    "ligue_1": "Ligue 1",
    "champions_league": "Champions League",
    "nba": "NBA",
}

SPORT_LABELS = {
    "football": "Fútbol",
    "nba": "NBA",
}


def _recommendation_text(item: dict, sport: str) -> str:
    home = item["home_team"]
    away = item["away_team"]
    home_prob = item["home_win_prob"]
    away_prob = item["away_win_prob"]
    draw_prob = item.get("draw_prob", 0.0)
    confidence = item["confidence"]
    favorite = home if home_prob >= away_prob else away
    favorite_prob = max(home_prob, away_prob)
    if sport == "football":
        if draw_prob >= 0.3:
            return f"Partido equilibrado. El empate tiene peso real, pero {favorite} llega con ligera ventaja."
        return f"{favorite} parte como favorito con {favorite_prob:.0%} de probabilidad estimada y confianza {confidence:.0%}."
    return f"{favorite} proyecta ventaja clara con {favorite_prob:.0%} de probabilidad y confianza {confidence:.0%}."


def _confidence_bucket(value: float) -> str:
    if value >= 0.8:
        return "alta"
    if value >= 0.65:
        return "media"
    return "baja"


def _decorate_payload(raw_payload: dict) -> dict:
    football = raw_payload["football"]
    nba = raw_payload["nba"]
    all_matches: list[dict] = []
    rankings: list[dict] = []

    football_mode = "live" if any(payload.get("upcoming_detail") for payload in football.values()) else "offline"
    nba_mode = "live" if nba.get("upcoming_detail") else "offline"

    for competition, payload in football.items():
        for row in payload["power_table"]:
            rankings.append({"sport": "football", "competition": competition, "competition_label": COMPETITION_LABELS[competition], **row})
        details = {
            (item["home_team"], item["away_team"]): item for item in payload.get("upcoming_detail", [])
        }
        for projection in payload["projections"]:
            favorite = projection["home_team"] if projection["home_win_prob"] >= projection["away_win_prob"] else projection["away_team"]
            favorite_prob = max(projection["home_win_prob"], projection["away_win_prob"])
            detail = details.get((projection["home_team"], projection["away_team"]), {})
            metrics = detail.get("metrics", {})
            item = {
                "sport": "football",
                "sport_label": SPORT_LABELS["football"],
                "competition": competition,
                "competition_label": COMPETITION_LABELS[competition],
                "mode": football_mode,
                "favorite": favorite,
                "favorite_prob": favorite_prob,
                "confidence_bucket": _confidence_bucket(projection["confidence"]),
                "date": detail.get("date"),
                "home_abbr": detail.get("home_abbr", projection["home_team"][:3].upper()),
                "away_abbr": detail.get("away_abbr", projection["away_team"][:3].upper()),
                "home_metrics": metrics.get("home", {}),
                "away_metrics": metrics.get("away", {}),
                **projection,
            }
            item["analysis_text"] = _recommendation_text(item, "football")
            all_matches.append(item)

    for row in nba["power_table"]:
        rankings.append({"sport": "nba", "competition": "nba", "competition_label": "NBA", **row})
    nba_details = {
        (item["home_team"], item["away_team"]): item for item in nba.get("upcoming_detail", [])
    }
    for projection in nba["projections"]:
        favorite = projection["home_team"] if projection["home_win_prob"] >= projection["away_win_prob"] else projection["away_team"]
        favorite_prob = max(projection["home_win_prob"], projection["away_win_prob"])
        detail = nba_details.get((projection["home_team"], projection["away_team"]), {})
        metrics = detail.get("metrics", {})
        item = {
            "sport": "nba",
            "sport_label": SPORT_LABELS["nba"],
            "competition": "nba",
            "competition_label": "NBA",
            "mode": nba_mode,
            "favorite": favorite,
            "favorite_prob": favorite_prob,
            "confidence_bucket": _confidence_bucket(projection["confidence"]),
            "date": detail.get("date"),
            "home_abbr": detail.get("home_abbr", projection["home_team"][:3].upper()),
            "away_abbr": detail.get("away_abbr", projection["away_team"][:3].upper()),
            "home_metrics": metrics.get("home", {}),
            "away_metrics": metrics.get("away", {}),
            **projection,
        }
        item["analysis_text"] = _recommendation_text(item, "nba")
        all_matches.append(item)

    all_matches.sort(key=lambda item: (item["confidence"], item["favorite_prob"]), reverse=True)
    raw_payload["matches"] = all_matches
    raw_payload["rankings"] = rankings
    raw_payload["top_picks"] = all_matches[:6]
    raw_payload["summary"] = {
        "total_matches": len(all_matches),
        "football_matches": len([m for m in all_matches if m["sport"] == "football"]),
        "nba_games": len([m for m in all_matches if m["sport"] == "nba"]),
        "competitions": len(FOOTBALL_COMPETITIONS) + 1,
        "updated_at": raw_payload["generated_at"],
        "top_picks": len(raw_payload["top_picks"]),
        "mode": "live" if football_mode == "live" or nba_mode == "live" else "offline",
        "sports": 2,
    }
    return raw_payload


def build_dashboard_payload(days_ahead: int = 7, top: int = 8) -> dict:
    football = {competition: build_live_football_payload(competition, days_ahead, top) for competition in FOOTBALL_COMPETITIONS}
    nba = build_live_nba_payload(days_ahead, top)
    payload = {"generated_at": datetime.now(UTC).isoformat(), "days_ahead": days_ahead, "top": top, "football": football, "nba": nba}
    return _decorate_payload(payload)


def render_dashboard_html(payload: dict) -> str:
    blob = json.dumps(payload, ensure_ascii=False)
    template = """<!doctype html>
<html lang=\"es\">
<head>
  <meta charset=\"utf-8\">
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">
  <title>Sports Analyzer Premium</title>
  <style>
    :root {
      --bg: #07111f;
      --panel: rgba(15, 23, 42, 0.78);
      --panel-strong: #0f172a;
      --panel-soft: #111c31;
      --line: rgba(148, 163, 184, 0.16);
      --text: #e5eefc;
      --muted: #8ca0bf;
      --accent: #38bdf8;
      --accent-2: #8b5cf6;
      --success: #22c55e;
      --warn: #f59e0b;
      --danger: #ef4444;
      --shadow: 0 30px 80px rgba(0,0,0,.35);
      --radius: 22px;
    }
    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background:
        radial-gradient(circle at top left, rgba(56,189,248,.15), transparent 30%),
        radial-gradient(circle at top right, rgba(139,92,246,.18), transparent 28%),
        linear-gradient(180deg, #050b15 0%, #091220 100%);
      color: var(--text);
    }
    .shell { max-width: 1440px; margin: 0 auto; padding: 24px; }
    .topbar {
      display: flex; justify-content: space-between; align-items: center; gap: 16px;
      padding: 18px 22px; border: 1px solid var(--line); border-radius: 18px;
      background: rgba(8, 15, 28, .7); backdrop-filter: blur(14px); position: sticky; top: 16px; z-index: 50;
      box-shadow: var(--shadow);
    }
    .brand h1 { margin: 0; font-size: clamp(1.4rem, 3vw, 2.3rem); letter-spacing: -.04em; }
    .brand p { margin: 8px 0 0; color: var(--muted); max-width: 760px; line-height: 1.55; }
    .nav { display: flex; gap: 10px; flex-wrap: wrap; }
    .nav a, .chip {
      text-decoration: none; color: var(--text); border: 1px solid var(--line); background: rgba(255,255,255,.03);
      padding: 10px 14px; border-radius: 999px; font-size: 13px; display: inline-flex; align-items: center; gap: 8px;
    }
    .hero { display: grid; grid-template-columns: 1.5fr .9fr; gap: 22px; margin-top: 24px; }
    .panel { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); box-shadow: var(--shadow); }
    .hero-main { padding: 30px; min-height: 280px; display: flex; flex-direction: column; justify-content: space-between; }
    .eyebrow { color: var(--accent); text-transform: uppercase; font-size: 12px; letter-spacing: .2em; font-weight: 700; }
    .hero-main h2 { font-size: clamp(2rem, 4vw, 3.6rem); line-height: .96; margin: 12px 0; letter-spacing: -.06em; max-width: 10ch; }
    .hero-main p { color: var(--muted); max-width: 65ch; line-height: 1.7; }
    .hero-side { padding: 24px; display: grid; gap: 14px; }
    .mini-stat { background: rgba(255,255,255,.03); border: 1px solid var(--line); border-radius: 18px; padding: 18px; }
    .mini-stat .label { color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .14em; }
    .mini-stat .value { font-size: 2rem; font-weight: 800; margin-top: 8px; }
    .kpi-grid { margin-top: 22px; display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; }
    .kpi { padding: 20px; }
    .kpi .value { font-size: 1.9rem; font-weight: 800; margin-bottom: 6px; }
    .kpi .label { color: var(--muted); font-size: 13px; }
    .section { margin-top: 28px; }
    .section-head { display:flex; justify-content:space-between; align-items:end; gap:16px; margin-bottom: 16px; }
    .section-head h3 { margin: 0; font-size: 1.5rem; letter-spacing: -.03em; }
    .section-head p { margin: 6px 0 0; color: var(--muted); }
    .filters { padding: 18px; display:grid; grid-template-columns: repeat(5, 1fr); gap: 12px; }
    .field { display:flex; flex-direction:column; gap:8px; }
    .field label { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: .12em; }
    .field input, .field select {
      width:100%; background: rgba(255,255,255,.04); color: var(--text); border: 1px solid var(--line);
      border-radius: 14px; padding: 12px 14px; outline: none;
    }
    .picks-grid { display:grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }
    .pick-card { padding: 22px; position: relative; overflow: hidden; }
    .pick-card::after { content:''; position:absolute; inset:auto -40px -40px auto; width:140px; height:140px; background: radial-gradient(circle, rgba(56,189,248,.22), transparent 70%); }
    .badges { display:flex; flex-wrap:wrap; gap:8px; margin-bottom: 12px; }
    .badge { padding: 6px 10px; border-radius: 999px; font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }
    .badge.sport-football { background: rgba(34,197,94,.16); color: #8df0b3; }
    .badge.sport-nba { background: rgba(249,115,22,.18); color: #fdba74; }
    .badge.conf-alta { background: rgba(34,197,94,.18); color: #86efac; }
    .badge.conf-media { background: rgba(245,158,11,.18); color: #fcd34d; }
    .badge.conf-baja { background: rgba(239,68,68,.18); color: #fca5a5; }
    .pick-card h4, .match-card h4 { margin: 0 0 6px; font-size: 1.15rem; }
    .subtle { color: var(--muted); font-size: 13px; }
    .odds-row { display:grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 16px; }
    .odd { background: rgba(255,255,255,.04); border: 1px solid var(--line); border-radius: 16px; padding: 12px; }
    .odd span { display:block; color: var(--muted); font-size: 12px; margin-bottom: 6px; }
    .odd strong { font-size: 1.15rem; }
    .match-grid { display:grid; grid-template-columns: repeat(2, 1fr); gap: 18px; }
    .match-card { padding: 22px; }
    .match-head { display:flex; justify-content:space-between; gap:14px; align-items:flex-start; }
    .favorite { color: var(--accent); font-weight: 700; }
    .summary-line { margin: 14px 0; color: #d8e2f0; line-height: 1.6; }
    details { margin-top: 14px; border-top: 1px solid var(--line); padding-top: 14px; }
    summary { cursor: pointer; color: #c6d4ea; font-weight: 600; }
    .detail-grid { display:grid; grid-template-columns: repeat(2, 1fr); gap: 12px; margin-top: 14px; }
    .detail-item { background: rgba(255,255,255,.03); border-radius: 14px; padding: 12px; border: 1px solid var(--line); }
    .detail-item span { display:block; color: var(--muted); font-size: 12px; margin-bottom: 6px; }
    .metric-bars { display:grid; gap:10px; margin-top:14px; }
    .metric-bar { display:grid; gap:6px; }
    .metric-bar-head { display:flex; justify-content:space-between; font-size:12px; color: var(--muted); }
    .metric-track { height:10px; border-radius:999px; background: rgba(255,255,255,.06); overflow:hidden; position:relative; }
    .metric-fill { height:100%; border-radius:999px; background: linear-gradient(90deg, var(--accent), var(--accent-2)); }
    .explain { display:inline-flex; align-items:center; justify-content:center; width:18px; height:18px; border-radius:50%; border:1px solid var(--line); color:var(--muted); font-size:11px; cursor:help; }
    .team-line { display:flex; align-items:center; gap:10px; }
    .team-token { width:38px; height:38px; border-radius:12px; background: rgba(255,255,255,.05); border:1px solid var(--line); display:flex; align-items:center; justify-content:center; font-weight:800; }
    .ranking-wrap { display:grid; grid-template-columns: repeat(2, 1fr); gap: 18px; }
    .ranking-card { padding: 20px; }
    table { width:100%; border-collapse: collapse; }
    th, td { padding: 12px 10px; text-align:left; border-bottom: 1px solid rgba(148,163,184,.12); }
    th { color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .12em; }
    tbody tr:hover { background: rgba(255,255,255,.02); }
    .empty { padding: 32px; text-align: center; color: var(--muted); }
    footer { color: var(--muted); text-align:center; padding: 28px 0 8px; font-size: 13px; }
    @media (max-width: 1180px) {
      .hero, .ranking-wrap, .picks-grid, .match-grid { grid-template-columns: 1fr; }
      .kpi-grid { grid-template-columns: repeat(2, 1fr); }
      .filters { grid-template-columns: repeat(2, 1fr); }
    }
    @media (max-width: 720px) {
      .shell { padding: 14px; }
      .topbar { position: static; flex-direction: column; align-items: flex-start; }
      .hero-main h2 { max-width: none; }
      .kpi-grid, .filters, .detail-grid { grid-template-columns: 1fr; }
      .odds-row { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class=\"shell\">
    <header class=\"topbar\">
      <div class=\"brand\">
        <div class=\"eyebrow\">Sports intelligence dashboard</div>
        <h1>Sports Analyzer Premium</h1>
        <p>Panel local de análisis para Big 5, Champions League y NBA. Muestra próximos eventos, rankings de fuerza, picks destacados y contexto visual para decidir rápido.</p>
      </div>
      <nav class=\"nav\">
        <a href=\"#overview\">Resumen</a>
        <a href=\"#filters\">Filtros</a>
        <a href=\"#picks\">Picks</a>
        <a href=\"#matches\">Partidos</a>
        <a href=\"#rankings\">Rankings</a>
      </nav>
    </header>

    <section class=\"hero\" id=\"overview\">
      <article class=\"panel hero-main\">
        <div>
          <div class=\"eyebrow\">Actualización diaria</div>
          <h2>Próximos partidos y juegos con lectura táctica clara</h2>
          <p>El dashboard combina fixtures reales, ratings de fuerza, forma reciente y métricas ofensivas y defensivas para mostrar favoritos, nivel de confianza y picks de mayor valor visual de un vistazo.</p>
        </div>
        <div class=\"badges\">
          <span class=\"chip\">6 ligas de fútbol</span>
          <span class=\"chip\">NBA</span>
          <span class=\"chip\">Modo local</span>
          <span class=\"chip\">HTML regenerable</span>
        </div>
      </article>
      <aside class=\"panel hero-side\">
        <div class=\"mini-stat\">
          <div class=\"label\">Última actualización</div>
          <div class=\"value\" id=\"updatedAt\">-</div>
        </div>
        <div class=\"mini-stat\">
          <div class=\"label\">Cobertura</div>
          <div class=\"value\">Big 5 + UCL + NBA</div>
        </div>
      </aside>
    </section>

    <section class=\"kpi-grid section\" id=\"kpis\"></section>

    <section class=\"panel section\" id=\"filters\">
      <div class=\"filters\">
        <div class=\"field\">
          <label>Deporte</label>
          <select id=\"sportFilter\">
            <option value=\"all\">Todos</option>
            <option value=\"football\">Fútbol</option>
            <option value=\"nba\">NBA</option>
          </select>
        </div>
        <div class=\"field\">
          <label>Liga</label>
          <select id=\"competitionFilter\"><option value=\"all\">Todas</option></select>
        </div>
        <div class=\"field\">
          <label>Equipo</label>
          <input id=\"teamSearch\" type=\"text\" placeholder=\"Buscar equipo\" />
        </div>
        <div class=\"field\">
          <label>Confianza mínima</label>
          <select id=\"confidenceFilter\">
            <option value=\"0\">Todas</option>
            <option value=\"0.65\">Media o más</option>
            <option value=\"0.8\">Alta</option>
          </select>
        </div>
        <div class=\"field\">
          <label>Probabilidad favorita</label>
          <select id=\"favoriteFilter\">
            <option value=\"0\">Todas</option>
            <option value=\"0.55\">55% o más</option>
            <option value=\"0.65\">65% o más</option>
            <option value=\"0.75\">75% o más</option>
          </select>
        </div>
      </div>
    </section>

    <section class=\"section\" id=\"picks\">
      <div class=\"section-head\">
        <div>
          <h3>Picks destacados</h3>
          <p>Selección visual de los escenarios con mejor mezcla de favoritismo y confianza. <span class="explain" title="Picks destacados basados en probabilidad favorita + confianza del modelo heurístico">?</span></p>
        </div>
      </div>
      <div class=\"picks-grid\" id=\"topPicks\"></div>
    </section>

    <section class=\"section\" id=\"matches\">
      <div class=\"section-head\">
        <div>
          <h3>Partidos y juegos analizados</h3>
          <p>Cards escaneables con detalle ampliado del modelo. <span class="explain" title="Modelo basado en Elo, forma reciente, ataque y defensa. En NBA también usa net rating simplificado.">?</span></p>
        </div>
        <div class=\"subtle\"><span id=\"matchCounter\">0</span> resultados visibles</div>
      </div>
      <div class=\"match-grid\" id=\"matchGrid\"></div>
      <div id=\"emptyState\" class=\"empty\" style=\"display:none\">No hay eventos que cumplan los filtros actuales.</div>
    </section>

    <section class=\"section\" id=\"rankings\">
      <div class=\"section-head\">
        <div>
          <h3>Rankings de fuerza</h3>
          <p>Lectura de poder relativo por equipo, forma reciente y performance ofensiva y defensiva. <span class="explain" title="Strength index: combinación heurística de rating, forma y producción ofensiva/defensiva.">?</span></p>
        </div>
      </div>
      <div class=\"ranking-wrap\" id=\"rankingsWrap\"></div>
    </section>

    <footer>
      Sports Analyzer Premium, dashboard local regenerado automáticamente desde el motor de análisis existente.
    </footer>
  </div>

  <script>
    const data = __DATA__;
    const state = { sport: 'all', competition: 'all', query: '', confidence: 0, favorite: 0 };
    const kpiContainer = document.getElementById('kpis');
    const topPicksContainer = document.getElementById('topPicks');
    const matchGrid = document.getElementById('matchGrid');
    const emptyState = document.getElementById('emptyState');
    const matchCounter = document.getElementById('matchCounter');
    const rankingsWrap = document.getElementById('rankingsWrap');
    const competitionFilter = document.getElementById('competitionFilter');
    document.getElementById('updatedAt').textContent = new Date(data.summary.updated_at).toLocaleString();

    function formatPct(v) { return (v * 100).toFixed(1) + '%'; }
    function formatScore(a, b) { return `${a} - ${b}`; }
    function escapeHtml(value) {
      return String(value)
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;')
        .replaceAll("'", '&#39;');
    }
    function confidenceLabel(v) {
      if (v >= 0.8) return 'Alta';
      if (v >= 0.65) return 'Media';
      return 'Baja';
    }
    function competitionOptions() {
      const comps = Array.from(new Set(data.matches.map(item => item.competition_label)));
      competitionFilter.innerHTML = '<option value="all">Todas</option>' + comps.map(c => `<option value="${c}">${c}</option>`).join('');
    }
    function renderKPIs() {
      const items = [
        ['Eventos analizados', data.summary.total_matches],
        ['Partidos de fútbol', data.summary.football_matches],
        ['Juegos NBA', data.summary.nba_games],
        ['Competiciones', data.summary.competitions],
        ['Picks destacados', data.summary.top_picks],
        ['Deportes cubiertos', data.summary.sports],
        ['Modo actual', data.summary.mode],
        ['Última actualización', new Date(data.summary.updated_at).toLocaleTimeString()],
      ];
      kpiContainer.innerHTML = items.map(([label, value]) => `
        <article class="panel kpi">
          <div class="value">${value}</div>
          <div class="label">${label}</div>
        </article>
      `).join('');
    }
    function renderTopPicks() {
      topPicksContainer.innerHTML = data.top_picks.map(item => {
        const middle = item.sport === 'football'
          ? `<div class="odd"><span>Empate</span><strong>${formatPct(item.draw_prob)}</strong></div>`
          : `<div class="odd"><span>Confianza</span><strong>${formatPct(item.confidence)}</strong></div>`;
        return `
          <article class="panel pick-card">
            <div class="badges">
              <span class="badge sport-${item.sport}">${item.sport_label}</span>
              <span class="badge conf-${item.confidence_bucket}">Confianza ${confidenceLabel(item.confidence)}</span>
              <span class="badge">${item.competition_label}</span>
            </div>
            <h4>${escapeHtml(item.home_team)} vs ${escapeHtml(item.away_team)}</h4>
            <div class="subtle">Favorito: <span class="favorite">${escapeHtml(item.favorite)}</span> · ${item.date ? new Date(item.date).toLocaleString() : 'Fecha pendiente'}</div>
            <p class="summary-line">${escapeHtml(item.analysis_text)}</p>
            <div class="odds-row">
              <div class="odd"><span>Local</span><strong>${formatPct(item.home_win_prob)}</strong></div>
              ${middle}
              <div class="odd"><span>Visitante</span><strong>${formatPct(item.away_win_prob)}</strong></div>
            </div>
          </article>
        `;
      }).join('');
    }
    function filterMatches() {
      return data.matches.filter(item => {
        const q = state.query.trim().toLowerCase();
        const matchesQuery = !q || item.home_team.toLowerCase().includes(q) || item.away_team.toLowerCase().includes(q) || item.favorite.toLowerCase().includes(q);
        const matchesSport = state.sport === 'all' || item.sport === state.sport;
        const matchesCompetition = state.competition === 'all' || item.competition_label === state.competition;
        const matchesConfidence = item.confidence >= state.confidence;
        const matchesFavorite = item.favorite_prob >= state.favorite;
        return matchesQuery && matchesSport && matchesCompetition && matchesConfidence && matchesFavorite;
      });
    }
    function metricWidth(part, total) {
      const safeTotal = total > 0 ? total : 1;
      return Math.max(8, Math.min(92, (part / safeTotal) * 100));
    }
    function renderMatches() {
      const matches = filterMatches();
      matchCounter.textContent = matches.length;
      emptyState.style.display = matches.length ? 'none' : 'block';
      matchGrid.innerHTML = matches.map(item => {
        const middle = item.sport === 'football'
          ? `<div class="odd"><span>Empate</span><strong>${formatPct(item.draw_prob)}</strong></div>`
          : `<div class="odd"><span>Confianza</span><strong>${formatPct(item.confidence)}</strong></div>`;
        const homeRating = item.home_metrics.rating || 1500;
        const awayRating = item.away_metrics.rating || 1500;
        const homeForm = (item.home_metrics.form || 0) + 1;
        const awayForm = (item.away_metrics.form || 0) + 1;
        const homeOff = item.home_metrics.offense || 0.01;
        const awayOff = item.away_metrics.offense || 0.01;
        const homeDef = item.home_metrics.defense || 0.01;
        const awayDef = item.away_metrics.defense || 0.01;
        const homeNet = (item.home_metrics.net || 0) + 10;
        const awayNet = (item.away_metrics.net || 0) + 10;
        const defensivePart = item.sport === 'nba' ? metricWidth(homeNet, homeNet + awayNet) : metricWidth(awayDef, homeDef + awayDef);
        const defensiveLabel = item.sport === 'nba'
          ? `${(item.home_metrics.net || 0).toFixed(2)} vs ${(item.away_metrics.net || 0).toFixed(2)}`
          : `${homeDef.toFixed(2)} vs ${awayDef.toFixed(2)}`;
        const defensiveTitle = item.sport === 'nba' ? 'Net rating simplificado' : 'Solidez defensiva';
        return `
          <article class="panel match-card">
            <div class="match-head">
              <div>
                <div class="badges">
                  <span class="badge sport-${item.sport}">${item.sport_label}</span>
                  <span class="badge">${item.competition_label}</span>
                  <span class="badge conf-${item.confidence_bucket}">${confidenceLabel(item.confidence)}</span>
                </div>
                <div class="team-line"><div class="team-token">${escapeHtml(item.home_abbr)}</div><h4>${escapeHtml(item.home_team)} vs ${escapeHtml(item.away_team)}</h4><div class="team-token">${escapeHtml(item.away_abbr)}</div></div>
                <div class="subtle">${item.date ? new Date(item.date).toLocaleString() + ' · ' : ''}Favorito: <span class="favorite">${escapeHtml(item.favorite)}</span> · Marcador esperado: ${formatScore(item.expected_home_score, item.expected_away_score)}</div>
              </div>
              <div class="subtle">Prob. favorita<br><strong>${formatPct(item.favorite_prob)}</strong></div>
            </div>
            <p class="summary-line">${escapeHtml(item.analysis_text)}</p>
            <div class="odds-row">
              <div class="odd"><span>${escapeHtml(item.home_team)}</span><strong>${formatPct(item.home_win_prob)}</strong></div>
              ${middle}
              <div class="odd"><span>${escapeHtml(item.away_team)}</span><strong>${formatPct(item.away_win_prob)}</strong></div>
            </div>
            <details>
              <summary>Ver detalle del análisis</summary>
              <div class="detail-grid">
                <div class="detail-item"><span>Fortaleza favorita</span><strong>${escapeHtml(item.favorite)}</strong></div>
                <div class="detail-item"><span>Confianza</span><strong>${formatPct(item.confidence)}</strong></div>
                <div class="detail-item"><span>Producción esperada local</span><strong>${item.expected_home_score}</strong></div>
                <div class="detail-item"><span>Producción esperada visitante</span><strong>${item.expected_away_score}</strong></div>
                <div class="detail-item"><span>Contexto</span><strong>${escapeHtml(item.competition_label)} · ${escapeHtml(item.sport_label)} · ${escapeHtml(item.mode)}</strong></div>
                <div class="detail-item"><span>Lectura rápida</span><strong>${escapeHtml(item.analysis_text)}</strong></div>
              </div>
              <div class="metric-bars">
                <div class="metric-bar">
                  <div class="metric-bar-head"><span>Elo comparado</span><span>${homeRating.toFixed(1)} vs ${awayRating.toFixed(1)}</span></div>
                  <div class="metric-track"><div class="metric-fill" style="width:${metricWidth(homeRating, homeRating + awayRating)}%"></div></div>
                </div>
                <div class="metric-bar">
                  <div class="metric-bar-head"><span>Forma reciente</span><span>${(item.home_metrics.form || 0).toFixed(3)} vs ${(item.away_metrics.form || 0).toFixed(3)}</span></div>
                  <div class="metric-track"><div class="metric-fill" style="width:${metricWidth(homeForm, homeForm + awayForm)}%"></div></div>
                </div>
                <div class="metric-bar">
                  <div class="metric-bar-head"><span>Ataque</span><span>${homeOff.toFixed(2)} vs ${awayOff.toFixed(2)}</span></div>
                  <div class="metric-track"><div class="metric-fill" style="width:${metricWidth(homeOff, homeOff + awayOff)}%"></div></div>
                </div>
                <div class="metric-bar">
                  <div class="metric-bar-head"><span>${defensiveTitle}</span><span>${defensiveLabel}</span></div>
                  <div class="metric-track"><div class="metric-fill" style="width:${defensivePart}%"></div></div>
                </div>
              </div>
            </details>
          </article>
        `;
      }).join('');
    }
    function renderRankings() {
      const football = data.rankings.filter(item => item.sport === 'football').sort((a,b) => b.strength_index - a.strength_index).slice(0, 16);
      const nba = data.rankings.filter(item => item.sport === 'nba').sort((a,b) => b.strength_index - a.strength_index).slice(0, 12);
      const table = (title, rows) => `
        <section class="panel ranking-card">
          <h4>${title}</h4>
          <table>
            <thead>
              <tr><th>#</th><th>Equipo</th><th>Liga</th><th>Rating</th><th>Forma</th><th>Strength</th></tr>
            </thead>
            <tbody>
              ${rows.map((row, idx) => `<tr><td>${idx + 1}</td><td>${escapeHtml(row.team)}</td><td>${escapeHtml(row.competition_label)}</td><td>${row.rating.toFixed(1)}</td><td>${row.form.toFixed(3)}</td><td>${row.strength_index.toFixed(3)}</td></tr>`).join('')}
            </tbody>
          </table>
        </section>
      `;
      rankingsWrap.innerHTML = table('Ranking global fútbol', football) + table('Ranking NBA', nba);
    }
    function bindFilters() {
      document.getElementById('sportFilter').addEventListener('change', e => { state.sport = e.target.value; renderMatches(); });
      document.getElementById('competitionFilter').addEventListener('change', e => { state.competition = e.target.value; renderMatches(); });
      document.getElementById('teamSearch').addEventListener('input', e => { state.query = e.target.value; renderMatches(); });
      document.getElementById('confidenceFilter').addEventListener('change', e => { state.confidence = Number(e.target.value); renderMatches(); });
      document.getElementById('favoriteFilter').addEventListener('change', e => { state.favorite = Number(e.target.value); renderMatches(); });
    }

    competitionOptions();
    renderKPIs();
    renderTopPicks();
    renderMatches();
    renderRankings();
    bindFilters();
  </script>
</body>
</html>
"""
    return template.replace("__DATA__", blob)


def generate_site(days_ahead: int = 7, top: int = 8) -> tuple[Path, Path]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = build_dashboard_payload(days_ahead=days_ahead, top=top)
    OUTPUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    OUTPUT_HTML.write_text(render_dashboard_html(payload), encoding="utf-8")
    return OUTPUT_HTML, OUTPUT_JSON
