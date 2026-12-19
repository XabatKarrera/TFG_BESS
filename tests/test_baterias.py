"""Fase 9: costes de baterías (D13) y escenarios 4."""

import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.network import build_network

SC = PROJECT_ROOT / "config" / "scenarios"


@pytest.mark.parametrize("year", ["2030", "2050"])
def test_escenario_4_hereda_limite_80_y_costes_d13(year):
    sc = load_scenario(SC / f"baterias_{year}.yaml")
    assert sc["scenario"]["name"] == f"baterias_{year}"
    assert sc["limits"]["loading_max_percent"] == 80.0   # lo usa optimization.build_model
    c = sc["costs"]
    assert c["capex_energy_eur_per_mwh"] == pytest.approx(128000 * 1.25)
    assert c["capex_power_eur_per_mw"] == pytest.approx(75000 * 1.25)
    assert c["capex_fixed_eur_per_site"] == pytest.approx(98014 * sc["reinforcement"]["price_index"])
    assert sc["battery"]["max_sites"] == (2 if year == "2030" else 3)


@pytest.mark.parametrize("year", ["2030", "2050"])
def test_escenario_4_misma_red_que_escenario_2(year):
    s2 = load_scenario(SC / f"sin_actuar_{year}.yaml")
    s4 = load_scenario(SC / f"baterias_{year}.yaml")
    for key in ("network", "time", "site", "profiles", "demand_growth", "pv", "ev", "oltc"):
        assert s4.get(key) == s2.get(key), key


@pytest.mark.parametrize("year", ["2030", "2050"])
def test_candidatos_validos_en_la_red(year):
    build_network(load_scenario(SC / f"baterias_{year}.yaml"))  # validate_scenario_buses


def test_demo_conserva_costes_y_limite():
    sc = load_scenario(SC / "demo_cigre_mv.yaml")
    assert sc["limits"]["loading_max_percent"] == 100.0
    assert sc["costs"]["capex_energy_eur_per_mwh"] == 250000
    assert sc["costs"]["capex_power_eur_per_mw"] == 120000
    assert sc["costs"]["capex_fixed_eur_per_site"] == pytest.approx(50000 * sc["reinforcement"]["price_index"])
