"""Desplazamiento de la recarga del VE dentro de la noche (D32): ventanas, topes y balance."""

import pandas as pd
import pandapower as pp
import pytest

from bess_research.linearization import linearize
from bess_research.optimization import build_model, shift_windows


def test_ventanas_dentro_del_dia_y_cruzando_medianoche():
    idx = pd.date_range("2026-01-15 18:00", periods=16, freq="1h", tz="Europe/Madrid")   # 18:00 ... 09:00
    w = shift_windows(idx, [0, 8])
    assert (w[:6] == -1).all() and w[6] >= 0 and (w[6:14] == w[6]).all() and (w[14:] == -1).all()
    w = shift_windows(idx, [20, 8])
    assert (w[:2] == -1).all() and w[2] >= 0 and (w[2:14] == w[2]).all() and (w[14:] == -1).all()
    with pytest.raises(ValueError, match="window"):
        shift_windows(idx, [8, 8])


def _red():
    net = pp.create_empty_network()
    hv, mv = pp.create_bus(net, 110.0), pp.create_bus(net, 20.0)
    a, b = pp.create_bus(net, 20.0), pp.create_bus(net, 20.0)
    pp.create_ext_grid(net, hv)
    pp.create_transformer(net, hv, mv, std_type="25 MVA 110/20 kV")
    for f, t in ((mv, a), (a, b)):
        pp.create_line(net, f, t, length_km=2.0, std_type="NA2XS2Y 1x240 RM/25 12/20 kV")
    pp.create_load(net, b, p_mw=3.0, q_mvar=1.0)
    pp.create_load(net, b, p_mw=1.0, q_mvar=0.0)
    net.load["categoria"] = ["residencial", "ve_hogar_gestionada"]
    net.load["p_ref_mw"], net.load["q_ref_mvar"] = net.load.p_mw, net.load.q_mvar
    idx = pd.date_range("2026-01-15 22:00", periods=4, freq="1h", tz="Europe/Madrid")   # 22, 23, 0, 1 h
    prof = pd.DataFrame({"load_residencial": [1.0] * 4, "load_ve_hogar_gestionada": [1.0, 1.0, 0.5, 1.0],
                         "pv_factor": [0.0] * 4, "price_eur_mwh": [50.0] * 4}, index=idx)
    return net, [a, b], prof


def _sc(**shift):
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
        "ev_shift": dict(enabled=True, price_eur_mwh=5.0, **shift),
    }


def test_topes_solo_en_la_ventana_y_balance_por_noche():
    net, cands, prof = _red()
    lin = linearize(net, prof, cands, delta_mw=0.5)
    m = build_model(lin, prof, _sc(window=[0, 8], k=1.5, buses=cands), net=net)
    # nudo b: recarga de VE 1, 1, 0,5 y 1 MW; solo las horas 0 y 1 están en la ventana
    assert [m.Pdn[1, t].ub for t in m.T] == pytest.approx([0.0, 0.0, 0.5, 1.0])
    assert [m.Pup[1, t].ub for t in m.T] == pytest.approx([0.0, 0.0, 1.0, 0.5])   # 1,5 · 1 MW − recarga
    assert [m.Pdn[0, t].ub for t in m.T] == pytest.approx([0.0] * 4)                # nudo sin VE
    assert len(m.N) == 1 and len(m.shift_balance) == 2                              # una noche × 2 nudos


def test_desplazamiento_sin_red_o_con_k_menor_que_1_da_error():
    net, cands, prof = _red()
    lin = linearize(net, prof, cands, delta_mw=0.5)
    with pytest.raises(ValueError, match="necesita la red"):
        build_model(lin, prof, _sc(buses=cands))
    with pytest.raises(ValueError, match="k debe ser"):
        build_model(lin, prof, _sc(k=0.8, buses=cands), net=net)
