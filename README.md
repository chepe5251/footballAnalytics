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
- Usa datasets de ejemplo incluidos
- Análisis basado en forma reciente, rating Elo, producción ofensiva y solidez defensiva
- Reportes legibles en consola y en JSON

## Instalación

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Uso

Reporte de fútbol:

```bash
python3 -m sports_analyzer football --competition premier_league --top 5
```

Reporte de Champions:

```bash
python3 -m sports_analyzer football --competition champions_league --format json
```

Reporte NBA:

```bash
python3 -m sports_analyzer nba --top 5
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

El proyecto está preparado para poder añadir proveedores remotos en el futuro, pero por defecto funciona offline con datos incluidos.
