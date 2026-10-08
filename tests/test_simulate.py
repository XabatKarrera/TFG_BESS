"""Simulación de 24 h por línea y hora: coherencia con pandapower y detección de sobrecargas."""

import numpy as np
import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.network import build_network, build_profiles, network_at, run_ac
from bess_research.simulate import branch_timeseries, overload_summary

SCENARIO = PROJECT_ROOT / "config" / "scenarios" / "demo_cigre_mv.yaml"


@pytest.fixture(scope="module")
def case():
    sc = load_scenario(SCENARIO)
    net, profiles = build_network(sc), build_profiles(sc)
    lines, trafos = branch_timeseries(net, profiles, 100.0)
    return net, profiles, lines, trafos


def test_one_row_per_element_and_hour(case):
    net, profiles, lines, trafos = case
    assert len(lines) == len(profiles) * len(net.line)
    assert len(trafos) == len(profiles) * len(net.trafo)
    assert not lines.isna().any().any()


def test_matches_pandapower_at_one_hour(case):
    net, profiles, lines, _ = case
    n = network_at(net, profiles, 21)
    run_ac(n)
    h = lines[lines.hour == 21].set_index("line")
    assert np.allclose(h.i_a, n.res_line.i_ka * 1000)
    assert np.allclose(h.loading_pct, n.res_line.loading_percent)


def test_current_and_loading_consistent(case):
    _, _, lines, _ = case
    assert np.allclose(lines.loading_pct, lines.i_a / lines.i_max_a * 100, rtol=1e-6)
    assert np.allclose(lines.margin_a, lines.i_max_a - lines.i_a)       # criterio 100 %


def test_reference_case_has_no_overload(case):
    """Caso de referencia: línea más cargada 90,9 % (2-3, 21 h); trafo 99,4 %."""
    _, _, lines, trafos = case
    assert not lines.overload.any() and not trafos.overload.any()
    worst = lines.loc[lines.loading_pct.idxmax()]
    assert worst["name"] == "Line 2-3" and worst.hour == 21
    assert worst.loading_pct == pytest.approx(90.9, abs=0.05)
    assert trafos.loading_pct.max() == pytest.approx(99.4, abs=0.05)


def test_lower_threshold_detects_overload(case):
    """Con un criterio del 85 %, las líneas 1-2 y 2-3 aparecen sobrecargadas a las 21 h."""
    net, profiles, _, _ = case
    lines, trafos = branch_timeseries(net, profiles, 85.0)
    summary = overload_summary(lines, trafos)
    lin = summary[summary.tipo == "línea"]
    assert set(lin.nombre) == {"Line 1-2", "Line 2-3"}
    assert (lin.hora_peor == 21).all()
    assert (lin.exceso_a > 0).all()
    assert (summary[summary.tipo == "trafo"].carga_max_pct > 85).all()
