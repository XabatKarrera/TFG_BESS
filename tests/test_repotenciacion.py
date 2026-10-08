"""Fase 8: repotenciación iterativa de líneas y trafos."""

import pandas as pd
import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.costes import load_cable_catalog
from bess_research.repotenciacion import pick_cable, pick_trafo, plan_reinforcement

SC_2030 = PROJECT_ROOT / "config" / "scenarios" / "escenario_2_2030.yaml"


def test_elige_el_cable_mas_pequeno_suficiente():
    cat = load_cable_catalog()
    # 230 A con límite 80 % necesitan >= 287,5 A -> 240 mm2 (345 A), no 150 mm2 (255 A)
    assert pick_cable(230, 80, cat, 0.145).seccion_mm2 == 240
    assert pick_cable(100, 80, cat, 0.145).seccion_mm2 == 150
    assert pick_cable(1000, 80, cat, 0.145) is None


def test_elige_la_potencia_normalizada_mas_pequena():
    sizes = [25, 31.5, 40, 50, 63]
    assert pick_trafo(23.5, 80, sizes, 25) == 31.5      # 23,5 / 0,8 = 29,4 MVA
    assert pick_trafo(26.0, 80, sizes, 25) == 40        # 26 / 0,8 = 32,5 MVA
    assert pick_trafo(60.0, 80, sizes, 25) is None


def test_2030_queda_sin_sobrecargas():
    sc = load_scenario(SC_2030)
    net, acts, tables, it = plan_reinforcement(sc)
    s = tables["resumen"]
    assert s[s.problema == "sobrecarga"].empty
    assert {"línea", "trafo"} <= set(acts.tipo)
    assert (acts.capex_eur > 0).all() and (acts.anual_eur > 0).all()
    lim = sc["limits"]["loading_max_percent"]
    assert tables["horas"].linea_max_pct.max() <= lim and tables["horas"].trafo_max_pct.max() <= lim
