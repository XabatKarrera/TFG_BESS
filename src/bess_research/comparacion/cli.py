"""Comparación: función main y línea de comandos (python -m bess_research.comparacion).

La ejecución completa guarda en <OUT>/cache_figuras.pkl lo que necesitan las figuras, para
poder redibujarlas después en segundos con ``--solo-figuras`` (sin repetir el diagnóstico AC).
"""
from __future__ import annotations

import argparse
import json
import pickle

import pandas as pd

from ..config import PROJECT_ROOT
from .datos import run_scenarios
from .figuras import _num, dibujar
from .valoracion import cost_table, periodo, technical_table
from . import datos as _datos
from .. import comparacion as _paquete

CACHE = "cache_figuras.pkl"
CLAVES_CACHE = ("sc", "tables", "design")   # lo que usan las figuras de cada alternativa


def _guardar_cache(all_runs: dict, costs: pd.DataFrame, tech: pd.DataFrame) -> None:
    runs = {y: {k: {c: r[c] for c in CLAVES_CACHE if c in r} for k, r in rr.items()} for y, rr in all_runs.items()}
    with open(_datos.OUT / CACHE, "wb") as f:
        pickle.dump({"runs": runs, "costes": costs, "tecnico": tech}, f, protocol=pickle.HIGHEST_PROTOCOL)


def _leer_cache() -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    path = _datos.OUT / CACHE
    if not path.is_file():
        raise SystemExit(f"No existe {path.relative_to(PROJECT_ROOT)}: ejecuta antes la comparación completa "
                         "(sin --solo-figuras).")
    with open(path, "rb") as f:
        c = pickle.load(f)
    return c["runs"], c["costes"], c["tecnico"]


def _listar_figuras(figs) -> None:
    print(f"\nResultados en {_datos.OUT.relative_to(PROJECT_ROOT)}/ (costes.csv, tecnico.csv, figuras/ en PNG y PDF):")
    for f in figs:
        print(f"  {f.relative_to(PROJECT_ROOT)}")
    (_datos.OUT / "figuras.json").write_text(json.dumps([str(f.relative_to(PROJECT_ROOT)) for f in figs], indent=1),
                                             encoding="utf-8")


# ----------------------------------------------------------------------------- main
def main(years=("2030", "2050"), sufijo: str = "", solo_figuras: bool = False) -> dict:
    """Compara las alternativas. sufijo "_anual": escenarios <nombre>_<año>_anual (año completo)
    y resultados en una carpeta propia (<OUT>_anual), sin pisar la comparación de 24 h.
    solo_figuras: redibuja las figuras desde la caché de la última ejecución completa."""
    if sufijo:
        _datos.OUT = _datos.OUT.with_name(_datos.OUT.name + sufijo)
        years = tuple(f"{y}{sufijo}" for y in years)
    _datos.OUT.mkdir(parents=True, exist_ok=True)

    if solo_figuras:
        all_runs, costs, tech = _leer_cache()
        figs = dibujar(all_runs, costs)
        _listar_figuras(figs)
        return {"costes": costs, "tecnico": tech, "figuras": figs}

    all_runs, costs, tech = {}, [], []
    for y in years:
        print(f"[{y}] Diagnóstico AC de los escenarios:", flush=True)
        runs = run_scenarios(y)
        all_runs[y] = runs
        costs.append(cost_table(y, runs))
        tech.append(technical_table(y, runs))
    costs, tech = pd.concat(costs, ignore_index=True), pd.concat(tech, ignore_index=True)
    costs.round(2).assign(tasa_descuento=costs.tasa_descuento).to_csv(_datos.OUT / "costes.csv", index=False)
    tech.round(4).to_csv(_datos.OUT / "tecnico.csv", index=False)
    _guardar_cache(all_runs, costs, tech)
    figs = dibujar(all_runs, costs)

    pd.set_option("display.width", 200)
    print(f"\nIndicadores técnicos del {periodo(next(iter(all_runs.values())))}:")
    print(tech.drop(columns="clave").round(3).to_string(index=False))
    print("\nCoste anual equivalente (€/año):")
    show = costs[["anio", "alternativa", "inversion_eur", "inversion_anualizada_eur_anio", "om_eur_anio",
                  "degradacion_eur_anio", "flexibilidad_eur_anio", "delta_perdidas_eur_anio", "coste_anual_red_eur_anio",
                  "arbitraje_eur_anio", "coste_anual_con_arbitraje_eur_anio", "horas_elemento_con_violacion"]].copy()
    show.columns = ["año", "alternativa", "inversión", "inv. anualiz.", "O&M", "degradación", "flexibilidad", "Δ pérdidas",
                    "COSTE RED", "arbitraje", "con arbitraje", "violaciones"]
    for c in show.columns[2:]:      # texto ya formateado: columnas siempre separadas
        show[c] = show[c].map(lambda v: _num(v) if pd.notna(v) else "")
    print(show.to_string(index=False, col_space=11))
    for r in costs[costs.detalle != ""].itertuples():
        print(f"  {r.anio} {r.alternativa}: {r.detalle}")
    _listar_figuras(figs)
    return {"costes": costs, "tecnico": tech, "figuras": figs}


def cli() -> None:
    parser = argparse.ArgumentParser(prog="python -m bess_research.comparacion", description=_paquete.__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--years", nargs="+", default=["2030", "2050"])
    parser.add_argument("--sufijo", default="",
                        help="p. ej. _anual: escenarios <nombre>_<año>_anual y base_2025")
    parser.add_argument("--solo-figuras", action="store_true",
                        help="redibuja las figuras desde la caché de la última ejecución completa (segundos)")
    parser.add_argument("--idioma", choices=("es", "en"), default="es",
                        help="en: figuras en inglés y sin título, en <OUT>/figuras_en (para el artículo)")
    args = parser.parse_args()
    from . import figuras as _figuras
    _figuras.set_idioma(args.idioma)
    main(tuple(args.years), args.sufijo, args.solo_figuras)
