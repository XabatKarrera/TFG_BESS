"""Verificaciones 2 y 4: flujo AC en una red de prueba y Pyomo con HiGHS/Gurobi."""

import pandapower as pp
import pandapower.networks as pn
import pyomo.environ as pyo
import pytest

from bess_research.optimization import available_solvers


def test_ac_powerflow_cigre_mv():
    net = pn.create_cigre_network_mv(with_der=False)
    pp.runpp(net, numba=False)
    assert net.converged
    assert net.res_bus.vm_pu.between(0.9, 1.1).all()
    assert net.res_line.loading_percent.notna().all()
    assert net.res_trafo.loading_percent.notna().all()
    assert net.res_line.pl_mw.sum() > 0


def _small_milp():
    m = pyo.ConcreteModel()
    m.x = pyo.Var(bounds=(0, 10))
    m.y = pyo.Var(domain=pyo.Binary)
    m.c1 = pyo.Constraint(expr=m.x <= 4 + 6 * m.y)
    m.obj = pyo.Objective(expr=-m.x + 3 * m.y, sense=pyo.minimize)   # óptimo: y=1, x=10, obj=-7
    return m


@pytest.mark.parametrize("solver", ["appsi_highs", "gurobi_direct"])
def test_pyomo_milp(solver):
    if not available_solvers()[solver]:
        pytest.skip(f"{solver} no disponible (Gurobi requiere licencia)")
    m = _small_milp()
    res = pyo.SolverFactory(solver).solve(m)
    assert res.solver.termination_condition == pyo.TerminationCondition.optimal
    assert pyo.value(m.obj) == pytest.approx(-7.0)


def test_pvlib_clearsky():
    import pandas as pd
    import pvlib
    loc = pvlib.location.Location(43.26, -2.93, tz="Europe/Madrid")
    cs = loc.get_clearsky(pd.date_range("2026-06-21 12:00", periods=3, freq="1h", tz="Europe/Madrid"))
    assert (cs.ghi > 500).all()


@pytest.mark.slow
def test_simbench_grid_loads_and_solves():
    import simbench as sb
    net = sb.get_simbench_net("1-MV-rural--0-sw")
    pp.runpp(net, numba=False)
    assert net.converged
    profiles = sb.get_absolute_values(net, profiles_instead_of_study_cases=True)
    assert profiles[("load", "p_mw")].shape[1] == len(net.load)   # perfiles anuales por carga


def test_pandapower_uses_numba():
    """numba debe estar disponible para acelerar los flujos de pandapower."""
    net = pn.create_cigre_network_mv(with_der=False)
    pp.runpp(net, numba=True)
    assert net._options["numba"], "pandapower no ha podido usar numba"
