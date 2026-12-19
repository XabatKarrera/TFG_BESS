"""Fase 9: carga de las ramas con signo (el flujo puede invertirse con la batería).

Misma red mínima que test_linearization_oltc.py: 110/20 kV con regulación de tomas y una
línea de MT con carga al final. Con la carga baja (hora 0) y 10 MW inyectados al final de
la línea, el flujo de la línea se invierte.
"""

import numpy as np
import pandas as pd
import pandapower as pp
import pytest

from bess_research.linearization import linear_loading, linearize
from bess_research.network import network_at, run_ac
from bess_research.network import add_tap_controllers


def _red_oltc():
    net = pp.create_empty_network()
    hv = pp.create_bus(net, vn_kv=110.0)
    mv = pp.create_bus(net, vn_kv=20.0)
    far = pp.create_bus(net, vn_kv=20.0)
    pp.create_ext_grid(net, hv, vm_pu=1.0)
    pp.create_transformer(net, hv, mv, std_type="25 MVA 110/20 kV")
    pp.create_line(net, mv, far, length_km=5.0, std_type="NA2XS2Y 1x240 RM/25 12/20 kV")
    pp.create_load(net, far, p_mw=15.0, q_mvar=3.0)
    net.load["categoria"] = "residencial"
    net.load["p_ref_mw"] = net.load.p_mw
    net.load["q_ref_mvar"] = net.load.q_mvar
    net.trafo["oltc"] = True
    add_tap_controllers(net, {"enabled": True, "vm_lower_pu": 1.01, "vm_upper_pu": 1.04})
    return net, far


def _perfiles():
    idx = pd.date_range("2026-06-21", periods=2, freq="1h", tz="Europe/Madrid")
    return pd.DataFrame({"load_residencial": [0.3, 1.0], "pv_factor": [0.0, 0.0],
                         "price_eur_mwh": [50.0, 80.0]}, index=idx)


def _carga_ac(net, prof, t, far, p, taps):
    n = network_at(net, prof, t)
    n.trafo["tap_pos"] = taps
    pp.create_sgen(n, bus=far, p_mw=p)
    run_ac(n, control=False)
    return np.concatenate([n.res_line.loading_percent, n.res_trafo.loading_percent])


def test_partes_activa_y_reactiva_reconstruyen_la_carga():
    net, far = _red_oltc()
    lin = linearize(net, _perfiles(), [far], delta_mw=0.5)
    np.testing.assert_allclose(np.hypot(lin.loading_p0, lin.loading_q0), lin.loading0, rtol=1e-9)


@pytest.mark.parametrize("p", [-5.0, 5.0, 10.0])
def test_carga_lineal_sigue_al_ac_aunque_se_invierta_el_flujo(p):
    net, far = _red_oltc()
    prof = _perfiles()
    lin = linearize(net, prof, [far], delta_mw=0.5)
    t = 0                                   # carga baja: 4,5 MW al final de la línea
    l_ac = _carga_ac(net, prof, t, far, p, lin.taps[t])
    p_net = np.zeros((len(prof), 1))
    p_net[t, 0] = p
    l_lin = linear_loading(lin, p_net)[t]
    assert np.max(np.abs(l_lin - l_ac)) < 5.0      # puntos de carga
    if p == 10.0:                           # flujo invertido: |I| lineal antiguo daría < 0
        old = lin.loading0[t] + lin.dloading[t, :, 0] * p
        assert old.min() < 0 < l_ac.min()
