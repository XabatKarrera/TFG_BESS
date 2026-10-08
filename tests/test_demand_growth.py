"""Crecimiento de la demanda por categoría de carga (demand_growth del escenario)."""

import copy

import numpy as np
import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.network import build_network

BASE = PROJECT_ROOT / "config" / "scenarios" / "escenario_1_base.yaml"
GROWTH = {"residencial": 1.06, "comercial_industrial": 1.10}


@pytest.fixture
def scenario():
    return copy.deepcopy(load_scenario(BASE))


def test_cada_categoria_crece_con_su_factor(scenario):
    ref = build_network(scenario)
    scenario["demand_growth"] = GROWTH
    net = build_network(scenario)
    for cat, f in GROWTH.items():
        m = ref.load.categoria == cat
        assert m.any()
        assert np.allclose(net.load.p_ref_mw[m], ref.load.p_ref_mw[m] * f)
        assert np.allclose(net.load.q_ref_mvar[m], ref.load.q_ref_mvar[m] * f)


def test_sin_clave_no_cambia_nada(scenario):
    a = build_network(scenario)
    scenario["demand_growth"] = {}
    b = build_network(scenario)
    assert np.allclose(a.load.p_ref_mw, b.load.p_ref_mw)


def test_categoria_inexistente(scenario):
    scenario["demand_growth"] = {"hospital": 1.2}
    with pytest.raises(ValueError, match="'hospital' no aparece en load.csv"):
        build_network(scenario)


@pytest.mark.parametrize("valor", [0, -1, "mucho"])
def test_factor_invalido(scenario, valor):
    scenario["demand_growth"] = {"residencial": valor}
    with pytest.raises(ValueError, match="demand_growth mal configurado"):
        build_network(scenario)


def test_el_yaml_admite_demand_growth(tmp_path):
    texto = BASE.read_text(encoding="utf-8") + "\ndemand_growth:\n  residencial: 1.06\n"
    path = tmp_path / "con_crecimiento.yaml"
    path.write_text(texto, encoding="utf-8")
    assert load_scenario(path)["demand_growth"] == {"residencial": 1.06}
