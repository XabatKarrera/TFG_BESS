"""Rendimiento sin perder validez: la linealización rápida (red reutilizada por hora y
arranque en caliente) y el reparto de horas entre procesos dan el mismo resultado que el
cálculo de referencia (una red nueva y un flujo desde cero por perturbación)."""

import numpy as np
import pandas as pd
import pandapower as pp
import pytest

from bess_research.linearization import _branch_parts, _branches, _with_injections, linearize
from bess_research.network import ac_snapshot, add_tap_controllers, run_ac
from bess_research.validation import ac_timeseries


def _red():
    net = pp.create_empty_network()
    hv, mv = pp.create_bus(net, 110.0), pp.create_bus(net, 20.0)
    a, b = pp.create_bus(net, 20.0), pp.create_bus(net, 20.0)
    pp.create_ext_grid(net, hv)
    pp.create_transformer(net, hv, mv, std_type="25 MVA 110/20 kV")
    pp.create_line(net, mv, a, length_km=3.0, std_type="NA2XS2Y 1x240 RM/25 12/20 kV")
    pp.create_line(net, a, b, length_km=3.0, std_type="NA2XS2Y 1x240 RM/25 12/20 kV")
    pp.create_load(net, a, p_mw=6.0, q_mvar=1.5)
    pp.create_load(net, b, p_mw=9.0, q_mvar=2.0)
    net.load["categoria"] = "residencial"
    net.load["p_ref_mw"], net.load["q_ref_mvar"] = net.load.p_mw, net.load.q_mvar
    net.trafo["oltc"] = True
    add_tap_controllers(net, {"enabled": True, "vm_lower_pu": 1.01, "vm_upper_pu": 1.04})
    return net, [a, b]


def _perfiles(T=3):
    idx = pd.date_range("2026-06-21", periods=T, freq="1h", tz="Europe/Madrid")
    return pd.DataFrame({"load_residencial": np.linspace(0.3, 1.0, T), "pv_factor": 0.0,
                         "price_eur_mwh": 50.0}, index=idx)


def _referencia(net, prof, cands, delta, p_ref):
    """Cálculo de referencia: una copia de la red y un flujo desde cero por perturbación."""
    T, C = len(prof), len(cands)
    buses = net.bus.index[~net.bus.index.isin(net.ext_grid.bus)].to_numpy()
    dv = np.zeros((T, len(buses), C))
    dlp = np.zeros((T, len(net.line) + len(net.trafo), C))
    for t in range(T):
        base = _with_injections(net, prof, t, cands, p_ref[t])
        run_ac(base)
        taps = base.trafo.tap_pos.to_numpy()
        for j in range(C):
            snaps = []
            for sign in (+1, -1):
                bump = np.zeros(C)
                bump[j] = sign * delta
                n = _with_injections(net, prof, t, cands, p_ref[t], bump)
                n.trafo["tap_pos"] = taps
                run_ac(n, control=False)
                snaps.append(ac_snapshot(n))
            dv[t, :, j] = (snaps[0]["vm_pu"][buses] - snaps[1]["vm_pu"][buses]) / (2 * delta)
            dlp[t, :, j] = (_branch_parts(snaps[0])[0] - _branch_parts(snaps[1])[0]) / (2 * delta)
    return dv, dlp


@pytest.mark.parametrize("con_baterias", [False, True])
def test_linealizacion_rapida_igual_a_la_de_referencia(con_baterias):
    net, cands = _red()
    prof = _perfiles()
    p_ref = np.array([[1.5, -2.0], [0.0, 3.0], [-1.0, 1.0]]) if con_baterias else np.zeros((3, 2))
    lin = linearize(net, prof, cands, 0.5, p_ref=p_ref)
    dv, dlp = _referencia(net, prof, cands, 0.5, p_ref)
    np.testing.assert_allclose(lin.dv, dv, atol=1e-7)
    np.testing.assert_allclose(lin.dloading_p, dlp, atol=1e-5)


@pytest.mark.slow   # arranca procesos nuevos (≈ 10 s): omitir con  pytest -m "not slow"
def test_procesos_en_paralelo_dan_lo_mismo():
    net, cands = _red()
    prof = _perfiles()
    a = linearize(net, prof, cands, 0.5, workers=1)
    b = linearize(net, prof, cands, 0.5, workers=2)
    for k in ("v0", "dv", "loading_p0", "dloading_p", "loading_q0", "dlosses", "dp_grid", "taps"):
        np.testing.assert_array_equal(getattr(a, k), getattr(b, k))
    op = pd.DataFrame({"time": prof.index, "bus": cands[1], "p_charge_mw": [1.0, 0.0, 0.0],
                       "p_discharge_mw": [0.0, 0.0, 2.0]})
    s1, v1 = ac_timeseries(net, prof, op, {"v_min_pu": 0.93, "v_max_pu": 1.07, "loading_max_percent": 80}, workers=1)
    s2, v2 = ac_timeseries(net, prof, op, {"v_min_pu": 0.93, "v_max_pu": 1.07, "loading_max_percent": 80}, workers=2)
    pd.testing.assert_frame_equal(s1, s2)
    np.testing.assert_array_equal(v1, v2)
