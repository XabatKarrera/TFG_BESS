"""Comparación: rutas, escenarios comparados, colores y estilos, carga de resultados."""
from __future__ import annotations
from ..config import results_dir

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.transforms import offset_copy

from .. import plotting  # noqa: F401  (estilo común de las figuras)
from ..config import PROJECT_ROOT, load_scenario, scenario_path
from ..costes import annualized_cost
from ..diagnostico import diagnose
from ..network import build_profiles
from ..plotting import INK, INK2

SC_DIR = PROJECT_ROOT / "config" / "scenarios"
RESULTS = PROJECT_ROOT / "results"
OUT = RESULTS / "comparacion"
HOURS_PER_YEAR = 8760


def year_factor(runs: dict) -> float:
    """Factor para pasar del horizonte simulado a un año: 8760 / horizon_hours.

    Con un día (24 h) es 365 y con el año completo (8760 h) es 1. Todas las alternativas
    de un mismo año deben simular el mismo horizonte, o la comparación no tiene sentido.
    """
    horizons = {k: float(r["sc"]["time"]["horizon_hours"]) for k, r in runs.items() if "sc" in r}
    if len(set(horizons.values())) != 1:
        raise ValueError(f"Las alternativas de un mismo año deben simular el mismo horizonte (h): {horizons}")
    return HOURS_PER_YEAR / next(iter(horizons.values()))

# (clave, etiqueta, fichero de escenario). Color fijo por escenario, nunca por orden:
# azul/naranja = sin/con baterías como en plotting.py; aqua = refuerzo; base en gris discontinuo.
SCENARIOS = [
    ("base", "Base (hoy)", "base"),
    ("sin_actuar", "Sin actuar", "sin_actuar_{y}"),
    ("refuerzo", "Refuerzo", "refuerzo_{y}"),
    ("baterias_plano", "Baterías (sin arbitraje)", "baterias_plano_{y}"),
    ("baterias", "Baterías (con arbitraje)", "baterias_{y}"),
    ("baterias_hibrido", "Híbrido (trafos + baterías)", "baterias_hibrido_{y}"),
    ("baterias_hibrido_arbitraje", "Híbrido con arbitraje", "baterias_hibrido_arbitraje_{y}"),
    ("flex_hibrido", "Híbrido con flexibilidad", "flex_hibrido_{y}_p25"),
    ("flex_ve_hibrido", "Híbrido con desplazamiento del VE", "flex_ve_hibrido_{y}"),
]
BATTERIES = ("baterias_plano", "baterias", "baterias_hibrido", "baterias_hibrido_arbitraje", "flex_hibrido", "flex_ve_hibrido")
HYBRIDS = ("baterias_hibrido", "baterias_hibrido_arbitraje", "flex_hibrido", "flex_ve_hibrido")   # trafos de la repotenciación + baterías o flexibilidad para las líneas
OPTIONAL = {"baterias", "baterias_plano", "baterias_hibrido", "baterias_hibrido_arbitraje", "flex_hibrido", "flex_ve_hibrido"}   # se omiten si no hay resultados de project_bess
LABEL = {k: lab for k, lab, _ in SCENARIOS}
# Etiquetas cortas para el eje x de la figura de costes (dos líneas como máximo)
XLABEL = {"refuerzo": "Refuerzo", "baterias_plano": "Baterías\nsin arbitraje",
          "baterias": "Baterías\ncon arbitraje", "baterias_hibrido": "Híbrido\ntrafos + baterías",
          "baterias_hibrido_arbitraje": "Híbrido\ncon arbitraje", "flex_hibrido": "Híbrido\nflexibilidad",
          "flex_ve_hibrido": "Híbrido\ndesplaz. VE"}
ARBITRAGE = ("baterias", "baterias_hibrido_arbitraje")   # alternativas con ingresos por arbitraje
COLOR = {"base": "#898781", "sin_actuar": "#2a78d6", "refuerzo": "#1baf7a", "baterias": "#eb6834",
         "baterias_plano": "#4a3aa7", "baterias_hibrido": "#1f8a70", "baterias_hibrido_arbitraje": "#7fbf3f",
         "flex_hibrido": "#b8860b", "flex_ve_hibrido": "#c2185b"}
STYLE = {"base": "--", "sin_actuar": "-", "refuerzo": "-", "baterias": "-", "baterias_plano": "-", "baterias_hibrido": "-", "baterias_hibrido_arbitraje": "--",
         "flex_hibrido": "-.", "flex_ve_hibrido": ":"}
# "Sin actuar" se dibuja más ancha y por debajo: cuando otra línea coincide con ella
# (p. ej. el refuerzo no cambia los flujos), sigue viéndose como un halo azul.
WIDTH = {"base": 2, "sin_actuar": 4.5, "refuerzo": 2, "baterias": 2, "baterias_plano": 2, "baterias_hibrido": 2, "baterias_hibrido_arbitraje": 2,
         "flex_hibrido": 2, "flex_ve_hibrido": 2}
CRITICAL = "#d03b3b"   # estado "crítico": solo para marcar celdas por encima del límite


# ---------------------------------------------------------------------------- datos
def load_battery_results(year: str, stem: str = "baterias_{y}") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Diseño (solo baterías instaladas) y operación de un escenario de baterías de ``year``."""
    name = stem.format(y=year)
    folder = results_dir(name, RESULTS)
    files = [folder / "design.csv", folder / "bess_operation.parquet"]
    missing = [f.relative_to(PROJECT_ROOT) for f in files if not f.is_file()]
    if missing:
        raise FileNotFoundError(
            f"Faltan resultados de baterías para {year}: {', '.join(map(str, missing))}. Ejecuta antes:\n"
            f"  python -m bess_research.project_bess --scenario config/scenarios/{name}.yaml")
    design = pd.read_csv(files[0])
    design = design[design.installed == 1].reset_index(drop=True)
    op = pd.read_parquet(files[1])
    # Nudos con batería instalada + nudos con flexibilidad de demanda (aunque no tengan batería)
    flex = op.loc[op["p_flex_mw"].abs() > 1e-9, "bus"].unique() if "p_flex_mw" in op else []   # reducción neta (corte + desplazamiento del VE; < 0 al recuperar la recarga). Corte puro: p_curtail_mw
    return design, op[op.bus.isin(design.bus) | op.bus.isin(flex)]


def run_scenarios(year: str) -> dict[str, dict]:
    """Diagnóstico AC de los cuatro escenarios de ``year`` (tablas guardadas en OUT/<año>/<clave>)."""
    runs = {}
    for key, label, stem in SCENARIOS:
        if key == "base" and "_anual" in year:
            stem = "base_2025" + year.split("_anual", 1)[1]   # _anual → base_2025; _anual_rep → base_2025_rep (B3)                # año base completo (8760 h)
        try:
            path = scenario_path(stem.format(y=year))      # también en subcarpetas
        except FileNotFoundError:
            path = SC_DIR / f"{stem.format(y=year)}.yaml"
        if key in OPTIONAL and not (path.is_file() and (results_dir(stem.format(y=year), RESULTS) / "design.csv").is_file()):
            print(f"  {label:<11} omitido: falta {path.name} o sus resultados de project_bess")
            continue
        sc = load_scenario(path)
        design, op = (load_battery_results(year, stem) if key in BATTERIES else (None, None))
        print(f"  {label:<11} ({sc['scenario']['name']})", flush=True)
        tables = diagnose(sc, OUT / year / key, operation=op)
        if not tables["horas"].convergido.all():
            raise RuntimeError(f"{sc['scenario']['name']}: flujo de cargas sin converger en alguna hora")
        runs[key] = {"sc": sc, "tables": tables, "profiles": build_profiles(sc), "design": design, "op": op}
    return runs
