"""Fase 9: linealización con las tomas congeladas.

Red mínima: red externa 110 kV, un trafo 110/20 kV con regulación de tomas y una línea
de MT con una carga al final (candidato a batería).
"""

import numpy as np
import pandas as pd
import pandapower as pp
import pytest

from bess_research import linearization as linmod
from bess_research.linearization import linearize
from bess_research.network import add_tap_controllers, ac_snapshot, network_at, run_ac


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


def test_perturbaciones_con_tomas_congeladas(monkeypatch):
    """El punto de operación se resuelve con regulación; las perturbaciones, sin ella."""
    net, far = _red_oltc()
    calls = []
    real = linmod.run_ac

    def spy(n, control=True, **kw):
        calls.append(control)
        real(n, control=control, **kw)

    monkeypatch.setattr(linmod, "run_ac", spy)
    lin = linearize(net, _perfiles(), [far], delta_mw=0.5)
    T, C = 2, 1
    assert len(calls) == T * (1 + 2 * C)
    assert calls.count(True) == T          # un flujo con regulación por hora
    assert calls.count(False) == 2 * C * T  # ±ΔP sin regulación
    assert lin.taps.shape == (T, len(net.trafo))
    assert not np.isnan(lin.taps).any()


def test_tomas_son_las_del_punto_regulado():
    """La toma guardada coincide con la que deja la regulación en cada hora."""
    net, far = _red_oltc()
    prof = _perfiles()
    lin = linearize(net, prof, [far], delta_mw=0.5)
    for t in range(len(prof)):
        n = network_at(net, prof, t)
        run_ac(n)
        assert lin.taps[t, 0] == pytest.approx(float(n.trafo.tap_pos.iloc[0]))


def test_sensibilidad_reproduce_flujo_con_toma_fija():
    """Con la toma fija, dV/dP predice bien un flujo AC con +1 MW en el candidato."""
    net, far = _red_oltc()
    prof = _perfiles()
    lin = linearize(net, prof, [far], delta_mw=0.5)
    t, dp = 1, 1.0
    n = network_at(net, prof, t)
    n.trafo["tap_pos"] = lin.taps[t]
    pp.create_sgen(n, bus=far, p_mw=dp)
    run_ac(n, control=False)
    v_ac = ac_snapshot(n)["vm_pu"][lin.buses]
    v_lin = lin.v0[t] + lin.dv[t, :, 0] * dp
    assert np.max(np.abs(v_ac - v_lin)) < 1e-3
