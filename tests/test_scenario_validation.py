"""El escenario debe encajar con su red: nudos de FV y candidatos válidos."""

import copy

import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.network import build_network

SCENARIO = PROJECT_ROOT / "config" / "scenarios" / "demo_cigre_mv.yaml"


@pytest.fixture
def scenario():
    return copy.deepcopy(load_scenario(SCENARIO))


def test_demo_scenario_is_valid(scenario):
    net = build_network(scenario)
    assert set(net.sgen.bus) == {int(b) for b in scenario["pv"]["buses"]}


@pytest.mark.parametrize(
    "section, key, value, message",
    [
        ("battery", "candidate_buses", [5, 99], "el nudo 99 no existe"),
        ("battery", "candidate_buses", [0, 8], "es el de la red externa"),
        ("battery", "candidate_buses", [8, 8], "está repetido"),
        ("battery", "candidate_buses", ["ocho"], "no es un número de nudo"),
        ("pv", "buses", {77: 1.0}, "el nudo 77 no existe"),
        ("pv", "buses", {5: -1.0}, "potencia pico negativa"),
    ],
)
def test_invalid_scenario_is_rejected(scenario, section, key, value, message):
    scenario[section][key] = value
    with pytest.raises(ValueError, match=message):
        build_network(scenario)


def test_all_problems_reported_together(scenario):
    scenario["battery"]["candidate_buses"] = [99]
    scenario["pv"]["buses"] = {77: 1.0}
    with pytest.raises(ValueError) as err:
        build_network(scenario)
    assert "99" in str(err.value) and "77" in str(err.value)


def test_out_of_service_bus_is_rejected(scenario, tmp_path):
    """Un nudo desactivado en bus.csv no puede ser candidato.

    Al desactivar el nudo 8 la red queda con islas, así que hay dos comprobaciones:
    - validate_scenario_buses, por sí sola, rechaza el nudo 8 como candidato;
    - build_network la rechaza antes, al cargar los CSV, por las islas.
    """
    import shutil

    import pandas as pd

    from bess_research.network import build_network, validate_scenario_buses
    from bess_research.network_io import load_network_csv
    from bess_research.network_validation import NetworkValidationError

    folder = tmp_path / "red"
    shutil.copytree(PROJECT_ROOT / scenario["network"]["folder"], folder)
    bus = pd.read_csv(folder / "bus.csv", index_col="index")
    bus.loc[8, "in_service"] = False
    bus.to_csv(folder / "bus.csv", index_label="index")

    net = load_network_csv(folder, validate=False)
    with pytest.raises(ValueError, match="el nudo 8 está fuera de servicio"):
        validate_scenario_buses(scenario, net, folder)

    scenario["network"]["folder"] = str(folder)   # ruta absoluta: PROJECT_ROOT / abs = abs
    with pytest.raises(NetworkValidationError, match="isla"):
        build_network(scenario)
