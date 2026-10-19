"""Fase 10: comparación de escenarios (costes) y diagnóstico con baterías."""

import numpy as np
import pandas as pd
import pandapower as pp
import pytest

from bess_research.comparacion import battery_capex, energy_cost_day, violation_hours
from bess_research.costes import annualized_cost, crf


def test_capex_baterias_suma_energia_potencia_y_fijo_por_sitio():
    design = pd.DataFrame({"bus": [1, 5], "p_n_mw": [5.0, 4.0], "e_n_mwh": [14.0, 13.0]})
    costs = {"capex_energy_eur_per_mwh": 160000, "capex_power_eur_per_mw": 93750,
             "capex_fixed_eur_per_site": 98014}
    assert battery_capex(design, costs) == pytest.approx(27 * 160000 + 9 * 93750 + 2 * 98014)


def test_coste_energia_valora_la_exportacion_con_signo():
    horas = pd.DataFrame({"p_subestacion_mw": [10.0, -2.0]})
    assert energy_cost_day(horas, np.array([50.0, 40.0]), 1.0) == pytest.approx(500 - 80)


def test_anualizacion_d14():
    # D14: FRC(5 %, 40) = 0,0583 y FRC(5 %, 15) = 0,0963
    assert crf(0.05, 40) == pytest.approx(0.0583, abs=1e-4)
    assert crf(0.05, 15) == pytest.approx(0.0963, abs=1e-4)
    assert annualized_cost(645560, 0, 0.05, 40) == pytest.approx(37_600, rel=0.01)


def test_violaciones_cuenta_horas_elemento():
    t = {"lineas": pd.DataFrame({"sobrecarga": [True, False, True]}),
         "trafos": pd.DataFrame({"sobrecarga": [False, True]}),
         "nudos": pd.DataFrame({"subtension": [False, True], "sobretension": [False, False]})}
    assert violation_hours(t) == 4


def test_diagnose_con_baterias_resta_la_descarga_en_la_subestacion(monkeypatch):
    """La descarga de la batería reduce la potencia en la subestación lo mismo que inyecta (± pérdidas)."""
    from bess_research import diagnostico

    net = pp.create_empty_network()
    hv, mv, b = pp.create_bus(net, 110.0), pp.create_bus(net, 20.0), pp.create_bus(net, 20.0)
    pp.create_ext_grid(net, hv)
    pp.create_transformer(net, hv, mv, std_type="25 MVA 110/20 kV")
    pp.create_line(net, mv, b, length_km=2.0, std_type="NA2XS2Y 1x240 RM/25 12/20 kV")
    pp.create_load(net, b, p_mw=8.0, q_mvar=1.0)
    net.load["categoria"] = "residencial"
    net.load["p_ref_mw"], net.load["q_ref_mvar"] = net.load.p_mw, net.load.q_mvar
    idx = pd.date_range("2026-06-21", periods=2, freq="1h", tz="Europe/Madrid")
    prof = pd.DataFrame({"load_residencial": [1.0, 1.0], "pv_factor": [0.0, 0.0],
                         "price_eur_mwh": [50.0, 50.0]}, index=idx)
    monkeypatch.setattr(diagnostico, "build_profiles", lambda sc: prof)
    sc = {"limits": {"v_min_pu": 0.93, "v_max_pu": 1.07, "loading_max_percent": 80.0}}
    op = pd.DataFrame({"time": idx, "bus": [b, b], "p_charge_mw": [0.0, 0.0], "p_discharge_mw": [0.0, 3.0]})
    h = diagnostico.diagnose(sc, net=net, operation=op)["horas"]
    assert h.bess_mw.tolist() == pytest.approx([0.0, 3.0])
    assert h.p_subestacion_mw[0] - h.p_subestacion_mw[1] == pytest.approx(3.0, abs=0.05)
    assert h.demanda_residencial_mw.tolist() == pytest.approx([8.0, 8.0])


def test_flexibilidad_por_hora_suma_nudos_y_alinea_con_el_horizonte():
    from bess_research.comparacion import flex_mw_per_hour
    idx = pd.date_range("2025-01-01", periods=3, freq="1h", tz="UTC")
    op = pd.DataFrame({"time": [idx[1], idx[1], idx[2]], "bus": [5, 8, 5], "p_flex_mw": [0.5, 0.25, 1.0]})
    assert flex_mw_per_hour(op, idx).tolist() == pytest.approx([0.0, 0.75, 1.0])
    assert flex_mw_per_hour(None, idx).tolist() == [0.0, 0.0, 0.0]
    assert flex_mw_per_hour(op.drop(columns="p_flex_mw"), idx).tolist() == [0.0, 0.0, 0.0]


def test_flexibilidad_fuera_del_horizonte_da_error():
    from bess_research.comparacion import flex_mw_per_hour
    idx = pd.date_range("2025-01-01", periods=2, freq="1h", tz="UTC")
    op = pd.DataFrame({"time": [idx[0] + pd.Timedelta(hours=5)], "bus": [5], "p_flex_mw": [1.0]})
    with pytest.raises(ValueError, match="fuera del horizonte"):
        flex_mw_per_hour(op, idx)


def test_resultados_sin_baterias_conservan_los_nudos_con_flexibilidad(tmp_path, monkeypatch):
    """Sin baterías instaladas, la operación de los nudos con flexibilidad no debe perderse."""
    from bess_research import comparacion
    d = tmp_path / "flex_x_2050"
    d.mkdir()
    pd.DataFrame({"bus": [5, 8], "installed": [0, 0], "p_n_mw": [0.0, 0.0],
                  "e_n_mwh": [0.0, 0.0]}).to_csv(d / "design.csv", index=False)
    pd.DataFrame({"time": [0, 0, 0], "bus": [5, 8, 10], "p_charge_mw": [0.0] * 3,
                  "p_discharge_mw": [0.0] * 3, "p_flex_mw": [0.3, 0.0, 0.0]}).to_parquet(d / "bess_operation.parquet")
    monkeypatch.setattr(comparacion.datos, "RESULTS", tmp_path)
    design, op = comparacion.load_battery_results("2050", "flex_x_{y}")
    assert design.empty
    assert op.bus.tolist() == [5]


def test_flexibilidad_por_hora_lee_la_columna_indicada():
    from bess_research.comparacion import flex_mw_per_hour
    idx = pd.date_range("2025-01-01", periods=2, freq="1h", tz="UTC")
    op = pd.DataFrame({"time": [idx[0], idx[1]], "bus": [5, 5], "p_flex_mw": [0.5, -0.5],
                       "p_shift_dn_mw": [0.5, 0.0]})
    assert flex_mw_per_hour(op, idx).tolist() == pytest.approx([0.5, -0.5])
    assert flex_mw_per_hour(op, idx, "p_shift_dn_mw").tolist() == pytest.approx([0.5, 0.0])
    assert flex_mw_per_hour(op, idx, "p_curtail_mw").tolist() == [0.0, 0.0]
