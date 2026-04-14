from __future__ import annotations

from math import exp, log


def _get_value(item, key, default=None):
    """Lee un valor desde dict u objeto."""
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def _require_params(params: dict, required: list[str]) -> None:
    """Valida parámetros obligatorios."""
    missing = [key for key in required if key not in params]
    if missing:
        raise ValueError(f"Faltan parámetros de NBA: {', '.join(missing)}")


def shrink_value(valor, partidos, min_partidos_estables, baseline):
    """Aplica shrinkage por baja muestra."""
    peso = min(1.0, partidos / float(min_partidos_estables)) if min_partidos_estables > 0 else 1.0
    return peso * valor + (1.0 - peso) * baseline


def forma_score(forma, n_max):
    """Convierte forma reciente a score centrado en cero."""
    if not n_max:
        return 0.0
    return (forma / n_max) - 0.5


def build_league_context(teams: list) -> dict:
    """Construye promedios de liga para NBA."""
    ofensivas = []
    elos = []
    nets = []
    for team in teams:
        partidos = _get_value(team, "partidos", _get_value(team, "games", 0)) or 0
        puntos_favor = _get_value(team, "puntos_favor", _get_value(team, "points_for", 0)) or 0
        puntos_contra = _get_value(team, "puntos_contra", _get_value(team, "points_against", 0)) or 0
        elo = _get_value(team, "elo_rating", _get_value(team, "elo", 1500.0))
        if partidos > 0:
            ofensivas.append(puntos_favor / partidos)
            nets.append((puntos_favor - puntos_contra) / partidos)
            elos.append(elo)
    return {
        "promedio_puntos_equipo": (sum(ofensivas) / len(ofensivas)) if ofensivas else 110.0,
        "elo_promedio_liga": (sum(elos) / len(elos)) if elos else 1500.0,
        "net_promedio": (sum(nets) / len(nets)) if nets else 0.0,
    }


def validate_weights(params):
    """Valida que los pesos sumen aproximadamente uno."""
    suma = params["peso_elo"] + params["peso_net"] + params["peso_forma"]
    if abs(suma - 1.0) > 0.05:
        raise ValueError("En NBA, peso_elo + peso_net + peso_forma debe ser aproximadamente 1.0")


def build_base_metrics(team, liga, params):
    """Calcula métricas ajustadas por shrinkage."""
    partidos = _get_value(team, "partidos", _get_value(team, "games", 0)) or 0
    puntos_favor = _get_value(team, "puntos_favor", _get_value(team, "points_for", 0)) or 0
    puntos_contra = _get_value(team, "puntos_contra", _get_value(team, "points_against", 0)) or 0

    off = (puntos_favor / partidos) if partidos else liga["promedio_puntos_equipo"]
    defense = (puntos_contra / partidos) if partidos else liga["promedio_puntos_equipo"]
    net = ((puntos_favor - puntos_contra) / partidos) if partidos else 0.0

    return {
        "off": shrink_value(off, partidos, params["min_partidos_estables"], liga["promedio_puntos_equipo"]),
        "def": shrink_value(defense, partidos, params["min_partidos_estables"], liga["promedio_puntos_equipo"]),
        "net": shrink_value(net, partidos, params["min_partidos_estables"], 0.0),
        "partidos": partidos,
    }


def strength_index(team, liga, params):
    """Calcula strength index logístico para NBA."""
    validate_weights(params)
    base = build_base_metrics(team, liga, params)
    elo = _get_value(team, "elo_rating", _get_value(team, "elo", liga["elo_promedio_liga"]))
    forma = _get_value(team, "forma_reciente", _get_value(team, "recent_form", 0.0))

    elo_component = (elo - liga["elo_promedio_liga"]) / params["elo_escala"]
    net_component = base["net"] / params["net_rating_escala"]
    forma_component = forma_score(forma, params["n_max_forma"])

    return (
        params["peso_elo"] * elo_component
        + params["peso_net"] * net_component
        + params["peso_forma"] * forma_component
    )


def predict_nba_game(local, visitante, liga, params):
    """Predice probabilidad y score esperado para NBA con logística pura."""
    _require_params(params, [
        "min_partidos_estables", "n_max_forma", "peso_elo", "peso_net", "peso_forma",
        "elo_escala", "net_rating_escala", "home_advantage", "logit_k", "delta_clip",
        "score_off_k", "score_def_k", "home_points_bonus"
    ])
    validate_weights(params)

    local_base = build_base_metrics(local, liga, params)
    visit_base = build_base_metrics(visitante, liga, params)
    si_local = strength_index(local, liga, params)
    si_visit = strength_index(visitante, liga, params)

    delta = (si_local - si_visit) + params["home_advantage"]
    delta = max(-params["delta_clip"], min(params["delta_clip"], delta))
    p_local = 1.0 / (1.0 + exp(-params["logit_k"] * delta))
    p_visitante = 1.0 - p_local

    pts_local = (
        liga["promedio_puntos_equipo"]
        + params["score_off_k"] * (local_base["off"] - liga["promedio_puntos_equipo"])
        - params["score_def_k"] * (visit_base["def"] - liga["promedio_puntos_equipo"])
        + params["home_points_bonus"]
    )
    pts_visit = (
        liga["promedio_puntos_equipo"]
        + params["score_off_k"] * (visit_base["off"] - liga["promedio_puntos_equipo"])
        - params["score_def_k"] * (local_base["def"] - liga["promedio_puntos_equipo"])
    )

    pts_local = max(85.0, min(140.0, pts_local))
    pts_visit = max(85.0, min(140.0, pts_visit))

    return {
        "p_local": p_local,
        "p_visitante": p_visitante,
        "pts_local": pts_local,
        "pts_visit": pts_visit,
    }


def brier_score_binario(predicciones, resultados):
    """Calcula Brier Score binario."""
    if not predicciones:
        return 0.0
    return sum((pred["p_local"] - y) ** 2 for pred, y in zip(predicciones, resultados)) / len(predicciones)


def log_loss_binario(predicciones, resultados):
    """Calcula log loss binario."""
    if not predicciones:
        return 0.0
    total = 0.0
    for pred, y in zip(predicciones, resultados):
        p = pred["p_local"] if y == 1 else pred["p_visitante"]
        p = max(min(p, 1.0 - 1e-7), 1e-7)
        total -= log(p)
    return total / len(predicciones)


def accuracy_binario(predicciones, resultados):
    """Calcula accuracy binario."""
    if not predicciones:
        return 0.0
    correct = 0
    for pred, y in zip(predicciones, resultados):
        guess = 1 if pred["p_local"] >= 0.5 else 0
        correct += guess == y
    return correct / len(predicciones)
