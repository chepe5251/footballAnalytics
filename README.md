# footballAnalytics

Plataforma local de análisis deportivo para fútbol y NBA, con modelos predictivos, dashboard premium y actualización regenerable.

## Qué incluye

### Fútbol
- Premier League
- La Liga
- Bundesliga
- Serie A
- Ligue 1
- Champions League

### NBA
- próximos juegos
- ranking de fuerza
- predicción de ganador y score esperado

## Modelos

### Fútbol
- modelo Poisson puro para 1X2 y goles esperados
- lambdas ajustados por:
  - ataque
  - defensa
  - ventaja local
  - Elo
  - forma reciente
- probabilidades coherentes derivadas de una matriz Poisson truncada

### NBA
- modelo logístico puro para probabilidad de victoria
- score esperado paralelo
- shrinkage por pocos partidos
- strength index con:
  - Elo
  - net rating
  - forma reciente

## Frontend
- dashboard dark mode premium
- filtros cliente
- picks destacados
- cards detalladas
- rankings de fuerza
- HTML local regenerable

## Estructura principal

- `sports_analyzer/analyzers/football.py`
- `sports_analyzer/analyzers/nba.py`
- `sports_analyzer/football_model.py`
- `sports_analyzer/nba_model.py`
- `sports_analyzer/live.py`
- `sports_analyzer/providers/espn.py`
- `sports_analyzer/site.py`

## Instalación

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Uso

### Generar dashboard local

```bash
python -m sports_analyzer site --days-ahead 7 --top 8
```

### Fútbol live

```bash
python -m sports_analyzer football --competition premier_league --live --days-ahead 5 --top 5
```

### NBA live

```bash
python -m sports_analyzer nba --live --days-ahead 7 --top 5
```

## Servir la web localmente

```bash
python3 -m http.server 8765 --directory site
```

## Script de actualización

```bash
bash scripts/update_site.sh
```

## Notas

- usa endpoints públicos de ESPN para próximos eventos
- mantiene fallback local/offline
- no usa dependencias pesadas para modelado
- el ranking de fuerza ya usa normalización z-score para evitar escalas incompatibles

## Estado

Proyecto listo para seguir iterando como base de una plataforma seria de análisis deportivo local.
