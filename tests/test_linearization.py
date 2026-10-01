"""La linealización debe reproducir el flujo AC para inyecciones moderadas."""

from pathlib import Path

import numpy as np
import pandapower as pp

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.linearization import linearize
from bess_research.network import ac_snapshot, build_network, build_profiles, network_at, run_ac


def test_linear_voltage_matches_ac_for_1mw():
    sc = load_scenario(Path(PROJECT_ROOT / "config" / "scenarios" / "demo_cigre_mv.yaml"))
    net = build_network(sc)
    profiles = build_profiles(sc).iloc[[20]]          # hora de punta
    lin = linearize(net, profiles, [10], delta_mw=0.5)
    n = network_at(net, profiles, 0)
    pp.create_sgen(n, bus=10, p_mw=1.0)
    run_ac(n)
    v_ac = ac_snapshot(n)["vm_pu"][lin.buses]
    v_lin = lin.v0[0] + lin.dv[0, :, 0] * 1.0
    assert np.abs(v_lin - v_ac).max() < 2e-3
