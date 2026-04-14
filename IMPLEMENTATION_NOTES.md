# Implementation Notes

## Cambios principales incorporados

- integración de análisis live para Big 5, Champions y NBA
- dashboard HTML premium regenerable
- filtros cliente en JavaScript vanilla
- picks destacados y detalle expandible por evento
- modelos separados:
  - `football_model.py`
  - `nba_model.py`
- ranking de fuerza corregido con normalización z-score
- enriquecimiento del payload para explicar mejor el modelo en frontend

## Decisiones técnicas

### Fútbol
Se usa enfoque Poisson para coherencia entre:
- probabilidades 1X2
- empate
- goles esperados

### NBA
Se usa enfoque logístico para probabilidad de victoria y score esperado paralelo.

### Frontend
Se mantuvo HTML local, sin frameworks pesados, para facilitar despliegue simple e intranet.

## Próximos pasos sugeridos

- calibración histórica real por liga
- logos de equipos y ligas
- tooltips aún más ricos
- mostrar componentes del strength index visualmente
- añadir exportación JSON/CSV desde la web
