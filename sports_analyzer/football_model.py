from __future__ import annotations

from math import exp, factorial, log


def _get_value(item, key, default=None):
    """Lee un valor desde dict u objeto."""
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def _require_params(params: dict, required: list[str]) -> None:
    """Valida que existan parámetros obligatorios."""
    missing = [key for key in required if key not in params]
    if missing:
        raise ValueError(f"Faltan parámetros de fútbol: {', '.join(missing)}")


def build_league_context(teams: list) -> dict:
    """Construye promedios de liga para el modelo Poisson."""
    total_goles = 0.0
    total_partidos = 0.0
    ataques = []
    defensas = []
    for team in teams:
        partidos = _get_value(team, "partidos_jugados", _get_value(team, "games", 0)) or 0
        goles_favor = _get_value(team, "goles_favor", _get_value(team, "points_for", 0)) or 0
        goles_contra = _get_value(team, "goles_contra", _get_value(team, "points_against", 0)) or 0
        if partidos > 0:
            total_goles += goles_favor
            total_partidos += partidos
            ataques.append(goles_favor / partidos)
            defensas.append(goles_contra / partidos)
    fallback = 1.35
    return {
        "media_goles_equipo": (total_goles / total_partidos) if total_partidos else fallback,
        "ataque_medio": (sum(ataques) / len(ataques)) if ataques else fallback,
        "defensa_media": (sum(defensas) / len(defensas)) if defensas else fallback,
    }


def forma_factor(forma, n_max, forma_k):
    """Convierte forma reciente en un factor multiplicativo moderado."""
    if not n_max:
        return 1.0
    forma_norm = (forma / n_max) - 0.5
    return 1.0 + forma_k * forma_norm * 2.0


def poisson_prob(lam, k):
    """Probabilidad Poisson puntual."""
    return exp(-lam) * (lam**k) / factorial(k)


def compute_lambdas(local, visitante, liga, params):
    """Calcula lambdas Poisson coherentes para local y visitante."""
    _require_params(params, ["home_advantage", "elo_k", "elo_escala", "forma_k", "n_max_forma"])

    partidos_local = _get_value(local, "partidos_jugados", _get_value(local, "games", 0)) or 0
    partidos_visit = _get_value(visitante, "partidos_jugados", _get_value(visitante, "games", 0)) or 0

    atk_local = (_get_value(local, "goles_favor", _get_value(local, "points_for", 0)) / partidos_local) if partidos_local else liga["ataque_medio"]
    def_local = (_get_value(local, "goles_contra", _get_value(local, "points_against", 0)) / partidos_local) if partidos_local else liga["defensa_media"]
    atk_visit = (_get_value(visitante, "goles_favor", _get_value(visitante, "points_for", 0)) / partidos_visit) if partidos_visit else liga["ataque_medio"]
    def_visit = (_get_value(visitante, "goles_contra", _get_value(visitante, "points_against", 0)) / partidos_visit) if partidos_visit else liga["defensa_media"]

    lam_local = liga["media_goles_equipo"] * (atk_local / liga["ataque_medio"]) * (def_visit / liga["defensa_media"])
    lam_visit = liga["media_goles_equipo"] * (atk_visit / liga["ataque_medio"]) * (def_local / liga["defensa_media"])

    lam_local *= params["home_advantage"]

    elo_local = _get_value(local, "elo_rating", _get_value(local, "elo", 1500.0))
    elo_visit = _get_value(visitante, "elo_rating", _get_value(visitante, "elo", 1500.0))
    diff_elo = (elo_local - elo_visit) / params["elo_escala"]

    factor_elo_local = max(0.5, min(1.5, 1.0 + params["elo_k"] * diff_elo))
    factor_elo_visit = max(0.5, min(1.5, 1.0 - params["elo_k"] * diff_elo))

    form_local = _get_value(local, "forma_reciente", _get_value(local, "recent_form", 0.0))
    form_visit = _get_value(visitante, "forma_reciente", _get_value(visitante, "recent_form", 0.0))

    lam_local *= factor_elo_local
    lam_visit *= factor_elo_visit
    lam_local *= forma_factor(form_local, params["n_max_forma"], params["forma_k"])
    lam_visit *= forma_factor(form_visit, params["n_max_forma"], params["forma_k"])

    lam_local = max(0.3, min(4.5, lam_local))
    lam_visit = max(0.3, min(4.5, lam_visit))
    return lam_local, lam_visit


def predict_football_match(local, visitante, liga, params):
    """Predice 1X2 y goles esperados con Poisson puro."""
    _require_params(params, ["max_goles"])
    lam_local, lam_visit = compute_lambdas(local, visitante, liga, params)
    max_goles = params["max_goles"]

    p_local = 0.0
    p_empate = 0.0
    p_visitante = 0.0
    for i in range(max_goles + 1):
        for j in range(max_goles + 1):
            p = poisson_prob(lam_local, i) * poisson_prob(lam_visit, j)
            if i > j:
                p_local += p
            elif i == j:
                p_empate += p
            else:
                p_visitante += p

    total = p_local + p_empate + p_visitante
    if total > 0:
        p_local /= total
        p_empate /= total
        p_visitante /= total

    return {
        "p_local": p_local,
        "p_empate": p_empate,
        "p_visitante": p_visitante,
        "goles_local": lam_local,
        "goles_visit": lam_visit,
    }


def brier_score_1x2(predicciones, resultados):
    """Calcula Brier Score multiclase para 1X2."""
    total = 0.0
    n = len(predicciones)
    if n == 0:
        return 0.0
    for pred, real in zip(predicciones, resultados):
        y_local, y_empate, y_visit = real
        total += (pred["p_local"] - y_local) ** 2 + (pred["p_empate"] - y_empate) ** 2 + (pred["p_visitante"] - y_visit) ** 2
    return total / n


def log_loss_1x2(predicciones, resultados):
    """Calcula log loss para 1X2."""
    total = 0.0
    n = len(predicciones)
    if n == 0:
        return 0.0
    for pred, real in zip(predicciones, resultados):
        if real[0] == 1:
            p = pred["p_local"]
        elif real[1] == 1:
            p = pred["p_empate"]
        else:
            p = pred["p_visitante"]
        p = max(p, 1e-7)
        total -= log(p)
    return total / n


def accuracy_1x2(predicciones, resultados):
    """Calcula accuracy sobre la clase más probable."""
    correct = 0
    n = len(predicciones)
    if n == 0:
        return 0.0
    for pred, real in zip(predicciones, resultados):
        pred_class = max(("1", pred["p_local"]), ("X", pred["p_empate"]), ("2", pred["p_visitante"]), key=lambda x: x[1])[0]
        real_class = "1" if real[0] == 1 else "X" if real[1] == 1 else "2"
        correct += pred_class == real_class
    return correct / n
