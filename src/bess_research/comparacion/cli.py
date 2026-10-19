"""Comparación: función main y línea de comandos (python -m bess_research.comparacion)."""
from __future__ import annotations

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
from ..config import PROJECT_ROOT, load_scenario
from ..costes import annualized_cost
from ..diagnostico import diagnose
from ..network import build_profiles
from ..plotting import INK, INK2
from .datos import run_scenarios
from .figuras import fig_carga_max, fig_costes, fig_curva_dia, fig_mapa_calor, fig_perdidas, fig_potencia_trafos, fig_tensiones, fig_tomas
from .valoracion import cost_table, periodo, technical_table
from . import datos as _datos
from .. import comparacion as _paquete


# ----------------------------------------------------------------------------- main
def main(years=("2030", "2050"), sufijo: str = "") -> dict:
    """Compara las alternativas. sufijo "_anual": escenarios <nombre>_<año>_anual (año completo)
    y resultados en una carpeta propia (<OUT>_anual), sin pisar la comparación de 24 h."""
    if sufijo:
        _datos.OUT = _datos.OUT.with_name(_datos.OUT.name + sufijo)
        years = tuple(f"{y}{sufijo}" for y in years)
    _datos.OUT.mkdir(parents=True, exist_ok=True)
    all_runs, costs, tech, figs = {}, [], [], []
    for y in years:
        print(f"[{y}] Diagnóstico AC de los escenarios:", flush=True)
        runs = run_scenarios(y)
        all_runs[y] = runs
        costs.append(cost_table(y, runs))
        tech.append(technical_table(y, runs))
        lim = runs["sin_actuar"]["sc"]["limits"]
        figs += [fig_carga_max(y, runs, lim["loading_max_percent"]), fig_tensiones(y, runs, lim),
                 fig_mapa_calor(y, runs, lim["loading_max_percent"]), fig_potencia_trafos(y, runs),
                 fig_tomas(y, runs), fig_perdidas(y, runs)]
    costs, tech = pd.concat(costs, ignore_index=True), pd.concat(tech, ignore_index=True)
    figs = [fig_curva_dia(all_runs)] + figs + [fig_costes(costs)]
    costs.round(2).assign(tasa_descuento=costs.tasa_descuento).to_csv(_datos.OUT / "costes.csv", index=False)
    tech.round(4).to_csv(_datos.OUT / "tecnico.csv", index=False)

    pd.set_option("display.width", 160)
    print(f"\nIndicadores técnicos del {periodo(next(iter(all_runs.values())))}:")
    print(tech.drop(columns="clave").round(3).to_string(index=False))
    print("\nCoste anual equivalente (€/año):")
    show = costs[["anio", "alternativa", "inversion_eur", "inversion_anualizada_eur_anio", "om_eur_anio",
                  "degradacion_eur_anio", "flexibilidad_eur_anio", "delta_perdidas_eur_anio", "coste_anual_red_eur_anio",
                  "arbitraje_eur_anio", "coste_anual_con_arbitraje_eur_anio", "horas_elemento_con_violacion"]].copy()
    show.columns = ["año", "alternativa", "inversión", "inv. anualiz.", "O&M", "degradación", "flexibilidad", "Δ pérdidas",
                    "COSTE RED", "arbitraje", "con arbitraje", "violaciones"]
    print(show.round(0).to_string(index=False))
    for r in costs[costs.detalle != ""].itertuples():
        print(f"  {r.anio} {r.alternativa}: {r.detalle}")
    print(f"\nResultados en {_datos.OUT.relative_to(PROJECT_ROOT)}/ (costes.csv, tecnico.csv, figuras/):")
    for f in figs:
        print(f"  {f.relative_to(PROJECT_ROOT)}")
    (_datos.OUT / "figuras.json").write_text(json.dumps([str(f.relative_to(PROJECT_ROOT)) for f in figs], indent=1),
                                      encoding="utf-8")
    return {"costes": costs, "tecnico": tech, "figuras": figs}


def cli() -> None:
    parser = argparse.ArgumentParser(description=_paquete.__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--years", nargs="+", default=["2030", "2050"])
    parser.add_argument("--sufijo", default="",
                        help="p. ej. _anual: escenarios <nombre>_<año>_anual y base_2025")
    args = parser.parse_args()
    main(tuple(args.years), args.sufijo)
