"""Tope físico de la flexibilidad de demanda: reducción <= f · demanda del nudo en cada hora."""

import pandas as pd
import pandapower as pp
import pytest

from bess_research.linearization import linearize
from bess_research.network import bus_demand_mw
from bess_research.optimization import build_model


def _red():
    net = pp.create_empty_network()
    hv, mv = pp.create_bus(net, 110.0), pp.create_bus(net, 20.0)
    a, b = pp.create_bus(net, 20.0), pp.create_bus(net, 20.0)
    pp.create_ext_grid(net, hv)
    pp.create_transformer(net, hv, mv, std_type="25 MVA 110/20 kV")
    for f, t in ((mv, a), (a, b)):
        pp.create_line(net, f, t, length_km=2.0, std_type="NA2XS2Y 1x240 RM/25 12/20 kV")
    pp.create_load(net, b, p_mw=4.0, q_mvar=1.0)
    pp.create_load(net, b, p_mw=1.0, q_mvar=0.0)
    net.load["categoria"] = ["residencial", "ve_hogar_libre"]
    net.load["p_ref_mw"], net.load["q_ref_mvar"] = net.load.p_mw, net.load.q_mvar
    idx = pd.date_range("2026-01-15", periods=2, freq="1h", tz="Europe/Madrid")
    prof = pd.DataFrame({"load_residencial": [0.5, 1.0], "load_ve_hogar_libre": [1.0, 0.0],
                         "pv_factor": [0.0, 0.0], "price_eur_mwh": [50.0, 50.0]}, index=idx)
    return net, [a, b], prof


def _sc(**flex):
    return {
        "battery": dict(max_sites=0, p_max_mw=2.0, e_max_mwh=8.0, e_to_p_min_h=1, e_to_p_max_h=4,
                        efficiency_charge=0.95, efficiency_discharge=0.95, soc_min=0.1, soc_max=0.9,
                        soc_initial=0.5, relax_complementarity=True),
        "costs": dict(capex_energy_eur_per_mwh=160000, capex_power_eur_per_mw=93750,
                      capex_fixed_eur_per_site=98014, lifetime_years=15, discount_rate=0.05,
                      degradation_eur_per_mwh=10, penalty_voltage_eur_per_pu_h=50000,
                      penalty_loading_eur_per_percent_h=500),
        "limits": dict(v_min_pu=0.93, v_max_pu=1.07, loading_max_percent=80.0),
        "time": dict(timestep_hours=1.0),
        "linearization": dict(voltage_margin_pu=0.003, loading_margin_percent=1.0),
        "flexibility": dict(enabled=True, price_eur_mwh=25.0, **flex),
    }


def test_demanda_por_nudo_y_hora_con_y_sin_filtro_de_categorias():
    net, (a, b), prof = _red()
    assert bus_demand_mw(net, prof, [a, b]).ravel().tolist() == pytest.approx([0.0, 3.0, 0.0, 4.0])
    assert bus_demand_mw(net, prof, [a, b], ["ve_hogar_libre"]).ravel().tolist() == pytest.approx([0.0, 1.0, 0.0, 0.0])
    with pytest.raises(ValueError, match="sin cargas"):
        bus_demand_mw(net, prof, [b], ["ve_trabajo"])


def test_la_flexibilidad_no_supera_la_demanda_del_nudo():
    net, cands, prof = _red()
    lin = linearize(net, prof, cands, delta_mw=0.5)
    m = build_model(lin, prof, _sc(max_mw=10.0, max_share_of_load=0.5, buses=cands), net=net)
    assert [m.Pflex[1, t].ub for t in m.T] == pytest.approx([1.5, 2.0])   # 0,5 × (3 y 4 MW)
    assert [m.Pflex[0, t].ub for t in m.T] == pytest.approx([0.0, 0.0])   # nudo sin carga
    m = build_model(lin, prof, _sc(max_mw=1.8, buses=cands), net=net)     # f = 1, tope de 1,8 MW
    assert [m.Pflex[1, t].ub for t in m.T] == pytest.approx([1.8, 1.8])


def test_flexibilidad_sin_red_da_error():
    net, cands, prof = _red()
    lin = linearize(net, prof, cands, delta_mw=0.5)
    with pytest.raises(ValueError, match="necesita la red"):
        build_model(lin, prof, _sc(max_mw=1.0, buses=cands))
