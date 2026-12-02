"""La red se guarda y se carga como CSV sin alterar los resultados del flujo AC."""

import numpy as np
import pandapower as pp
import pandapower.networks as pn
import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.network import build_network
from bess_research.network_io import load_network_csv, save_network_csv


def test_csv_round_trip_keeps_power_flow(tmp_path):
    original = pn.create_cigre_network_mv(with_der=False)
    pp.runpp(original)
    save_network_csv(original, tmp_path / "red")
    loaded = load_network_csv(tmp_path / "red")
    pp.runpp(loaded)
    assert np.allclose(loaded.res_bus.vm_pu, original.res_bus.vm_pu)
    assert np.allclose(loaded.res_line.loading_percent, original.res_line.loading_percent)
    assert loaded.switch.closed.tolist() == original.switch.closed.tolist()


def test_save_refuses_to_overwrite(tmp_path):
    net = pn.create_cigre_network_mv(with_der=False)
    save_network_csv(net, tmp_path / "red")
    with pytest.raises(FileExistsError):
        save_network_csv(net, tmp_path / "red")


def test_scenario_network_loads_and_solves():
    sc = load_scenario(PROJECT_ROOT / "config" / "scenarios" / "demo_cigre_mv.yaml")
    net = build_network(sc)
    pp.runpp(net)
    assert net.converged
    assert len(net.sgen) == len(sc["pv"]["buses"])
