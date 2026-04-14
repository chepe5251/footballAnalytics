# Sports Analyzer

Analizador local de partidos de fútbol y NBA.

## Cobertura

- Premier League
- La Liga
- Bundesliga
- Serie A
- Ligue 1
- UEFA Champions League
- NBA

## Características

- CLI local
- Funciona sin claves API
- Usa datos reales próximos desde ESPN público cuando se activa `--live`
- Tiene fallback local offline con datasets incluidos
- Análisis basado en forma reciente, rating Elo, producción ofensiva y solidez defensiva
- Reportes legibles en consola y en JSON

## Instalación

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Uso

Reporte de fútbol offline:

```bash
python3 -m sports_analyzer football --competition premier_league --top 5
```

Reporte de próximos partidos reales de fútbol:

```bash
python3 -m sports_analyzer football --competition premier_league --live --days-ahead 5 --top 5
```

Reporte de Champions en JSON:

```bash
python3 -m sports_analyzer football --competition champions_league --live --days-ahead 7 --format json
```

Reporte NBA offline:

```bash
python3 -m sports_analyzer nba --top 5
```

Reporte de próximos juegos reales NBA:

```bash
python3 -m sports_analyzer nba --live --days-ahead 7 --top 5
```

Ver competiciones:

```bash
python3 -m sports_analyzer competitions
```

## Estrategia de análisis

### Fútbol

- Elo base por equipo
- Forma reciente ponderada
- Producción ofensiva y defensiva por partido
- Diferencia esperada de gol
- Probabilidades heurísticas de victoria, empate y derrota

### NBA

- Rating base por equipo
- Forma reciente
- Net rating aproximado
- Ritmo ofensivo/defensivo simplificado
- Probabilidad heurística de victoria

## Estructura

- `sports_analyzer/cli.py`: entrada principal
- `sports_analyzer/analyzers/`: motores de análisis
- `sports_analyzer/data/`: datasets de ejemplo
- `sports_analyzer/providers/`: carga de datos
- `tests/`: pruebas básicas

## Notas

En modo `--live`, consulta endpoints públicos de ESPN para próximos partidos y juegos. El modelo de predicción combina esos calendarios con forma histórica local o reciente.
