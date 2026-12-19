"""Costes de refuerzo de red y anualización (fase 8)."""

import pandapower.networks as pn
import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.costes import (annualized_cost, apply_cable, crf, line_reinforcement_cost,
                                  load_cable_catalog, trafo_cost)

SC = load_scenario(PROJECT_ROOT / "config" / "scenarios" / "base.yaml")
REINF = SC["reinforcement"]


def test_crf_valores_del_documento():
    assert crf(0.05, 40) == pytest.approx(0.05828, abs=1e-5)
    assert crf(0.05, 15) == pytest.approx(0.09634, abs=1e-5)
    assert crf(0.0, 40) == pytest.approx(1 / 40)


def test_catalogo_ordenado_y_coherente():
    cat = load_cable_catalog(reinforcement=REINF)
    assert list(cat.seccion_mm2) == [150, 240, 400]
    assert cat.max_i_ka.is_monotonic_increasing          # más sección, más intensidad
    assert cat.r_ohm_per_km.is_monotonic_decreasing      # y menos resistencia


def test_coste_de_repotenciar_una_linea():
    cat = load_cable_catalog(reinforcement=REINF)
    c = line_reinforcement_cost(2.82, cat.iloc[1])        # 240 mm2
    f = REINF["price_index"]                              # € de 2015 → € de 2025
    assert c["capex_eur"] == pytest.approx(2.82 * 131347 * f)
    assert c["om_eur_year"] == pytest.approx(2.82 * 1363 * f)


def test_coste_de_trafo():
    f = REINF["price_index"]                              # € de 2015 → € de 2025
    sust = trafo_cost(40, REINF)
    assert sust["capex_eur"] == pytest.approx(40 * 16139 * f)    # 645.560 € de 2015 (D14)
    nuevo = trafo_cost(40, REINF, new_position=True)
    assert nuevo["capex_eur"] == pytest.approx((40 * 16139 + 378163 + 98014) * f)
    assert annualized_cost(sust["capex_eur"], 0, 0.05, 40) == pytest.approx(37_624 * f, rel=1e-3)


def test_aplicar_cable_a_una_linea():
    net = pn.create_cigre_network_mv(with_der=False)
    cable = load_cable_catalog(reinforcement=REINF).iloc[1]
    apply_cable(net, 0, cable)
    assert net.line.at[0, "max_i_ka"] == pytest.approx(0.345)
    assert net.line.at[0, "r_ohm_per_km"] == pytest.approx(0.168)
    assert net.line.at[0, "std_type"] == "HEPRZ1 12/20 kV 1x240 Al"
