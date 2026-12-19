"""Criterio de carga de líneas y trafos con presupuesto anual de sobrecarga.

Parámetros (``limits`` del escenario):

- ``loading_max_percent``: límite de planificación (80 %, criterio del tutor).
- ``overload_budget_pct_h`` (B): suma de excesos sobre ese límite que se admite por
  elemento y AÑO, en %·h. Con B = 0 el límite es estricto en todas las horas.
- ``loading_hard_max_percent``: tope físico que no se supera en ninguna hora (100 %).

Un elemento CUMPLE si su exceso acumulado (Σ max(0, carga − límite)·Δt) no pasa del
presupuesto, escalado al horizonte simulado (B · horizonte / 8760 h), y nunca supera el
tope. Si no cumple, todas sus horas por encima del límite cuentan como violación.

El mismo criterio lo usan el optimizador, la validación AC, el diagnóstico y la
repotenciación, para que todas las alternativas se juzguen igual. Con B > 0, el exceso
que queda dentro del presupuesto es la necesidad de flexibilidad que tendría que cubrir
un tercero (mercados de flexibilidad).
"""

from __future__ import annotations

import numpy as np

HOURS_PER_YEAR = 8760.0


def budget_for_horizon(limits: dict, horizon_hours: float) -> float:
    """Presupuesto de sobrecarga (%·h) para el horizonte simulado."""
    return float(limits.get("overload_budget_pct_h", 0.0)) * horizon_hours / HOURS_PER_YEAR


def assess(loading, limits: dict, dt: float, horizon_hours: float) -> dict:
    """Evalúa el criterio sobre la carga [T, E] (%) de E elementos en T pasos.

    Devuelve arrays por elemento (exceso_pct_h, horas_sobre_limite, horas_sobre_tope,
    carga_max_pct, cumple), el presupuesto y dos matrices [T, E]: ``exceso`` (% sobre el
    límite) y ``violacion`` (horas que incumplen el criterio).
    """
    L = np.nan_to_num(np.asarray(loading, dtype=float), nan=0.0)
    if L.ndim == 1:
        L = L[:, None]
    lmax = float(limits["loading_max_percent"])
    hard = float(limits.get("loading_hard_max_percent", 100.0))
    budget = budget_for_horizon(limits, horizon_hours)
    exceso = np.clip(L - lmax, 0.0, None)
    exceso_pct_h = exceso.sum(axis=0) * dt
    sobre_tope = L > hard + 1e-9
    cumple = (exceso_pct_h <= budget + 1e-6) & ~sobre_tope.any(axis=0)
    violacion = sobre_tope | ((L > lmax) & ~cumple[None, :])
    return {
        "presupuesto_pct_h": budget,
        "exceso_pct_h": exceso_pct_h,
        "horas_sobre_limite": (L > lmax).sum(axis=0),
        "horas_sobre_tope": sobre_tope.sum(axis=0),
        "carga_max_pct": L.max(axis=0) if len(L) else np.zeros(L.shape[1]),
        "cumple": cumple,
        "exceso": exceso,
        "violacion": violacion,
    }


def design_value(series, limits: dict, dt: float, horizon_hours: float) -> float:
    """Valor de diseño para dimensionar un refuerzo con el criterio anual.

    ``series``: corriente (A) o potencia aparente (MVA) del elemento en cada paso.
    Devuelve el valor X (misma unidad) tal que dimensionar el elemento para llevar X al
    límite de planificación (capacidad = X / límite) es lo mínimo que cumple el criterio.
    Con presupuesto 0 es el máximo de la serie (criterio estricto: la peor hora); con
    presupuesto > 0 es menor, porque se admite el exceso dentro del presupuesto.
    """
    x = np.abs(np.nan_to_num(np.asarray(series, dtype=float), nan=0.0))
    peak = float(x.max()) if x.size else 0.0
    if peak <= 0:
        return 0.0
    lmax = float(limits["loading_max_percent"])
    hard = float(limits.get("loading_hard_max_percent", 100.0))
    if budget_for_horizon(limits, horizon_hours) <= 0:
        return peak                           # criterio estricto: exactamente como antes (la peor hora)

    def ok(rating):
        return bool(assess(x / rating * 100.0, limits, dt, horizon_hours)["cumple"][0])

    hi = peak * 100.0 / lmax                  # capacidad que deja la peor hora en el límite: siempre cumple
    lo = peak * 100.0 / max(hard, lmax)       # capacidad mínima posible: la peor hora en el tope físico
    if lo < hi and ok(lo):
        hi = lo
    else:
        for _ in range(60):                   # bisección: el criterio es monótono en la capacidad
            mid = 0.5 * (lo + hi)
            if ok(mid):
                hi = mid
            else:
                lo = mid
    return hi * lmax / 100.0
