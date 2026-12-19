"""Fase 9: fase B de la linealización sucesiva (emplazamientos fijos)."""

import pandas as pd
import pandapower as pp
import pyomo.environ as pyo

from bess_research.linearization import linearize
from bess_research.optimization import build_model, fix_sites


def _red():
    net = pp.create_empty_network()
    hv, mv = pp.create_bus(net, 110.0), pp.create_bus(net, 20.0)
    a, b = pp.create_bus(net, 20.0), pp.create_bus(net, 20.0)
    pp.create_ext_grid(net, hv)
    pp.create_transformer(net, hv, mv, std_type="25 MVA 110/20 kV")
    for f, t in ((mv, a), (a, b)):
        pp.create_line(net, f, t, length_km=2.0, std_type="NA2XS2Y 1x240 RM/25 12/20 kV")
    pp.create_load(net, b, p_mw=5.0, q_mvar=1.0)
    net.load["categoria"] = "residencial"
    net.load["p_ref_mw"], net.load["q_ref_mvar"] = net.load.p_mw, net.load.q_mvar
    return net, [a, b]


def _sc():
    return {
        "battery": dict(max_sites=2, p_max_mw=2.0, e_max_mwh=8.0, e_to_p_min_h=1, e_to_p_max_h=4,
                        efficiency_charge=0.95, efficiency_discharge=0.95, soc_min=0.1, soc_max=0.9,
                        soc_initial=0.5),
        "costs": dict(capex_energy_eur_per_mwh=160000, capex_power_eur_per_mw=93750,
                      capex_fixed_eur_per_site=98014, lifetime_years=15, discount_rate=0.05,
                      degradation_eur_per_mwh=10, penalty_voltage_eur_per_pu_h=50000,
                      penalty_loading_eur_per_percent_h=500),
        "limits": dict(v_min_pu=0.93, v_max_pu=1.07, loading_max_percent=80.0),
        "time": dict(timestep_hours=1.0),
        "linearization": dict(voltage_margin_pu=0.003, loading_margin_percent=1.0),
    }


def test_fix_sites_fija_emplazamientos_y_deja_libre_el_tamano():
    net, cands = _red()
    idx = pd.date_range("2026-06-21", periods=2, freq="1h", tz="Europe/Madrid")
    prof = pd.DataFrame({"load_residencial": [0.5, 1.0], "pv_factor": [0.0, 0.0],
                         "price_eur_mwh": [40.0, 90.0]}, index=idx)
    lin = linearize(net, prof, cands, delta_mw=0.5)
    m = build_model(lin, prof, _sc())
    fix_sites(m, lin, [cands[1]])
    assert [m.y[c].fixed for c in m.C] == [True, True]
    assert [pyo.value(m.y[c]) for c in m.C] == [0, 1]
    assert not m.Pn[1].fixed and not m.En[1].fixed
