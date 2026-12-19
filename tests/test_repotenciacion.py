"""Fase 8: repotenciación iterativa de líneas y trafos."""

import pandas as pd
import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.costes import load_cable_catalog
from bess_research.repotenciacion import pick_cable, pick_trafo, plan_reinforcement

SC_2030 = PROJECT_ROOT / "config" / "scenarios" / "sin_actuar_2030.yaml"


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


# --------------------------------------------------------------------------- poda
def _red_y_diagnostico_falsos():
    """Dos líneas en serie: la 0 (cabecera) lleva 200 A; la 1 lleva 125 A con la 0 sin reforzar
    y 110 A con la 0 reforzada (límite: 0,8 × 145 A = 116 A)."""
    from types import SimpleNamespace
    line = pd.DataFrame({"name": ["Line A", "Line B"], "length_km": [3.0, 1.0],
                         "r_ohm_per_km": [0.5, 0.5], "x_ohm_per_km": [0.1, 0.1], "c_nf_per_km": [200.0, 200.0],
                         "max_i_ka": [0.145, 0.145], "std_type": ["CABLE_CIGRE_MV", "CABLE_CIGRE_MV"]})
    net = SimpleNamespace(line=line, trafo=pd.DataFrame(columns=["name", "sn_mva"]))

    def diagnose(scenario, net):
        i = {0: 200.0, 1: 125.0 if net.line.at[0, "max_i_ka"] <= 0.145 else 110.0}
        lim = scenario["limits"]["loading_max_percent"] / 100
        over = [("línea", k, "sobrecarga") for k, v in i.items() if v > lim * 1000 * net.line.at[k, "max_i_ka"]]
        return {"resumen": pd.DataFrame(over, columns=["tipo", "elemento", "problema"]),
                "lineas": pd.DataFrame({"linea": [0, 1], "i_a": [i[0], i[1]]}),
                "trafos": pd.DataFrame(columns=["trafo", "carga_pct"]),
                "horas": pd.DataFrame({"x": [0]})}
    return net, diagnose


@pytest.mark.parametrize("podar, esperadas", [(True, {"Line A"}), (False, {"Line A", "Line B"})])
def test_poda_quita_la_linea_que_deja_de_hacer_falta(monkeypatch, podar, esperadas):
    import bess_research.repotenciacion as rep
    net, diag = _red_y_diagnostico_falsos()
    monkeypatch.setattr(rep, "build_network", lambda sc: net)
    monkeypatch.setattr(rep, "diagnose", diag)
    sc = load_scenario(SC_2030)
    sc["reinforcement"] = {**sc["reinforcement"], "prune_lines": podar}
    sc["limits"] = {**sc["limits"], "overload_budget_pct_h": 0.0}
    red, acts, tables, it = plan_reinforcement(sc)
    assert set(acts.nombre) == esperadas
    assert tables["resumen"].empty
    # La línea podada vuelve exactamente a su cable original
    if podar:
        assert red.line.at[1, "std_type"] == "CABLE_CIGRE_MV" and red.line.at[1, "max_i_ka"] == 0.145
